# Iteration 59 UI setup/cleanup: python ui_setup_iter60.py setup|cleanup  (ids saved in /tmp/iter60.json)
import json, os, random, re, sys
from datetime import datetime, timezone
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", open('/app/frontend/.env').read()).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
F = "/tmp/iter60.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(a * b for a, b in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def setup():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
    s.headers["Authorization"] = f"Bearer {r['token']}"
    u = r["user"]
    out = {"leads": {}, "orc": [], "people": []}
    for k in ("vazio", "comorc", "conv"):
        lid = f"TESTE-{random.randint(10**8, 10**9)}"
        tel = f"6199{random.randint(1000000, 9999999)}"
        M.leads.insert_one({"id": lid, "nome": f"TESTE UI {k.upper()}", "telefone": tel, "email": "", "corretor_id": u["id"], "corretor_nome": u["name"],
                            "status": "atribuido", "cliente_id": None, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                            "produto": {"id": UNI, "nome": "Unique"}})
        out["leads"][k] = {"id": lid, "tel": tel}
    for k in ("comorc", "conv"):
        o = s.post(f"{BASE}/orcamentos", json={"lead_id": out["leads"][k]["id"], "loteamento_id": UNI, "valor_simulacao": 199990,
                                                 "cenarios": [{"nome": "TESTE SIM", "params": {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}}]}).json()
        out["orc"].append(o["id"])
        out["leads"][k]["orc"] = o["id"]
    o2 = s.post(f"{BASE}/orcamentos", json={"lead_id": out["leads"]["comorc"]["id"], "loteamento_id": UNI, "valor_simulacao": 150000,
                                            "cenarios": [{"nome": "TESTE VENC", "params": {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}}]}).json()
    out["orc"].append(o2["id"])
    M.orcamentos.update_one({"id": o2["id"]}, {"$set": {"validade": "2020-01-01T00:00:00+00:00"}})
    out["leads"]["comorc"]["vencido"] = o2["id"]
    p = s.post(f"{BASE}/people", json={"nome": "TESTE UI CONV", "doc_numero": cpf(), "tipos": ["cliente"], "whatsapp": out["leads"]["conv"]["tel"], "lead_id": out["leads"]["conv"]["id"]}).json()
    out["people"].append(p["id"])
    out["leads"]["conv"]["cliente_id"] = p["id"]
    out["admin_id"] = u["id"]
    json.dump(out, open(F, "w"))
    print(json.dumps(out))


def cleanup():
    d = json.load(open(F))
    lids = [v["id"] for v in d["leads"].values()]
    orcs = d["orc"] + [o["id"] for o in M.orcamentos.find({"$or": [{"lead_id": {"$in": lids}}, {"cliente_id": {"$in": d["people"]}}]}, {"id": 1})]
    M.orc_links.delete_many({"orcamento_id": {"$in": orcs}})
    print("orc", M.orcamentos.delete_many({"id": {"$in": orcs}}).deleted_count,
          "leads", M.leads.delete_many({"id": {"$in": lids}}).deleted_count,
          "people", M.people.delete_many({"id": {"$in": d["people"]}}).deleted_count)


{"setup": setup, "cleanup": cleanup}[sys.argv[1]]()
