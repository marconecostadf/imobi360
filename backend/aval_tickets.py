"""Etapa 5: TICKET "Preço a estudar" (notificação diária, escalonamento), DESCARTE (60 dias, retornar, exclusão definitiva) e APROVAÇÃO COMO CAPTAÇÃO."""
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, require, audit, notify, manager_of, purge_file

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
CFG0 = {"hora": "09:00", "dias_urgente": 5, "dias_exclusao": 60, "aviso_exclusao_dias": 7, "cor_verde_ate": 2, "cor_amarelo_ate": 5}
TIPO_IMOVEL = {"Casa": "Casa de rua", "Sobrado": "Casa de rua", "Apartamento": "Apartamento de rua", "Lote/Terreno": "Lote em loteamento aberto", "Chácara": "Chácara", "Comercial": "Sala comercial"}
MOTIVOS = ["Preço fora da realidade", "Cliente desistiu", "Documentação irregular", "Imóvel fora do perfil", "Outro"]
RESOLVE = "avaliacoes.tickets"


async def cfg():
    return {**CFG0, **(await db.settings.find_one({"id": "aval_tickets"}, {"_id": 0}) or {})}


def _dt(s):
    return datetime.fromisoformat(s)


def dias_de(desde, agora=None):
    return max(0, ((agora or now()).astimezone(TZ).date() - _dt(desde).astimezone(TZ).date()).days)


def _h(user, txt):
    return {"data": iso(), "usuario": (user or {}).get("name") or "Sistema", "descricao": txt}


async def destinatarios(corretor_id):
    """Gerente do corretor + Gerente Administrativo + Diretor (perfis correlatos: mesmas notificações)."""
    ids = {u["id"] for u in await db.users.find({"role": {"$in": ["GERENTE_ADM", "DIRETOR"]}, "active": True}, {"_id": 0, "id": 1}).to_list(200)}
    g = await manager_of(corretor_id)
    if g:
        ids.add(g["id"])
    return list(ids)


async def _avisar(t, dias, c, inicial=False):
    urg = dias > int(c["dias_urgente"])
    tit = ("URGENTE – ATRASADO: " if urg else "") + f"Preço a estudar – ticket {t['numero']}"
    msg = f"Avaliação de {t['cliente']} com preço a estudar há {dias} dia{'s' if dias != 1 else ''} – ticket {t['numero']}"
    await notify("avaliacao.preco_estudar", tit, msg, extra_users=await destinatarios(t["corretor_id"]), admins=False, link=f"/avaliacoes?aba=pendencias&ticket={t['id']}",
                 chave=f"ticket|{t['id']}|{dias}|{'ab' if inicial else 'd'}", critico=True if urg else None, extra={"urgente": urg})
    return urg, msg


async def abrir_ticket(a, ficha, user):
    if await db.aval_tickets.find_one({"avaliacao_id": a["id"], "status": "ABERTO"}, {"_id": 0, "id": 1}):
        return None
    d = ficha["dados"]
    import tenant
    teste = tenant.modo_teste.get() or a.get("teste")  # TESTE usa contador próprio (não consome a numeração real)
    seq = await db.settings.find_one_and_update({"id": "aval_ticket_seq_teste" if teste else "aval_ticket_seq"}, {"$inc": {"n": 1}}, upsert=True, return_document=True)
    e = d.get("endereco") or {}
    t = {"id": new_id(), "numero": f"{'TESTE-' if teste else ''}T{int(seq['n']):05d}", "avaliacao_id": a["id"], "cliente": a["proprietario"].get("nome"), "telefone": a["proprietario"].get("telefone"),
         "corretor_id": a["corretor_id"], "corretor_nome": a["corretor_nome"], "tipo": d.get("tipo"), "conservacao": d.get("conservacao"),
         "endereco": ", ".join(x for x in [e.get("rua"), e.get("numero"), e.get("bairro"), e.get("cidade"), e.get("uf")] if x),
         "area_construida": d.get("area_construida"), "area_total": d.get("area_total"), "preco_pretendido": d.get("preco_pretendido"), "obs": d.get("obs"),
         "ficha_link": f"/avaliacoes/{a['id']}/ficha", "pdf_link": f"/api/avaliacoes/{a['id']}/ficha/pdf", "aberto_em": iso(), "status": "ABERTO",
         "ultimo_aviso_dia": now().astimezone(TZ).date().isoformat(), "historico": [_h(user, "Ticket aberto (preço a estudar)")]}
    await db.aval_tickets.insert_one(dict(t))
    _, msg = await _avisar(t, 0, await cfg(), inicial=True)
    await db.aval_tickets.update_one({"id": t["id"]}, {"$push": {"historico": _h(None, f"Notificação: {msg}")}})
    return t


def _cor(dias, c):
    return "verde" if dias <= int(c["cor_verde_ate"]) else "amarelo" if dias <= int(c["cor_amarelo_ate"]) else "vermelho"


async def _scope(user):
    """Corretor: os seus. Gerente: os da equipe. Gerente Adm., Diretor (correlatos) e Administrador: todos."""
    if RESOLVE not in user["permissions"]:
        return {"corretor_id": user["id"]}
    if user["role"] == "GERENTE":
        from core import visible_owner_ids
        return {"corretor_id": {"$in": await visible_owner_ids(user)}}
    return {}


@router.get("/avaliacoes/tickets")
async def listar(status: Optional[str] = "ABERTO", corretor_id: Optional[str] = None, de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require("avaliacoes.ver"))):
    c, q = await cfg(), await _scope(user)
    if status:
        q["status"] = status
    if corretor_id:
        q["corretor_id"] = corretor_id
    if de or ate:  # datas do filtro em horário de Brasília
        ini = datetime.fromisoformat(de).replace(tzinfo=TZ).isoformat() if de else None
        fim = (datetime.fromisoformat(ate).replace(tzinfo=TZ) + timedelta(days=1)).isoformat() if ate else None
        q["aberto_em"] = {**({"$gte": iso(datetime.fromisoformat(ini))} if ini else {}), **({"$lt": iso(datetime.fromisoformat(fim))} if fim else {})}
    out = []
    for t in await db.aval_tickets.find(q, {"_id": 0}).to_list(1000):
        dias = dias_de(t["aberto_em"], _dt(t["resolvido_em"]) if t.get("resolvido_em") else None)
        out.append({**t, "dias": dias, "cor": _cor(dias, c), "atrasado": t["status"] == "ABERTO" and dias > int(c["dias_urgente"])})
    out.sort(key=lambda x: (not x["atrasado"], -x["dias"]))
    return out


@router.get("/avaliacoes/tickets/resumo")
async def resumo(user=Depends(require("avaliacoes.ver"))):
    c = await cfg()
    ab = await db.aval_tickets.find({**await _scope(user), "status": "ABERTO"}, {"_id": 0, "aberto_em": 1}).to_list(1000)
    return {"abertos": len(ab), "atrasados": sum(1 for t in ab if dias_de(t["aberto_em"]) > int(c["dias_urgente"]))}


class ComIn(BaseModel):
    texto: str


@router.post("/avaliacoes/tickets/{tid}/comentario")
async def comentar(tid: str, body: ComIn, user=Depends(require("avaliacoes.ver"))):
    t = await db.aval_tickets.find_one({"id": tid, **await _scope(user)}, {"_id": 0, "id": 1})
    if not t or not body.texto.strip():
        raise HTTPException(400, "Escreva o comentário")
    await db.aval_tickets.update_one({"id": tid}, {"$push": {"historico": _h(user, f"Comentário: {body.texto.strip()}")}})
    return {"ok": True}


async def _fechar(aid, user, como):
    await db.aval_tickets.update_many({"avaliacao_id": aid, "status": "ABERTO"}, {"$set": {"status": "RESOLVIDO", "resolucao": como, "resolvido_em": iso(), "resolvido_por": user["name"]},
                                                                                  "$push": {"historico": _h(user, f"Resolvido: {como}. Notificações encerradas.")}})


async def _aval(aid, user):
    if RESOLVE not in user["permissions"]:
        raise HTTPException(403, "Só Gerente, Gerente Administrativo, Diretor ou Administrador decidem")
    a = await db.avaliacoes.find_one({"id": aid}, {"_id": 0})
    f = await db.aval_fichas.find_one({"avaliacao_id": aid}, {"_id": 0})
    if not a or not f or f["status"] != "concluida":
        raise HTTPException(400, "Decida depois de concluir a ficha de avaliação")
    return a, f


class DescIn(BaseModel):
    motivo: str
    obs: str = ""


@router.post("/avaliacoes/{aid}/descartar")
async def descartar(aid: str, body: DescIn, user=Depends(require("avaliacoes.ver"))):
    a, _ = await _aval(aid, user)
    if body.motivo not in MOTIVOS or (body.motivo == "Outro" and not body.obs.strip()):
        raise HTTPException(400, "Informe o motivo do descarte")
    if a.get("descarte"):
        raise HTTPException(400, "Avaliação já descartada")
    if a.get("captacao_aprovada"):
        raise HTTPException(400, "Avaliação já aprovada como captação – não pode ser descartada")
    mot = body.motivo + (f" – {body.obs.strip()}" if body.obs.strip() else "")
    await db.avaliacoes.update_one({"id": aid}, {"$set": {"descarte": {"em": iso(), "por": user["name"], "motivo": mot, "aviso_gerente": False}},
                                                 "$push": {"historico": _h(user, f"Avaliação descartada: {mot}")}})
    await _fechar(aid, user, "descartada")
    c = await cfg()
    await notify("avaliacao.descartada", "Avaliação descartada", f"A avaliação de {a['proprietario'].get('nome')} foi descartada: {mot}. Será apagada em {c['dias_exclusao']} dias.",
                 extra_users=[a["corretor_id"]], admins=False, link="/avaliacoes?aba=descartadas")
    await audit(user, "avaliacao.descartada", "avaliacao", aid, {"motivo": mot})
    return {"ok": True}


@router.post("/avaliacoes/{aid}/retornar")
async def retornar(aid: str, user=Depends(require("avaliacoes.ver"))):
    if RESOLVE not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    a = await db.avaliacoes.find_one({"id": aid}, {"_id": 0})
    if not a or not a.get("descarte"):
        raise HTTPException(400, "Avaliação não está descartada")
    await db.avaliacoes.update_one({"id": aid}, {"$unset": {"descarte": ""}, "$push": {"historico": _h(user, f"Avaliação RETORNADA (recuperada) por {user['name']}")}})
    await audit(user, "avaliacao.retornada", "avaliacao", aid, {})
    return {"ok": True}


@router.get("/avaliacoes/descartadas")
async def descartadas(user=Depends(require("avaliacoes.ver"))):
    c = await cfg()
    q = {"descarte": {"$exists": True}, **await _scope(user)}
    out = []
    for a in await db.avaliacoes.find(q, {"_id": 0, "id": 1, "proprietario": 1, "corretor_nome": 1, "descarte": 1}).to_list(1000):
        out.append({**a, "dias_para_exclusao": max(0, int(c["dias_exclusao"]) - dias_de(a["descarte"]["em"]))})
    return sorted(out, key=lambda x: x["dias_para_exclusao"])


class CapIn(BaseModel):
    preco: str
    obs: str = ""


@router.post("/avaliacoes/{aid}/aprovar-captacao")
async def aprovar(aid: str, body: CapIn, user=Depends(require("avaliacoes.ver"))):
    from avaliacao_ficha import num, diferenca
    a, f = await _aval(aid, user)
    v = num(body.preco)
    if not v:
        raise HTTPException(400, "Informe o preço de avaliação/venda")
    if a.get("captacao_aprovada"):
        raise HTTPException(400, "Já aprovada como captação")
    if a.get("descarte"):
        raise HTTPException(400, "Avaliação descartada – retorne-a antes de aprovar")
    d = {**f["dados"], "preco_avaliacao": body.preco, "preco_estudar": False}
    await db.aval_fichas.update_one({"avaliacao_id": aid}, {"$set": {"dados": d}})
    e, ger = d.get("endereco") or {}, await manager_of(a["corretor_id"])
    im = {"id": new_id(), "titulo": f"{d.get('tipo') or 'Imóvel'} – {e.get('bairro') or e.get('cidade') or ''}".strip(" –"), "tipo": TIPO_IMOVEL.get(d.get("tipo"), ""),
          "status": "aguardando_autorizacao", "dados": {"area_construida": d.get("area_construida"), "area_terreno": d.get("area_total")},
          "endereco": {"cep": e.get("cep"), "logradouro": e.get("rua"), "numero": e.get("numero"), "complemento": e.get("complemento"), "bairro": e.get("bairro"), "cidade": e.get("cidade"), "uf": e.get("uf")},
          "situacao": {"tipo": "quitado", "valor_venda": v}, "proprietarios": [{"nome": a["proprietario"].get("nome"), "telefone": a["proprietario"].get("telefone")}], "comissao": {"modo": "pct"},
          "descricao": "\n".join(x for x in [d.get("obs"), body.obs] if x), "captador_id": a["corretor_id"], "captador_name": a["corretor_nome"], "vendedor_id": None,
          "fotos": [x["fid"] for x in d.get("fachada") or [] if x.get("fid")], "documentos": [], "foto_principal_id": None, "publicacao": "pendente",
          "gerente_id": ger["id"] if ger else None, "gerente_nome": ger["name"] if ger else None, "avaliacao_id": aid, "created_at": iso()}
    from imoveis_terceiros import descricao_sugerida, garantir_codigo
    fid = lambda x: x.get("fid") if isinstance(x, dict) else x  # noqa: E731
    fotos_f = [fid(x) for x in d.get("fachada") or []] + [fid(p) for it in (d.get("comodos") or {}).values() if isinstance(it, dict) for ln in it.get("linhas") or [] for p in ln.get("fotos") or []]
    im["fotos"] = [x for x in fotos_f if x]
    im["foto_principal_id"] = (im["fotos"] or [None])[0]
    im["descricao_curta"] = descricao_sugerida(im, f)
    await db.imoveis.insert_one(dict(im))
    await garantir_codigo(im)
    await db.avaliacoes.update_one({"id": aid}, {"$set": {"imovel_id": im["id"], "captacao_aprovada": {"em": iso(), "por": user["name"], "preco": v, "obs": body.obs}},
                                                 "$push": {"historico": _h(user, f"Aprovada como captação: {body.preco}")}})
    await _fechar(aid, user, "aprovada como captação")
    from calc import brl
    await notify("avaliacao.captacao", "Avaliação aprovada como captação", f"A avaliação de {a['proprietario'].get('nome')} foi aprovada como captação: {brl(v)}",
                 extra_users=[a["corretor_id"]], admins=False, link=f"/imoveis/{im['id']}")
    await audit(user, "avaliacao.captacao", "avaliacao", aid, {"preco": v, "imovel_id": im["id"]})
    return {"ok": True, "imovel_id": im["id"], "diferenca": diferenca(d.get("preco_pretendido"), v)}


@router.get("/avaliacoes/aprovadas")
async def aprovadas(user=Depends(require("avaliacoes.ver"))):
    q = {"captacao_aprovada": {"$exists": True}, **await _scope(user)}
    return await db.avaliacoes.find(q, {"_id": 0, "id": 1, "proprietario": 1, "corretor_nome": 1, "captacao_aprovada": 1, "imovel_id": 1}).sort("captacao_aprovada.em", -1).to_list(500)


async def _apagar_definitivo(a, c):
    f = await db.aval_fichas.find_one({"avaliacao_id": a["id"]}, {"_id": 0}) or {}
    d = f.get("dados") or {}
    fotos = [x.get("fid") for x in d.get("fachada") or []] + [p.get("fid") for it in (d.get("comodos") or {}).values() for l in it.get("linhas") or [] for p in l.get("fotos") or []]
    for fid in filter(None, fotos):
        await purge_file(fid, "avaliacao_descartada")
    hoje = now().astimezone(TZ).strftime("%d/%m/%Y")
    reg = f"Avaliação descartada em {_dt(a['descarte']['em']).astimezone(TZ).strftime('%d/%m/%Y')} por {a['descarte']['motivo']}, apagada em {hoje}"
    if f.get("lead_id"):
        await db.leads.update_one({"id": f["lead_id"]}, {"$push": {"historico": _h(None, reg)}})
    await db.aval_excluidas.insert_one({"id": new_id(), "avaliacao_id": a["id"], "cliente": a["proprietario"].get("nome"), "telefone": a["proprietario"].get("telefone"),
                                        "corretor_id": a["corretor_id"], "registro": reg, "apagada_em": iso()})
    await db.aval_tickets.delete_many({"avaliacao_id": a["id"]})
    await db.aval_fichas.delete_many({"avaliacao_id": a["id"]})
    await db.agenda.delete_many({"avaliacao_id": a["id"]})
    await db.avaliacoes.delete_one({"id": a["id"]})


async def aval_tickets_tick(agora=None, so_avaliacoes=None):
    """A cada minuto: aviso diário dos tickets abertos (no horário), aviso ao Gerente 7 dias antes e exclusão definitiva após 60 dias."""
    agora = agora or now()
    c = await cfg()
    local = agora.astimezone(TZ)
    hoje = local.date().isoformat()
    if local.strftime("%H:%M") >= c["hora"]:
        lim_ids = {"avaliacao_id": {"$in": so_avaliacoes}} if so_avaliacoes is not None else {}  # testes: só os próprios registros
        for t in await db.aval_tickets.find({"status": "ABERTO", "ultimo_aviso_dia": {"$ne": hoje}, **lim_ids}, {"_id": 0}).to_list(1000):
            dias = dias_de(t["aberto_em"], agora)
            urg, msg = await _avisar(t, dias, c)
            await db.aval_tickets.update_one({"id": t["id"]}, {"$set": {"ultimo_aviso_dia": hoje}, "$push": {"historico": _h(None, f"Notificação{' URGENTE' if urg else ''}: {msg}")}})
    lim = int(c["dias_exclusao"])
    for a in await db.avaliacoes.find({"descarte": {"$exists": True}, **({"id": {"$in": so_avaliacoes}} if so_avaliacoes is not None else {})}, {"_id": 0}).to_list(1000):
        dias = dias_de(a["descarte"]["em"], agora)
        if dias >= lim:
            await _apagar_definitivo(a, c)
        elif dias >= lim - int(c["aviso_exclusao_dias"]) and not a["descarte"].get("aviso_gerente"):
            g = await manager_of(a["corretor_id"])
            if g:
                await notify("avaliacao.exclusao_proxima", "Avaliação descartada será apagada", f"A avaliação descartada de {a['proprietario'].get('nome')} será apagada definitivamente em {lim - dias} dias.",
                             extra_users=[g["id"]], admins=False, link="/avaliacoes?aba=descartadas")
            await db.avaliacoes.update_one({"id": a["id"]}, {"$set": {"descarte.aviso_gerente": True}})


class TCfgIn(BaseModel):
    hora: str = "09:00"
    dias_urgente: int = 5
    dias_exclusao: int = 60
    cor_verde_ate: int = 2
    cor_amarelo_ate: int = 5


@router.get("/avaliacoes/tickets-config")
async def get_tcfg(user=Depends(require("avaliacoes.ver"))):
    return {**await cfg(), "motivos": MOTIVOS}


@router.put("/avaliacoes/tickets-config")
async def put_tcfg(body: TCfgIn, user=Depends(require("avaliacoes.config"))):
    await db.settings.update_one({"id": "aval_tickets"}, {"$set": body.model_dump()}, upsert=True)
    return {"ok": True}
