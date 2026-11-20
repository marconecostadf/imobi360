# Seed/cleanup for iter83 UI test: linked GERENTE + CORRETOR (TEST_CV). Usage: python ui_setup_iter83.py setup|cleanup
import json
import os
import sys
import requests
from pymongo import MongoClient
sys.path.insert(0, os.path.dirname(__file__))
from test_iter83_contas_vinculadas import gen_cpf, gen_phone, suf  # noqa

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient("mongodb://localhost:27017")["test_database"]
F = "/tmp/iter83_ui.json"

if sys.argv[1] == "setup":
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    cpf, ph, cpf2 = gen_cpf(), gen_phone(), gen_cpf()
    out = {"cpf": cpf, "phone": ph, "cpf2": cpf2, "ids": []}
    for role, nm in (("GERENTE", "TEST_CV UI Gerente"), ("CORRETOR", "TEST_CV UI Corretor")):
        e = f"test_cv_ui_{role.lower()}_{suf()}@x.com"
        r = s.post(f"{API}/users", json={"name": nm, "cpf": cpf, "phone": ph, "email": e, "role": role, "birth_date": "1990-05-10", "active": True})
        r.raise_for_status()
        out[role] = {"id": r.json()["id"], "email": e}
        out["ids"].append(r.json()["id"])
    json.dump(out, open(F, "w"))
    print(json.dumps(out))
else:
    out = json.load(open(F))
    ids = out["ids"] + [u["id"] for u in MDB.users.find({"email": {"$regex": "^test_cv_ui"}}, {"id": 1})]
    MDB.sessions.delete_many({"user_id": {"$in": ids}})
    MDB.notifications.delete_many({"$or": [{"user_id": {"$in": ids}}, {"message": {"$regex": "test_cv_ui"}}]})
    MDB.audit.delete_many({"$or": [{"entity_id": {"$in": ids}}, {"user_id": {"$in": ids}}]})
    MDB.password_tokens.delete_many({"user_id": {"$in": ids}})
    print("deleted", MDB.users.delete_many({"id": {"$in": ids}}).deleted_count)
