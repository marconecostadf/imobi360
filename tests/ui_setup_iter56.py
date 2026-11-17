# Iter56 UI setup/cleanup: python ui_setup_iter56.py setup|cleanup
import sys, random, datetime, json, bcrypt
from pymongo import MongoClient
from dotenv import dotenv_values
BE = dotenv_values("/app/backend/.env"); DB = MongoClient(BE["MONGO_URL"])[BE["DB_NAME"]]
def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1))); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))
U = [("TEST56UI-ORIG", "GERENTE", "test56ui_orig@x.com"), ("TEST56UI-DEST", "CORRETOR", "test56ui_dest@x.com"), ("TEST56UI-PW", "CORRETOR", "test56ui_pw@x.com")]
if sys.argv[1] == "setup":
    for uid, role, em in U:
        DB.users.delete_one({"id": uid})
        DB.users.insert_one({"id": uid, "name": f"TEST_56UI {role} {uid[-4:]}", "email": em, "role": role, "active": True, "pending": False, "cadastro_completo": True,
            "must_change_password": False, "cpf": cpf(), "password_hash": bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode(), "produto": {"modo": "todos", "itens": []},
            "created_at": datetime.datetime.utcnow().isoformat() + "+00:00"})
    print("ok")
else:
    ids = [u[0] for u in U]
    DB.sessions.delete_many({"user_id": {"$in": ids}}); DB.notifications.delete_many({"user_id": {"$in": ids}}); DB.users.delete_many({"id": {"$in": ids}})
    p = DB.settings.find_one({"id": "permissions"})
    print("perfis:", [(x["id"], x["nome"]) for x in p.get("perfis", [])])
