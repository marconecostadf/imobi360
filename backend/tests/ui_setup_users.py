# Helper: creates TEST_ gerente + corretor (password Teste@1234) for UI tests; prints JSON
import json, os, uuid, requests
from test_central_vendas import gen_cpf
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
t = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
h = {"Authorization": f"Bearer {t}"}
suf = uuid.uuid4().hex[:5]
out = {}
g = requests.post(f"{API}/users", json={"name": f"TEST_UI Gerente {suf}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_uiger_{suf}@x.com", "role": "GERENTE"}, headers=h).json()
c = requests.post(f"{API}/users", json={"name": f"TEST_UI Corretor {suf}", "cpf": gen_cpf(), "phone": "61988887776", "email": f"test_uicor_{suf}@x.com", "role": "CORRETOR", "superior_id": g["id"]}, headers=h).json()
out = {"ger": {"id": g["id"], "email": f"test_uiger_{suf}@x.com", "temp": g["temp_password"]},
       "cor": {"id": c["id"], "email": f"test_uicor_{suf}@x.com", "temp": c["temp_password"]}}
# gerente: change password via API now; corretor's temp kept to test force-change in UI
tk = requests.post(f"{API}/auth/login", json={"email": out["ger"]["email"], "password": g["temp_password"]}).json()["token"]
requests.post(f"{API}/auth/change-password", json={"current_password": g["temp_password"], "new_password": "Teste@1234"}, headers={"Authorization": f"Bearer {tk}"})
print(json.dumps(out))
