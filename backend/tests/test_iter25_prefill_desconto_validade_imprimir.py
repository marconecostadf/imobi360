# Iteration 25: entrada prefill, table discount rows, no interest rate text, preview PDF, validade, vencido, campanha PUT
import io
import os
import re
import random
from datetime import date, timedelta
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
BOT, BOT_LOTE, BOT_TAB = "99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e", "ae568ad4-634b-4762-80e7-92330ccd65a8"
UNI, UNI_LOTE = "8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
VV, VV_LOTE = "3456a73e-1aae-42a2-bc46-6cb8d71db67f", "4e411d1b-ddec-41a3-836b-720d5a47fc3d"
VS, VS_LOTE = "2d4975fc-84ef-4a11-b881-d081faa54c46", "002c7c2a-f6c4-4d33-ab54-a22acc7c83fb"
RATE = re.compile(r"\d+(?:[.,]\d+)?\s?% a\.[ma]\.")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
CREATED, CTX = [], {}


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def adm():
    s = _login("admin@luhimoveis.com.br", "Admin@123")
    pr = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter25 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]})
    assert pr.status_code == 200, pr.text
    CTX["cli"] = pr.json()["id"]
    yield s
    if CREATED:
        DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED}})
        DB.orcamentos.delete_many({"id": {"$in": CREATED}})
    DB.people.delete_one({"id": CTX["cli"]})


def calc(s, lid, lote, params=None):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": lid, "lote_id": lote, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


def body(lid, lote, validade=None, params=None):
    return {"cliente_id": CTX["cli"], "loteamento_id": lid, "lote_id": lote, "validade": validade,
            "cenarios": [{"nome": "TEST_c1", "params": {"entrada_tipo": "pct", "desconto_tipo": "valor", **(params or {})}, "plano_id": None}]}


def texts(d):
    out = [p["nome"] for p in d["planos"]] + d.get("memoria", []) + sum([p.get("memoria") or [] for p in d["planos"]], [])
    q = d["entrada"]["quadro"]
    out += [i.get("rotulo", "") + " " + (i.get("detalhe") or "") for i in q.get("itens", [])]
    for c in (d.get("composicoes") or {}).values():
        out += [x["descricao"] for side in ("loteadora", "imobiliaria") for x in c[side]["itens"]]
    return out


# 1) entrada_pct_tabela prefill per product
@pytest.mark.parametrize("lid,lote,exp", [(BOT, BOT_LOTE, 8), (UNI, UNI_LOTE, 3), (VV, VV_LOTE, 10), (VS, VS_LOTE, 5)])
def test_entrada_pct_tabela(adm, lid, lote, exp):
    assert calc(adm, lid, lote)["entrada_pct_tabela"] == exp


# 2) desconto rows
def test_desconto_botanico(adm):
    d = calc(adm, BOT, BOT_LOTE, {"entrada_tipo": "pct", "entrada_valor": "8"})
    ds = d["entrada"]["quadro"]["descontos"]
    assert ds and ds[0]["rotulo"] == "Desconto Black Friday – R$ 35.000,00" and ds[0]["valor"] == 35000


def test_desconto_unique(adm):
    ds = calc(adm, UNI, UNI_LOTE, {"entrada_tipo": "pct", "entrada_valor": "3"})["entrada"]["quadro"]["descontos"]
    assert any(x["rotulo"] == "Desconto da tabela – R$ 8.400,00" for x in ds), ds


def test_desconto_vista_vale_prevenda(adm):
    ds = calc(adm, VV, VV_LOTE)["entrada"]["quadro"]["descontos"]
    print("VV descontos:", ds)
    assert all("pré-venda" in x["rotulo"] for x in ds)


def test_sem_desconto_vale_sol(adm):
    assert calc(adm, VS, VS_LOTE)["entrada"]["quadro"]["descontos"] == []


# 3) no interest rate text
@pytest.mark.parametrize("lid,lote,params", [(BOT, BOT_LOTE, {}), (UNI, UNI_LOTE, {"entrada_tipo": "pct", "entrada_valor": "3"}),
                                             (UNI, UNI_LOTE, {"entrada_tipo": "pct", "entrada_valor": "3", "intermediarias": [{"qtd": 2, "periodicidade": "anual", "total": 20000}]}),
                                             (VV, VV_LOTE, {}), (VS, VS_LOTE, {})])
def test_sem_taxa(adm, lid, lote, params):
    bad = [t for t in texts(calc(adm, lid, lote, params)) if RATE.search(t) and "rojeção" not in t]
    assert not bad, bad


# 4) preview PDF
def _pdf_text(content):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(content)).pages)


@pytest.mark.parametrize("lid,lote", [(BOT, BOT_LOTE), (UNI, UNI_LOTE)])
def test_preview_pdf(adm, lid, lote):
    r = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=body(lid, lote))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf") and r.content[:4] == b"%PDF"
    t = _pdf_text(r.content)
    bad = [ln for ln in t.splitlines() if RATE.search(ln) and "rojeção" not in ln]
    assert not bad, bad
    assert "Divisão interna" not in t
    if lid == BOT:
        assert "Black Friday" in t


def test_preview_pdf_validade_excedida(adm):
    r = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=body(BOT, BOT_LOTE, (date.today() + timedelta(days=9)).isoformat()))
    assert r.status_code == 400


# 5) validade
def test_validade_excede_max(adm):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body(BOT, BOT_LOTE, (date.today() + timedelta(days=9)).isoformat()))
    assert r.status_code == 400 and "7 dias" in r.json()["detail"]


def test_validade_passado(adm):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body(BOT, BOT_LOTE, (date.today() - timedelta(days=1)).isoformat()))
    assert r.status_code == 400


def test_validade_default_and_shorter(adm):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body(BOT, BOT_LOTE))
    assert r.status_code == 200, r.text
    CREATED.append(r.json()["id"])
    assert adm.get(f"{BASE_URL}/api/orcamentos/{r.json()['id']}").json()["validade"][:10] == (date.today() + timedelta(days=7)).isoformat()
    v = (date.today() + timedelta(days=3)).isoformat()
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body(BOT, BOT_LOTE, v))
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    g = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    assert g["validade"][:10] == v and g["vencido"] is False
    CTX["oid"] = oid
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_vencido_flow(adm):
    oid = CTX["oid"]
    lk = adm.post(f"{BASE_URL}/api/orcamentos/{oid}/links", json={"canal": "link"})
    assert lk.status_code == 200, lk.text
    tok = DB.orc_links.find_one({"orcamento_id": oid}, {"_id": 0})["token"]
    DB.orcamentos.update_one({"id": oid}, {"$set": {"validade": "2020-01-01T23:59:59+00:00"}})
    g = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    assert g["vencido"] is True
    lst = [x for x in adm.get(f"{BASE_URL}/api/orcamentos").json() if x["id"] == oid]
    assert lst and lst[0]["vencido"] is True
    v = adm.post(f"{BASE_URL}/api/propostas/validar", json={"orcamento_id": oid})
    assert v.status_code == 200, v.text
    assert any("Recalcule" in e for e in v.json()["erros"]), v.json()["erros"]
    pub = requests.get(f"{BASE_URL}/api/public/orc/{tok}").json()
    assert pub["vencido"] is True and "cliente" not in pub
    pp = requests.get(f"{BASE_URL}/api/public/orc/{tok}/pdf")
    assert pp.status_code == 410 and "Simulação vencida – fale com seu corretor" in pp.json()["detail"]
    CTX["tok"] = tok


# campanha PUT
def test_campanha_put(adm):
    orig_t = DB.price_tables.find_one({"id": BOT_TAB}, {"_id": 0, "campanha": 1})
    orig_r = DB.loteamentos.find_one({"id": BOT}, {"_id": 0, "regras.desconto_campanha_nome": 1, "regras.desconto_campanha_valor": 1, "regras.desconto_campanha_validade": 1})["regras"]
    try:
        r = adm.put(f"{BASE_URL}/api/tabelas/{BOT_TAB}/campanha", json={"nome": "TEST_Camp", "valor": 1234, "pct": 0, "validade": "2026-12-31"})
        assert r.status_code == 200, r.text
        rg = DB.loteamentos.find_one({"id": BOT}, {"_id": 0, "regras": 1})["regras"]
        assert rg["desconto_campanha_nome"] == "TEST_Camp" and rg["desconto_campanha_valor"] == 1234
        ds = calc(adm, BOT, BOT_LOTE)["entrada"]["quadro"]["descontos"]
        assert ds[0]["rotulo"] == "Desconto TEST_Camp – R$ 1.234,00"
        cor = _login("teste.ana@luhimoveis.com.br", "Teste@123")
        assert cor.put(f"{BASE_URL}/api/tabelas/{BOT_TAB}/campanha", json={"nome": "X"}).status_code == 403
        assert adm.put(f"{BASE_URL}/api/tabelas/nao-existe/campanha", json={"nome": "X"}).status_code == 404
    finally:
        DB.loteamentos.update_one({"id": BOT}, {"$set": {f"regras.{k}": v for k, v in orig_r.items()}})
        if orig_t and "campanha" in orig_t:
            DB.price_tables.update_one({"id": BOT_TAB}, {"$set": {"campanha": orig_t["campanha"]}})
        else:
            DB.price_tables.update_one({"id": BOT_TAB}, {"$unset": {"campanha": ""}})
    rg = DB.loteamentos.find_one({"id": BOT}, {"_id": 0, "regras": 1})["regras"]
    assert rg["desconto_campanha_nome"] == "Black Friday" and rg["desconto_campanha_valor"] == 35000 and rg["desconto_campanha_validade"] == "2026-11-30"
