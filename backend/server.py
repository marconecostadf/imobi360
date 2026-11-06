import asyncio
import logging
import os
from contextlib import suppress

from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from core import db, client, init_storage, logger
from seed import seed
import routes_users
import routes_auth
import routes_people
import routes_loteamentos
import routes_comercial
import routes_misc
import routes_propostas
import routes_imoveis

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

app = FastAPI(title="Central de Vendas - LUH IMÓVEIS")
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"app": "Central de Vendas", "ok": True}


for m in (routes_users, routes_auth, routes_people, routes_loteamentos, routes_comercial, routes_misc, routes_propostas, routes_imoveis):
    api.include_router(m.router)
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await seed()
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td
    agora = _dt.now(_tz.utc)
    await db.webauthn_challenges.delete_many({"expires_at": {"$lt": agora.isoformat()}})
    await db.sessions.delete_many({"$or": [{"expires_at": {"$lt": agora.isoformat()}}, {"revoked": True, "revoked_at": {"$lt": (agora - _td(days=30)).isoformat()}}]})
    await db.sessions.create_index("refresh_hash")
    await db.webauthn_credentials.create_index("credential_id", unique=True)
    perm = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if perm and perm.get("roles"):
        for r in ("ADMIN", "GERENTE"):
            if "usuarios.resetar_senha" not in perm["roles"].get(r, []):
                await db.settings.update_one({"id": "permissions"}, {"$addToSet": {f"roles.{r}": "usuarios.resetar_senha"}})
    for col in ("propostas", "orcamentos"):
        top = await db[col].find_one({}, {"_id": 0, "numero": 1}, sort=[("numero", -1)])
        await db.counters.update_one({"id": col}, {"$max": {"seq": (top or {}).get("numero") or 0}}, upsert=True)
        seen = set()
        async for d in db[col].find({}, {"_id": 0, "id": 1, "numero": 1}).sort("created_at", 1):
            if d.get("numero") in seen:
                c = await db.counters.find_one_and_update({"id": col}, {"$inc": {"seq": 1}}, return_document=True)
                await db[col].update_one({"id": d["id"]}, {"$set": {"numero": c["seq"]}})
            seen.add(d.get("numero"))
        try:
            await db[col].create_index("numero", unique=True)
        except Exception as e:
            logger.error(f"índice numero {col}: {e}")
    try:
        await asyncio.to_thread(init_storage)
    except Exception as e:
        logger.error(f"Storage init falhou: {e}")
    app.state.job = asyncio.create_task(routes_comercial.reservas_job())
    app.state.job2 = asyncio.create_task(routes_imoveis.documentos_job())


@app.on_event("shutdown")
async def shutdown():
    app.state.job.cancel()
    app.state.job2.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.job
    client.close()
