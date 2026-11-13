"""Unique: entrada pretendida pelo cliente, abatendo ou não a comissão da imobiliária."""
import os

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    return s


def calc(s, **p):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_199, "params": {"urba_avista": True, "prazo": 180, **p}})
    assert r.status_code == 200, r.text
    return r.json()


def test_desligado_somente_urba(adm):
    d = calc(adm, entrada_tipo="valor", entrada_valor=19999, abater_comissao=False)
    e = d["entrada"]
    assert not d["erros"]
    assert e["urba"] == 19999.0 and abs(e["urba_pct"] - 10) < 1e-6
    assert d["desconto_total"] == 19999.0 and e["comissao"] == 8999.55 and e["ato"] == 28998.55
    it = e["quadro"]["itens"][0]
    assert it["rotulo"].replace("\xa0", " ") == "Entrada pretendida: R$ 19.999,00 (somente Urba)" and it["valor"] is None
    assert any("ENTRADA PRETENDIDA" in m and "somente Urba" in m for m in d["memoria"])


def test_ligado_comissao_abatida(adm):
    d = calc(adm, entrada_tipo="valor", entrada_valor=19999, abater_comissao=True)
    e = d["entrada"]
    assert not d["erros"]
    assert e["urba"] == 10499.47 and round(e["urba_pct"], 2) == 5.25
    assert d["desconto_total"] == 9999.5 and d["desconto_faixa_pct"] == 5.0
    assert e["comissao"] == 9499.53 and e["ato"] == 19999.0
    assert "(comissão abatida deste valor)" in e["quadro"]["itens"][0]["rotulo"]
    assert e["quadro"]["loteadora"]["valor"] == 10499.47 and e["quadro"]["imobiliaria"]["valor"] == 9499.53


def test_sem_valor_digitado_nao_mostra_pretendida(adm):
    d = calc(adm, urba_avista=False)
    assert d["entrada"]["urba"] == 5999.7 and not any(i.get("pretendida") for i in d["entrada"]["quadro"]["itens"])


@pytest.mark.parametrize("ab,urba,desc,com,tot", [(False, 19999.0, 19999.0, 8999.55, 28998.55), (True, 10499.47, 9999.5, 9499.53, 19999.0)])
def test_digitando_em_pct(adm, ab, urba, desc, com, tot):
    d = calc(adm, entrada_tipo="pct", entrada_valor=10, abater_comissao=ab)
    e = d["entrada"]
    assert (e["urba"], d["desconto_total"], e["comissao"], e["ato"]) == (urba, desc, com, tot)


def test_pretendida_menor_que_comissao_erro(adm):
    d = calc(adm, entrada_tipo="valor", entrada_valor=5000, abater_comissao=True)
    assert d["erros"]
