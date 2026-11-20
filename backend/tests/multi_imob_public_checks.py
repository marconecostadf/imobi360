# Multi-imobiliária: public (no-tenant-context) flows writing data of a non-LUH agency
import os, re, requests
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient("mongodb://localhost:27017")["test_database"]
ALFA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB ALFA"})["id"]
tok = requests.post(f"{BASE}/auth/login", json={"email": "resp@alfa-teste.com", "password": "Senha1234", "forcar": True}).json()["token"]
h = {"Authorization": f"Bearer {tok}"}
r = requests.post(f"{BASE}/autocadastros", headers=h, json={"nome": "TEST AUTO ALFA", "telefone": "61999995555"})
print("gerar link:", r.status_code, r.text[:200])
j = r.json()
print("mensagem:", j.get("mensagem", "")[:200])
ptok = re.search(r"cadastro%2F([A-Za-z0-9_\-]{16,})", j["link"]).group(1)
print("public get:", requests.get(f"{BASE}/public/autocadastro/{ptok}").status_code)
up = requests.post(f"{BASE}/public/autocadastro/{ptok}/documentos", files=[("files", ("TEST_doc.png", b"\x89PNG\r\n\x1a\n" + b"0" * 100, "image/png"))])
print("upload:", up.status_code, up.text[:200])
if up.status_code == 200:
    fid = up.json()[0]["id"]
    f = mdb.files.find_one({"id": fid}, {"_id": 0, "imobiliaria_id": 1})
    print("file tenant:", f, "expected", ALFA)
    print("ALFA GET /files:", requests.get(f"{BASE}/files/{fid}", headers=h).status_code)
a = mdb.autocadastros.find_one({"token": ptok}, {"_id": 0, "id": 1, "imobiliaria_id": 1})
print("autocadastro doc:", a)
# public loteamento page of ALFA's loteamento
lot = requests.post(f"{BASE}/loteamentos", headers=h, json={"nome": "TEST_LOT_PUB"}).json()["id"]
pl = requests.get(f"{BASE}/public/loteamentos/{lot}")
print("public loteamento ALFA:", pl.status_code, str(pl.json())[:300])
print("public contato (no ctx):", requests.get(f"{BASE}/public/contato").json())
mdb.loteamentos.delete_one({"id": lot, "imobiliaria_id": ALFA})
