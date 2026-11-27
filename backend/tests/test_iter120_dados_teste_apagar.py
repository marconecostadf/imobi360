"""ETAPA 2 - Dados de TESTE: per-type and full delete (only teste=True), history entry. Run LAST (deletes all teste=True of tenant luh)."""
import os
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")


def _adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def test_apagar_per_type_then_all():
    s = _adm()
    h0 = len(s.get(f"{BASE_URL}/api/dados-teste").json()["historico"])
    pv = s.post(f"{BASE_URL}/api/dados-teste/apagar", json={"colecoes": ["leads"], "confirmar": False}).json()
    assert [g["colecao"] for g in pv["previa"]] == ["leads"]
    r = s.post(f"{BASE_URL}/api/dados-teste/apagar", json={"colecoes": ["leads"], "confirmar": True})
    assert r.status_code == 200 and r.json()["apagados"].get("leads", 0) >= 1
    d = s.get(f"{BASE_URL}/api/dados-teste").json()
    assert "leads" not in [g["colecao"] for g in d["colecoes"]]
    assert len(d["historico"]) == h0 + 1 and d["historico"][0]["acao"] == "apagar"
    r = s.post(f"{BASE_URL}/api/dados-teste/apagar", json={"confirmar": True})
    assert r.status_code == 200
    print("APAGADOS", r.json())
    d = s.get(f"{BASE_URL}/api/dados-teste").json()
    assert d["total"] == 0
