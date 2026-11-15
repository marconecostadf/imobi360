# Regressão: aprovar uma proposta antiga (valores como texto, campos ausentes) não pode dar 500
import os
import subprocess
import sys

import requests

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
D = os.path.dirname(__file__)


def test_aprovar_proposta_antiga():
    subprocess.run([sys.executable, os.path.join(D, "seed_proposta_antiga.py"), "texto"], check=True)
    try:
        s = requests.Session()
        s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
        assert s.get(f"{BASE}/propostas/test-prop-old").status_code == 200
        r = s.post(f"{BASE}/propostas/test-prop-old/decisao", json={"acao": "aprovar"}, timeout=120)
        assert r.status_code == 200, r.text
        p = s.get(f"{BASE}/propostas/test-prop-old").json()
        assert p["status"] == "emitida" and p["venda"]
    finally:
        subprocess.run([sys.executable, os.path.join(D, "clean_proposta_antiga.py")], check=True)
        subprocess.run([sys.executable, os.path.join(D, "restore_regras_botanico.py")], check=True)
