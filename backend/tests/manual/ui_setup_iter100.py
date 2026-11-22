# Iteration 100 UI setup: create/delete a TEST copy of BOTANICO (empty grade). Usage: python ui_setup_iter100.py create|delete <id>
import os, sys, requests
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
tk = requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
h = {"Authorization": f"Bearer {tk}"}
if sys.argv[1] == "create":
    b = DB.plantao_locais.find_one({"id": "398792b0-083b-4d77-b382-a468b0df4b34"}, {"_id": 0})
    r = requests.post(f"{BASE}/plantao-locais", json={"nome": "TEST_UI_BOT_COPIA", "tipo": "empreendimento", "empreendimento_id": b["empreendimento_id"], "dias": b["dias"],
                                                     "periodos": b["periodos"], "ativo": True, "prioridade": 60, "qtd": {}}, headers=h)
    print(r.json()["id"])
else:
    print(requests.delete(f"{BASE}/plantao-locais/{sys.argv[2]}", headers=h).json())
    DB.plantao_locais.delete_many({"id": sys.argv[2]})
