import asyncio
import logging
import os
from contextlib import suppress

from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from core import db, client, init_storage, logger
from seed import seed
import routes_users
import routes_people
import routes_loteamentos
import routes_comercial
import routes_misc

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

app = FastAPI(title="Central de Vendas - LUH IMÓVEIS")
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"app": "Central de Vendas", "ok": True}


for m in (routes_users, routes_people, routes_loteamentos, routes_comercial, routes_misc):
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
    try:
        await asyncio.to_thread(init_storage)
    except Exception as e:
        logger.error(f"Storage init falhou: {e}")
    app.state.job = asyncio.create_task(routes_comercial.reservas_job())


@app.on_event("shutdown")
async def shutdown():
    app.state.job.cancel()
    with suppress(asyncio.CancelledError):
        await app.state.job
    client.close()
