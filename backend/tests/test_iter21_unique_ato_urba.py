# Iteration 21: Unique – Ato Urba, Desconto Urba automático por faixa, À VISTA, diferença parcelada, quadro itens
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_LOT = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # Conjunto 01 Lote 14, 199.990,00


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def calc(s, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": UNI_LOT, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def test_lote_value(adm):
    d = calc(adm, {})
    assert d["valor_base"] == 199990.0
    assert not d["erros"], d["erros"]


def test_ato2_parcelas3_avista(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "urba_avista": True})
    assert not d["erros"], d["erros"]
    assert d["desconto_total"] == 0
    assert d["urba_avista"] is False
    e = d["entrada"]
    assert e["urba"] == 3999.80
    assert e["diferenca_urba"] == 1999.90
    dif = next(p for p in e["partes"] if p["nome"].startswith("Parcelas da diferença"))
    assert [x["valor"] for x in dif["parcelas"]] == [666.63, 666.63, 666.64]
    assert any("À VISTA" in a for a in d["alertas"]), d["alertas"]
    q = e["quadro"]
    assert q["loteadora"]["valor"] == 6999.66, q["loteadora"]
    assert q["itens"]
    rot = [i["rotulo"] for i in q["itens"]]
    assert "Ato Urba" in rot and any("diferença" in r for r in rot)
    assert not any("Desconto Urba" in r for r in rot)
    # saldo deduz diferença
    print("saldo", d["saldo"], "itens", q["itens"])


def test_ato2_sem_parcelas_erro(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2})
    assert any("informe o nº de parcelas da entrada" in x for x in d["erros"]), d["erros"]


def test_ato_minimo(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 0.5, "entrada_parcelas": 3})
    assert any("Ato Urba mínimo" in x for x in d["erros"]), d["erros"]


@pytest.mark.parametrize("ato,desc", [(3, 5999.70), (4, 7999.60), (7, 9999.50), (10, 19999.00), (12, 19999.00)])
def test_faixas_desconto(adm, ato, desc):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": ato, "urba_avista": True})
    assert not d["erros"], d["erros"]
    assert d["desconto_total"] == desc
    assert d["entrada"]["diferenca_urba"] == 0
    rot = [i["rotulo"] for i in d["entrada"]["quadro"]["itens"]]
    assert any("Desconto Urba" in r for r in rot)


def test_ato3_comissao(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "urba_avista": True})
    assert d["entrada"]["comissao"] == 9699.52
    eq = next(i for i in d["entrada"]["quadro"]["itens"] if i["rotulo"] == "Entrada total equivalente")
    assert "Ato Urba 3" in eq["detalhe"] and "entrada total 8" in eq["detalhe"]


def test_ato5_sem_avista(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 5, "urba_avista": False})
    assert d["desconto_total"] == 0
    assert not d["erros"]


def test_ato_em_reais(adm):
    # R$ 7.999,60 = 4% -> desconto 4%
    d = calc(adm, {"entrada_tipo": "valor", "entrada_valor": 7999.60, "urba_avista": True})
    assert d["desconto_total"] == 7999.60
