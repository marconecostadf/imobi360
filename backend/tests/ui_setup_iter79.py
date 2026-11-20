# Iter79 UI setup/cleanup: TEST local + draft escala (Dec 2027) with TESTE brokers + one indisponibilidade (ana Seg/Qua). Usage: python ui_setup_iter79.py [cleanup]
import json
import os
import sys

import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui_ids_iter79.json"


def login(email, pw="Teste@123"):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open(F))
    esc = [e["id"] for e in MDB.escalas.find({"$or": [{"id": d["esc"]}, {"origem_id": d["esc"]}]})]
    MDB.plantoes.delete_many({"escala_id": {"$in": esc}})
    MDB.escala_log.delete_many({"escala_id": {"$in": esc}})
    MDB.escalas.delete_many({"id": {"$in": esc}})
    ids = [uid(k) for k in ("ana", "bruno", "carla")]
    print("restr", MDB.escala_restricoes.delete_many({"corretor_id": {"$in": ids}}).deleted_count)
    MDB.plantao_locais.delete_many({"id": d["loc"]})
    print("done", esc)
    sys.exit(0)

ger = login("teste.gerente@luhimoveis.com.br")
loc = ger.post(f"{BASE}/plantao-locais", json={"nome": "TEST_Local UI Indisp", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 50,
                                               "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]})
print(loc.status_code, loc.text[:200])
loc = loc.json()
ana = uid("ana")
r = ger.post(f"{BASE}/escala/restricoes", json={"corretor_id": ana, "tipo": "semana", "dias": [1, 3], "motivo": "Faculdade"})
print("restr", r.status_code)
e = ger.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_Escala UI Indisp", "inicio": "2027-12-01", "fim": "2027-12-14", "local_ids": [loc["id"]],
                                            "participantes": [ana, uid("bruno"), uid("carla")]})
print("esc", e.status_code, e.text[:200])
json.dump({"loc": loc["id"], "per": [p["id"] for p in loc["periodos"]], "esc": e.json()["id"], "ana": ana, "bruno": uid("bruno"), "carla": uid("carla")}, open(F, "w"))
print(open(F).read())
