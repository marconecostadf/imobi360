"""Seed/cleanup TEST_KNR_ leads + TEST product (tenant luh) for kanban Normal/Reduzido + product filter UI tests. Usage: python knr_seed.py seed|prod_add|prod_off|show|clean"""
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant

db = core.db
IDS = ["TEST_KNR_1", "TEST_KNR_2", "TEST_KNR_3"]
PROD = "TEST_KNR_PROD"


async def main(cmd):
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "id": 1})
    prods = {p["nome"]: p["id"] async for p in db.loteamentos.find({"parent_id": None}, {"_id": 0, "id": 1, "nome": 1})}
    bot = next(((n, i) for n, i in prods.items() if "Bot" in n), None)
    uni = next(((n, i) for n, i in prods.items() if "Unique" in n), None)
    if cmd == "seed":
        base = {"corretor_id": adm["id"], "crm_etapa": "novo", "encerrado": None, "historico": [], "created_at": core.iso()}
        await db.leads.insert_one({**base, "id": IDS[0], "nome": "TEST_KNR Ana Botanico", "telefone": "+5562911110001", "status": "agendado", "produto": {"id": bot[1], "nome": bot[0]}, "termometro": {"valor": "quente"}})
        await db.leads.insert_one({**base, "id": IDS[1], "nome": "TEST_KNR Bruno Unique", "telefone": "+5562911110002", "status": "novo", "produto": {"id": uni[1], "nome": uni[0]}, "termometro": {"valor": "frio"}})
        await db.leads.insert_one({**base, "id": IDS[2], "nome": "TEST_KNR Carla Botanico", "telefone": "+5562911110003", "status": "novo", "produto": {"id": bot[1], "nome": bot[0]}, "termometro": {"valor": "frio"}})
        print("seeded", adm["id"], bot, uni)
    elif cmd == "prod_add":
        await db.loteamentos.insert_one({"id": PROD, "nome": "TEST_KNR Produto", "parent_id": None, "desativado": False, "created_at": core.iso()})
        await db.leads.update_one({"id": IDS[1]}, {"$set": {"produto": {"id": PROD, "nome": "TEST_KNR Produto"}}})
        print("prod added")
    elif cmd == "prod_off":
        await db.loteamentos.update_one({"id": PROD}, {"$set": {"desativado": True}})
        print("prod off")
    elif cmd == "show":
        print(bot, uni)
        async for l in db.leads.find({"id": {"$in": IDS}}, {"_id": 0, "id": 1, "crm_etapa": 1, "nome": 1, "produto": 1}):
            print(l)
        print(await db.loteamentos.find_one({"id": PROD}, {"_id": 0}))
    else:
        r = await db.leads.delete_many({"id": {"$in": IDS}})
        print("leads deleted", r.deleted_count)
        r = await db.loteamentos.delete_many({"id": PROD})
        print("prod deleted", r.deleted_count)
        for c in await db.list_collection_names():
            r = await db[c].delete_many({"lead_id": {"$in": IDS}})
            if r.deleted_count:
                print(c, r.deleted_count)


asyncio.run(main(sys.argv[1]))
