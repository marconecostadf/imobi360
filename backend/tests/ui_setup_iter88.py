# Setup/cleanup TEST corretor for termos-aceite UI test (iter 88). usage: python ui_setup_iter88.py setup|cleanup|check
import sys, asyncio, uuid
sys.path.insert(0, "/app/backend")
from core import db, hash_password, iso

EMAIL = "test_termos_ui88@x.com"


async def main(cmd):
    b = db.bruto
    if cmd == "setup":
        await b.users.delete_many({"email": EMAIL})
        uid = "test-termos-ui88-" + uuid.uuid4().hex[:6]
        await b.users.insert_one({"id": uid, "imobiliaria_id": "luh", "email": EMAIL, "name": "TEST_TERMOS UI88", "role": "CORRETOR",
                                  "active": True, "cadastro_completo": True, "must_change_password": False,
                                  "password_hash": hash_password("Teste@123"), "termos_aceitos_em": "2025-01-01T00:00:00+00:00",
                                  "created_at": iso()})
        print("created", uid)
    elif cmd == "check":
        u = await b.users.find_one({"email": EMAIL}, {"_id": 0, "termos_aceitos_em": 1, "termos_versao_aceita": 1, "termos_aceites": 1})
        s = await b.settings.find_one({"id": "sobre", "imobiliaria_id": "luh"}, {"_id": 0, "termos_versao": 1, "termos_atualizado_em": 1, "privacidade_atualizado_em": 1})
        print(u); print(s)
    else:
        us = [u["id"] async for u in b.users.find({"email": EMAIL}, {"id": 1})]
        for col, k in (("sessions", "user_id"), ("notifications", "user_id"), ("push_fila", "user_id")):
            r = await b[col].delete_many({k: {"$in": us}})
            print(col, r.deleted_count)
        print("users", (await b.users.delete_many({"id": {"$in": us}})).deleted_count)

asyncio.run(main(sys.argv[1]))
