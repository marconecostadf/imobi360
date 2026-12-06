"""CORRETOR RESPONSÁVEL: quando um gestor (gerente, supervisor, diretor ou administrador) lança reserva, simulação ou proposta,
precisa indicar de quem é a venda (pode ser ele mesmo). A venda fica no perfil desse corretor, inclusive depois de aprovada
pela loteadora; o gestor pode trocar o corretor da proposta em qualquer estágio (exceto cancelada)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, get_current_user, audit, notify, visible_owner_ids, manager_of

router = APIRouter()

GESTORES = ("ADMIN", "GERENTE_ADM", "GERENTE", "SUPERVISOR", "DIRETOR")
ELEGIVEIS = ("CORRETOR", "SUPERVISOR", "GERENTE", "DIRETOR")
MSG = "Escolha o corretor responsável pela venda (pode ser você mesmo)"


def escolhe(user):
    """Gestores escolhem o corretor; o corretor lança sempre em nome próprio."""
    return user.get("role") in GESTORES


async def opcoes(user):
    ids = await visible_owner_ids(user)
    q = {"active": True, "pending": {"$ne": True}, "role": {"$in": list(ELEGIVEIS)}}
    if ids is not None:
        q["id"] = {"$in": ids}
    us = await db.users.find(q, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(2000)
    if not any(u["id"] == user["id"] for u in us):  # o próprio gestor sempre pode ficar com a venda
        us.insert(0, {"id": user["id"], "name": user["name"], "role": user["role"]})
    return us


async def resolver(user, corretor_id: Optional[str], padrao: Optional[str] = None, obrigatorio: bool = True):
    """Corretor responsável do lançamento. Corretor = ele mesmo; gestor = o escolhido (dentro da equipe dele)."""
    if not escolhe(user):
        return user
    cid = corretor_id or padrao
    if not cid:
        if obrigatorio:
            raise HTTPException(400, MSG)
        return user
    if cid == user["id"]:
        return user
    if cid != padrao and cid not in {u["id"] for u in await opcoes(user)}:  # o corretor já gravado vale mesmo se saiu da equipe
        raise HTTPException(400, "Corretor responsável inválido ou fora da sua equipe")
    u = await db.users.find_one({"id": cid}, {"_id": 0, "password_hash": 0, "temp_password_hash": 0})
    if not u:
        raise HTTPException(400, "Corretor responsável não encontrado")
    return u


def lancado_por(user, dono):
    """Campos gravados quando o gestor lança em nome de outro corretor."""
    return {} if dono["id"] == user["id"] else {"lancado_por_id": user["id"], "lancado_por_nome": user["name"]}


@router.get("/corretor-responsavel/opcoes")
async def get_opcoes(user=Depends(get_current_user)):
    if not escolhe(user):
        return {"obrigatorio": False, "opcoes": []}
    return {"obrigatorio": True, "opcoes": await opcoes(user)}


class TrocaIn(BaseModel):
    corretor_id: str
    motivo: str = ""


@router.post("/propostas/{pid}/corretor")
async def trocar_corretor(pid: str, body: TrocaIn, user=Depends(get_current_user)):
    """Troca o corretor da venda (também depois de aprovada pela loteadora): proposta, reserva, lote, parcelas e comissões previstas."""
    if not escolhe(user):
        raise HTTPException(403, "Somente gerente, supervisor, gerente administrativo, diretor ou administrador podem trocar o corretor da venda")
    from routes_propostas import _get, _pub
    p = await _get(pid, user)
    if p["status"] == "cancelada" or p.get("excluida"):
        raise HTTPException(400, "Proposta cancelada: não é possível trocar o corretor")
    novo = await resolver(user, body.corretor_id)
    if novo["id"] == p["corretor_id"]:
        return {"ok": True, "corretor_id": novo["id"], "corretor_nome": novo["name"]}
    antigo_id, antigo_nome = p["corretor_id"], (p.get("corretor") or {}).get("name") or ""
    ger = novo if novo.get("role") == "GERENTE" else await manager_of(novo["id"])
    agora = iso()
    obs = f"{antigo_nome or 'sem corretor'} → {novo['name']}" + (f" · motivo: {body.motivo.strip()}" if body.motivo.strip() else "")
    sets = {"corretor_id": novo["id"], "corretor": _pub(novo), "gerente": _pub(ger) or p.get("gerente")}
    sig = next((i for i, a in enumerate(p.get("assinaturas") or []) if a.get("papel") == "corretor"), None)
    if sig is not None and not p["assinaturas"][sig].get("signed_at"):
        sets[f"assinaturas.{sig}.nome"] = novo["name"]
    await db.propostas.update_one({"id": pid}, {"$set": sets, "$push": {"historico": {"data": agora, "acao": "corretor da venda alterado", "usuario": user["name"], "obs": obs}}})
    if p.get("reserva_id"):
        await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"corretor_id": novo["id"], "corretor_name": novo["name"]},
                                                             "$push": {"historico": {"data": agora, "acao": "corretor alterado", "usuario": user["name"], "obs": obs}}})
        await db.lots.update_one({"id": (p.get("lote") or {}).get("id"), "reserva_id": p["reserva_id"]}, {"$set": {"reserva_corretor_id": novo["id"]}})
    if p.get("orcamento_id"):
        await db.orcamentos.update_one({"id": p["orcamento_id"], "corretor_id": antigo_id}, {"$set": {"corretor_id": novo["id"], "corretor_name": novo["name"]}})
    await db.fin_parcelas.update_many({"venda_id": pid}, {"$set": {"corretor_id": novo["id"], "corretor_nome": novo["name"]}})
    revisar = await _comissoes(p, novo, user, obs)
    await audit(user, "proposta.corretor_alterado", "proposta", pid, {"de": antigo_id, "para": novo["id"], "motivo": body.motivo})
    await notify("proposta.corretor", "Corretor da venda alterado", f"Proposta #{p['numero']}: {obs}", admins=False,
                 extra_users=[x for x in {antigo_id, novo["id"]} if x and x != user["id"]], link=f"/propostas/{pid}")
    return {"ok": True, "corretor_id": novo["id"], "corretor_nome": novo["name"], "comissoes_revisar": revisar}


async def _comissoes(p, novo, user, obs):
    """Comissões previstas passam para o novo corretor e a hierarquia dele; as já pagas ficam marcadas para o financeiro revisar."""
    from routes_financeiro import _participantes, _hist
    if not await db.comissoes.find_one({"venda_id": p["id"]}, {"_id": 1}):
        return 0
    parts = await _participantes(novo["id"], p.get("captador_id"))
    nomes = {u["id"]: u["name"] for u in await db.users.find({"id": {"$in": [x for x in parts.values() if x]}}, {"_id": 0, "id": 1, "name": 1}).to_list(20)}
    revisar = 0
    for f in ("corretor", "supervisor", "gerente", "diretor"):
        uid = parts.get(f)
        if uid:
            await db.comissoes.update_many({"venda_id": p["id"], "funcao": f, "status": "prevista", "pessoa_id": {"$ne": uid}},
                                           {"$set": {"pessoa_id": uid, "pessoa_nome": nomes.get(uid, "")}, "$push": {"historico": _hist("corretor da venda alterado", user, obs)}})
            q = {"venda_id": p["id"], "funcao": f, "status": {"$nin": ["prevista", "cancelada"]}, "pessoa_id": {"$ne": uid}}  # já paga/liberada a outra pessoa
        else:
            q = {"venda_id": p["id"], "funcao": f, "status": {"$ne": "cancelada"}}  # o novo corretor não tem essa função na hierarquia
        r = await db.comissoes.update_many(q, {"$set": {"revisar": "corretor da venda alterado – revisar", "revisar_motivo": obs, "revisar_em": iso()}})
        revisar += r.modified_count
    tot = {}
    v = await db.propostas.find_one({"id": p["id"]}, {"_id": 0, "comissao_totais": 1})
    for f, t in ((v or {}).get("comissao_totais") or {}).items():
        tot[f] = {**t, "pessoa_id": parts.get(f, t.get("pessoa_id"))}
    if tot:
        await db.propostas.update_one({"id": p["id"]}, {"$set": {"comissao_totais": tot}})
    return revisar
