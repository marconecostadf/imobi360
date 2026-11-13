# Iteration 31: Unique Plano Fácil params (pf_qtd/pf_valor/taxa) editable + historico + snapshot; PF in all plans; reservas for painel
import io
import os
import random
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
P = {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180, "plano_facil": True, "urba_avista": False}
CREATED = {"orc": [], "people": [], "hist_ids": []}


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    hist_before = {h["id"] for h in DB.regras_historico.find({"loteamento_id": UNI}, {"id": 1})}
    yield s
    s.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_valor": 1299, "pf_qtd": 24, "taxa_plano_facil_pct": 0.65})
    reg = DB.loteamentos.find_one({"id": UNI})["regras"]
    assert reg["pf_valor"] == 1299 and reg["pf_qtd"] == 24 and reg["taxa_plano_facil_pct"] == 0.65
    new = [h["id"] for h in DB.regras_historico.find({"loteamento_id": UNI}, {"id": 1}) if h["id"] not in hist_before]
    DB.regras_historico.delete_many({"id": {"$in": new}})
    DB.orcamentos.delete_many({"id": {"$in": CREATED["orc"]}})
    DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED["orc"]}})
    DB.people.delete_many({"id": {"$in": CREATED["people"]}})


def calc(s, params, lote=LOT_199):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": lote, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def plan(d, pid):
    return next((p for p in d["planos"] if p["id"] == pid), None)


def test_regras_initial_params(adm):
    reg = adm.get(f"{BASE_URL}/api/loteamentos/{UNI}").json()["regras"]
    assert reg.get("pf_qtd") == 24 and reg.get("pf_valor") == 1299 and reg.get("taxa_plano_facil_pct") == 0.65


@pytest.mark.parametrize("n,valor", [(156, 1824.41), (36, 5577.83), (48, 4341.55)])
def test_pf_on_values(adm, n, valor):
    d = calc(adm, P)
    p = plan(d, str(n))
    assert [(s["qtd"], s["valor"]) for s in p["series"]] == [(24, 1299.0), (n, valor)]


def test_pf_on_all_plans_named(adm):
    d = calc(adm, P)
    assert plan(d, "plano_facil") is None
    for p in d["planos"]:
        assert abs(p["taxa_mensal"] - 0.65) < 1e-9
        assert p["nome"].replace("\xa0", " ").startswith(f"24 × R$ 1.299,00 + {p['id']}x"), p["nome"]


def test_pf_off_band_rates(adm):
    d = calc(adm, {**P, "plano_facil": False})
    rates = {p["id"]: p["taxa_mensal"] for p in d["planos"]}
    assert rates == {"36": 0.0, "48": 0.5, "60": 0.6, "120": 0.6, "180": 0.6}, rates
    for p in d["planos"]:
        assert all(s["descricao"] != "Plano Fácil" for s in p["series"])
        assert "×" not in p["nome"]


def test_pf_typed_prazo(adm):
    d = calc(adm, {**P, "prazo": 100})
    p = plan(d, "100")
    assert p and p["series"][0]["qtd"] == 24 and p["series"][1]["qtd"] == 100 and abs(p["taxa_mensal"] - 0.65) < 1e-9


def test_regras_reject_invalid_pf(adm):
    r = adm.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_valor": "abc"})
    assert r.status_code == 400


def test_snapshot_and_param_change(adm):
    # save orcamento with current params
    pr = adm.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter31 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]})
    assert pr.status_code == 200, pr.text
    CREATED["people"].append(pr.json()["id"])
    body = {"cliente_id": pr.json()["id"], "loteamento_id": UNI, "lote_id": LOT_199,
            "cenarios": [{"nome": "TEST_C1", "params": P, "plano_id": "156"}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED["orc"].append(oid)
    # change pf_valor
    r = adm.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_valor": 1399})
    assert r.status_code == 200, r.text
    d = calc(adm, P)
    for p in d["planos"]:
        assert p["nome"].replace("\xa0", " ").startswith(f"24 × R$ 1.399,00 + {p['id']}x"), p["nome"]
        assert p["series"][0]["valor"] == 1399
    p156 = plan(d, "156")
    assert p156["series"][1]["valor"] < 1824.41
    # historico
    h = adm.get(f"{BASE_URL}/api/loteamentos/{UNI}/regras/historico").json()
    e = next(x for x in h if x["campo"] == "pf_valor")
    assert e["de"] == 1299 and e["para"] == 1399 and e.get("usuario") and e.get("em")
    # snapshot kept in saved orcamento
    o = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    assert o["regras"]["pf_valor"] == 1299
    res = o["cenarios"][0]["resultado"]
    sp = plan(res, "156")
    assert [(s["qtd"], s["valor"]) for s in sp["series"]] == [(24, 1299.0), (156, 1824.41)]
    # PDF of saved quote shows the old PF series
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200
    try:
        from pypdf import PdfReader
        txt = " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages).replace("\xa0", " ")
        print("PDF snippet:", [l for l in txt.splitlines() if "1.299" in l or "1.399" in l or "Plano" in l][:8])
        assert "1.299,00" in txt and "1.399,00" not in txt
    except ImportError:
        pass
    # proposta validar from saved orcamento uses snapshot
    v = adm.post(f"{BASE_URL}/api/propostas/validar", json={"orcamento_id": oid})
    assert v.status_code == 200, v.text
    vp = plan(v.json()["resultado"], "156")
    assert vp["series"][0]["valor"] == 1299.0, vp["series"]
    # restore
    r = adm.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_valor": 1299})
    assert r.status_code == 200
    assert plan(calc(adm, P), "156")["series"][1]["valor"] == 1824.41


def test_pf_qtd_and_taxa_change(adm):
    r = adm.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_qtd": 12, "taxa_plano_facil_pct": 0.7})
    assert r.status_code == 200
    try:
        d = calc(adm, P)
        for p in d["planos"]:
            assert p["series"][0]["qtd"] == 12 and abs(p["taxa_mensal"] - 0.7) < 1e-9 and p["capitalizacao"]["meses"] == 12
            assert p["nome"].replace("\xa0", " ").startswith(f"12 × R$ 1.299,00 + {p['id']}x")
    finally:
        adm.put(f"{BASE_URL}/api/loteamentos/{UNI}/regras", json={"pf_qtd": 24, "taxa_plano_facil_pct": 0.65})


def test_preview_pdf_pf(adm):
    pr = adm.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter31 Cliente2", "doc_numero": _cpf(), "tipos": ["cliente"]})
    CREATED["people"].append(pr.json()["id"])
    body = {"cliente_id": pr.json()["id"], "loteamento_id": UNI, "lote_id": LOT_199,
            "cenarios": [{"nome": "TEST_C1", "params": P, "plano_id": "36"}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=body)
    assert r.status_code == 200, r.text[:300]
    from pypdf import PdfReader
    txt = " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(r.content)).pages).replace("\xa0", " ")
    assert "1.299,00" in txt and "5.577,83" in txt, txt[:1500]
