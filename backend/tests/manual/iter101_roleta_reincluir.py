# Iter101: member saved with ausente=true (inactive / doesn't sell product) can be re-included without critique? TEST data only, deleted at end.
import os, uuid, requests
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
h = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]}
prods = requests.get(f"{BASE}/produtos", headers=h).json()
ok, inat = str(uuid.uuid4()), str(uuid.uuid4())
for uid, n, act, prod in ((ok, "TEST_R101_OK", True, {"modo": "todos"}), (inat, "TEST_R101_INAT", False, {"modo": "focado", "itens": [prods[0]["id"]]})):
    DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": "CORRETOR", "active": act, "pending": False, "cadastro_completo": True, "imobiliaria_id": "luh", "produto": prod})
rid = None
try:
    r = requests.post(f"{BASE}/roletas", headers=h, json={"nome": "TEST_R101", "produto_id": prods[1]["id"], "status": "pausada", "membros": [{"user_id": ok}, {"user_id": inat, "ausente": True}]})
    print("create with ausente inactive+nao-atende:", r.status_code, r.text[:120]); rid = r.json().get("id")
    r = requests.post(f"{BASE}/roletas/{rid}/membros/{inat}/ausente", headers=h, json={"ausente": False})
    print("re-include via /membros/{uid}/ausente false:", r.status_code, r.text[:150])
    m = next(x for x in DB.roletas.find_one({"id": rid})["membros"] if x["user_id"] == inat)
    print("member state after:", {k: m.get(k) for k in ("ausente", "excecao")})
finally:
    if rid:
        DB.roletas.delete_one({"id": rid})
    DB.users.delete_many({"id": {"$in": [ok, inat]}})
    print("cleanup roletas:", DB.roletas.count_documents({}), "users:", DB.users.count_documents({}))
