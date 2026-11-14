# UI setup helper (iter37): lists TEST_E2 users/loteamentos/sales created by test_iter37_etapa2.py
import os, requests, json
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
h = {"Authorization": "Bearer " + requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]}
us = [u for u in requests.get(f"{API}/users", headers=h).json() if "TEST_E2" in u.get("name", "")]
print("users", [(u["name"], u["email"], u["role"], u["id"]) for u in us][-4:])
ls = [l for l in requests.get(f"{API}/loteamentos", headers=h).json() if "TEST_E2" in l["nome"] or "otân" in l["nome"] or "otan" in l["nome"]]
print("lots", [(l["nome"], l["id"]) for l in ls][-4:])
mv = requests.get(f"{API}/minhas-vendas", headers=h).json()
for g in mv:
    if "TEST_E2" in g["produto"]:
        print("venda", g["produto"], [(v["numero"], v["id"], v["status"], v["corretor"].get("email") if isinstance(v.get("corretor"), dict) else None) for v in g["vendas"]])
b = requests.get(f"{API}/boletos-a-gerar", headers=h).json()
print("boletos count", len(b), {s: sum(1 for x in b if x["status"] == s) for s in set(x["status"] for x in b)})
