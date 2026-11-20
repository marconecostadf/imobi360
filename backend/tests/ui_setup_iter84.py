# UI setup/cleanup for iter84 (percentual, inversão, vagas). usage: python ui_setup_iter84.py setup|cleanup
import json, os, sys
from datetime import datetime, timezone
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui84.json"


def login(e, p="Teste@123"):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": e, "password": p, "forcar": True})
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


uid = lambda k: DB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]  # noqa
LOC = lambda n: {"nome": n, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60, "um_plantao_por_dia": True,  # noqa
                 "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}

if sys.argv[1] == "setup":
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ger = login("teste.gerente@luhimoveis.com.br")
    since = datetime.now(timezone.utc).isoformat()
    L = adm.post(f"{BASE}/plantao-locais", json=LOC("TEST_L84 UI")).json()
    L2 = adm.post(f"{BASE}/plantao-locais", json=LOC("TEST_L84 UI2")).json()
    ids = {k: uid(k) for k in ("ana", "bruno", "carla")}
    rs = [adm.post(f"{BASE}/escala/restricoes", json={"corretor_id": c, "tipo": "datas", "datas": ["2028-03-08"], "motivo": "TEST_ ui"}).json()["id"] for c in (ids["ana"], ids["bruno"])]
    E = ger.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_E84 UI", "inicio": "2028-03-06", "fim": "2028-03-10", "local_ids": [L["id"]], "participantes": [ids["ana"], ids["bruno"], ids["carla"]],
                                               "modo": "igualitario", "regras": [{"tipo": "periodo", "corretor_id": ids["ana"], "periodo": "manha", "percentual": 80}]}).json()
    M = ger.post(f"{BASE}/escalas/manual", json={"nome": "TEST_E84 UI man", "inicio": "2028-04-03", "fim": "2028-04-04", "local_ids": [L2["id"]], "participantes": [ids["ana"], ids["bruno"]]}).json()
    for d in ("2028-04-03", "2028-04-04"):
        for c, i in ((ids["ana"], 0), (ids["bruno"], 1)):
            ger.post(f"{BASE}/escalas/{M['id']}/colocar", json={"corretor_id": c, "celulas": [{"data": d, "local_id": L2["id"], "periodo_id": L2["periodos"][i]["id"]}]})
    json.dump({"since": since, "locais": [L["id"], L2["id"]], "escala": E["id"], "manual": M["id"], "rest": rs, **ids,
               "avisos": [a["tipo"] for a in E["avisos"]]}, open(F, "w"))
    print(json.dumps({"escala": E["id"], "manual": M["id"], "avisos": [a["mensagem"] for a in E["avisos"]]}, ensure_ascii=False, indent=1))
else:
    d = json.load(open(F))
    es = [x["id"] for x in DB.escalas.find({"local_ids": {"$in": d["locais"]}}, {"_id": 0, "id": 1})]
    pls = [p["id"] for p in DB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": d["locais"]}}]}, {"_id": 0, "id": 1})]
    DB.plantoes.delete_many({"id": {"$in": pls}})
    for c in ("escala_log", "escala_snap", "escalas_lixeira"):
        DB[c].delete_many({"escala_id": {"$in": es}})
    DB.escalas.delete_many({"id": {"$in": es}})
    DB.escala_restricoes.delete_many({"$or": [{"id": {"$in": d["rest"]}}, {"corretor_id": {"$in": [d["ana"], d["bruno"], d["carla"]]}, "created_at": {"$gte": d["since"]}}]})
    DB.escala_conflitos.delete_many({"escalas.plantao_id": {"$in": pls}})
    rx = {"$regex": "TEST_E84|TEST_L84"}
    DB.notifications.delete_many({"created_at": {"$gte": d["since"]}, "message": rx})
    DB.activities.delete_many({"created_at": {"$gte": d["since"]}, "message": rx})
    DB.audit.delete_many({"created_at": {"$gte": d["since"]}, "entity_id": {"$in": es + d["locais"] + d["rest"]}})
    DB.plantao_locais.delete_many({"id": {"$in": d["locais"]}})
    print("cleanup ok", len(es), len(pls))
