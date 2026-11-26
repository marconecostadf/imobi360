# TEST leads for the delete-column UI test (inserted directly; no roleta/notifications). Usage: setup <col_id> | cleanup
import asyncio, os, sys, datetime
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
IDS = ["test-busca-lead-1", "test-busca-lead-2"]
ADM = "673fbd3e-eb8b-4a34-b3ba-bad4cccaa75a"
async def m():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    if sys.argv[1] == "setup":
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        for i, lid in enumerate(IDS):
            await db.leads.delete_one({"id": lid})
            await db.leads.insert_one({"id": lid, "nome": f"TEST_Lead Coluna {i+1}", "email": "", "telefone": "61900000000", "origem": "Indicação", "status": "atendimento",
                "corretor_id": ADM, "corretor_nome": "Administrador", "tipo_imovel": "Loteamento", "crm_etapa": sys.argv[2], "encerrado": None, "created_by": ADM,
                "created_at": now, "observacoes": [], "historico": [], "proprio": True, "imobiliaria_id": "luh"})
        print("inserted", IDS)
    elif sys.argv[1] == "show":
        async for l in db.leads.find({"id": {"$in": IDS}}, {"_id": 0, "id": 1, "crm_etapa": 1, "historico": 1}): print(l)
    else:
        print("deleted", (await db.leads.delete_many({"id": {"$in": IDS}})).deleted_count)
asyncio.run(m())
