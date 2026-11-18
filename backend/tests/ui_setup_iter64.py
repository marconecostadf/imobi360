"""UI setup/cleanup for iter64 (roleta painel). Usage: python ui_setup_iter64.py setup|cleanup"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui64.json"


def setup():
    suf = uuid.uuid4().hex[:5]
    T0 = datetime.now(timezone.utc).isoformat()
    users = []
    for i in range(1, 5):
        uid = str(uuid.uuid4())
        mdb.users.insert_one({"id": uid, "email": f"test_ui64_c{i}_{suf}@x.com", "name": f"TEST_UI Corretor{i}", "role": "CORRETOR", "active": True, "pending": False,
                              "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password("Teste@123"), "superior_id": None,
                              "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": T0})
        users.append(uid)
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    prod = mdb.loteamentos.find_one({"nome": {"$regex": "Vale do Sol"}}, {"_id": 0, "id": 1, "nome": 1})
    body = lambda n, **kw: {"nome": n, "produto_id": prod["id"], "membros": [{"user_id": u} for u in users], "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00", "hora_fim": "23:59", "confirmar_excecao": True, **kw}
    rid = s.post(f"{BASE}/roletas", json=body(f"TEST_UI Seq {suf}")).json()["id"]
    rida = s.post(f"{BASE}/roletas", json=body(f"TEST_UI Aleat {suf}", forma="aleatoria")).json()["id"]
    lid = str(uuid.uuid4())
    mdb.leads.insert_one({"id": lid, "nome": f"TEST_UI LEAD {suf}", "telefone": "11988887777", "email": "", "produto": prod, "status": "novo", "corretor_id": None,
                          "oferta": None, "historico": [], "passagens": [], "created_at": T0})
    s.post(f"{BASE}/leads/{lid}/roleta", json={"roleta_id": rid})
    d = {"suf": suf, "users": users, "rid": rid, "rida": rida, "leads": [lid], "c1_email": f"test_ui64_c1_{suf}@x.com", "T0": T0}
    json.dump(d, open(F, "w"))
    print(json.dumps(d))


def cleanup():
    d = json.load(open(F))
    mdb.roletas.delete_many({"id": {"$in": [d["rid"], d["rida"]]}})
    mdb.leads.delete_many({"$or": [{"id": {"$in": d["leads"]}}, {"nome": {"$regex": f"^TEST_UI LEAD {d['suf']}"}}]})
    for c in ("sessions", "push_fila", "sessoes_hist", "notifications"):
        mdb[c].delete_many({"user_id": {"$in": d["users"]}})
    mdb.users.delete_many({"id": {"$in": d["users"]}})
    print("cleaned")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
