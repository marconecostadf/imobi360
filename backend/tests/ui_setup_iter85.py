# UI setup/cleanup for iter85 (link Plantão vago, undo). usage: python ui_setup_iter85.py setup|cleanup
import json, os, sys
from datetime import datetime, timezone
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui85.json"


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
    L = adm.post(f"{BASE}/plantao-locais", json=LOC("TEST_L85 UIpub")).json()
    L2 = adm.post(f"{BASE}/plantao-locais", json=LOC("TEST_L85 UIman")).json()
    ids = {k: uid(k) for k in ("ana", "bruno", "carla", "gerente")}
    E = ger.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_E85 UIpub", "inicio": "2028-08-14", "fim": "2028-08-15", "local_ids": [L["id"]],
                                               "participantes": [ids["ana"], ids["bruno"]], "modo": "igualitario", "regras": []}).json()
    adm.post(f"{BASE}/escalas/{E['id']}/publicar", params={"confirmar": True})
    p = next(p for p in E["plantoes"] if p["corretor_id"])
    dono = login(DB.users.find_one({"id": p["corretor_id"]})["email"])
    sol = dono.post(f"{BASE}/escala/solicitacoes", json={"tipo": "outro", "plantao_id": p["id"], "motivo": "TEST_ sair"}).json()
    ger = login("teste.gerente@luhimoveis.com.br")
    ger.post(f"{BASE}/escala/solicitacoes/{sol['id']}/decidir", json={"decisao": "atendida", "alteracoes": [{"acao": "remover", "plantao_id": p["id"]}]})
    n = DB.notifications.find_one({"user_id": ids["gerente"], "title": "Plantão vago", "link": {"$regex": E["id"]}}, {"_id": 0})
    M = ger.post(f"{BASE}/escalas/manual", json={"nome": "TEST_E85 UIman", "inicio": "2028-09-04", "fim": "2028-09-07", "local_ids": [L2["id"]],
                                                 "participantes": [ids["ana"], ids["bruno"], ids["carla"]]}).json()
    m_id, t_id = L2["periodos"][0]["id"], L2["periodos"][1]["id"]
    for d, c in (("2028-09-04", "ana"), ("2028-09-06", "ana")):
        ger.post(f"{BASE}/escalas/{M['id']}/colocar", json={"corretor_id": ids[c], "celulas": [{"data": d, "local_id": L2["id"], "periodo_id": m_id}]})
    json.dump({"since": since, "locais": [L["id"], L2["id"]], "escala": E["id"], "manual": M["id"], "sol": sol.get("id"), "link": n and n["link"],
               "vaga": p, "L2": L2, **ids}, open(F, "w"))
    print(json.dumps({"escala": E["id"], "manual": M["id"], "link": n and n["link"], "vaga_cor": p["corretor_id"], "L2": L2["id"], "m": m_id, "t": t_id, **ids}, indent=1))
else:
    d = json.load(open(F))
    es = [x["id"] for x in DB.escalas.find({"local_ids": {"$in": d["locais"]}}, {"_id": 0, "id": 1})]
    pls = [p["id"] for p in DB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": d["locais"]}}]}, {"_id": 0, "id": 1})]
    DB.plantoes.delete_many({"id": {"$in": pls}})
    for c in ("escala_log", "escala_snap", "escalas_lixeira"):
        DB[c].delete_many({"escala_id": {"$in": es}})
    DB.escalas.delete_many({"id": {"$in": es}})
    DB.escala_conflitos.delete_many({"escalas.plantao_id": {"$in": pls}})
    DB.escala_solicitacoes.delete_many({"id": d["sol"]})
    DB.escala_trocas.delete_many({"plantao_id": {"$in": pls}})
    rx = {"$regex": "TEST_E85|TEST_L85|" + "|".join(es or ["zzz"])}
    nids = [n["id"] for n in DB.notifications.find({"created_at": {"$gte": d["since"]}, "$or": [{"message": rx}, {"link": rx}]}, {"_id": 0, "id": 1})]
    DB.notifications.delete_many({"id": {"$in": nids}})
    DB.push_fila.delete_many({"notif_id": {"$in": nids}})
    DB.activities.delete_many({"created_at": {"$gte": d["since"]}, "$or": [{"message": rx}, {"link": rx}]})
    DB.audit.delete_many({"created_at": {"$gte": d["since"]}, "entity_id": {"$in": es + d["locais"]}})
    DB.plantao_locais.delete_many({"id": {"$in": d["locais"]}})
    print("cleanup ok", len(es), len(pls), len(nids))
