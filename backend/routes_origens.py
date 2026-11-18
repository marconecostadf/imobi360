"""Origens do Lead: tabela única (descrição, ativa, ordem). Gerente, Diretor e Administrador gerenciam e alteram a origem dos leads."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, get_current_user, audit

router = APIRouter()
GESTORES = ("GERENTE", "DIRETOR", "ADMIN")
INICIAIS = ["Plantão Stand", "Plantão Tenda", "Campanha Meta", "Panfletagem", "Faixas"]


def _norm(s):
    return " ".join((s or "").split()).casefold()


def gestor(user):
    if user["role"] not in GESTORES:
        raise HTTPException(403, "Somente Gerente, Diretor e Administrador")


async def garantir_origem(desc):
    """Origens automáticas (plantão, captação própria, IA, autocadastro, formulários) viram registros da tabela."""
    d = " ".join((desc or "").split())
    if not d:
        return d
    async for o in db.lead_origens.find({}, {"_id": 0, "descricao": 1}):
        if _norm(o["descricao"]) == _norm(d):
            return o["descricao"]
    top = await db.lead_origens.find_one({}, {"_id": 0, "ordem": 1}, sort=[("ordem", -1)])
    await db.lead_origens.insert_one({"id": new_id(), "descricao": d, "ativa": True, "ordem": ((top or {}).get("ordem") or 0) + 1, "created_at": iso()})
    return d


async def validar_origem(desc, novo=True):
    """Campo ORIGEM só aceita a lista (sem digitação livre); inativa não serve para lead novo."""
    if not desc:
        return ""
    o = None
    async for x in db.lead_origens.find({}, {"_id": 0}):
        if _norm(x["descricao"]) == _norm(desc):
            o = x
            break
    if not o or (novo and not o.get("ativa", True)):
        raise HTTPException(400, f"Origem inválida: escolha uma origem ativa da lista ({desc})")
    return o["descricao"]


async def seed_origens():
    if not await db.settings.find_one({"id": "origens_seed"}):
        for i, d in enumerate(INICIAIS):
            if not await db.lead_origens.find_one({"descricao": d}):
                await db.lead_origens.insert_one({"id": new_id(), "descricao": d, "ativa": True, "ordem": i + 1, "created_at": iso()})
        await db.settings.update_one({"id": "origens_seed"}, {"$set": {"em": iso()}}, upsert=True)
    # migração (idempotente): origens já gravadas fora da lista entram como ativas
    for d in await db.leads.distinct("origem"):
        if isinstance(d, str) and d.strip():
            await garantir_origem(d)


async def _uso(desc):
    return await db.leads.count_documents({"$or": [{"origem": desc}, {"origem_original": desc}]})


@router.get("/origens")
async def listar(ativas: bool = False, user=Depends(get_current_user)):
    out = await db.lead_origens.find({"ativa": True} if ativas else {}, {"_id": 0}).sort("ordem", 1).to_list(500)
    if not ativas and user["role"] in GESTORES:
        for o in out:
            o["usos"] = await _uso(o["descricao"])
    return out


class OrigemIn(BaseModel):
    descricao: str
    ativa: bool = True


async def _repetida(desc, oid=None):
    async for o in db.lead_origens.find({}, {"_id": 0, "id": 1, "descricao": 1}):
        if o["id"] != oid and _norm(o["descricao"]) == _norm(desc):
            raise HTTPException(400, "Já existe uma origem com essa descrição")


@router.post("/origens")
async def criar(body: OrigemIn, user=Depends(get_current_user)):
    gestor(user)
    d = " ".join(body.descricao.split())
    if not d:
        raise HTTPException(400, "Informe a descrição da origem")
    await _repetida(d)
    top = await db.lead_origens.find_one({}, {"_id": 0, "ordem": 1}, sort=[("ordem", -1)])
    o = {"id": new_id(), "descricao": d, "ativa": body.ativa, "ordem": ((top or {}).get("ordem") or 0) + 1, "created_at": iso(), "criado_por": user["name"]}
    await db.lead_origens.insert_one(dict(o))
    await audit(user, "origem.criada", "origem", o["id"], {"descricao": d})
    return {k: v for k, v in o.items() if k != "_id"}


@router.put("/origens/{oid}")
async def editar(oid: str, body: OrigemIn, user=Depends(get_current_user)):
    gestor(user)
    o = await db.lead_origens.find_one({"id": oid}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Origem não encontrada")
    d = " ".join(body.descricao.split())
    if not d:
        raise HTTPException(400, "Informe a descrição da origem")
    await _repetida(d, oid)
    await db.lead_origens.update_one({"id": oid}, {"$set": {"descricao": d, "ativa": body.ativa}})
    if d != o["descricao"]:  # reflete em todos os leads
        await db.leads.update_many({"origem": o["descricao"]}, {"$set": {"origem": d}})
        await db.leads.update_many({"origem_original": o["descricao"]}, {"$set": {"origem_original": d}})
    await audit(user, "origem.editada", "origem", oid, {"de": o["descricao"], "para": d, "ativa": body.ativa})
    return {"ok": True}


@router.delete("/origens/{oid}")
async def excluir(oid: str, user=Depends(get_current_user)):
    gestor(user)
    o = await db.lead_origens.find_one({"id": oid}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Origem não encontrada")
    if await _uso(o["descricao"]):
        raise HTTPException(400, "Origem já usada em leads: não pode ser excluída, apenas inativada")
    await db.lead_origens.delete_one({"id": oid})
    await audit(user, "origem.excluida", "origem", oid, {"descricao": o["descricao"]})
    return {"ok": True}


class OrdemIn(BaseModel):
    ids: list[str]


@router.put("/origens-ordem")
async def ordenar(body: OrdemIn, user=Depends(get_current_user)):
    gestor(user)
    for i, oid in enumerate(body.ids):
        await db.lead_origens.update_one({"id": oid}, {"$set": {"ordem": i + 1}})
    return {"ok": True}


class AlterarIn(BaseModel):
    lead_ids: list[str]
    origem: str
    motivo: Optional[str] = ""


async def alterar_origem(ld, nova, user, motivo=""):
    """Só muda a origem (não mexe em corretor, roleta, rodada nem status); guarda a origem original e o histórico."""
    if (ld.get("origem") or "") == nova:
        return False
    h = {"data": iso(), "usuario": user["name"], "descricao": f"Origem: {ld.get('origem') or '—'} → {nova} (por {user['name']}, {user['role']}){f' · motivo: {motivo}' if motivo else ''}"}
    reg = {"de": ld.get("origem"), "para": nova, "por_id": user["id"], "por": user["name"], "em": iso(), "motivo": motivo or ""}
    st = {"origem": nova, "atualizado_em": iso()}
    if not ld.get("origem_original"):
        st["origem_original"] = ld.get("origem") or ""
    await db.leads.update_one({"id": ld["id"]}, {"$set": st, "$push": {"historico": h, "origem_historico": reg}})
    return True


@router.post("/leads-origem")
async def alterar_lote(body: AlterarIn, user=Depends(get_current_user)):
    gestor(user)
    from routes_leads_edit import alcance
    nova = await validar_origem(body.origem, novo=False)
    n = 0
    for lid in body.lead_ids[:500]:
        ld = await db.leads.find_one({"id": lid}, {"_id": 0})
        if ld and await alcance(ld, user) and await alterar_origem(ld, nova, user, (body.motivo or "").strip()):
            n += 1
    await audit(user, "lead.origem_lote", "lead", None, {"origem": nova, "qtd": n})
    return {"alterados": n}
