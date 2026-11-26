# Setup/cleanup helper for Busca/Permissões/Kanban UI test: creates TEST corretor directly in Mongo (no emails sent)
import asyncio, os, sys, uuid, datetime
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
from core import hash_password

UID = "test-busca-cor-0001"


async def main(cmd):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    if cmd == "setup":
        await db.users.delete_one({"id": UID})
        await db.users.insert_one({"id": UID, "name": "TEST_Busca Corretor", "nome_guerra": "TEST_BUSCA", "email": "test_busca_cor@x.com", "cpf": "00000000000",
                                   "phone": "", "role": "CORRETOR", "active": True, "pending": False, "must_change_password": False, "cadastro_completo": True,
                                   "password_hash": hash_password("Teste@123"), "created_at": datetime.datetime.utcnow().isoformat()})
        print("created", UID)
    else:
        r = await db.users.delete_one({"id": UID})
        await db.sessions.delete_many({"user_id": UID}) if "sessions" in await db.list_collection_names() else None
        print("deleted", r.deleted_count)

asyncio.run(main(sys.argv[1]))
