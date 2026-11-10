# Iteration 29: Unique – parcelamento da entrada sempre "N × valor único" (diferença até 3% e acréscimo 0,5%)
import os
import io
import random
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # Conjunto 01 Lote 14, 199.990,00
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
CREATED, S = [], {}
CASES = [(2, 999.95, 1999.90, 183990.80), (3, 666.63, 1999.89, 183990.81), (4, 499.98, 1999.92, 183990.78), (6, 333.32, 1999.92, 183990.78)]


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def n(s):
    return (s or "").replace("\xa0", " ").replace("\u202f", " ")


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    pr = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter29 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]})
    assert pr.status_code == 200, pr.text
    S["cli"] = pr.json()["id"]
    yield s
    if CREATED:
        DB.orcamentos.delete_many({"id": {"$in": CREATED}})
        DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED}})
    DB.people.delete_one({"id": S["cli"]})


def calc(s, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_199, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def items(d):
    return {i["rotulo"]: i for i in d["entrada"]["quadro"]["itens"]}


def partes(d):
    return {p["nome"]: p for p in d["entrada"]["partes"]}


# Diferença até 3% (Ato 2%) uniform parcels for 2/3/4/6x
@pytest.mark.parametrize("ne,pv,tot,saldo", CASES)
def test_diferenca_uniforme(adm, ne, pv, tot, saldo):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": ne, "prazo": 180})
    assert not d.get("erros"), d["erros"]
    parc = [x["valor"] for x in partes(d)["Parcelas da diferença até 3%"]["parcelas"]]
    assert parc == [pv] * ne
    assert abs(partes(d)["Parcelas da diferença até 3%"]["valor"] - tot) < 0.005
    it = items(d)["Parcelas da diferença até 3%"]
    assert n(it["detalhe"]) == f"{ne} × {brl(pv)}", it
    assert abs(it["valor"] - tot) < 0.005
    assert abs(d["saldo"] - saldo) < 0.005, d["saldo"]
    assert abs(d["entrada"]["diferenca_urba"] - tot) < 0.005
    mem = n(" | ".join(d["memoria"]))
    assert f"÷ {ne} = {ne} × {brl(pv)} = {brl(tot)}" in mem, mem
    assert f"diferença até 3% parcelada {brl(tot)}" in mem and brl(saldo) in mem
    for comp in d["composicoes"].values():
        rows = [x for x in comp["loteadora"]["itens"] if "diferen" in x["descricao"].lower()]
        assert len(rows) == 1 and rows[0]["qtd"] == ne and abs(rows[0]["valor"] - pv) < 0.005, rows
        assert "ultima" not in rows[0]
        assert abs(rows[0]["total"] - tot) < 0.005
    S[ne] = d


def test_plan_total_uses_parcelado(adm):
    d = S.get(4) or calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 4, "prazo": 180})
    p = next(x for x in d["planos"] if x["id"] == "180")
    pm = next(s for s in p["series"] if s["descricao"].startswith("Mensais"))
    exp = round(pm["valor"] * pm["qtd"] + d["entrada"]["ato"] + 1999.92, 2)
    assert abs(p["total"] - exp) < 0.02, (p["total"], exp)


# Ato 3% keeps 0,5% acréscimo, uniform
def test_ato3_acrescimo_uniforme(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": 3, "prazo": 180})
    it = items(d)["Parcelas da entrada parcelada"]
    assert n(it["detalhe"]) == "3 × R$ 333,32"
    assert [x["valor"] for x in partes(d)["Parcelas de entrada"]["parcelas"]] == [333.32] * 3
    assert abs(d["saldo"] - 182990.84) < 0.005


@pytest.mark.parametrize("ne", [4, 7])
def test_ato3_acrescimo_other_n(adm, ne):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": ne, "prazo": 180})
    pv = round(199990 * 0.005 / ne, 2)
    assert [x["valor"] for x in partes(d)["Parcelas de entrada"]["parcelas"]] == [pv] * ne
    assert n(items(d)["Parcelas da entrada parcelada"]["detalhe"]) == f"{ne} × {brl(pv)}"
    assert abs(d["saldo"] - round(199990 - 5999.70 - d["entrada"]["comissao"] - pv * ne, 2)) < 0.01


# Orçamento save -> GET, validar proposta, PDF, ficha
def test_orc_pdf_proposta_ficha(adm):
    params = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 4, "prazo": 180}
    body = {"cliente_id": S["cli"], "loteamento_id": UNI, "lote_id": LOT_199, "cenarios": [{"params": params, "plano_id": "180"}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    v = adm.post(f"{BASE_URL}/api/propostas/validar", json={"orcamento_id": oid})
    assert v.status_code == 200, v.text
    rr = v.json()["resultado"]
    assert abs(rr["saldo"] - 183990.78) < 0.005
    assert [x["valor"] for x in partes(rr)["Parcelas da diferença até 3%"]["parcelas"]] == [499.98] * 4
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = n(" ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages))
    S["pdftxt"] = txt
    assert "499,98" in txt and "183.990,78" in txt and "1.999,92" in txt, txt[:3000]
    assert "499,96" not in txt and "última" not in txt.lower(), txt[:3000]
    import sys
    sys.path.insert(0, "/app/backend")
    from docs import unique_pdf
    lot = DB.lots.find_one({"id": LOT_199}, {"_id": 0})
    l = DB.loteamentos.find_one({"id": UNI}, {"_id": 0})
    p = {"numero": 0, "resultado": rr, "cliente": {"nome": "TEST_iter29", "doc_numero": "12345678909"},
         "corretor": {"name": "TEST Corretor"}, "gerente": {}, "empresa": {}, "params": {}, "plano_id": "180",
         "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao", "proprietaria", "loteadora", "endereco")},
         "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")},
         "assinaturas": [], "created_at": "2026-01-10T10:00:00"}
    ft = n(" ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(unique_pdf(p, {}))).pages))
    S["fichatxt"] = ft
    assert "4 x R$ 499,98" in ft, ft[:2000]
    assert "183.990,78" in ft and "499,96" not in ft
