# UI setup/cleanup for iter82 (indisponibilidade nas restrições individuais). usage: python ui_setup_iter82.py setup|cleanup
import json, os, sys
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui82.json"


def login(e, p="Teste@123"):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": e, "password": p, "forcar": True})
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


uid = lambda k: DB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]  # noqa

if sys.argv[1] == "setup":
    adm, ger = login("admin@luhimoveis.com.br", "Admin@123"), login("teste.gerente@luhimoveis.com.br")
    L = adm.post(f"{BASE}/plantao-locais", json={"nome": "TEST_L82 UI", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
                                                  "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}).json()
    ids = {k: uid(k) for k in ("ana", "bruno", "carla")}
    E = ger.post(f"{BASE}/escalas/manual", json={"nome": "TEST_E82 UI", "inicio": "2027-09-01", "fim": "2027-09-30", "local_ids": [L["id"]], "participantes": list(ids.values())}).json()
    r = ger.post(f"{BASE}/escalas/{E['id']}/colocar", json={"corretor_id": ids["bruno"], "celulas": [{"data": "2027-09-14", "local_id": L["id"], "periodo_id": L["periodos"][0]["id"]}]}).json()
    pre = adm.post(f"{BASE}/escala/restricoes", json={"corretor_id": ids["carla"], "tipo": "datas", "datas": ["2027-09-10"], "motivo": "TEST_ cadastro"}).json()
    json.dump({"local": L["id"], "escala": E["id"], **ids, "pre": pre["id"], "pl_bruno": r["resultados"][0].get("plantao_id")}, open(F, "w"))
    print(open(F).read())
else:
    d = json.load(open(F))
    es = [x["id"] for x in DB.escalas.find({"local_ids": d["local"]}, {"id": 1})]
    pls = [p["id"] for p in DB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": d["local"]}]}, {"id": 1})]
    tu = [x["id"] for x in DB.users.find({"email": {"$regex": r"^teste\..*@luhimoveis\.com\.br$"}}, {"id": 1})]
    print("plantoes", DB.plantoes.delete_many({"id": {"$in": pls}}).deleted_count)
    DB.escala_log.delete_many({"escala_id": {"$in": es}}); DB.escala_snap.delete_many({"escala_id": {"$in": es}})
    print("escalas", DB.escalas.delete_many({"id": {"$in": es}}).deleted_count)
    DB.escalas_lixeira.delete_many({"$or": [{"escala_id": {"$in": es}}, {"local_ids": d["local"]}]})
    rs = [r["id"] for r in DB.escala_restricoes.find({"corretor_id": {"$in": tu}}, {"id": 1})]
    print("restricoes", DB.escala_restricoes.delete_many({"id": {"$in": rs}}).deleted_count)
    DB.audit.delete_many({"entity_id": {"$in": es + rs + pls + [d["local"]]}})
    DB.plantao_locais.delete_many({"id": d["local"]})
