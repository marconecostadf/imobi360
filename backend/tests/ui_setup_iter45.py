# UI setup/cleanup for iter45 (python ui_setup_iter45.py setup|cleanup)
import os, sys, json, uuid, time, random
from datetime import datetime, timezone
import requests, bcrypt
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
API = "https://luh-imoveis--9k4ochv6.preview.emergentagent.com/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui45.json"
PW = "Teste@123"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n)); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def mk(key, name, role, sup=None, genero=None):
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_ui45{key}@x.com", "name": name, "role": role, "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "superior_id": sup,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "genero": genero, "phone": "11999990000", "cpf": cpf(),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    return uid


def login(email):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": PW}); s = requests.Session(); s.headers["Authorization"] = "Bearer " + r.json()["token"]; return s


if sys.argv[1] == "setup":
    ger = mk("ger", "TEST_GERALDO UI", "GERENTE")
    cor = mk("cor", "TEST_DIONELIA UI", "CORRETOR", ger, "F")
    gadm = mk("gadm", "TEST_GADM UI", "GERENTE_ADM")
    c = login("test_ui45cor@x.com")
    r = c.post(f"{API}/autocadastros", json={"nome": "TEST_CLIENTE UIAUTO", "telefone": "11988887777"}).json()
    aid = r["id"]; tok = mdb.autocadastros.find_one({"id": aid})["token"]
    g = requests.get(f"{API}/public/autocadastro/{tok}").json(); time.sleep(6)
    p = requests.post(f"{API}/public/autocadastro/{tok}", json={"dados": {"nome": "TEST_CLIENTE UIAUTO", "doc_numero": cpf(), "data_nascimento": "1990-01-01", "whatsapp": "11988887777", "estado_civil": "Solteiro(a)"}, "aceite_lgpd": True, "aberto_em": g["aberto_em"]})
    print("submit", p.status_code, p.text[:100])
    ga = login("test_ui45gadm@x.com")
    lot = mdb.loteamentos.find_one({}, {"_id": 0, "id": 1})
    lr = ga.post(f"{API}/leads", json={"nome": "TEST_LEAD UIGADM", "telefone": "11977776666", "origem": "Outros", "produto_id": lot["id"]})
    print("lead", lr.status_code, lr.text[:150])
    json.dump({"users": [ger, cor, gadm], "aid": aid, "lead": lr.json().get("id")}, open(ST, "w"))
    print(json.load(open(ST)))
else:
    s = json.load(open(ST)); ids = s["users"]
    autos = list(mdb.autocadastros.find({"corretor_id": {"$in": ids}}, {"_id": 0}))
    aids = [a["id"] for a in autos]
    lids = [s.get("lead")] + [a.get("lead_id") for a in autos if a.get("lead_id")] + [l["id"] for l in mdb.leads.find({"$or": [{"corretor_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    lids = [x for x in lids if x]
    pids = [a["pessoa_id"] for a in autos if a.get("pessoa_id")] + [p["id"] for p in mdb.people.find({"$or": [{"owner_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    mdb.autocadastros.delete_many({"id": {"$in": aids}}); mdb.leads.delete_many({"id": {"$in": lids}}); mdb.people.delete_many({"id": {"$in": pids}})
    for col in ("notifications", "push_fila", "sessions", "push_subs", "push_relay_devices"):
        mdb[col].delete_many({"user_id": {"$in": ids}})
    if lids or aids:
        rx = "|".join(lids + aids)
        mdb.notifications.delete_many({"link": {"$regex": rx}}); mdb.push_fila.delete_many({"link": {"$regex": rx}}); mdb.activities.delete_many({"link": {"$regex": rx}})
    mdb.notifications.delete_many({"$or": [{"title": {"$regex": "TEST_(LEAD|CLIENTE) UI"}}, {"message": {"$regex": "TEST_(LEAD|CLIENTE) UI|TEST_GADM UI|TEST_DIONELIA UI"}}]})
    mdb.push_fila.delete_many({"$or": [{"title": {"$regex": "TEST_(LEAD|CLIENTE) UI"}}, {"message": {"$regex": "TEST_(LEAD|CLIENTE) UI|TEST_GADM UI|TEST_DIONELIA UI"}}]})
    mdb.activities.delete_many({"$or": [{"actor_id": {"$in": ids}}, {"title": {"$regex": "TEST_(LEAD|CLIENTE) UI"}}, {"message": {"$regex": "TEST_(LEAD|CLIENTE) UI|TEST_GADM UI|TEST_DIONELIA UI"}}]})
    mdb.users.delete_many({"id": {"$in": ids}})
    print("cleaned", len(aids), len(lids), len(pids))
