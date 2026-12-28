# Alteração de leads: corretor (lead próprio, com trava do telefone; lead recebido, só o nome no dia do recebimento) e demais perfis (por alcance), em lote e pedido de alteração do telefone
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, get_current_user, require, iso, now, only_digits, notify, manager_of, visible_owner_ids
from routes_leads import hist, get_lead, produtos, TZ_SP

router = APIRouter()
CAMPOS = {"nome": "Nome", "telefone": "Telefone", "email": "E-mail", "produto": "Produto", "tipo_imovel": "Tipo de imóvel", "origem": "Origem",
          "interesse_detalhe": "Detalhe do interesse", "status": "Status", "interesse": "Interesse"}
STATUS = ["novo", "atribuido", "em_atendimento", "agendado", "convertido", "perdido", "vencido"]


def norm_tel(v):
    t = only_digits(v)
    return t[2:] if not t.startswith("+") and t.startswith("55") and len(t) in (12, 13) else t


async def cfg_edicao():
    d = await db.settings.find_one({"id": "leads_edicao"}, {"_id": 0}) or {}
    return {"trava_horas": int(d.get("trava_horas") or 12)}


def travado(ld, horas):
    try:
        velho = now() - datetime.fromisoformat(ld["created_at"]) > timedelta(hours=horas)
    except Exception:
        velho = True
    return velho or (ld.get("crm_etapa") or "novo") != "novo"


async def alcance(ld, user):
    """Pode alterar? CORRETOR: só lead próprio dele. SDR: leads da imobiliária que cadastrou/distribuiu. Supervisor/Gerente: equipe. Diretor/Master: todos."""
    r = user["role"]
    if r == "CORRETOR":
        return ld.get("corretor_id") == user["id"] and bool(ld.get("proprio"))
    if r == "SDR":
        return not ld.get("proprio") and user["id"] in (ld.get("created_by"), ld.get("sdr_id"), (ld.get("roleta") or {}).get("sdr_id"))
    if r in ("ADMIN", "DIRETOR"):
        return True
    ids = await visible_owner_ids(user)
    return ids is None or ld.get("corretor_id") in ids or ld.get("created_by") in ids


def pode_nome(ld, user):
    """Lead recebido (não próprio): o corretor dono corrige SOMENTE o nome, até o fim do dia (Brasília) em que o lead foi atribuído a ele."""
    if user["role"] != "CORRETOR" or ld.get("corretor_id") != user["id"] or ld.get("proprio"):
        return False
    try:
        return datetime.fromisoformat(ld["atribuido_em"]).astimezone(TZ_SP).date() == now().astimezone(TZ_SP).date()
    except (KeyError, TypeError, ValueError):
        return False


async def _lead(lid, user, so_nome=False):
    ld = await db.leads.find_one({"id": lid}, {"_id": 0})
    if ld and so_nome and pode_nome(ld, user):
        return ld
    if ld and so_nome and user["role"] == "CORRETOR" and ld.get("corretor_id") == user["id"] and not ld.get("proprio"):
        raise HTTPException(403, "O nome do lead só pode ser alterado no dia em que você o recebeu. Peça a alteração ao gerente.")
    if not ld or not await alcance(ld, user):
        raise HTTPException(403, "Você não pode alterar este lead")
    return ld


async def duplicado(lid, tel, email):
    q = [{"telefone": tel}] if tel else []
    q += [{"email": email}] if email else []
    if not q:
        return None
    ld = await db.leads.find_one({"id": {"$ne": lid}, "$or": q}, {"_id": 0, "id": 1, "nome": 1})
    pq = ([{"whatsapp": tel}, {"telefone_fixo": tel}] if tel else []) + ([{"email": email}] if email else [])
    pe = await db.people.find_one({"$or": pq}, {"_id": 0, "id": 1, "nome": 1})
    return ld and f"lead {ld['nome']}" or pe and f"cliente {pe['nome']}"


@router.get("/leads/{lid}/edicao")
async def info_edicao(lid: str, user=Depends(get_current_user)):
    ld = await _lead(lid, user, so_nome=True)
    if pode_nome(ld, user):
        return {"lead": {"id": ld["id"], "nome": ld.get("nome")}, "so_nome": True}
    c = await cfg_edicao()
    trava = user["role"] == "CORRETOR" and travado(ld, c["trava_horas"])
    return {"lead": {k: ld.get(k) for k in ("id", "nome", "telefone", "email", "produto", "tipo_imovel", "origem", "interesse_detalhe", "status", "crm_etapa", "created_at")},
            "telefone_bloqueado": trava, "trava_horas": c["trava_horas"], "pode_status": user["role"] != "CORRETOR", "pedido_telefone": ld.get("pedido_telefone"),
            "motivo_trava": f"Telefone bloqueado: passou do prazo de {c['trava_horas']} horas da inclusão ou o lead já evoluiu no Kanban. Solicite a alteração ao gerente." if trava else ""}


class EditIn(BaseModel):
    nome: Optional[str] = None
    telefone: Optional[str] = None
    email: Optional[str] = None
    produto_id: Optional[str] = None
    tipo_imovel: Optional[str] = None
    origem: Optional[str] = None
    interesse_detalhe: Optional[str] = None
    status: Optional[str] = None
    confirmar_duplicado: bool = False
    motivo_origem: Optional[str] = ""


async def _novos(body, user, ld):
    s = {}
    if body.nome is not None:
        if not body.nome.strip():
            raise HTTPException(400, "Informe o nome")
        s["nome"] = body.nome.strip().upper()
    if body.telefone is not None:
        t = norm_tel(body.telefone)
        if len(t.lstrip("+")) < 10:
            raise HTTPException(400, "Telefone inválido")
        s["telefone"] = t
    if body.email is not None:
        s["email"] = body.email.strip().lower()
    if body.produto_id is not None and body.produto_id != (ld.get("produto") or {}).get("id"):
        p = next((x for x in await produtos() if x["id"] == body.produto_id), None)
        if not p:
            raise HTTPException(400, "Produto de interesse inválido")
        s["produto"] = {"id": p["id"], "nome": p["nome"], "imovel_id": None, "imovel_nome": None}
        from interesses import ao_mudar_produto
        ni = await ao_mudar_produto(ld, p["id"])
        if ni:
            s["interesse"] = ni
    if body.origem is not None and body.origem.strip() != (ld.get("origem") or ""):
        from routes_origens import validar_origem, GESTORES
        if user["role"] not in GESTORES:
            raise HTTPException(403, "Alterar a origem do lead: somente Gerente, Diretor e Administrador")
        body.origem = await validar_origem(body.origem, novo=False)
    for k in ("tipo_imovel", "origem", "interesse_detalhe"):
        if getattr(body, k) is not None:
            s[k] = getattr(body, k).strip()
    if body.status is not None and body.status != ld.get("status"):
        if user["role"] == "CORRETOR" or body.status not in STATUS:
            raise HTTPException(400, "Status inválido para o seu perfil")
        s["status"] = body.status
    return {k: v for k, v in s.items() if (v or None) != (ld.get(k) or None)}


def _txt(v):
    return v.get("nome") if isinstance(v, dict) else (v or "—")


async def aplicar(ld, s, user, aprovado_por=None, motivo=""):
    if "origem" in s:
        from routes_origens import alterar_origem
        await alterar_origem(ld, s.pop("origem"), user, motivo)
        if not s:
            return
    hs = [hist(user, f"{CAMPOS[k]}: {_txt(ld.get(k))} → {_txt(v)} (por {user['name']}, {user['role']}{f'; aprovado por {aprovado_por}' if aprovado_por else ''})") for k, v in s.items()]
    await db.leads.update_one({"id": ld["id"]}, {"$set": {**s, "atualizado_em": iso()}, "$push": {"historico": {"$each": hs}}})
    sens = [CAMPOS[k] for k in ("telefone", "produto", "status") if k in s]
    if sens and ld.get("corretor_id") and ld["corretor_id"] != user["id"]:
        await notify("lead.alterado", f"Lead {ld['nome']} alterado", f"{user['name']} alterou {', '.join(sens)} do seu lead.", user["id"],
                     extra_users=[ld["corretor_id"]], link=f"/meus-leads?lead={ld['id']}", admins=False)


@router.put("/leads/{lid}/editar")
async def editar(lid: str, body: EditIn, user=Depends(get_current_user)):
    ld = await _lead(lid, user, so_nome=body.nome is not None)
    if pode_nome(ld, user) and body.model_fields_set - {"nome", "confirmar_duplicado"}:
        raise HTTPException(403, "Neste lead você pode alterar somente o nome")
    s = await _novos(body, user, ld)
    if not s:
        return {"ok": True, "alterados": []}
    if "telefone" in s and user["role"] == "CORRETOR" and travado(ld, (await cfg_edicao())["trava_horas"]):
        raise HTTPException(403, "Telefone bloqueado: passou do prazo da inclusão ou o lead já evoluiu no Kanban. Solicite a alteração ao gerente.")
    if "telefone" in s or "email" in s:
        dup = await duplicado(lid, s.get("telefone"), s.get("email"))
        if dup and user["role"] == "CORRETOR":
            ger = await manager_of(user["id"])
            await notify("lead.duplicidade", "Alteração de lead com duplicidade", f"{user['name']} tentou alterar o lead {ld['nome']} para um telefone/e-mail que já pertence a {dup}.",
                         user["id"], extra_users=[ger["id"]] if ger else [], link=f"/leads?lead={lid}")
            raise HTTPException(409, "Este telefone/e-mail já está cadastrado em outro registro. O gerente foi avisado para verificar.")
        if dup and not body.confirmar_duplicado:
            raise HTTPException(409, f"Atenção: este telefone/e-mail já pertence ao {dup}. Confirme para salvar mesmo assim.")
    alt = list(s)
    await aplicar(ld, s, user, motivo=(body.motivo_origem or "").strip())
    return {"ok": True, "alterados": alt}


class PedidoTelIn(BaseModel):
    telefone: str
    motivo: str


@router.post("/leads/{lid}/solicitar-telefone")
async def solicitar(lid: str, body: PedidoTelIn, user=Depends(get_current_user)):
    ld = await _lead(lid, user)
    t = norm_tel(body.telefone)
    if len(t.lstrip("+")) < 10 or not body.motivo.strip():
        raise HTTPException(400, "Informe o novo telefone e o motivo")
    ger = await manager_of(ld.get("corretor_id") or user["id"])
    p = {"telefone": t, "motivo": body.motivo.strip(), "por_id": user["id"], "por_nome": user["name"], "em": iso(), "status": "pendente"}
    await db.leads.update_one({"id": lid}, {"$set": {"pedido_telefone": p}, "$push": {"historico": hist(user, f"Solicitou alteração do telefone: {body.motivo.strip()}")}})
    await notify("lead.pedido_telefone", f"Pedido de alteração de telefone – {ld['nome']}", f"{user['name']} pediu para alterar o telefone. Motivo: {body.motivo.strip()}",
                 user["id"], extra_users=[ger["id"]] if ger else [], link=f"/leads?lead={lid}", critico=True)
    return {"ok": True}


class DecisaoTelIn(BaseModel):
    aprovar: bool
    motivo: str = ""


@router.post("/leads/{lid}/pedido-telefone/decidir")
async def decidir(lid: str, body: DecisaoTelIn, user=Depends(get_current_user)):
    if user["role"] not in ("GERENTE", "ADMIN"):
        raise HTTPException(403, "Somente GERENTE ou GERENTE MASTER aprovam a alteração do telefone")
    ld = await get_lead(lid, user)
    p = ld.get("pedido_telefone") or {}
    if p.get("status") != "pendente":
        raise HTTPException(400, "Não há pedido pendente")
    if body.aprovar:
        dup = await duplicado(lid, p["telefone"], None)
        if dup and not body.motivo:
            raise HTTPException(409, f"O novo telefone já pertence ao {dup}. Informe um motivo para aprovar mesmo assim.")
        solicitante = await db.users.find_one({"id": p["por_id"]}, {"_id": 0}) or user
        await aplicar(ld, {"telefone": p["telefone"]}, {**solicitante, "role": solicitante.get("role", "")}, aprovado_por=user["name"])
    await db.leads.update_one({"id": lid}, {"$set": {"pedido_telefone.status": "aprovado" if body.aprovar else "recusado", "pedido_telefone.decidido_por": user["name"], "pedido_telefone.decidido_em": iso()},
                                            "$push": {"historico": hist(user, f"Pedido de alteração do telefone {'aprovado' if body.aprovar else 'recusado'}{f': {body.motivo}' if body.motivo else ''}")}})
    await notify("lead.pedido_telefone_decidido", f"Pedido de telefone {'aprovado' if body.aprovar else 'recusado'} – {ld['nome']}", body.motivo or "Veja o lead.", user["id"],
                 extra_users=[p["por_id"]], link=f"/meus-leads?lead={lid}", admins=False)
    return {"ok": True}


class LoteIn(BaseModel):
    lead_ids: list
    origem: Optional[str] = None
    produto_id: Optional[str] = None
    status: Optional[str] = None


@router.post("/leads/editar-lote")
async def editar_lote(body: LoteIn, user=Depends(get_current_user)):
    if user["role"] not in ("GERENTE", "DIRETOR", "ADMIN"):
        raise HTTPException(403, "Alteração em lote: somente Gerente, Diretor e Administrador")
    if not body.lead_ids or not any([body.origem, body.produto_id, body.status]):
        raise HTTPException(400, "Selecione leads e ao menos um campo")
    n = 0
    for lid in body.lead_ids[:500]:
        ld = await db.leads.find_one({"id": lid}, {"_id": 0})
        if not ld or not await alcance(ld, user):
            continue
        s = await _novos(EditIn(origem=body.origem, produto_id=body.produto_id, status=body.status), user, ld)
        if s:
            await aplicar(ld, s, user)
            n += 1
    return {"alterados": n}


class CfgIn(BaseModel):
    trava_horas: int


@router.get("/config/leads-edicao")
async def get_cfg(user=Depends(get_current_user)):
    return await cfg_edicao()


@router.put("/config/leads-edicao")
async def put_cfg(body: CfgIn, user=Depends(require("usuarios.gerenciar"))):
    if user["role"] != "ADMIN" or not 1 <= body.trava_horas <= 720:
        raise HTTPException(400, "Somente o GERENTE MASTER, prazo entre 1 e 720 horas")
    await db.settings.update_one({"id": "leads_edicao"}, {"$set": {"trava_horas": body.trava_horas}}, upsert=True)
    return {"ok": True}
