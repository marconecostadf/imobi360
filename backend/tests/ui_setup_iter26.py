import os, sys, requests, json
from pymongo import MongoClient
B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
ana = DB.users.find_one({"email": "teste.ana@luhimoveis.com.br"})["id"]
if sys.argv[1] == "setup":
    lid = s.post(f"{B}/api/leads", json={"nome": "TEST_UI26 Lead", "telefone": "11966665555", "produto_id": "99475aa1-0ad1-428f-8839-e565634a9fc1", "tipo_imovel": "Loteamento"}).json()["id"]
    print(s.post(f"{B}/api/leads/atribuir", json={"lead_ids": [lid], "corretor_id": ana}).status_code)
    json.dump({"lead": lid, "ana": ana}, open("/tmp/ui26.json", "w"))
    print(lid)
else:
    c = json.load(open("/tmp/ui26.json"))
    names = [x["nome"] for x in DB.leads.find({"nome": {"$regex": "^TEST_UI26"}, "id": {"$in": [c["lead"]] + c.get("extra", [])}})]
    for n in names:
        DB.notifications.delete_many({"message": {"$regex": n}}); DB.activities.delete_many({"message": {"$regex": n}})
    DB.agenda.delete_many({"lead_id": {"$in": [c["lead"]] + c.get("extra", [])}})
    DB.leads.delete_many({"id": {"$in": [c["lead"]] + c.get("extra", [])}})
    DB.people.delete_many({"id": {"$in": c.get("people", [])}})
    print("cleaned", names)
