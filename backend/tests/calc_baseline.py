"""Valores conhecidos Botânico/Unique via /api/calc (somente leitura). Uso: python3 calc_baseline.py saida.json"""
import json, os, sys, hashlib, requests
API = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0] + "/api"
TK = open("/tmp/tk").read().strip()
H = {"Authorization": f"Bearer {TK}"}
CASOS = {
    "botanico": ("99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"),
    "unique": ("8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"),
}
BASE = {"desconto_tipo": "valor", "parc_loteadora_qtd": 1, "parc_inter_qtd": 1, "parc_ideal_qtd": 1, "parc_luh_qtd": 1, "prazo": 180, "entrada_parcelas": 0}
PARAMS = [{"entrada_tipo": "pct", "entrada_valor": ""}, {"entrada_tipo": "pct", "entrada_valor": "8"}, {"entrada_tipo": "pct", "entrada_valor": "10"},
          {"entrada_tipo": "valor", "entrada_valor": "30000"}, {"entrada_tipo": "pct", "entrada_valor": "8", "desconto_valor": "2000"},
          {"entrada_tipo": "pct", "entrada_valor": "8", "parc_loteadora_qtd": 3}, {"entrada_tipo": "pct", "entrada_valor": "3"}]
out = {}
for k, (lid, lote) in CASOS.items():
    for i, p in enumerate(PARAMS):
        for modo, body in (("lote", {"lote_id": lote, "valor_simulacao": None}), ("valor", {"lote_id": None, "valor_simulacao": 150000})):
            r = requests.post(f"{API}/calc", json={"loteamento_id": lid, **body, "params": {**BASE, **p}}, headers=H, timeout=30).json()
            r.pop("calculado_em", None)
            out[f"{k}|{modo}|{i}"] = {"valor_final": r.get("valor_final"), "entrada": (r.get("entrada") or {}).get("total"), "saldo": r.get("saldo"),
                                      "hash": hashlib.md5(json.dumps(r, sort_keys=True, default=str).encode()).hexdigest()}
json.dump(out, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
print(len(out), "casos;", {k: (v["valor_final"], v["entrada"], v["saldo"]) for k, v in list(out.items())[:4]})
