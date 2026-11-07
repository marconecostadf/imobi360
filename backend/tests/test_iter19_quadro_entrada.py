# Iteration 19: Quadro de entrada (3 linhas) — /api/calc, orçamento PDF, Vale do Sol aviso/rule
import os
import sys
import io
import pytest
import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from calc import calcular  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_LOT = "536548f2-6907-45b1-9c8f-ed38fae9011f"   # QD10 L45
VISTA = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"
VISTA_LOT = "3ed8563c-8a08-4ed4-9282-b93441db9142"  # QD92 L01
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_LOT = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # 199.990,00
VS1 = "2d4975fc-84ef-4a11-b881-d081faa54c46"
VS1_LOT = "002c7c2a-f6c4-4d33-ab54-a22acc7c83fb"


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def adm():
    return _login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def cor():
    return _login("teste.ana@luhimoveis.com.br", "Teste@123")


def calc(s, lid, lot, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": lid, "lote_id": lot, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def check_sum(q):
    if q["loteadora"]["valor"] is not None:
        assert round(q["loteadora"]["valor"] + q["imobiliaria"]["valor"], 2) == q["total"]["valor"]


# ---- Botânico ----
def test_botanico_8pct(adm):
    q = calc(adm, BOT, BOT_LOT, {"entrada_tipo": "pct", "entrada_valor": 8})["entrada"]["quadro"]
    assert q["total"]["valor"] == 9197.08
    assert q["loteadora"]["valor"] == 4023.72
    assert "GRUPOCAP" in q["loteadora"]["rotulo"]
    assert q["imobiliaria"]["valor"] == 5173.36
    assert q["aviso"] is None
    assert q["imobiliaria"]["divisao_interna"]  # admin sees divisão
    check_sum(q)


def test_botanico_forma_parcelada(adm):
    q = calc(adm, BOT, BOT_LOT, {"entrada_valor": 8, "parc_loteadora_qtd": 3, "parc_inter_qtd": 2})["entrada"]["quadro"]
    assert q["loteadora"]["forma"] and q["imobiliaria"]["forma"]
    print(q["loteadora"]["forma"], q["imobiliaria"]["forma"], q["total"]["forma"])
    check_sum(q)


def test_corretor_no_divisao_interna(cor):
    r = cor.post(f"{BASE_URL}/api/calc", json={"loteamento_id": BOT, "lote_id": BOT_LOT, "params": {"entrada_valor": 8}})
    assert r.status_code == 200, r.text
    q = r.json()["entrada"]["quadro"]
    me = cor.get(f"{BASE_URL}/api/auth/me").json()
    perms = me.get("permissions") or me.get("user", {}).get("permissions") or []
    print("corretor has comissao.ver:", "comissao.ver" in perms, "divisao_interna:", q["imobiliaria"].get("divisao_interna"))
    if "comissao.ver" not in perms:
        assert not q["imobiliaria"].get("divisao_interna"), "divisao_interna leaked to user without comissao.ver"


# ---- Reserva do Vale / Vista do Vale ----
def test_vista_real_lot_10pct(adm):
    q = calc(adm, VISTA, VISTA_LOT, {"entrada_valor": 10})["entrada"]["quadro"]
    assert q["total"]["valor"] == 29437.09
    assert q["loteadora"]["valor"] == 0.0
    assert q["imobiliaria"]["valor"] == 29437.09
    partes = {p["nome"]: p["valor"] for p in q["imobiliaria"]["partes"]}
    assert partes == {"IDEAL": 14718.54, "LUH IMÓVEIS": 14718.55}
    check_sum(q)


def test_vista_unit_exact_294370_89(adm):
    l = adm.get(f"{BASE_URL}/api/loteamentos/{VISTA}").json()
    res = calcular("reserva_vale", {"valor_final": 327078.77}, l["regras"], {"entrada_valor": 10})
    assert res["valor_final"] == 294370.89
    q = res["entrada"]["quadro"]
    assert q["total"]["valor"] == 29437.09
    assert q["loteadora"]["valor"] == 0.0
    assert {p["nome"]: p["valor"] for p in q["imobiliaria"]["partes"]} == {"IDEAL": 14718.54, "LUH IMÓVEIS": 14718.55}


def test_vista_15pct_proprietaria(adm):
    res = calc(adm, VISTA, VISTA_LOT, {"entrada_valor": 15})
    q = res["entrada"]["quadro"]
    inter = round(res["valor_final"] * 0.10, 2)
    assert q["imobiliaria"]["valor"] == inter
    assert q["loteadora"]["valor"] == round(q["total"]["valor"] - inter, 2) > 0
    assert any(p["nome"] for p in q["loteadora"]["partes"])
    print(q["loteadora"]["rotulo"], q["loteadora"]["partes"])
    assert "Proprietária" in [p["nome"] for p in res["entrada"]["partes"]] or q["loteadora"]["partes"]
    check_sum(q)


# ---- Unique ----
def test_unique_parcelada(adm):
    res = calc(adm, UNI, UNI_LOT, {"urba_avista": True, "entrada_parcelas": 3})  # iter21: desconto Urba agora automático via À VISTA
    q = res["entrada"]["quadro"]
    print(res.get("erros"), q)
    assert q["total"]["valor"] == 16699.18
    assert q["loteadora"]["valor"] == 6999.66
    assert "URBA" in q["loteadora"]["rotulo"].upper()
    assert q["imobiliaria"]["valor"] == 9699.52
    f = " | ".join(q["loteadora"]["forma"])
    assert "R$ 5.999,70 à vista no ato" in f and "3 × R$ 333,32" in f
    names = [p["nome"] for p in q["loteadora"]["partes"] + q["imobiliaria"]["partes"]]
    assert not any("Fácil" in n for n in names)
    check_sum(q)


# ---- Vale do Sol ----
def test_vale_sol_aviso_then_rule(adm):
    l = adm.get(f"{BASE_URL}/api/loteamentos/{VS1}").json()
    q = calc(adm, VS1, VS1_LOT, {})["entrada"]["quadro"]
    assert q["aviso"] and "não configurada" in q["aviso"]
    assert q["loteadora"]["valor"] is None and q["imobiliaria"]["valor"] is None
    assert q["total"]["valor"] == round(215160.0 * 0.05, 2)
    try:
        r = adm.put(f"{BASE_URL}/api/loteamentos/{VS1}/regras", json={"entrada_imobiliaria_pct": 2})
        assert r.status_code == 200, r.text
        res = calc(adm, VS1, VS1_LOT, {})
        q = res["entrada"]["quadro"]
        assert q["aviso"] is None
        assert q["imobiliaria"]["valor"] == round(res["valor_final"] * 0.02, 2)
        assert q["loteadora"]["valor"] == round(q["total"]["valor"] - q["imobiliaria"]["valor"], 2)
    finally:
        r = adm.put(f"{BASE_URL}/api/loteamentos/{VS1}/regras", json={"entrada_imobiliaria_pct": ""})
        print("reset to empty via API:", r.status_code, r.text)
        back = adm.get(f"{BASE_URL}/api/loteamentos/{VS1}").json()["regras"].get("entrada_imobiliaria_pct")
        assert back in ("", None), f"cannot reset entrada_imobiliaria_pct to empty via API: {back} ({r.text})"
