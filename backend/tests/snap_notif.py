"""Snapshot de notificações/push (apenas leitura) para provar que testes não avisam usuários reais."""
import asyncio, os
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")


async def main():
    c = AsyncIOMotorClient(os.environ["MONGO_URL"])
    out = {}
    for dbn in await c.list_database_names():
        d = c[dbn]
        cols = await d.list_collection_names()
        if "notifications" not in cols:
            continue
        reais = [u["id"] async for u in d.users.find({"teste": {"$ne": True}}, {"_id": 0, "id": 1})]
        out[dbn] = {
            "notif_reais": await d.notifications.count_documents({"user_id": {"$in": reais}}),
            "notif_imovel_reais": await d.notifications.count_documents({"user_id": {"$in": reais}, "event": {"$regex": "^imovel"}}),
            "push_fila_reais": await d.push_fila.count_documents({"user_id": {"$in": reais}}) if "push_fila" in cols else 0,
            "imoveis": await d.imoveis.count_documents({}),
            "imoveis_nao_teste": await d.imoveis.count_documents({"teste": {"$ne": True}}),
            "users_teste": await d.users.count_documents({"teste": True}),
        }
    print(out)

asyncio.run(main())
