# UI setup for iteration 10: gerente + corretor A + SDR, a cliente and an orçamento for A. Writes /tmp/ui10.json
import json
import os
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_iter9_sdr_roleta_solicitacao import mk, lg, ADMIN, H, PW, API, DB, UNIQUE, gen_cpf  # noqa: E402

adm = H(lg(ADMIN["email"], ADMIN["password"]).json()["token"])
g = mk(adm, "GERENTE")
A = mk(g["h"], "CORRETOR")
sdr = mk(g["h"], "SDR")
c = requests.post(f"{API}/people", json={"nome": "TESTE Cliente UI10", "doc_numero": gen_cpf(), "whatsapp": "61987650000"}, headers=A["h"]).json()
lot = DB.lots.find_one({"loteamento_id": UNIQUE, "status": "disponivel"})
o = requests.post(f"{API}/orcamentos", json={"cliente_id": c["id"], "loteamento_id": UNIQUE, "lote_id": lot["id"],
                                            "cenarios": [{"nome": "C1", "params": {"data_base": "2026-11-06", "dia_vencimento": 25}}]}, headers=A["h"]).json()
out = {"pw": PW, "ger": g, "A": A, "sdr": sdr, "cliente_id": c["id"], "oid": o["id"]}
for k in ("ger", "A", "sdr"):
    out[k].pop("h", None)
json.dump(out, open("/tmp/ui10.json", "w"), indent=1)
print(json.dumps(out, indent=1))
