# Helper (iter3): runs ui_setup_propostas, then emits 2 propostas (one approved) + one approved imóvel; prints JSON with ids/tokens
import json, subprocess, sys, requests
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, login, H
out = json.loads(subprocess.check_output([sys.executable, "/app/backend/tests/ui_setup_propostas.py"]).decode().strip().splitlines()[-1])
hc = H(login(out["cor"]["email"], "Teste@1234").json()["token"])
hg = H(login(out["ger"]["email"], "Teste@1234").json()["token"])
for k, lote in (("p_aprov", "01"), ("p_emit", "02")):
    r = requests.post(f"{API}/propostas", json={"cliente_id": out["cli"], "loteamento_id": out["lid"], "lote_id": out["lots"][lote]}, headers=hc, timeout=200).json()
    d = requests.get(f"{API}/propostas/{r['id']}", headers=hc).json()
    out[k] = {"id": r["id"], "numero": r["numero"], "tokens": {a["papel"]: a["link"].rsplit("/", 1)[1] for a in d["assinaturas"]}}
requests.post(f"{API}/propostas/{out['p_aprov']['id']}/aprovar", headers=hg)
im = requests.post(f"{API}/imoveis", json={"titulo": f"TEST_UI Casa {out['suf']}", "tipo": "Casa", "endereco": {"cidade": "Brasília", "uf": "DF", "bairro": "Asa Sul"},
                                            "situacao": {"tipo": "agio", "valor_agio": 100000, "saldo_devedor": 250000, "valor_parcela": 2000},
                                            "proprietarios": [{"pessoa_id": out["owner"], "pct": 100}], "comissao": {"modo": "pct", "valor": 5}}, headers=hc).json()
requests.post(f"{API}/imoveis/{im['id']}/publicacao", json={"aprovar": True}, headers=hg)
out["im"] = im["id"]
print(json.dumps(out))
