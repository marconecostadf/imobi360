# Iteration 61 UI setup/cleanup: python ui_setup_iter61.py setup|cleanup  (ids saved in /tmp/iter61.json)
import json, os, random, re, sys
from datetime import datetime, timezone, timedelta
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", open('/app/frontend/.env').read()).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/iter61.json"


def setup():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
    s.headers["Authorization"] = f"Bearer {r['token']}"
    u = r["user"]
    out = {"leads": [], "orc": {}}
    for k in ("sem", "env", "aberto", "venc"):
        lid = f"TESTE-{random.randint(10**8, 10**9)}"
        tel = f"6199{random.randint(1000000, 9999999)}"
        M.leads.insert_one({"id": lid, "nome": f"TESTE UI61 {k.upper()}", "telefone": tel, "email": "", "corretor_id": u["id"], "corretor_nome": u["name"],
                            "status": "atribuido", "cliente_id": None, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                            "produto": {"id": UNI, "nome": "Unique"}})
        out["leads"].append(lid)
        o = s.post(f"{BASE}/orcamentos", json={"lead_id": lid, "loteamento_id": UNI, "valor_simulacao": 199990,
                                                "cenarios": [{"nome": "TESTE SIM", "params": {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}}]}).json()
        ln = s.post(f"{BASE}/orcamentos/{o['id']}/links", json={"canal": "whatsapp", "para": "cliente", "destino": tel}).json()
        if k in ("sem", "venc"):
            M.orc_links.update_one({"token": ln["token"]}, {"$set": {"created_at": (datetime.now(timezone.utc) - timedelta(hours=26)).isoformat()}})
        if k == "aberto":
            M.orc_links.update_one({"token": ln["token"]}, {"$set": {"qtd": 1, "primeira": datetime.now(timezone.utc).isoformat(), "ultima": datetime.now(timezone.utc).isoformat()}})
        if k == "venc":
            M.orcamentos.update_one({"id": o["id"]}, {"$set": {"validade": "2020-01-01T00:00:00+00:00"}})
        out["orc"][k] = {"id": o["id"], "tel": tel}
    json.dump(out, open(F, "w"))
    print(json.dumps(out))


def cleanup():
    d = json.load(open(F))
    oids = [v["id"] for v in d["orc"].values()]
    M.orc_links.delete_many({"orcamento_id": {"$in": oids}})
    nids = [n["id"] for n in M.notifications.find({"link": {"$in": [f"/orcamentos/{i}?reenviar=1" for i in oids]}}, {"id": 1})]
    M.notifications.delete_many({"id": {"$in": nids}})
    M.push_fila.delete_many({"notif_id": {"$in": nids}})
    M.activities.delete_many({"link": {"$in": [f"/orcamentos/{i}?reenviar=1" for i in oids]}})
    print("orc", M.orcamentos.delete_many({"id": {"$in": oids}}).deleted_count, "leads", M.leads.delete_many({"id": {"$in": d["leads"]}}).deleted_count, "notifs", len(nids))


{"setup": setup, "cleanup": cleanup}[sys.argv[1]]()
