"""UI setup/cleanup iter78: 3 TEST brokers + TEST_R78UI roleta sequencial. Usage: python tests/ui_setup_iter78.py setup|cleanup"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter78_ui.json"

if sys.argv[1] == "setup":
    T0, suf = datetime.now(timezone.utc).isoformat(), uuid.uuid4().hex[:5]
    us = []
    for i in range(1, 4):
        uid = str(uuid.uuid4())
        mdb.users.insert_one({"id": uid, "email": f"test_r78ui_{i}_{suf}@x.com", "name": f"TEST_R78UI C{i}", "role": "CORRETOR", "imobiliaria_id": "luh", "active": True, "pending": False,
                              "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password("Teste@123"), "superior_id": None,
                              "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": T0})
        us.append(uid)
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    prod = mdb.loteamentos.find_one({}, {"_id": 0, "id": 1})
    r = s.post(f"{BASE}/roletas", json={"nome": "TEST_R78UI Roleta", "produto_id": prod["id"], "membros": [{"user_id": u} for u in us], "dias": [0, 1, 2, 3, 4, 5, 6],
                                        "hora_ini": "00:00", "hora_fim": "23:59", "confirmar_excecao": True})
    print(r.status_code, r.text)
    json.dump({"users": us, "rid": r.json()["id"], "T0": T0}, open(F, "w"))
    print(json.dumps(json.load(open(F))))
else:
    d = json.load(open(F))
    mdb.roletas.delete_one({"id": d["rid"]})
    mdb.leads.delete_many({"nome": {"$regex": "^TEST_R78UI"}, "created_at": {"$gte": d["T0"]}})
    for c in ("sessions", "push_fila", "sessoes_hist", "notifications"):
        mdb[c].delete_many({"user_id": {"$in": d["users"]}})
    print(mdb.users.delete_many({"id": {"$in": d["users"]}}).deleted_count)
