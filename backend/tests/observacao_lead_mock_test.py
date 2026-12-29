# Observação no Novo lead de quem distribui (SDR): fica no lead e o corretor que recebe vê na ficha. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/observacao_lead_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import server, core, tenant, interesses, routes_leads as rl  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver"]}
SDR = {"id": "s1", "name": "Sofia", "role": "SDR", "permissions": ["leads.ver", "leads.gerenciar", "leads.distribuir"]}


async def _produtos():  # o banco simulado não tem collation
    return [{"id": "p1", "nome": "Botânico"}]
interesses.produtos = rl.produtos = _produtos
PERGUNTA = "Aceita carro na entrada?"


async def main():
    await db.users.insert_one({"id": "u1", "name": "Carla", "role": "CORRETOR", "active": True, "email": "c@x.com"})
    await db.loteamentos.insert_one({"id": "p1", "nome": "Botânico", "ativo": True})
    await db.interesses.insert_one({"id": "i1", "nome": "BOTÂNICO", "ativo": True, "produto_id": "p1"})
    r = await rl.create_lead(rl.LeadIn(nome="joao", telefone="61999998888", interesse_id="i1", observacao=f" {PERGUNTA} "), SDR)
    ld = await db.leads.find_one({"id": r["id"]})
    chk("observação salva com autor", [(o["texto"], o["autor"]) for o in ld["observacoes"]] == [(PERGUNTA, "Sofia")], ld["observacoes"])
    await db.leads.update_one({"id": r["id"]}, {"$set": {"corretor_id": "u1", "corretor_nome": "Carla", "status": "atribuido"}})
    d = await rl.lead_detail(r["id"], CARLA)
    chk("corretor vê na ficha", [o["texto"] for o in d["observacoes"]] == [PERGUNTA], d.get("observacoes"))
    r = await rl.create_lead(rl.LeadIn(nome="ana", telefone="61999997777", interesse_id="i1"), SDR)
    chk("sem observação continua opcional", (await db.leads.find_one({"id": r["id"]}))["observacoes"] == [])
    print("OK", len(OK))
    [print("FALHOU", f) for f in FAIL]
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
