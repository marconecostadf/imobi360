# Iteration 4 UI setup: gerente + corretor (birth 1990-05-15) + casas_vale TEST loteamento with lot area 240
import json, os, sys, uuid, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx
SUF = uuid.uuid4().hex[:5]
a = H(login(**ADMIN).json()["token"])
out = {}
def mk(key, role, sup=None, birth=""):
    u = {"name": f"TEST_UI4 {key} {SUF}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_ui4{key}_{SUF}@x.com", "role": role, "birth_date": birth, "superior_id": sup}
    r = requests.post(f"{API}/users", json=u, headers=a).json()
    tp = r["temp_password"]; tok = login(u["email"], tp).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@1234"}, headers=H(tok))
    out[key] = {"id": r["id"], "email": u["email"]}
mk("ger", "GERENTE"); mk("cor", "CORRETOR", out["ger"]["id"], "1990-05-15"); mk("cor2", "CORRETOR", out["ger"]["id"])
lid = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_UI4 Casas {SUF}", "motor": "casas_vale", "organizacao": "Quadra"}, headers=a).json()["id"]
t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"}, files={"file": ("t.xlsx", xlsx([["01", "01", 240, 925010, 0, 925010]]), "application/octet-stream")}, headers=a).json()
requests.post(f"{API}/tabelas/{t['id']}/publicar", headers=a)
out["lid"] = lid
print(json.dumps(out))
