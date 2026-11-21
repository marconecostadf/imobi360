# Setup/cleanup UI iter91 (marca do cliente): cria cliente TESTE_LOGO + orçamento + link whatsapp; "clean <oid> <pid>" apaga.
import os, sys, uuid, json
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import requests
from pymongo import MongoClient
B = "http://localhost:8001"
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
if len(sys.argv) > 1 and sys.argv[1] == "clean":
    oid, pid = sys.argv[2], sys.argv[3]
    print(D.orc_links.delete_many({"orcamento_id": oid}).deleted_count, D.orcamentos.delete_many({"id": oid}).deleted_count,
          D.people.delete_many({"id": pid}).deleted_count, D.audit.delete_many({"entity_id": oid}).deleted_count)
    sys.exit()
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
pid = str(uuid.uuid4())
D.people.insert_one({"id": pid, "nome": "TESTE_LOGO Cliente UI", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "whatsapp": "61999990000", "email": "cli@teste.local", "historico": []})
lt = D.loteamentos.find_one({"ativo": {"$ne": False}, "motor": {"$ne": "unique"}}, {"_id": 0, "id": 1})
body = {"loteamento_id": lt["id"], "cliente_id": pid, "valor_simulacao": 100000, "cenarios": [{"nome": "C1", "params": {"entrada_tipo": "pct", "entrada_valor": 10, "prazo": 60}}]}
oid = s.post(f"{B}/api/orcamentos", json=body).json()["id"]
url = s.post(f"{B}/api/orcamentos/{oid}/links", json={"canal": "whatsapp", "destino": "+5561999990000"}).json()["url"]
print(json.dumps({"oid": oid, "pid": pid, "url": url, "lid": lt["id"]}))
