from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel

from core import db, now, iso, get_current_user, require, audit, store_file, visible_owner_ids, PERMISSIONS, ROLES, ROLE_LABEL

router = APIRouter()


@router.get("/meta")
async def meta(user=Depends(get_current_user)):
    regions = await db.settings.find_one({"id": "regions"}, {"_id": 0}) or {}
    return {"permissions": PERMISSIONS, "roles": ROLES, "role_label": ROLE_LABEL, "regions": regions.get("items", [])}


@router.get("/dashboard")
async def dashboard(user=Depends(require("painel.ver"))):
    ids = await visible_owner_ids(user)
    rq = {} if ids is None else {"corretor_id": {"$in": ids}}
    pq = {} if ids is None else {"owner_id": {"$in": ids}}
    lots = []
    for l in await db.loteamentos.find({"parent_id": {"$ne": None}}, {"_id": 0, "id": 1, "nome": 1}).to_list(100) + \
             await db.loteamentos.find({"parent_id": None}, {"_id": 0, "id": 1, "nome": 1}).to_list(100):
        if await db.loteamentos.find_one({"parent_id": l["id"]}):
            continue
        st = {"disponivel": 0, "reservado": 0, "vendido": 0, "indisponivel": 0, "bloqueado": 0}
        async for g in db.lots.aggregate([{"$match": {"loteamento_id": l["id"]}}, {"$group": {"_id": "$status", "n": {"$sum": 1}}}]):
            st[g["_id"]] = g["n"]
        lots.append({"nome": l["nome"], "id": l["id"], **st})
    ativas = await db.reservas.find({**rq, "status": {"$in": ["ativa", "pendente"]}}, {"_id": 0, "historico": 0}).sort("expires_at", 1).to_list(500)
    limite = iso(now() + timedelta(hours=24))
    vencendo = [r for r in ativas if r["status"] == "ativa" and r.get("expires_at") and r["expires_at"] <= limite]
    ini_mes = now().replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()
    vendas = await db.reservas.find({**rq, "status": "vendida", "sold_at": {"$gte": ini_mes}}, {"_id": 0, "corretor_name": 1, "valor": 1}).to_list(2000)
    por_corretor = {}
    for v in vendas:
        d = por_corretor.setdefault(v["corretor_name"], {"corretor": v["corretor_name"], "qtd": 0, "vgv": 0})
        d["qtd"] += 1
        d["vgv"] += v.get("valor") or 0
    funil = {}
    async for g in db.people.aggregate([{"$match": {**pq, "tipos": "cliente"}}, {"$group": {"_id": "$funil", "n": {"$sum": 1}}}]):
        funil[g["_id"] or "Novo"] = g["n"]
    mes = now().strftime("%m")
    aniversariantes = []
    if "painel.gestor" in user["permissions"]:
        uq = {} if ids is None else {"id": {"$in": ids}}
        for u in await db.users.find({**uq, "active": True}, {"_id": 0, "name": 1, "birth_date": 1, "role": 1}).to_list(2000):
            b = u.get("birth_date") or ""
            if len(b) >= 10 and b[5:7] == mes:
                aniversariantes.append({"nome": u["name"], "dia": b[8:10], "role": u["role"]})
        aniversariantes.sort(key=lambda x: x["dia"])
    orc = await db.orcamentos.count_documents({**rq})
    pend_desc = await db.orcamentos.count_documents({**rq, "status": "aguardando_desconto"})
    return {"lotes": lots, "reservas_ativas": len(ativas), "reservas_pendentes": sum(1 for r in ativas if r["status"] == "pendente"),
            "reservas_vencendo": vencendo[:20], "minhas_reservas": [r for r in ativas if r["corretor_id"] == user["id"]][:20],
            "vendas_mes": sorted(por_corretor.values(), key=lambda x: -x["vgv"]), "funil": funil,
            "clientes": await db.people.count_documents({**pq, "tipos": "cliente"}), "orcamentos": orc,
            "descontos_pendentes": pend_desc, "aniversariantes": aniversariantes}


@router.get("/notifications")
async def notifications(user=Depends(get_current_user)):
    items = await db.notifications.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    unread = await db.notifications.count_documents({"user_id": user["id"], "read": False})
    return {"items": items, "unread": unread}


@router.post("/notifications/read-all")
async def read_all(user=Depends(get_current_user)):
    await db.notifications.update_many({"user_id": user["id"]}, {"$set": {"read": True}})
    return {"ok": True}


@router.get("/activities")
async def activities(event: Optional[str] = None, user=Depends(require("notificacoes.ver"))):
    q = {"event": {"$regex": f"^{event}"}} if event else {}
    if user["role"] != "ADMIN":
        ids = await visible_owner_ids(user)
        q["actor_id"] = {"$in": ids + [None]}
    return await db.activities.find(q, {"_id": 0}).sort("created_at", -1).to_list(200)


@router.get("/audit")
async def audit_log(entity: Optional[str] = None, user=Depends(require("auditoria.ver"))):
    q = {"entity": entity} if entity else {}
    return await db.audit.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)


SETTINGS_KEYS = ("company", "permissions", "regions", "general", "ai")


@router.get("/settings/{key}")
async def get_setting(key: str, user=Depends(get_current_user)):
    if key not in SETTINGS_KEYS:
        raise HTTPException(404, "Configuração inexistente")
    if key in ("ai", "permissions") and "config.gerenciar" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    d = await db.settings.find_one({"id": key}, {"_id": 0}) or {"id": key}
    if key == "ai":
        k = d.get("anthropic_key") or ""
        d["anthropic_key"] = ("••••" + k[-4:]) if k else ""
        d["usando_chave_universal"] = not k
    return d


@router.put("/settings/{key}")
async def put_setting(key: str, body: dict, user=Depends(require("config.gerenciar"))):
    if key not in SETTINGS_KEYS:
        raise HTTPException(404, "Configuração inexistente")
    body.pop("id", None)
    body.pop("_id", None)
    if key == "ai":
        body.pop("usando_chave_universal", None)
        if (body.get("anthropic_key") or "").startswith("••••"):
            body.pop("anthropic_key")
    if key == "permissions":
        roles = body.get("roles") or {}
        roles["ADMIN"] = list(PERMISSIONS.keys())
        body = {"roles": {r: [p for p in roles.get(r, []) if p in PERMISSIONS] for r in ROLES}}
    await db.settings.update_one({"id": key}, {"$set": body}, upsert=True)
    await audit(user, f"config.{key}", "settings", key, {} if key == "ai" else body)
    return {"ok": True}


@router.post("/settings/company/logo")
async def logo(file: UploadFile = File(...), user=Depends(require("config.gerenciar"))):
    rec = await store_file(await file.read(), file.filename, file.content_type, "empresa", user["id"], {"public": True})
    await db.settings.update_one({"id": "company"}, {"$set": {"logo_id": rec["id"]}}, upsert=True)
    return {"logo_id": rec["id"]}
