# Iteration 17: Vale do Sol Etapa 1/2 subdivisions, calc (coordenacao + anual plans), PDF import (anual merge) API tests
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
E1 = "2d4975fc-84ef-4a11-b881-d081faa54c46"
E2 = "bc4b4b80-385f-442d-a407-da8668656f0f"
PAI = "8b1ca920-c88d-4754-8f81-d201c2734f2b"
FX = os.path.join(os.path.dirname(__file__), "fixtures", "vale_sol")


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    ss.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return ss


def _lots(s, lid):
    r = s.get(f"{BASE_URL}/api/lots", params={"loteamento_id": lid})
    assert r.status_code == 200
    return r.json()


def _lot(s, lid, q, n):
    for x in _lots(s, lid):
        if x["quadra"] == q and x["lote"] == n:
            return x
    raise AssertionError(f"lot {q}/{n} not found")


def _plans(res):
    return {p["id"]: p for p in res["planos"]}


# --- loteamentos listing ---
def test_subdivisoes_listed(s):
    r = s.get(f"{BASE_URL}/api/loteamentos")
    assert r.status_code == 200
    by = {l["id"]: l for l in r.json()}
    for lid, nome in ((E1, "Vale do Sol – Etapa 1"), (E2, "Vale do Sol – Etapa 2")):
        assert lid in by
        assert by[lid]["nome"] == nome
        assert by[lid]["parent_id"] == PAI
        assert by[lid]["motor"] == "padrao"
        assert by[lid]["tabela_vigente"] is not None


def test_lot_counts(s):
    e1, e2 = _lots(s, E1), _lots(s, E2)
    assert len(e1) == 8 and len(e2) == 97
    assert all(x["status"] == "disponivel" for x in e1 + e2)
    assert sorted((x["quadra"], x["lote"]) for x in e1) == sorted(
        [("18", "01"), ("18", "38")] + [("19", n) for n in ("03", "05", "06", "07", "09", "10")])
    assert {x["quadra"] for x in e2} == {"05", "06", "08", "09", "16", "17"}


# --- calc ---
def test_calc_e2_qd16_01(s):
    lot = _lot(s, E2, "16", "01")
    assert abs(lot["valor_final"] - 207953.90) < 0.01
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": E2, "lote_id": lot["id"], "params": {}})
    assert r.status_code == 200, r.text
    d = r.json()
    assert not d.get("erros")
    assert abs(d["entrada"]["total"] - 10397.70) < 0.011
    assert abs(d["saldo"] - 197556.21) < 0.011
    assert d["coordenacao"]["pct"] == 0.5 and abs(d["coordenacao"]["valor"] - 1039.77) < 0.011
    p = _plans(d)
    exp = {"24": 8231.51, "48": 4115.75, "120": 1646.30, "180": 1097.53, "240": 823.15, "300": 658.52}
    for k, v in exp.items():
        pid = next(i for i in p if i.endswith(k) and not i.startswith("anual"))
        assert abs(p[pid]["series"][0]["valor"] - v) < 0.011, (k, p[pid]["series"][0]["valor"])
    for n, m, q in ((180, 889.20, 15), (240, 614.82, 20), (300, 450.19, 25)):
        a = p[f"anual_{n}"]
        assert abs(a["series"][0]["valor"] - m) < 0.011
        assert a["series"][1]["qtd"] == q and a["series"][1]["valor"] == 2500.0
        assert a["nome"] == f"{n} mensais + {q} anuais"


def test_calc_e2_no_anual_other_quadras(s):
    for q in ("05", "06", "08", "09"):
        lot = next(x for x in _lots(s, E2) if x["quadra"] == q)
        d = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": E2, "lote_id": lot["id"], "params": {}}).json()
        assert not any(pid.startswith("anual_") for pid in _plans(d)), q


def test_calc_e1_qd18_01(s):
    lot = _lot(s, E1, "18", "01")
    assert abs(lot["valor_final"] - 215160.0) < 0.01
    d = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": E1, "lote_id": lot["id"], "params": {}}).json()
    p = _plans(d)
    pid24 = next(i for i in p if i.endswith("24") and not i.startswith("anual"))
    assert abs(p[pid24]["series"][0]["valor"] - 8516.75) < 0.011
    assert abs(p["anual_180"]["series"][0]["valor"] - 968.90) < 0.011
    assert p["anual_180"]["series"][1]["valor"] == 2000.0 and p["anual_180"]["series"][1]["qtd"] == 15


def test_calc_entrada_below_min(s):
    lot = _lot(s, E2, "16", "01")
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": E2, "lote_id": lot["id"], "params": {"entrada_valor": 5000}})
    assert r.status_code == 200
    assert r.json().get("erros"), r.json().get("erros")


def test_calc_high_entrada_anual_not_negative(s):
    # edge: big entrada -> saldo < sum of anuais -> mensal must not go negative
    lot = _lot(s, E2, "16", "01")
    d = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": E2, "lote_id": lot["id"], "params": {"entrada_tipo": "valor", "entrada_valor": 180000}}).json()
    for pid, pl in _plans(d).items():
        for ser in pl["series"]:
            assert ser["valor"] >= 0, (pid, ser)


# --- import ---
def test_import_anual_merge_and_discard(s):
    with open(os.path.join(FX, "e2b.pdf"), "rb") as f:
        r = s.post(f"{BASE_URL}/api/tabelas/importar", data={"loteamento_id": E2, "metodo": "pdf"},
                   files={"file": ("e2b.pdf", f, "application/pdf")})
    assert r.status_code == 200, r.text
    d = r.json()
    try:
        assert d["status"] == "rascunho"
        assert len(d["items"]) == 97
        anual = [i for i in d["items"] if any(k.startswith("anual_") for k in i["planos_impressos"])]
        assert len(anual) == 45
        assert {i["quadra"] for i in anual} <= {"16", "17"}
        assert d["diff"]["divergencias"] == []
        assert "layout" in d["leitura"] and "pendentes" in d["leitura"]
        assert d["leitura"]["layout"]["anual"] is True
    finally:
        rr = s.delete(f"{BASE_URL}/api/tabelas/{d['id']}")
        assert rr.status_code == 200
    assert s.get(f"{BASE_URL}/api/tabelas/{d['id']}").status_code == 404


def test_import_parent_rejected(s):
    with open(os.path.join(FX, "e2a.pdf"), "rb") as f:
        r = s.post(f"{BASE_URL}/api/tabelas/importar", data={"loteamento_id": PAI, "metodo": "pdf"},
                   files={"file": ("e2a.pdf", f, "application/pdf")})
    assert r.status_code == 400


def test_no_extra_vale_drafts(s):
    for lid in (E1, E2):
        t = s.get(f"{BASE_URL}/api/tabelas", params={"loteamento_id": lid}).json()
        assert sum(1 for x in t if x["status"] == "rascunho") == 0
        assert sum(1 for x in t if x["status"] == "publicada") == 1
