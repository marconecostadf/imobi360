# Iteration 69: Unique — ATO IMOB quando Ato Urba < 3% (ato_imob_valor/ato_imob_tipo), clamp, travado, saldo inalterado, partes/itens
import re

import pytest
import requests

FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def calc(adm, params, lid=UNI, valor=199990):
    r = adm.post(f"{BASE}/calc", json={"loteamento_id": lid, "params": params, "valor_simulacao": valor})
    assert r.status_code == 200, r.text
    return r.json()


def P(pct=2, n=3, **kw):
    return {"entrada_tipo": "pct", "entrada_valor": pct, "entrada_parcelas": n, "primeiro_vencimento": "2026-12-15", "dia_vencimento": 15, **kw}


def imob(res):
    return next(x for x in res["entrada"]["partes"] if "omiss" in (x["nome"] or "").lower())


def urba_dates(res):
    return sorted({x["vencimento"] for pa in res["entrada"]["partes"] if "omiss" not in pa["nome"].lower() for x in pa["parcelas"] if x.get("serie") == "dif" or "dif" in pa["nome"].lower()})


# default Ato Imob = same % as Ato Urba
def test_default_same_pct(adm):
    r = calc(adm, P())
    e = r["entrada"]
    print(e["quadro"]["itens"])
    assert e["ato_imob_visivel"] is True
    assert e["comissao"] == 9999.5
    assert e["ato_imob"] == 3999.8 and e["ato_imob_pct"] == 2.0
    assert e["ato"] == 7999.6
    assert e["comissao_parcelas"] == [1999.9, 1999.9, 1999.9]
    assert e["ato_imob_max"] == 9999.5 and e["ato_imob_base"] == 199990
    assert e["ato_imob_travado"] is False and e["ato_imob_ajustado"] is False
    txt = " | ".join(f"{i['rotulo']}: {i.get('detalhe')}" for i in e["quadro"]["itens"])
    assert "Ato: Urba R$ 3.999,80 + Imob R$ 3.999,80 = Total R$ 7.999,60" in txt
    assert "3 × (Urba" in txt and "Imob R$ 1.999,90" in txt


def test_explicit_pct_2(adm):
    e = calc(adm, P(ato_imob_valor=2, ato_imob_tipo="pct"))["entrada"]
    assert e["ato_imob"] == 3999.8 and e["ato"] == 7999.6
    assert e["comissao_parcelas"] == [1999.9] * 3


def test_valor_5000(adm):
    e = calc(adm, P(ato_imob_valor=5000, ato_imob_tipo="valor"))["entrada"]
    assert e["ato_imob"] == 5000.0
    assert abs(e["ato_imob_pct"] - 2.5) < 0.01
    assert e["comissao_parcelas"] == [1666.5] * 3
    assert e["ato"] == 8999.8


def test_zero(adm):
    r = calc(adm, P(ato_imob_valor=0, ato_imob_tipo="valor"))
    e = r["entrada"]
    assert e["ato_imob"] == 0
    assert e["comissao_parcelas"] == [3333.17, 3333.17, 3333.16]
    assert e["ato"] == 3999.8
    ps = imob(r)["parcelas"]
    assert len(ps) == 3 and all(p["tipo"] == "Boleto" for p in ps), ps


def test_zero_pct(adm):
    e = calc(adm, P(ato_imob_valor=0, ato_imob_tipo="pct"))["entrada"]
    assert e["ato_imob"] == 0 and e["comissao_parcelas"] == [3333.17, 3333.17, 3333.16]


def test_above_max_clamped(adm):
    for v, t in ((10000, "valor"), (6, "pct")):
        r = calc(adm, P(ato_imob_valor=v, ato_imob_tipo=t))
        e = r["entrada"]
        assert e["ato_imob"] == 9999.5 and e["ato_imob_ajustado"] is True
        assert e["comissao_parcelas"] == []
        assert any("Ato Imob ajustado para o máximo" in a for a in r["alertas"]), r["alertas"]


def test_exact_max(adm):
    r = calc(adm, P(ato_imob_valor=9999.5, ato_imob_tipo="valor"))
    e = r["entrada"]
    assert e["ato_imob"] == 9999.5 and e["ato_imob_ajustado"] is False and e["comissao_parcelas"] == []
    assert not any("ajustado" in a for a in r["alertas"])
    ps = imob(r)["parcelas"]
    assert len(ps) == 1 and ps[0]["tipo"] == "Pix"


def test_negative_floor(adm):
    e = calc(adm, P(ato_imob_valor=-100, ato_imob_tipo="valor"))["entrada"]
    assert e["ato_imob"] == 0


def test_sem_parcelamento_travado(adm):
    r = calc(adm, P(n=0, ato_imob_valor=1000, ato_imob_tipo="valor"))
    e = r["entrada"]
    print("erros:", r["erros"], "alertas:", r["alertas"])
    assert e["ato_imob_travado"] is True
    assert e["ato"] == round(3999.8 + 9999.5, 2)
    assert e["comissao_parcelas"] == []
    assert any("Sem parcelamento da entrada da Urba: comissão da imobiliária paga integralmente no ato" in a for a in r["alertas"])


def test_ato_3pct_hidden_unchanged(adm):
    r = calc(adm, P(pct=3, ato_imob_valor=1000, ato_imob_tipo="valor"))
    e = r["entrada"]
    assert e["ato_imob_visivel"] is False and e["ato_imob"] is None
    assert e["comissao_parcelas"] == []
    assert e["ato"] == round(e["urba"] + e["comissao"], 2)
    assert not any("Ato Imob" in (i.get("detalhe") or "") for i in e["quadro"]["itens"])


def test_saldo_identical(adm):
    saldos, totals = set(), set()
    for v in (None, 0, 2000, 5000, 9999.5):
        p = P() if v is None else P(ato_imob_valor=v, ato_imob_tipo="valor")
        r = calc(adm, p)
        saldos.add(r["saldo"])
        totals.add(tuple((pl["id"], pl["series"][-1]["valor"] if pl["series"] else None, round(pl["total"], 2)) for pl in r["planos"]))
    assert len(saldos) == 1, saldos
    assert len(totals) == 1, totals


def test_imob_dates_equal_urba_dates(adm):
    r = calc(adm, P(ato_imob_valor=5000, ato_imob_tipo="valor"))
    ps = imob(r)["parcelas"]
    print(r["entrada"]["partes"])
    assert ps[0]["tipo"] == "Pix" and ps[0]["valor"] == 5000
    imob_d = [x["vencimento"] for x in ps[1:]]
    dif = next(x for x in r["entrada"]["partes"] if "diferen" in x["nome"].lower())
    assert imob_d == [x["vencimento"] for x in dif["parcelas"]] == ["15/12/2026", "15/01/2027", "15/02/2027"]
    lst = r["entrada"]["quadro"]["parcelas"]["lista"]
    print(lst)


def test_other_loteamento_unaffected(adm):
    ls = adm.get(f"{BASE}/loteamentos").json()
    ls = ls if isinstance(ls, list) else ls.get("items", [])
    others = [x for x in ls if x.get("motor") not in ("unique", None)]
    assert others
    for lo in others[:4]:
        r = adm.post(f"{BASE}/calc", json={"loteamento_id": lo["id"], "params": {"ato_imob_valor": 500, "ato_imob_tipo": "valor", "entrada_parcelas": 3}, "valor_simulacao": 199990})
        assert r.status_code in (200, 400), r.text
        if r.status_code == 200:
            e = r.json().get("entrada") or {}
            assert not e.get("ato_imob_visivel"), lo["nome"]


def _any_person():
    import os, asyncio
    from dotenv import load_dotenv
    from motor.motor_asyncio import AsyncIOMotorClient
    load_dotenv('/app/backend/.env')
    async def g():
        db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
        x = await db.leads.find_one({}, {"_id": 0, "id": 1})
        return x["id"]
    return asyncio.run(g())


# PDF preview (no persistence) shows ATO IMOB composition
def test_pdf_preview_ato_imob(adm):
    import io
    from pypdf import PdfReader
    pid = _any_person()
    body = {"cliente_id": None, "lead_id": pid, "loteamento_id": UNI, "lote_id": "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2", "valor_simulacao": None,
            "cenarios": [{"nome": "TEST_ CJ 01 LT 14 - ATO 2% - IMOB 2,5%", "params": P(ato_imob_valor=5000, ato_imob_tipo="valor"), "plano_id": "180"}]}
    r = adm.post(f"{BASE}/imprimir/orcamento", json=body)
    assert r.status_code == 200, r.text[:500]
    txt = "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(r.content)).pages)
    print(txt[:4000])
    assert "Imob" in txt or "IMOB" in txt
    assert "5.000,00" in txt and "1.666,50" in txt
