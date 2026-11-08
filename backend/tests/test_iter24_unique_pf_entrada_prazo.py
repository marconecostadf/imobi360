# Iteration 24: Unique – Plano Fácil only in 24+156, entrada parcels with Ato Urba < 3% (exact N), single prazo field (1..180)
import os
import re
import random
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # Conjunto 01 Lote 14, 199.990,00
LOT_299 = "2d25096f-5a2d-46b0-bbd2-77342851682d"   # Conjunto 01 Lote 17, 299.990,00
CREATED = []
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
CLI = None


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


@pytest.fixture(scope="module")
def adm():
    global CLI
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    pr = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter24 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]})
    assert pr.status_code == 200, pr.text
    CLI = pr.json()["id"]
    yield s
    if CREATED:
        DB.orcamentos.delete_many({"id": {"$in": CREATED}})
        DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED}})
    DB.people.delete_one({"id": CLI})


def calc(s, lote, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": lote, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def item(d, rot):
    return next(i for i in d["entrada"]["quadro"]["itens"] if i["rotulo"].startswith(rot))


def plan(d, pid):
    return next((p for p in d["planos"] if p["id"] == pid), None)


# Item 2: Ato Urba 2% with entrada Nx -> exact N parcels, single series row, same day of month
@pytest.mark.parametrize("n,detail,last", [
    (2, "2 parcelas: 2 × R$ 999,95", None),
    (3, "3 parcelas: 2 × R$ 666,63 + 1 × R$ 666,64", 666.64),
    (4, "4 parcelas: 3 × R$ 499,98 + 1 × R$ 499,96", 499.96),
    (6, "6 parcelas: 5 × R$ 333,32 + 1 × R$ 333,30", 333.30),
])
def test_ato2_entrada_parcels(adm, n, detail, last):
    d = calc(adm, LOT_199, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": n, "prazo": 180})
    assert not d.get("erros"), d.get("erros")
    it = item(d, "Parcelas da diferença até 3%")
    assert abs(it["valor"] - 1999.90) < 0.005
    assert it["detalhe"].replace("\xa0", " ") == detail, it["detalhe"]
    partes = {p["nome"]: p for p in d["entrada"]["partes"]}
    dif = partes["Parcelas da diferença até 3%"]["parcelas"]
    ent = partes["Parcelas de entrada"]["parcelas"]
    assert len(dif) == n and len(ent) == n
    assert abs(sum(x["valor"] for x in dif) - 1999.90) < 0.005
    days = {x["vencimento"][:2] for x in dif + ent}
    assert len(days) == 1, days
    assert [x["vencimento"] for x in dif] == [x["vencimento"] for x in ent]
    # composição: single row for the diferença
    comp = d["composicoes"][d["planos"][0]["id"]] if "180" not in d["composicoes"] else d["composicoes"]["180"]
    rows = [x for x in comp["loteadora"]["itens"] if x["descricao"].startswith("Parcelas da diferença")]
    assert len(rows) == 1, rows
    assert rows[0]["qtd"] == n and abs(rows[0]["total"] - 1999.90) < 0.005
    assert rows[0].get("ultima") == last if last is not None else "ultima" not in rows[0]
    ent_rows = [x for x in comp["loteadora"]["itens"] if x["descricao"] == "Parcelas de entrada"]
    assert len(ent_rows) == 1 and ent_rows[0]["qtd"] == n
    # capitalização = N
    p180 = plan(d, "180")
    assert p180["capitalizacao"]["meses"] == n
    assert any(f"CAPITALIZAÇÃO: {n} meses" in m for m in d["memoria"])
    # first financing installment day aligned
    assert p180["series"][0]["inicio"][:2] == dif[0]["vencimento"][:2]


@pytest.mark.parametrize("n", [2, 3, 4, 6])
def test_ato3_same_parcel_count(adm, n):
    d = calc(adm, LOT_199, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": n, "prazo": 180})
    assert not d.get("erros"), d.get("erros")
    partes = {p["nome"]: p for p in d["entrada"]["partes"]}
    assert "Parcelas da diferença até 3%" not in partes
    assert len(partes["Parcelas de entrada"]["parcelas"]) == n
    assert plan(d, "180")["capitalizacao"]["meses"] == n


def test_ato2_with_pf_capitalizacao(adm):
    d = calc(adm, LOT_199, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "prazo": 180, "plano_facil": True})
    assert plan(d, "plano_facil")["capitalizacao"]["meses"] == 27
    assert plan(d, "180")["capitalizacao"]["meses"] == 3


# Item 1: Plano Fácil affects only 24+156
def _pm(p):
    return next(s for s in p["series"] if s["descricao"].startswith("Mensais"))


def test_pf_only_in_24_156(adm):
    off = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180})
    on = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180, "plano_facil": True})
    assert abs(_pm(plan(off, "180"))["valor"] - 2511.65) < 0.005
    assert abs(_pm(plan(on, "180"))["valor"] - 2511.65) < 0.005
    assert plan(off, "plano_facil") is None
    pf = plan(on, "plano_facil")
    assert pf and pf["nome"].startswith("Plano Fácil – 24 + 156")
    assert abs(pf["taxa_mensal"] - 0.65) < 1e-9
    assert [s["qtd"] for s in pf["series"]][:2] == [24, 156]
    for pid in ("36", "48", "60", "120", "180"):
        assert plan(on, pid)["series"] == plan(off, pid)["series"], pid
        assert plan(on, pid)["total"] == plan(off, pid)["total"]
    assert {p["id"] for p in on["planos"]} - {p["id"] for p in off["planos"]} == {"plano_facil"}


def test_pf_on_plano_id_180_selected(adm):
    d = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180, "plano_facil": True, "plano_id": "180"})
    assert abs(d["saldo"] - calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180})["saldo"]) < 0.005


# Item 3: single prazo field
@pytest.mark.parametrize("prazo,taxa", [(48, 0.5), (36, 0.0), (37, 0.5), (49, 0.6), (150, 0.6), (12, 0.0)])
def test_prazo_rates(adm, prazo, taxa):
    d = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": prazo})
    assert not d.get("erros"), d.get("erros")
    p = plan(d, str(prazo))
    assert p and abs(p["taxa_mensal"] - taxa) < 1e-9
    assert _pm(p)["qtd"] == prazo


def test_prazo_200_error(adm):
    d = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 200})
    assert any("Prazo do plano direto deve ser de 1 a 180 meses" in e for e in d["erros"]), d["erros"]


def test_prazo_direto_ignored_for_unique(adm):
    d = calc(adm, LOT_299, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180, "prazo_direto": 150})
    assert plan(d, "150") is None


# Save with PF on and plano 180 -> saved plano_id 180
def test_save_pf_on_plano_180(adm):
    body = {"cliente_id": CLI, "loteamento_id": UNI, "lote_id": LOT_299,
            "cenarios": [{"nome": "TEST_C1", "params": {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180, "plano_facil": True}, "plano_id": "180"}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    o = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    assert o["cenarios"][0]["plano_id"] == "180"
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code in (200, 404), pdf.status_code
