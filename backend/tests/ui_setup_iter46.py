# UI setup/cleanup for iter46 (python ui_setup_iter46.py setup|cleanup)
import os, sys, json, uuid, random
from datetime import datetime, timezone
import requests, bcrypt
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui46.json"
PW = "Teste@123"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n)); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


if sys.argv[1] == "setup":
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": "test_ui46cor@x.com", "name": "TEST_CORRETORA UI46", "role": "CORRETOR", "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "superior_id": None,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "genero": "F", "phone": "11999990000", "cpf": cpf(),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    r = requests.post(f"{API}/auth/login", json={"email": "test_ui46cor@x.com", "password": PW})
    s = requests.Session(); s.headers["Authorization"] = "Bearer " + r.json()["token"]
    a = s.post(f"{API}/autocadastros", json={"nome": "TEST_CLIENTE UI46", "telefone": "71988887777"}).json()
    tok = mdb.autocadastros.find_one({"id": a["id"]})["token"]
    json.dump({"users": [uid], "aid": a["id"], "tok": tok, "cpf1": cpf(), "cpf2": cpf(), "cpf3": cpf(), "cpf4": cpf()}, open(ST, "w"))
    print(json.load(open(ST)))
else:
    s = json.load(open(ST)); ids = s["users"]
    autos = list(mdb.autocadastros.find({"corretor_id": {"$in": ids}}, {"_id": 0}))
    aids = [a["id"] for a in autos]
    lids = [a.get("lead_id") for a in autos if a.get("lead_id")] + [l["id"] for l in mdb.leads.find({"$or": [{"corretor_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    pids = [a["pessoa_id"] for a in autos if a.get("pessoa_id")] + [p["id"] for p in mdb.people.find({"$or": [{"owner_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    oids = [o["id"] for o in mdb.orcamentos.find({"$or": [{"corretor_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    mdb.autocadastros.delete_many({"id": {"$in": aids}}); mdb.leads.delete_many({"id": {"$in": lids}}); mdb.people.delete_many({"id": {"$in": pids}})
    mdb.orcamentos.delete_many({"id": {"$in": oids}})
    links = [f"/autocadastro/{x}" for x in aids] + [f"/clientes/{x}" for x in pids] + [f"/leads/{x}" for x in lids]
    for col in ("notifications", "push_fila", "activities"):
        mdb[col].delete_many({"$or": [{"user_id": {"$in": ids}}, {"actor_id": {"$in": ids}}, {"link": {"$in": links}}]})
    mdb.sessions.delete_many({"user_id": {"$in": ids}})
    mdb.audit_logs.delete_many({"user_id": {"$in": ids}})
    mdb.users.delete_many({"id": {"$in": ids}})
    print("cleaned", len(aids), len(lids), len(pids), len(oids))
