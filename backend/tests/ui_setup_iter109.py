# Setup/cleanup for iter109 UI test (proposta datas): creates TEST_UI109 client; `cleanup <id>` removes it
import os, random, sys, requests
from pymongo import MongoClient
B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
if sys.argv[1] == "setup":
    r = s.post(f"{B}/people", json={"nome": "TEST_UI109 Cliente", "email": "test_ui109@example.com", "doc_numero": cpf(), "tipos": ["cliente"]})
    print("client", r.status_code, r.json().get("id"))
    for l in DB.loteamentos.find({}, {"_id": 0, "id": 1, "nome": 1, "regras.dias_vencimento": 1}):
        lots = [x for x in s.get(f"{B}/lots", params={"loteamento_id": l["id"]}).json() if x["status"] == "disponivel"]
        print(l["id"], l.get("nome"), (l.get("regras") or {}).get("dias_vencimento"), lots[0]["id"] if lots else None, len(lots))
else:
    pid = sys.argv[2]
    print(DB.people.delete_one({"id": pid}).deleted_count, DB.audit.delete_many({"entity_id": pid}).deleted_count,
          DB.propostas.count_documents({"cliente_id": pid}), DB.rascunhos.count_documents({"cliente_id": pid}) if "rascunhos" in DB.list_collection_names() else "-")
