import os, asyncio
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')
from motor.motor_asyncio import AsyncIOMotorClient


async def m():
    db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    ids = [u["id"] async for u in db.users.find({"email": {"$regex": "^teste\\."}}, {"_id": 0, "id": 1})]
    mine = {"$or": [{"created_by": {"$in": ids}}, {"corretor_id": {"$in": ids}}, {"nome": {"$regex": "^TESTE", "$options": "i"}}]}
    lids = [x["id"] async for x in db.leads.find(mine, {"_id": 0, "id": 1})]
    r = {}
    r["orc"] = (await db.orcamentos.delete_many({"$or": [{"corretor_id": {"$in": ids}}, {"montado_por_id": {"$in": ids}}]})).deleted_count
    r["leads"] = (await db.leads.delete_many({"id": {"$in": lids}})).deleted_count
    r["agenda"] = (await db.agenda.delete_many({"$or": [{"lead_id": {"$in": lids}}, {"corretor_id": {"$in": ids}}]})).deleted_count
    r["roletas"] = (await db.roletas.delete_many({"$or": [{"created_by": {"$in": ids}}, {"nome": {"$regex": "^TESTE", "$options": "i"}}]})).deleted_count
    r["sol"] = (await db.solicitacoes.delete_many({"$or": [{"corretor_id": {"$in": ids}}, {"sdr_id": {"$in": ids}}]})).deleted_count
    r["people"] = (await db.people.delete_many({"$or": [{"nome": {"$regex": "^TESTE"}}, {"owner_id": {"$in": ids}}]})).deleted_count
    r["res"] = (await db.reservas.delete_many({"corretor_id": {"$in": ids}})).deleted_count
    await db.lots.update_many({"reserva_corretor_id": {"$in": ids}}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    r["notif"] = (await db.notifications.delete_many({"user_id": {"$in": ids}})).deleted_count
    for c in ("sessions", "push_subs", "expo_push_tokens", "password_tokens", "webauthn_credentials"):
        await db[c].delete_many({"user_id": {"$in": ids}})
    await db.login_attempts.delete_many({})
    await db.settings.update_one({"id": "estrutura"}, {"$set": {"usa_gerente": True, "usa_supervisor": True, "usa_sdr": True}})
    r["users"] = (await db.users.delete_many({"id": {"$in": ids}})).deleted_count
    print(r, [u["email"] async for u in db.users.find({}, {"_id": 0, "email": 1})])

asyncio.run(m())
