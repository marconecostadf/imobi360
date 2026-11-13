# Helper: UI data for iter32 list filters (TEST_ client, 2 orçamentos, 1 proposta on real Botânico). Prints JSON with ids + T0
import json, os, sys, requests
from datetime import datetime, timezone
from pymongo import MongoClient
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import gen_cpf
from test_propostas_imoveis_push import cliente_completo
B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
out = {"t0": datetime.now(timezone.utc).isoformat()}
h = {"Authorization": "Bearer " + requests.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]}
lid = DB.loteamentos.find_one({"nome": "Residencial Horizontal Botânico"})["id"]
lots = [x["id"] for x in DB.lots.find({"loteamento_id": lid, "status": "disponivel"}).skip(10).limit(2)]
out["lots"] = lots
c = requests.post(f"{B}/people", json=cliente_completo("TEST_iter32 Cliente", "iter32"), headers=h)
out["cli"] = c.json().get("id"); print("cli", c.status_code, file=sys.stderr)
out["orcs"] = []
for l in lots:
    o = requests.post(f"{B}/orcamentos", json={"cliente_id": out["cli"], "loteamento_id": lid, "lote_id": l, "cenarios": [{"nome": "Cen A", "params": {}}]}, headers=h)
    print("orc", o.status_code, o.text[:200], file=sys.stderr)
    out["orcs"].append(o.json().get("id"))
p = requests.post(f"{B}/propostas", json={"cliente_id": out["cli"], "loteamento_id": lid, "lote_id": lots[0], "observacoes": "TEST_iter32"}, headers=h)
print("prop", p.status_code, p.text[:300], file=sys.stderr)
out["prop"] = p.json().get("id") if p.status_code == 200 else None
print(json.dumps(out))
