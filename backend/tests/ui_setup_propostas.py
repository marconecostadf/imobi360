# Helper: UI test data for propostas/imoveis (TEST_ gerente/corretor/corretor2 w/ pwd Teste@1234, TEST botanico loteamento, clients, orçamento)
import json, sys, uuid, requests
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx
from test_propostas_imoveis_push import cliente_completo
h = H(login(**ADMIN).json()["token"])
suf = uuid.uuid4().hex[:4]
out = {"suf": suf}
def mk(key, role, sup=None):
    u = {"name": f"TEST_UI {key} {suf}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_ui{key}_{suf}@x.com", "role": role}
    if sup: u["superior_id"] = sup
    r = requests.post(f"{API}/users", json=u, headers=h).json()
    tk = login(u["email"], r["temp_password"]).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "Teste@1234"}, headers=H(tk))
    out[key] = {"id": r["id"], "email": u["email"], "name": u["name"]}
    return H(login(u["email"], "Teste@1234").json()["token"])
mk("ger", "GERENTE"); hc = mk("cor", "CORRETOR", out["ger"]["id"]); mk("cor2", "CORRETOR", out["ger"]["id"]); mk("sdr", "SDR", out["ger"]["id"])
lid = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_UI Botanico {suf}", "motor": "botanico", "organizacao": "Quadra"}, headers=h).json()["id"]
t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"}, files={"file": ("t.xlsx", xlsx([["01", f"{i:02d}", 300, 200000 + i * 1000, 0, 200000 + i * 1000] for i in range(1, 6)]), "application/octet-stream")}, headers=h).json()
requests.post(f"{API}/tabelas/{t['id']}/publicar", headers=h)
out["lid"] = lid
out["lots"] = {l["lote"]: l["id"] for l in requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=h).json()}
out["cli"] = requests.post(f"{API}/people", json=cliente_completo(f"TEST_UI Cliente Completo {suf}", f"ui{suf}"), headers=hc).json()["id"]
out["cli_inc"] = requests.post(f"{API}/people", json={"nome": f"TEST_UI Cliente Incompleto {suf}", "doc_numero": gen_cpf()}, headers=hc).json()["id"]
o = requests.post(f"{API}/orcamentos", json={"cliente_id": out["cli"], "loteamento_id": lid, "lote_id": out["lots"]["03"], "cenarios": [{"nome": "Cen A", "params": {}}]}, headers=hc).json()
out["orc"] = o["id"]; out["orc_status"] = o["status"]
out["owner"] = requests.post(f"{API}/people", json={"nome": f"TEST_UI Proprietario {suf}", "doc_numero": gen_cpf()}, headers=hc).json()["id"]
print(json.dumps(out))
