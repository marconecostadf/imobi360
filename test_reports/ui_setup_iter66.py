"""UI setup/cleanup iter66 (escala). python ui_setup_iter66.py setup|cleanup"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui66.json"
PW = "Teste@123"


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    r.raise_for_status()
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def setup():
    suf = uuid.uuid4().hex[:5]
    st = {"users": {}, "escalas": [], "locais": []}
    for key, role in (("ger", "GERENTE"), ("sup", "SUPERVISOR"), ("gadm", "GERENTE_ADM"), ("c0", "CORRETOR"), ("c1", "CORRETOR"), ("c2", "CORRETOR")):
        uid, email = str(uuid.uuid4()), f"test_ui66_{key}_{suf}@x.com"
        mdb.users.insert_one({"id": uid, "email": email, "name": f"TEST_UI66 {key.upper()}", "role": role, "active": True, "pending": False, "cadastro_completo": True,
                              "must_change_password": False, "password_hash": hash_password(PW), "superior_id": None, "produto": {"modo": "todos", "itens": []},
                              "permissions_override": None, "app_plataforma": "desktop", "created_at": datetime.now(timezone.utc).isoformat()})
        st["users"][key] = {"id": uid, "email": email}
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    lid = adm.post(f"{BASE}/plantao-locais", json={"nome": f"TEST_UI66 Local {suf}", "tipo": "avulso", "dias": list(range(7)),
                                                    "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}]}).json()["id"]
    st["locais"].append(lid)
    g = login(st["users"]["ger"]["email"])
    cor = [st["users"][k]["id"] for k in ("c0", "c1", "c2")]
    for ini, fim in (("2027-06-07", "2027-06-09"), ("2027-06-14", "2027-06-16")):
        r = g.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_UI66 {ini}", "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": cor})
        r.raise_for_status()
        st["escalas"].append(r.json()["id"])
    pub = st["escalas"][1]
    g.post(f"{BASE}/escalas/{pub}/publicar?confirmar=true").raise_for_status()
    c = g.post(f"{BASE}/escalas/{pub}/editar").json()
    g.put(f"{BASE}/plantoes/{c['plantoes'][0]['id']}", json={"corretor_id": None, "confirmar": True}).raise_for_status()
    json.dump(st, open(F, "w"))
    print(json.dumps(st, indent=1))


def cleanup():
    st = json.load(open(F))
    for eid in list(st["escalas"]) + [e["id"] for e in mdb.escalas.find({"local_ids": {"$in": st["locais"]}}, {"_id": 0, "id": 1})]:
        cs = [c["id"] for c in mdb.escalas.find({"origem_id": eid}, {"_id": 0, "id": 1})]
        mdb.plantoes.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escalas.delete_many({"id": {"$in": [eid] + cs}})
        mdb.escala_snapshots.delete_many({"escala_id": eid})
        mdb.escala_log.delete_many({"escala_id": eid})
    mdb.plantao_locais.delete_many({"id": {"$in": st["locais"]}})
    ids = [u["id"] for u in st["users"].values()]
    mdb.notifications.delete_many({"user_id": {"$in": ids}})
    mdb.users.delete_many({"id": {"$in": ids}})
    mdb.users.update_one({"email": "admin@luhimoveis.com.br"}, {"$set": {"app_plataforma": "desktop", "app_versao": "1.0.11"}})
    print("cleaned")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
