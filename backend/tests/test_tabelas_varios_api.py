# Importação de várias tabelas de uma vez (Vale do Sol: uma tabela por etapa, com e sem parcela anual)
import os
import pytest
import requests

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or "").rstrip("/")
E1 = "2d4975fc-84ef-4a11-b881-d081faa54c46"
E2 = "bc4b4b80-385f-442d-a407-da8668656f0f"
PAI = "8b1ca920-c88d-4754-8f81-d201c2734f2b"
FX = os.path.join(os.path.dirname(__file__), "fixtures", "vale_sol")


@pytest.fixture(scope="module")
def s():
    if not BASE_URL:
        pytest.skip("REACT_APP_BACKEND_URL não definido")
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    ss.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return ss


def _files(*nomes):
    return [("files", (n, open(os.path.join(FX, n), "rb").read(), "application/pdf")) for n in nomes]


def _anual(t):
    return sum(1 for i in t["items"] if any(k.startswith("anual_") for k in i["planos_impressos"]))


def test_quatro_tabelas_no_produto_pai(s):
    r = s.post(f"{BASE_URL}/api/tabelas/importar-varios", data={"loteamento_id": PAI}, files=_files("e1.pdf", "e2b.pdf", "e1a.pdf", "e2a.pdf"))
    assert r.status_code == 200, r.text
    d = r.json()
    try:
        assert d["grupo"]
        por = {t["loteamento_id"]: t for t in d["tabelas"]}
        assert set(por) == {E1, E2}
        assert all(t["grupo"] == d["grupo"] and t["status"] == "rascunho" for t in d["tabelas"])
        assert len(por[E1]["items"]) == 8 and _anual(por[E1]) == 8
        assert len(por[E2]["items"]) == 97 and _anual(por[E2]) == 45
        assert {a["nome"] for a in por[E2]["arquivos"]} == {"e2a.pdf", "e2b.pdf"}
        grupo = s.get(f"{BASE_URL}/api/tabelas", params={"grupo": d["grupo"]}).json()
        assert {t["id"] for t in grupo} == {t["id"] for t in d["tabelas"]}
        hist = s.get(f"{BASE_URL}/api/tabelas", params={"loteamento_id": PAI}).json()
        assert {t["id"] for t in d["tabelas"]} <= {t["id"] for t in hist}
    finally:
        for t in d["tabelas"]:
            assert s.delete(f"{BASE_URL}/api/tabelas/{t['id']}").status_code == 200


def test_etapa_errada_na_subdivisao(s):
    r = s.post(f"{BASE_URL}/api/tabelas/importar-varios", data={"loteamento_id": E1}, files=_files("e2a.pdf"))
    assert r.status_code == 400
    assert "Etapa 2" in r.json()["detail"]


def test_mesmo_lote_em_dois_arquivos(s):
    f = _files("e2a.pdf") + [("files", ("copia.pdf", open(os.path.join(FX, "e2a.pdf"), "rb").read(), "application/pdf"))]
    r = s.post(f"{BASE_URL}/api/tabelas/importar-varios", data={"loteamento_id": PAI}, files=f)
    assert r.status_code == 400
    assert "dois arquivos" in r.json()["detail"]
