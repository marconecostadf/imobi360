# Iter81 UI setup/cleanup: TEST local (2 periods) + rascunho (Jul 2027) + publicada (Aug 2027, TESTE brokers). Usage: python ui_setup_iter81.py [cleanup]
import json
import os
import sys
from datetime import datetime, timezone

import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui_ids_iter81.json"


def login(email, pw="Teste@123"):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(F))
    lid = d["local"]
    esc = list({e["id"] for e in MDB.escalas.find({"local_ids": lid})} | set(d["esc"]) | {x["escala_id"] for x in MDB.escalas_lixeira.find({"local_ids": lid})})
    MDB.plantoes.delete_many({"$or": [{"escala_id": {"$in": esc}}, {"local_id": lid}]})
    MDB.escala_log.delete_many({"escala_id": {"$in": esc}})
    MDB.escala_snapshots.delete_many({"escala_id": {"$in": esc}})
    MDB.escalas.delete_many({"id": {"$in": esc}})
    MDB.escalas_lixeira.delete_many({"local_ids": lid})
    MDB.audit.delete_many({"created_at": {"$gte": d["since"]}, "entity_id": {"$in": esc + [lid]}})
    MDB.plantao_locais.delete_many({"id": lid})
    tu = [x["id"] for x in MDB.users.find({"email": {"$regex": r"^teste\..*@luhimoveis\.com\.br$"}}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"user_id": {"$in": tu}, "created_at": {"$gte": d["since"]}})
    if d.get("cfg_old") is not None:
        MDB.settings.update_one({"id": "escala"}, {"$unset": {"lixeira_dias": ""}} if d["cfg_old"] == "unset" else {"$set": {"lixeira_dias": d["cfg_old"]}})
    print("cleaned")
    sys.exit()

since = datetime.now(timezone.utc).isoformat()
adm = login("admin@luhimoveis.com.br", "Admin@123")
ger = login("teste.gerente@luhimoveis.com.br")
lc = adm.post(f"{BASE}/plantao-locais", json={"nome": "TEST_L81 UI", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 70,
                                               "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}).json()
part = [uid(k) for k in ("ana", "bruno", "carla")]
r1 = ger.post(f"{BASE}/escalas/manual", json={"nome": "TEST_R81 UI Rascunho", "inicio": "2027-07-01", "fim": "2027-07-05", "local_ids": [lc["id"]], "participantes": part}).json()
r2 = ger.post(f"{BASE}/escalas/manual", json={"nome": "TEST_R81 UI Publicada", "inicio": "2027-08-01", "fim": "2027-08-05", "local_ids": [lc["id"]], "participantes": part}).json()
ger.post(f"{BASE}/escalas/{r2['id']}/colocar", json={"corretor_id": part[0], "celulas": [{"data": "2027-08-02", "local_id": lc["id"], "periodo_id": lc["periodos"][0]["id"]}]})
p = ger.post(f"{BASE}/escalas/{r2['id']}/publicar?confirmar=true")
old = (MDB.settings.find_one({"id": "escala"}) or {}).get("lixeira_dias", "unset")
json.dump({"local": lc["id"], "esc": [r1["id"], r2["id"]], "since": since, "cfg_old": old}, open(F, "w"))
print(json.dumps({"local": lc["id"], "rasc": r1["id"], "pub": r2["id"], "pub_status": p.status_code}))
