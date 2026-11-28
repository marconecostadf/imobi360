"""Avaliações de imóvel agendadas pelo corretor, com convocação de superior e lembretes parametrizáveis."""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, notify, visible_owner_ids, logger, ROLE_LABEL
from routes_leads import hist

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
SIT = {"agendada": "Agendada", "confirmada": "Confirmada", "realizada": "Realizada", "reagendada": "Reagendada", "cancelada": "Cancelada"}
SUPERIORES = ("SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
CFG0 = {"id": "avaliacoes", "lembretes": [{"qtd": 1, "unidade": "dias", "para": "ambos"}, {"qtd": 1, "unidade": "horas", "para": "ambos"}], "reenvio_horas": 2}
MIN = {"dias": 1440, "horas": 60, "minutos": 1}


async def cfg():
    return {**CFG0, **(await db.settings.find_one({"id": "avaliacoes"}, {"_id": 0}) or {})}


def _fmt(s, f="%d/%m/%Y às %H:%M"):
    try:
        return datetime.fromisoformat(s).astimezone(TZ).strftime(f) if s else ""
    except (ValueError, TypeError):
        return "data inválida"


def _utc(s):
    try:
        d = datetime.fromisoformat((s or "").replace("Z", "+00:00"))
    except (ValueError, TypeError):
        raise HTTPException(400, "Informe uma data válida (dd/mm/aaaa) e a hora no formato hh:mm")
    return (d if d.tzinfo else d.replace(tzinfo=TZ)).astimezone(timezone.utc).isoformat()


async def superiores_de(uid):
    """Superiores na estrutura do corretor (Supervisor, Gerente, Gerente Administrativo/Administrador, Diretor)."""
    out, seen = [], set()
    cur = await db.users.find_one({"id": uid}, {"_id": 0})
    while cur and cur.get("superior_id") and cur["superior_id"] not in seen:
        seen.add(cur["superior_id"])
        cur = await db.users.find_one({"id": cur["superior_id"], "active": True}, {"_id": 0, "id": 1, "name": 1, "role": 1, "superior_id": 1, "perfil": 1})
        if cur and cur["role"] in SUPERIORES:
            out.append(cur)
    extra = await db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["DIRETOR", "GERENTE_ADM", "ADMIN"]}, "id": {"$nin": [x["id"] for x in out] + [uid]}},
                                {"_id": 0, "id": 1, "name": 1, "role": 1, "perfil": 1}).to_list(50)
    return [{"id": x["id"], "name": x["name"], "cargo": ROLE_LABEL.get(x.get("perfil") or x["role"], x["role"])} for x in out + extra]


def _lembretes(inicio, c):
    ini = datetime.fromisoformat(inicio)
    return [{"em": iso(ini - timedelta(minutes=int(l["qtd"]) * MIN[l["unidade"]])), "para": l["para"], "rot": f"{l['qtd']} {l['unidade']} antes", "enviado": False}
            for l in c["lembretes"] if int(l.get("qtd") or 0) > 0]


class AvalIn(BaseModel):
    proprietario: dict
    imovel: dict
    inicio: str
    duracao_min: int = 60
    responsavel_id: Optional[str] = None
    convocar: bool = False
    convocados: list = []
    mensagem: str = ""
    fotos: list = []


def _txt(a):
    im = a["imovel"]
    lugar = ", ".join(x for x in [im.get("bairro"), im.get("cidade")] if x)
    return f"{a['corretor_nome']} convocou você para acompanhar a avaliação em {_fmt(a['inicio'])} – {im.get('tipo') or 'imóvel'}" + (f", {lugar}" if lugar else "")


def _mapa(im):
    end = ", ".join(str(x) for x in [im.get("logradouro"), im.get("numero"), im.get("bairro"), im.get("cidade"), im.get("uf"), im.get("cep")] if x)
    return f"https://www.google.com/maps/search/?api=1&query={re.sub(r' ', '+', end)}" if end else ""


async def _convocar(a, ids, user):
    for uid in ids:
        if any(c["user_id"] == uid for c in a["convocados"]):
            continue
        u = await db.users.find_one({"id": uid}, {"_id": 0, "name": 1}) or {}
        a["convocados"].append({"user_id": uid, "nome": u.get("name"), "status": "aguardando", "motivo": "", "reenviado": False, "parecer": ""})
        await notify("avaliacao.convocacao", "Convocação para acompanhar avaliação", _txt(a) + (f". Mensagem: {a['mensagem']}" if a.get("mensagem") else ""), None,
                     extra_users=[uid], link=f"/avaliacoes?id={a['id']}", admins=False, critico=True)


@router.get("/avaliacoes/config")
async def get_cfg(user=Depends(require("avaliacoes.ver"))):
    return await cfg()


class CfgIn(BaseModel):
    lembretes: list
    reenvio_horas: float = 2


@router.put("/avaliacoes/config")
async def put_cfg(body: CfgIn, user=Depends(require("avaliacoes.config"))):
    ls = []
    for l in body.lembretes:
        if l.get("unidade") not in MIN or l.get("para") not in ("corretor", "superiores", "ambos") or int(l.get("qtd") or 0) <= 0:
            raise HTTPException(400, "Lembrete inválido: informe a antecedência (dias, horas ou minutos) e para quem vai")
        ls.append({"qtd": int(l["qtd"]), "unidade": l["unidade"], "para": l["para"]})
    await db.settings.update_one({"id": "avaliacoes"}, {"$set": {"lembretes": ls, "reenvio_horas": max(float(body.reenvio_horas), 0)}}, upsert=True)
    await audit(user, "config.avaliacoes", "settings", "avaliacoes", {"lembretes": ls})
    return {"ok": True}


@router.get("/avaliacoes/superiores")
async def sup(user=Depends(require("avaliacoes.ver"))):
    return await superiores_de(user["id"])


async def _scope(user):
    if "avaliacoes.equipe" not in user["permissions"]:
        return {"$or": [{"corretor_id": user["id"]}, {"convocados.user_id": user["id"]}]}
    ids = await visible_owner_ids(user)
    return {} if ids is None else {"$or": [{"corretor_id": {"$in": ids}}, {"convocados.user_id": user["id"]}]}


@router.get("/avaliacoes")
async def listar(situacao: Optional[str] = None, de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, com_superior: bool = False,
                 user=Depends(require("avaliacoes.ver"))):
    f = await _scope(user)
    f["descarte"] = {"$exists": False}  # descartadas ficam na aba "Descartadas"
    if situacao:
        f["situacao"] = situacao
    if corretor_id:
        f["corretor_id"] = corretor_id
    if com_superior:
        f["convocados.0"] = {"$exists": True}
    if de or ate:
        f["inicio"] = {**({"$gte": _utc(de + "T00:00")} if de else {}), **({"$lte": _utc(ate + "T23:59")} if ate else {})}
    out = await db.avaliacoes.find(f, {"_id": 0}).sort("inicio", 1).to_list(2000)
    for a in out:
        a["convocado_por_mim"] = any(c["user_id"] == user["id"] for c in a.get("convocados") or [])
    return out


async def _get(aid, user):
    # quem decide tickets (Gerente Adm./Diretor, perfis correlatos) abre qualquer avaliação para decidir
    livre = user["role"] in ("GERENTE_ADM", "DIRETOR") and "avaliacoes.tickets" in user["permissions"]
    a = await db.avaliacoes.find_one({"id": aid, **({} if livre else await _scope(user))}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Avaliação não encontrada")
    return a


async def _ag_sync(a):
    """Agenda do corretor e dos superiores que confirmaram."""
    await db.agenda.delete_many({"avaliacao_id": a["id"]})
    if a["situacao"] in ("cancelada", "realizada"):
        return
    quem = [(a["corretor_id"], a["corretor_nome"])] + [(c["user_id"], c["nome"]) for c in a["convocados"] if c["status"] == "confirmado"]
    for uid, nome in quem:
        await db.agenda.insert_one({"id": new_id(), "avaliacao_id": a["id"], "origem": "avaliacao", "lead_id": None, "lead_nome": a["proprietario"].get("nome"),
                                    "lead_telefone": a["proprietario"].get("telefone"), "produto_nome": f"Avaliação – {a['imovel'].get('tipo') or 'imóvel'}",
                                    "corretor_id": uid, "corretor_nome": nome, "inicio": a["inicio"], "tipo": "reuniao", "descricao": f"Avaliação de imóvel ({a['imovel'].get('bairro') or ''})",
                                    "status": "agendado", "alertas": [], "created_at": iso(), "historico": []})


@router.post("/avaliacoes")
async def criar(body: AvalIn, user=Depends(require("avaliacoes.ver"))):
    if not (body.proprietario.get("nome") or "").strip() or not re.sub(r"\D", "", body.proprietario.get("telefone") or ""):
        raise HTTPException(400, "Informe nome e telefone do proprietário/solicitante")
    inicio = _utc(body.inicio)
    if inicio < iso():
        raise HTTPException(400, "A data da avaliação já passou")
    resp = user
    if body.responsavel_id and body.responsavel_id != user["id"]:
        if user["role"] not in ("GERENTE", "GERENTE_ADM", "ADMIN", "DIRETOR"):
            raise HTTPException(403, "Só o Gerente pode indicar outro responsável")
        resp = await db.users.find_one({"id": body.responsavel_id, "active": True}, {"_id": 0}) or HTTPException
        if resp is HTTPException:
            raise HTTPException(400, "Responsável inválido")
    c = await cfg()
    a = {"id": new_id(), "proprietario": body.proprietario, "imovel": body.imovel, "inicio": inicio, "duracao_min": body.duracao_min, "fotos": body.fotos,
         "corretor_id": resp["id"], "corretor_nome": resp["name"], "criado_por": user["id"], "situacao": "agendada", "mensagem": body.mensagem.strip(),
         "convocados": [], "lembretes": _lembretes(inicio, c), "historico": [hist(user, "Avaliação agendada")], "created_at": iso()}
    if body.convocar and body.convocados:
        await _convocar(a, body.convocados, user)
    await db.avaliacoes.insert_one(dict(a))
    await _ag_sync(a)
    await audit(user, "avaliacao.criada", "avaliacao", a["id"], {"inicio": inicio})
    a.pop("_id", None)
    return a


def _pode_alterar(a, user):
    if a["corretor_id"] != user["id"] and user["role"] not in ("ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE"):
        raise HTTPException(403, "Somente o corretor ou a gerência alteram a avaliação")


@router.put("/avaliacoes/{aid}")
async def editar(aid: str, body: AvalIn, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    _pode_alterar(a, user)
    novo = _utc(body.inicio)
    mudou = novo != a["inicio"]
    if mudou and a["situacao"] in ("cancelada", "realizada"):
        raise HTTPException(400, "Avaliação cancelada ou realizada não pode ser reagendada")
    a.update(proprietario=body.proprietario, imovel=body.imovel, duracao_min=body.duracao_min, mensagem=body.mensagem.strip(), fotos=body.fotos)
    if mudou:
        a.update(inicio=novo, situacao="reagendada", lembretes=_lembretes(novo, await cfg()))
        a["historico"].append(hist(user, f"Reagendada para {_fmt(novo)}"))
        for cv in a["convocados"]:
            cv["reenviado"] = False
        await notify("avaliacao.alterada", "Avaliação reagendada", f"A avaliação de {a['corretor_nome']} foi reagendada para {_fmt(novo)}", None,
                     extra_users=[cv["user_id"] for cv in a["convocados"] if cv["status"] != "recusado"], link=f"/avaliacoes?id={aid}", admins=False)
    if body.convocar:
        await _convocar(a, body.convocados, user)
    await db.avaliacoes.update_one({"id": aid}, {"$set": {k: a[k] for k in ("proprietario", "imovel", "duracao_min", "mensagem", "fotos", "inicio", "situacao", "lembretes", "historico", "convocados")}})
    await _ag_sync(a)
    return a


class SitIn(BaseModel):
    situacao: str
    motivo: str = ""
    valor_avaliado: Optional[float] = None
    parecer: str = ""
    anexos: list = []


@router.post("/avaliacoes/{aid}/situacao")
async def situacao(aid: str, body: SitIn, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    _pode_alterar(a, user)
    if body.situacao not in SIT or body.situacao == "reagendada":
        raise HTTPException(400, "Situação inválida (para reagendar, altere a data)")
    if body.situacao == "cancelada" and not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo do cancelamento")
    s = {"situacao": body.situacao}
    if body.situacao == "realizada":
        s.update(valor_avaliado=body.valor_avaliado, parecer=body.parecer.strip(), anexos=body.anexos, realizada_em=iso())
    if body.situacao == "cancelada":
        s["motivo_cancelamento"] = body.motivo.strip()
        await notify("avaliacao.alterada", "Avaliação cancelada", f"A avaliação de {a['corretor_nome']} em {_fmt(a['inicio'])} foi cancelada: {body.motivo.strip()}", None,
                     extra_users=[c["user_id"] for c in a["convocados"] if c["status"] != "recusado"], link=f"/avaliacoes?id={aid}", admins=False)
    await db.avaliacoes.update_one({"id": aid}, {"$set": s, "$push": {"historico": hist(user, f"Situação: {SIT[body.situacao]}" + (f" — {body.motivo.strip()}" if body.motivo.strip() else ""))}})
    a.update(s)
    await _ag_sync(a)
    return a


class RespIn(BaseModel):
    aceitar: bool
    motivo: str = ""


@router.post("/avaliacoes/{aid}/resposta")
async def responder(aid: str, body: RespIn, user=Depends(require("avaliacoes.equipe"))):
    a = await _get(aid, user)
    cv = next((c for c in a["convocados"] if c["user_id"] == user["id"]), None)
    if not cv:
        raise HTTPException(403, "Você não foi convocado para esta avaliação")
    cv.update(status="confirmado" if body.aceitar else "recusado", motivo=body.motivo.strip(), respondido_em=iso())
    await db.avaliacoes.update_one({"id": aid}, {"$set": {"convocados": a["convocados"]}})
    d = _fmt(a["inicio"], "%d/%m/%Y")
    await notify("avaliacao.resposta", "Resposta da convocação", f"{user['name']} {'confirmou' if body.aceitar else 'recusou'} o acompanhamento da avaliação de {d}" + (f" — {body.motivo.strip()}" if body.motivo.strip() else ""),
                 None, extra_users=[a["corretor_id"]], link=f"/avaliacoes?id={aid}", admins=False)
    await _ag_sync(a)
    return a


class ParecerIn(BaseModel):
    parecer: str


@router.post("/avaliacoes/{aid}/parecer")
async def parecer(aid: str, body: ParecerIn, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    if a["situacao"] != "realizada":
        raise HTTPException(400, "O parecer é registrado depois de \"Realizada\"")
    cv = next((c for c in a["convocados"] if c["user_id"] == user["id"]), None)
    if cv:
        cv["parecer"] = body.parecer.strip()
        await db.avaliacoes.update_one({"id": aid}, {"$set": {"convocados": a["convocados"]}})
    elif a["corretor_id"] == user["id"]:
        await db.avaliacoes.update_one({"id": aid}, {"$set": {"parecer": body.parecer.strip()}})
    else:
        raise HTTPException(403, "Só o corretor e os superiores convocados registram parecer")
    return await _get(aid, user)


@router.post("/avaliacoes/{aid}/captacao")
async def captacao(aid: str, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    if a["situacao"] != "realizada":
        raise HTTPException(400, "Converta em captação depois de \"Realizada\"")
    if a.get("imovel_id"):
        return {"imovel_id": a["imovel_id"]}
    im, pr = a["imovel"], a["proprietario"]
    from core import manager_of
    ger = await manager_of(a["corretor_id"])
    d = {"id": new_id(), "titulo": f"{(im.get('tipo') or 'Imóvel').title()} – {im.get('bairro') or im.get('condominio') or ''}".strip(" –"), "tipo": im.get("tipo") or "outros", "status": "disponivel",
         "dados": {k: im.get(k) for k in ("area_terreno", "area_construida", "quartos", "suites", "vagas", "condominio", "quadra", "lote", "unidade")},
         "endereco": {k: im.get(k) for k in ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf")},
         "situacao": {"tipo": im.get("situacao") or "quitado", "valor_venda": a.get("valor_avaliado") or im.get("valor_pretendido")},
         "proprietarios": [{"nome": pr.get("nome"), "telefone": pr.get("telefone"), "email": pr.get("email")}], "comissao": {"modo": "pct"}, "descricao": im.get("observacoes") or "",
         "captador_id": a["corretor_id"], "captador_name": a["corretor_nome"], "vendedor_id": None, "fotos": a.get("fotos") or [], "documentos": [], "foto_principal_id": None,
         "publicacao": "pendente", "gerente_id": ger["id"] if ger else None, "gerente_nome": ger["name"] if ger else None, "avaliacao_id": aid, "created_at": iso()}
    await db.imoveis.insert_one(dict(d))
    await db.avaliacoes.update_one({"id": aid}, {"$set": {"imovel_id": d["id"]}, "$push": {"historico": hist(user, "Convertida em captação")}})
    return {"imovel_id": d["id"]}


async def avaliacoes_tick():
    """Lembretes e reenvio da convocação (respeita o horário de notificações de cada usuário no notify)."""
    agora, c = iso(), await cfg()
    async for a in db.avaliacoes.find({"situacao": {"$in": ["agendada", "confirmada", "reagendada"]}, "inicio": {"$gt": agora}}, {"_id": 0}):
        try:
            mud = False
            for l in a.get("lembretes") or []:
                if not l["enviado"] and l["em"] <= agora:
                    l["enviado"], mud = True, True
                    alvo = ([a["corretor_id"]] if l["para"] in ("corretor", "ambos") else []) + ([x["user_id"] for x in a["convocados"] if x["status"] == "confirmado"] if l["para"] in ("superiores", "ambos") else [])
                    await notify("avaliacao.lembrete", "Lembrete de avaliação", f"Avaliação em {_fmt(a['inicio'])} – {a['imovel'].get('tipo') or 'imóvel'} ({a['proprietario'].get('nome')})",
                                 None, extra_users=alvo, link=f"/avaliacoes?id={a['id']}", admins=False)
            lim = iso(datetime.fromisoformat(a["inicio"]) - timedelta(hours=float(c["reenvio_horas"])))
            for x in a["convocados"]:
                if x["status"] == "aguardando" and not x.get("reenviado") and agora >= lim:
                    x["reenviado"], mud = True, True
                    await notify("avaliacao.convocacao", "Convocação sem resposta", _txt(a) + " (reenvio)", None, extra_users=[x["user_id"]], link=f"/avaliacoes?id={a['id']}", admins=False, critico=True)
            if mud:
                await db.avaliacoes.update_one({"id": a["id"]}, {"$set": {"lembretes": a["lembretes"], "convocados": a["convocados"]}})
        except Exception as e:
            logger.error(f"avaliacoes_tick {a.get('id')}: {e}")
