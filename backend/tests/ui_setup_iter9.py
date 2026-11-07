# UI setup for iteration 9: gerente + 2 corretores + SDR with known password (PW). Writes /tmp/ui9.json
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_iter9_sdr_roleta_solicitacao import mk, lg, ADMIN, H, PW  # noqa: E402

adm = H(lg(ADMIN["email"], ADMIN["password"]).json()["token"])
g = mk(adm, "GERENTE")
out = {"pw": PW, "ger": g, "A": mk(g["h"], "CORRETOR"), "B": mk(g["h"], "CORRETOR"), "sdr": mk(g["h"], "SDR")}
for k in ("ger", "A", "B", "sdr"):
    out[k].pop("h", None)
json.dump(out, open("/tmp/ui9.json", "w"), indent=1)
print(json.dumps(out, indent=1))
