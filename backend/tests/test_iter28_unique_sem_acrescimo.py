# Iteration 28: Unique – no 0,5% acréscimo when Ato Urba < 3% (diferença split equally); Ato >= 3% keeps acréscimo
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
    pr = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter28 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]})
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


def test_pct_min_unchanged():
    l = DB.loteamentos.find_one({"id": UNI}, {"_id": 0, "regras": 1})
    assert float(l["regras"]["entrada_urba_pct"]) == 3.0  # percentual mínimo de entrada (UI label)


def test_ato2_3x_no_acrescimo(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "prazo": 180})
    assert not d.get("erros"), d["erros"]
    it, pt = items(d), partes(d)
    assert "Parcelas da entrada parcelada" not in it
    assert "Parcelas de entrada" not in pt
    dif = [x["valor"] for x in pt["Parcelas da diferença até 3%"]["parcelas"]]
    assert dif == [666.63, 666.63, 666.63]
    assert abs(d["saldo"] - 183990.81) < 0.005
    al = " | ".join(d["alertas"]).replace("\xa0", " ")
    assert "Ato abaixo de 3,00% – diferença de R$ 1.999,90 parcelada em 3 vezes de R$ 666,63" in al, al
    mem = " | ".join(d["memoria"])
    assert "sem acréscimo" in mem and "7. ENTRADA PARCELADA" in mem
    comp = d["composicoes"]["180"] if "180" in d["composicoes"] else next(iter(d["composicoes"].values()))
    print("loteadora total:", comp["loteadora"].get("total"), [(x["descricao"], x.get("total")) for x in comp["loteadora"]["itens"]])
    assert abs(d["entrada"]["quadro"]["loteadora"]["valor"] - 5999.69) < 0.005
    assert abs(d["entrada"]["quadro"]["total"]["valor"] - 15999.19) < 0.005
    assert not [x for x in comp["loteadora"]["itens"] if "entrada" in x["descricao"].lower() and "diferen" not in x["descricao"].lower()]
    S["ato2"] = d


@pytest.mark.parametrize("pct_,n", [(2, 4), (1, 6), (2, 2), (2.5, 3)])
def test_ato_below_variants(adm, pct_, n):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": pct_, "entrada_parcelas": n, "prazo": 180})
    assert not d.get("erros"), d["erros"]
    assert "Parcelas da entrada parcelada" not in items(d)
    assert "Parcelas de entrada" not in partes(d)
    dif = round(199990 * (3 - pct_) / 100, 2)
    pv = [x["valor"] for x in partes(d)["Parcelas da diferença até 3%"]["parcelas"]]
    assert len(pv) == n and pv == [round(dif / n, 2)] * n
    e = d["entrada"]
    assert abs(d["saldo"] - round(199990 - e["urba"] - sum(pv) - e["comissao"], 2)) < 0.005, d["saldo"]


def test_ato3_3x_acrescimo_kept(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": 3, "prazo": 180})
    it = items(d)
    assert abs(it["Parcelas da entrada parcelada"]["valor"] - 999.96) < 0.005
    assert it["Parcelas da entrada parcelada"]["detalhe"].replace("\xa0", " ") == "3 × R$ 333,32"
    assert [x["valor"] for x in partes(d)["Parcelas de entrada"]["parcelas"]] == [333.32] * 3
    assert abs(d["saldo"] - 182990.84) < 0.005


def test_ato5_avista_3x_acrescimo_kept(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 5, "entrada_parcelas": 3, "prazo": 180, "urba_avista": True})
    assert [x["valor"] for x in partes(d)["Parcelas de entrada"]["parcelas"]] == [333.32] * 3
    assert abs(d["saldo"] - 169491.51) < 0.005, d["saldo"]


def test_plan_total_consistent(adm):
    d = S.get("ato2") or calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "prazo": 180})
    p = next(x for x in d["planos"] if x["id"] == "180")
    pm = next(s for s in p["series"] if s["descricao"].startswith("Mensais"))
    exp = round(pm["valor"] * pm["qtd"] + d["entrada"]["ato"] + 1999.89, 2)
    assert abs(p["total"] - exp) < 0.02, (p["total"], exp)


def test_save_orc_and_validar_proposta(adm):
    params = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "prazo": 180}
    body = {"cliente_id": S["cli"], "loteamento_id": UNI, "lote_id": LOT_199, "cenarios": [{"params": params, "plano_id": "180"}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    o = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    res = o["cenarios"][0].get("resultado") or {}
    if res:
        assert abs(res["saldo"] - 183990.81) < 0.005
    v = adm.post(f"{BASE_URL}/api/propostas/validar", json={"orcamento_id": oid})
    assert v.status_code == 200, v.text
    rr = v.json()["resultado"]
    assert abs(rr["saldo"] - 183990.81) < 0.005
    assert "Parcelas de entrada" not in partes(rr)
    S["res_prop"] = rr
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages).replace("\xa0", " ")
    assert "666,63" in txt and "183.990,81" in txt, txt[:2000]
    assert "333,32" not in txt


def test_unique_pdf_ficha_values():
    """Generate the Unique ficha locally (same function used by POST /propostas) to avoid reserving a real lot."""
    import sys
    sys.path.insert(0, "/app/backend")
    from docs import unique_pdf
    from pypdf import PdfReader
    r = S.get("res_prop") or S["ato2"]
    lot = DB.lots.find_one({"id": LOT_199}, {"_id": 0})
    l = DB.loteamentos.find_one({"id": UNI}, {"_id": 0})
    p = {"numero": 0, "resultado": r, "cliente": {"nome": "TEST_iter28", "doc_numero": "12345678909"},
         "corretor": {"name": "TEST Corretor"}, "gerente": {}, "empresa": {}, "params": {}, "plano_id": "180",
         "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao", "proprietaria", "loteadora", "endereco")},
         "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")},
         "assinaturas": [], "created_at": "2026-01-10T10:00:00"}
    pdf = unique_pdf(p, {})
    txt = " ".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf)).pages).replace("\xa0", " ")
    print(txt[:1500])
    assert "3 x R$ 666,63" in txt
    ato = r["entrada"]["ato"]
    tot = f"{ato + 1999.89:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    assert tot in txt, tot
    assert "183.990,81" in txt
