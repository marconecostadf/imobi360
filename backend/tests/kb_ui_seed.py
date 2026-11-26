"""Seed/cleanup TEST_KB_UI_ leads in tenant luh for UI testing of kanban search/zoom. Usage: python kb_ui_seed.py seed|clean|show"""
import asyncio, os, sys, json
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant

db = core.db
IDS = ["TEST_KB_UI_1", "TEST_KB_UI_2"]


async def main(cmd):
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "id": 1})
    if cmd == "seed":
        await db.leads.insert_one({"id": IDS[0], "nome": "José da Silva Teste", "telefone": "+5562999998888", "corretor_id": adm["id"], "crm_etapa": "novo", "status": "novo", "encerrado": None, "historico": [], "created_at": core.iso()})
        await db.leads.insert_one({"id": IDS[1], "nome": "TEST_KB_UI Maria Zoomtest", "telefone": "+5562933331111", "corretor_id": adm["id"], "crm_etapa": "novo", "status": "novo", "encerrado": None, "historico": [], "created_at": core.iso()})
        print("seeded", adm["id"])
    elif cmd == "show":
        async for l in db.leads.find({"id": {"$in": IDS}}, {"_id": 0, "id": 1, "crm_etapa": 1, "nome": 1}):
            print(l)
    else:
        r = await db.leads.delete_many({"id": {"$in": IDS}})
        print("leads deleted", r.deleted_count)
        for c in await db.list_collection_names():
            r = await db[c].delete_many({"lead_id": {"$in": IDS}})
            if r.deleted_count:
                print(c, r.deleted_count)


asyncio.run(main(sys.argv[1]))
