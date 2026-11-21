"""UI setup/cleanup iter87 (exclusões). python ui_setup_iter87.py local|gerar|publicar|cleanup"""
import json, os, sys
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
BASE = "http://localhost:8001/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui87.json"
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
st = json.load(open(F)) if os.path.exists(F) else {"locs": [], "eids": [], "n0": None}
cmd = sys.argv[1]
if cmd == "local":
    st["t0"] = MDB.notifications.count_documents({})
    L = s.post(f"{BASE}/plantao-locais", json={"nome": "TEST_UIX Stand", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 70,
                                                 "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}).json()
    st["locs"].append(L["id"])
    L = next(x for x in s.get(f"{BASE}/plantao-locais").json() if x["id"] == L["id"])
    st["M"], st["T"] = L["periodos"][0]["id"], L["periodos"][1]["id"]
    print(json.dumps({"lid": L["id"], "M": st["M"], "T": st["T"]}))
elif cmd == "gerar":
    ids = [MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"] for k in ("ana", "bruno", "carla")]
    st["ids"] = ids
    e = s.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_UIX dez", "inicio": "2026-12-01", "fim": "2026-12-31", "local_ids": st["locs"], "participantes": ids}).json()
    st["eids"].append(e["id"])
    print(json.dumps({"eid": e["id"], "plantoes": len(e["plantoes"]), "exclusoes": len(e["exclusoes"]), "ids": ids}))
elif cmd == "publicar":
    r = s.post(f"{BASE}/escalas/{st['eids'][-1]}/publicar?confirmar=true", json={})
    print(r.status_code, r.text[:200])
elif cmd == "info":
    print(json.dumps(s.get(f"{BASE}/plantao-locais/{st['locs'][0]}/exclusoes").json(), ensure_ascii=False)[:1500])
    print(MDB.plantoes.count_documents({"escala_id": {"$in": st["eids"]}, "data": "2026-12-10"}), "pl 10/12")
elif cmd == "cleanup":
    locs = st["locs"]
    eids = st["eids"] + [x["id"] for x in MDB.escalas.find({"local_ids": {"$in": locs}}, {"id": 1})]
    print("plantoes", MDB.plantoes.delete_many({"escala_id": {"$in": eids}}).deleted_count)
    MDB.escala_log.delete_many({"escala_id": {"$in": eids}})
    print("escalas", MDB.escalas.delete_many({"id": {"$in": eids}}).deleted_count)
    print("excl", MDB.local_exclusoes.delete_many({"local_id": {"$in": locs}}).deleted_count)
    print("locais", MDB.plantao_locais.delete_many({"id": {"$in": locs}}).deleted_count)
    print("notif", MDB.notifications.delete_many({"user_id": {"$in": st.get("ids", [])}, "$or": [{"message": {"$regex": "TEST_UIX"}}, {"body": {"$regex": "TEST_UIX"}}, {"title": {"$regex": "scala|lant"}}]}).deleted_count)
    os.remove(F)
json.dump(st, open(F, "w"))
if cmd == "excl15":
    r = s.post(f"{BASE}/plantao-locais/{st['locs'][0]}/exclusoes", json={"modo": "data", "datas": ["2026-12-15"], "turno": "manha", "motivo": "Stale", "confirmar": True})
    print(r.status_code, r.text[:200])
    json.dump(st, open(F, "w"))
