# Setup/cleanup for iter31 UI: create 3 Botânico reservations (sem/com cliente) as admin; `cleanup` cancels them and deletes the TEST_ client
import json
import os
import random
import sys
import requests
from pymongo import MongoClient

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
STATE = "/tmp/iter31_state.json"
LOTS = ["5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e", "38e6ad8b-166a-4949-8ff0-20a7e0df6e80", "25757fd7-e692-44d6-a484-afa941251e76"]


def cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
if sys.argv[1:] == ["cleanup"]:
    st = json.load(open(STATE))
    for rid in st["res"]:
        print("cancel", rid, s.post(f"{BASE}/api/reservas/{rid}/cancelar", json={"motivo": "TEST cleanup"}).status_code)
    DB.people.delete_one({"id": st["cli"]})
    DB.reservas.delete_many({"id": {"$in": st["res"]}})
    print("lots", [DB.lots.find_one({"id": l}, {"_id": 0, "status": 1})["status"] for l in LOTS])
else:
    cli = s.post(f"{BASE}/api/people", json={"nome": "TEST_iter31 Reserva Cli", "doc_numero": cpf(), "tipos": ["cliente"]}).json()["id"]
    res = []
    for i, lid in enumerate(LOTS):
        r = s.post(f"{BASE}/api/reservas", json={"lote_id": lid, "cliente_id": cli if i == 1 else None, "observacao": "TEST_iter31"})
        print(r.status_code, r.text[:200])
        if r.status_code == 200:
            res.append(r.json()["id"])
    # make the first one urgent (inside warning window of 10 min)
    if res:
        from datetime import datetime, timedelta, timezone
        DB.reservas.update_one({"id": res[0]}, {"$set": {"expires_at": (datetime.now(timezone.utc) + timedelta(minutes=5)).isoformat()}})
    json.dump({"cli": cli, "res": res}, open(STATE, "w"))
