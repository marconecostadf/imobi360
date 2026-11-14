# iter39: API-level tests for "Aplicar desconto de tabela" + parcelas_lot (via public URL)
import os, io, pytest, requests

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
SEM = {"Vale do Sol – Etapa 1": "2d4975fc-84ef-4a11-b881-d081faa54c46", "Vale do Sol – Etapa 2": "bc4b4b80-385f-442d-a407-da8668656f0f", "Brisas do Vale": "4ad03cb8-50c8-4db1-bf48-869630affb65", "Mirante do Vale": "70277624-f6e4-4a4b-b547-4fb64b764fa2"}  # Vista do Vale has pré-venda 10% -> toggle expected
CREATED = []


@pytest.fixture(scope="module")
def h():
    r = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}


def lots(h, lid):
    return requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=h).json()


def calc(h, lid, lote, params):
    r = requests.post(f"{API}/calc", json={"loteamento_id": lid, "lote_id": lote, "params": params}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def serie(r, pid):
    return [(s["qtd"], s["valor"]) for s in next(p for p in r["planos"] if p["id"] == pid)["series"]]


@pytest.fixture(scope="module")
def bot_lot(h):
    l = next((x for x in lots(h, BOT) if abs(x["valor_final"] - 149963.48) < 0.01 and x["status"] == "disponivel"), None)
    if not l:
        pytest.skip("no available Botânico lot 149963.48")
    return l


@pytest.fixture(scope="module")
def cli(h):
    ps = requests.get(f"{API}/people", params={"tipo": "cliente"}, headers=h).json()
    c = next((p for p in ps if p["nome"].startswith("TEST_")), None)
    if not c:
        pytest.skip("no TEST_ client")
    return c["id"]


# Botânico toggle ON/OFF
def test_botanico_toggle(h, bot_lot):
    on = calc(h, BOT, bot_lot["id"], {"entrada_valor": 8, "entrada_tipo": "pct"})
    assert serie(on, "228") == [(228, 852.56)]
    assert on["descontos_tabela"] and "Black Friday" in on["descontos_tabela"][0]["rotulo"]
    off = calc(h, BOT, bot_lot["id"], {"entrada_valor": 8, "entrada_tipo": "pct", "aplicar_desconto_tabela": False})
    assert off["valor_final"] == 149963.48
    assert serie(off, "228") != [(228, 852.56)]
    assert off["entrada"]["quadro"]["descontos"][0]["aplicado"] is False
    assert off["desconto_tabela_aplicado"] is False


# Botânico parcelas_lot editing + independence from imob + sum error
def test_botanico_parcelas_lot(h, bot_lot):
    p = {"entrada_valor": 8, "entrada_tipo": "pct", "parc_loteadora_qtd": 5, "parc_inter_qtd": 3}
    r = calc(h, BOT, bot_lot["id"], p)
    g = max([x for x in r["entrada"]["partes"] if "GRUPOCAP" in x["nome"].upper() or len(x["parcelas"]) == 5], key=lambda x: len(x["parcelas"]))
    assert len(g["parcelas"]) == 5
    imob = [x for x in r["entrada"]["partes"] if x is not g]
    v = g["valor"]
    rest = round((v - 500) / 4, 2)
    ps = [{"valor": 500, "vencimento": "2026-12-05", "editada": True}] + [{"valor": rest, "vencimento": f"2027-0{i}-05"} for i in range(1, 5)]
    ps[-1]["valor"] = round(v - 500 - rest * 3, 2)
    r2 = calc(h, BOT, bot_lot["id"], {**p, "parcelas_lot": ps})
    assert not r2["erros"], r2["erros"]
    g2 = next(x for x in r2["entrada"]["partes"] if x["nome"] == g["nome"])
    assert g2["parcelas"][0]["valor"] == 500
    assert [x["parcelas"] for x in r2["entrada"]["partes"] if x["nome"] != g["nome"]] == [x["parcelas"] for x in imob]
    ps[1]["valor"] -= 50
    r3 = calc(h, BOT, bot_lot["id"], {**p, "parcelas_lot": ps})
    assert any("loteadora/construtora" in e for e in r3["erros"])


# Unique 01/14 toggle + Urba discount + entrada 4x
def test_unique_toggle_and_entrada(h):
    l = next((x for x in lots(h, UNI) if x["quadra"] == "01" and x["lote"] == "14"), None)
    assert l
    p = {"entrada_valor": 10, "entrada_tipo": "pct", "urba_avista": True}
    on = calc(h, UNI, l["id"], p)
    off = calc(h, UNI, l["id"], {**p, "aplicar_desconto_tabela": False})
    assert on["descontos_tabela"]
    assert off["valor_base"] == l["valor_tabela"] and on["valor_base"] == l["valor_final"]
    assert abs(off["valor_final"] - l["valor_tabela"] * 0.9) < 0.01
    r = calc(h, UNI, l["id"], {"entrada_parcelas": 4})
    lotp = [x for x in r["entrada"]["partes"] if len(x.get("parcelas") or []) == 4]
    assert lotp


# Lots without table discount: no toggle
@pytest.mark.parametrize("nome", list(SEM))
def test_sem_desconto(h, nome):
    ls = lots(h, SEM[nome])[:3]
    if not ls:
        pytest.skip("no lots")
    for x in ls:
        r = calc(h, SEM[nome], x["id"], {})
        assert r.get("descontos_tabela") == [], (nome, x["quadra"], x["lote"], r.get("descontos_tabela"))


# Orçamento save with OFF -> GET keeps OFF; PDF has no Black Friday
def test_orcamento_off_persist_pdf(h, bot_lot, cli):
    body = {"cliente_id": cli, "loteamento_id": BOT, "lote_id": bot_lot["id"],
            "cenarios": [{"nome": "TEST_off", "params": {"entrada_valor": 8, "entrada_tipo": "pct", "aplicar_desconto_tabela": False}, "plano_id": "228"}]}
    r = requests.post(f"{API}/orcamentos", json=body, headers=h)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    o = requests.get(f"{API}/orcamentos/{oid}", headers=h).json()
    c = o["cenarios"][0]
    assert c["params"]["aplicar_desconto_tabela"] is False
    assert c["resultado"]["valor_final"] == 149963.48
    pdf = requests.get(f"{API}/orcamentos/{oid}/pdf", headers=h)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    from pypdf import PdfReader
    txt = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages)
    assert "Black Friday" not in txt
    print("ORC", oid, o.get("numero"))


# Orçamento save with mismatched parcelas_lot -> 400
def test_orcamento_parcelas_lot_mismatch_rejected(h, bot_lot, cli):
    ps = [{"valor": 100, "vencimento": f"2027-0{i}-05"} for i in range(1, 6)]
    body = {"cliente_id": cli, "loteamento_id": BOT, "lote_id": bot_lot["id"],
            "cenarios": [{"nome": "TEST_bad", "params": {"entrada_valor": 8, "entrada_tipo": "pct", "parc_loteadora_qtd": 5, "parcelas_lot": ps}, "plano_id": "228"}]}
    r = requests.post(f"{API}/orcamentos", json=body, headers=h)
    assert r.status_code == 400 and "loteadora" in r.text
