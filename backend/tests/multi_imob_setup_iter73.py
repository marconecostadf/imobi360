# Setup for multi-imobiliária tests (iter73): creates + approves TEST agencies ALFA (resp@alfa-teste.com) and BETA (resp@beta-teste.com)
import os, requests
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
mdb.login_attempts.delete_many({"identifier": {"$regex": "^cad_imob:"}})
luh = requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
H = {"Authorization": f"Bearer {luh}"}
for nome, em, wa in (("TESTE IMOB ALFA", "resp@alfa-teste.com", "61988880001"), ("TESTE IMOB BETA", "resp@beta-teste.com", "61988880002")):
    if not mdb.users.find_one({"email": em}):
        r = requests.post(f"{BASE}/public/imobiliarias/cadastro", json={"nome": nome, "cnpj": "", "email": "contato_" + em, "resp_nome": "TEST RESP " + nome[-4:],
                                                                         "resp_email": em, "resp_whatsapp": wa, "senha": "Senha1234"})
        print("cadastro", nome, r.status_code, r.text[:200])
    im = mdb.imobiliarias.find_one({"responsavel.email": em})
    r = requests.post(f"{BASE}/imobiliarias/{im['id']}/status", headers=H, json={"status": "ativa"})
    print("aprovar", nome, im["id"], r.status_code, r.text[:200])
