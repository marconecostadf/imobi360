import asyncio, os, json
from dotenv import load_dotenv; load_dotenv('/app/backend/.env')
from motor.motor_asyncio import AsyncIOMotorClient
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
LOTE = "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
async def m():
    pid = "test-prop-old"
    r = {"prop": (await db.propostas.delete_many({"id": pid})).deleted_count, "res": (await db.reservas.delete_many({"id": "test-res-old"})).deleted_count,
         "parc": (await db.fin_parcelas.delete_many({"venda_id": pid})).deleted_count, "com": (await db.comissoes.delete_many({"venda_id": pid})).deleted_count,
         "people": (await db.people.delete_many({"id": "test-cli-prop"})).deleted_count}
    for c in ("notifications", "push_fila", "activities"):
        r[c] = (await db[c].delete_many({"$or": [{"link": {"$regex": pid}}, {"message": {"$regex": "9901|TEST"}}]})).deleted_count
    r["audit"] = (await db.audit.delete_many({"entity_id": pid})).deleted_count
    r["files"] = (await db.files.delete_many({"path": {"$regex": pid}})).deleted_count if "files" in await db.list_collection_names() else 0
    bk = json.load(open("/tmp/lot_bk.json"))
    await db.lots.update_one({"id": LOTE}, {"$set": bk})
    print(r, await db.lots.find_one({"id": LOTE}, {"_id": 0, "status": 1, "reserva_id": 1}))
asyncio.run(m())
