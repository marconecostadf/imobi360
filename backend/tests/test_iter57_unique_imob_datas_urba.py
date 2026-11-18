# Iteration 57: Unique — parcelas da imobiliária alinhadas às datas da Urba (uma linha por parcela), Ato >=3% e <3%
import re
from datetime import date

import pytest
import requests

FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
DATAS = ["15/12/2026", "15/01/2027", "15/02/2027"]


def split(v, n):
    c = round(v * 100)
    base = c // n
    out = [base] * n
    out[-1] += c - base * n
    return [x / 100 for x in out]


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def calc(adm, params):
    r = adm.post(f"{BASE}/calc", json={"loteamento_id": UNI, "params": params, "valor_simulacao": 199990})
    assert r.status_code == 200, r.text
    return r.json()


def P(pct, **kw):
    return {"entrada_tipo": "pct", "entrada_valor": pct, "entrada_parcelas": 3, "primeiro_vencimento": "2026-12-15", "dia_vencimento": 15, **kw}


def imob_parte(res):
    return next(x for x in res["entrada"]["partes"] if "omiss" in (x["nome"] or "").lower() or "imob" in (x["nome"] or "").lower())


def lista(res):
    return res["entrada"]["quadro"]["parcelas"]["lista"]


def with_imob(adm, pct, datas_fn):
    b = calc(adm, P(pct))
    imob = imob_parte(b)
    vals = split(imob["valor"], 3)
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(vals, datas_fn())]
    return b, calc(adm, P(pct, parcelas_imob=pi))


def day10():
    return ["2026-12-10", "2027-01-10", "2027-02-10"]


def from_today():
    t = date.today()
    out = []
    for k in range(3):
        m = t.month - 1 + k
        out.append(date(t.year + m // 12, m % 12 + 1, min(t.day, 28)).isoformat())
    return out


def _dump(res):
    print("ATO:", res["entrada"]["quadro"].get("ato"))
    for r in lista(res):
        print("ROW:", r)


@pytest.mark.parametrize("fn", [day10, from_today])
def test_ato4_imob_3x_combined(adm, fn):
    b, res = with_imob(adm, 4, fn)
    _dump(res)
    assert not res.get("erros"), res.get("erros")
    rows = lista(res)
    assert len(rows) == 3, rows
    assert [r["vencimento"] for r in rows] == DATAS
    for r in rows:
        assert abs(r["loteadora"] - 333.32) < 0.02, r
        assert abs(r["imobiliaria"] - 3333.17) < 0.05, r
    forma = " ".join(res["entrada"]["quadro"]["imobiliaria"]["forma"])
    print("IMOB FORMA:", forma, "| TOTAL FORMA:", res["entrada"]["quadro"]["total"]["forma"])
    assert "no ato" not in forma, forma
    ato_p = next(x for x in res["entrada"]["partes"] if x["nome"] == "Ato Urba")
    assert any("no ato" in f and abs(float(re.sub(r"[^0-9,]", "", f.split(" à")[0]).replace(",", ".")) - ato_p["valor"]) < 0.01 for f in res["entrada"]["quadro"]["total"]["forma"]), res["entrada"]["quadro"]["total"]["forma"]
    assert imob_parte(res).get("datas_urba") is True


def test_ato2_imob_3x_combined(adm):
    b = calc(adm, P(2))
    imob = imob_parte(b)
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(split(imob["valor"], 3), day10())]
    res = calc(adm, P(2, parcelas_imob=pi))
    _dump(res)
    assert not res.get("erros"), res.get("erros")
    rows = lista(res)
    assert len(rows) == 3, rows
    assert [r["vencimento"] for r in rows] == DATAS
    assert all(float(r.get("imobiliaria") or 0) > 0 for r in rows)


def test_ato2_default(adm):
    res = calc(adm, P(2))
    _dump(res)
    assert len(lista(res)) == 3


def test_ato4_default_commission_in_ato(adm):
    res = calc(adm, P(4))
    _dump(res)
    rows = lista(res)
    assert len(rows) == 3, rows
    assert all(not float(r.get("imobiliaria") or 0) for r in rows), rows
    forma = " ".join(res["entrada"]["quadro"]["imobiliaria"]["forma"])
    assert "no ato" in forma, forma


def test_ato4_imob_5x_extends_monthly(adm):
    b = calc(adm, P(4))
    imob = imob_parte(b)
    ds = ["2026-12-10", "2027-01-10", "2027-02-10", "2027-03-10", "2027-04-10"]
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(split(imob["valor"], 5), ds)]
    res = calc(adm, P(4, parcelas_imob=pi))
    _dump(res)
    rows = lista(res)
    assert [r["vencimento"] for r in rows] == DATAS + ["15/03/2027", "15/04/2027"], rows


def test_imob_sum_mismatch_error(adm):
    pi = [{"valor": 100, "vencimento": d} for d in day10()]
    res = calc(adm, P(4, parcelas_imob=pi))
    assert res.get("erros"), "expected sum mismatch error"


# ---- PDF / public link / proposta: only totals per parcel ----
import io
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
CLI = "9c0fcdc4-b8dd-4cb3-b30c-f5be7e85416d"  # existing 'TEST CLIENTE ENTRADA' from iter51
LOTE14 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"  # Unique C01 lote 14 (199.990)


def _pdf(content):
    import pypdf
    return " ".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(content)).pages)


def test_orc_pdf_and_public_link_totals(adm):
    b = calc(adm, P(4))
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(split(imob_parte(b)["valor"], 3), day10())]
    body = {"cliente_id": CLI, "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TEST_57", "params": P(4, parcelas_imob=pi)}]}
    r = adm.post(f"{BASE}/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    m = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    try:
        o = adm.get(f"{BASE}/orcamentos/{oid}").json()
        rows = o["cenarios"][0]["resultado"]["entrada"]["quadro"]["parcelas"]["lista"]
        assert [x["vencimento"] for x in rows] == DATAS
        txt = _pdf(adm.get(f"{BASE}/orcamentos/{oid}/pdf").content)
        print(txt[:2500])
        assert not re.search(r"Loteadora R\$.*\+ Imobili", txt)
        for d in DATAS:
            assert d in txt, d
        assert "10/12/2026" not in txt and "10/01/2027" not in txt
        assert "3.666,48" in txt
        lk = adm.post(f"{BASE}/orcamentos/{oid}/links", json={"canal": "link"})
        assert lk.status_code == 200, lk.text
        tok = lk.json()["token"]
        pub = requests.get(f"{BASE}/public/orc/{tok}/pdf")
        assert pub.status_code == 200
        ptxt = _pdf(pub.content)
        assert "3.666,48" in ptxt and "10/12/2026" not in ptxt
        assert not re.search(r"Loteadora R\$.*\+ Imobili", ptxt)
    finally:
        m.orc_links.delete_many({"orcamento_id": oid})
        m.orcamentos.delete_one({"id": oid})


def test_proposta_validar_unique_aligned(adm):
    r0 = adm.post(f"{BASE}/calc", json={"loteamento_id": UNI, "lote_id": LOTE14, "params": P(4)})
    assert r0.status_code == 200, r0.text
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(split(imob_parte(r0.json())["valor"], 3), day10())]
    r = adm.post(f"{BASE}/propostas/validar", json={"cliente_id": CLI, "loteamento_id": UNI, "lote_id": LOTE14, "params": P(4, parcelas_imob=pi)})
    print(r.status_code, r.text[:300])
    assert r.status_code == 200, r.text
    rows = r.json()["resultado"]["entrada"]["quadro"]["parcelas"]["lista"]
    assert [x["vencimento"] for x in rows] == DATAS
    assert all(x["imobiliaria"] > 0 and x["loteadora"] > 0 for x in rows)
