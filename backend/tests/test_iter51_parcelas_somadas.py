# Iteration 51: Entrada — parcelas somadas (loteadora + imobiliária), ato, resumo, total_entrada; PDF rows; proposta validar
import io
import os
import re
from datetime import date

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_LOT = "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
UNI_P = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}
BOT_P = {"entrada_tipo": "pct", "entrada_valor": 8, "parc_loteadora_qtd": 4}
CREATED = {"orc": [], "people": []}


def iso(d):  # dd/mm/yyyy -> yyyy-mm-dd
    return "-".join(reversed(d.split("/")))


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
    s.admin_id = r.json()["user"]["id"]
    return s


@pytest.fixture(scope="module")
def cli(adm):
    r = adm.post(f"{BASE}/proprietarios/rapido", json={"nome": "TEST CLIENTE ENTRADA", "telefone": "(61) 97777-3434"})
    if r.status_code == 409:  # reuse the TEST client created by a previous run
        pid = r.json()["detail"]["id"]
    else:
        assert r.status_code in (200, 201), r.text
        pid = r.json()["id"]
    CREATED["people"].append(pid)
    m = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
    m.people.update_one({"id": pid}, {"$set": {"tipos": ["cliente", "proprietario"], "owner_id": adm.admin_id}})
    open('/tmp/cli51', 'w').write(pid)
    return pid


def calc(adm, lid, params, **kw):
    r = adm.post(f"{BASE}/calc", json={"loteamento_id": lid, "params": params, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def uni_base(adm):
    return calc(adm, UNI, UNI_P, valor_simulacao=199990)


def uni_imob(adm):
    b = uni_base(adm)
    imob = next(x for x in b["entrada"]["partes"] if "omiss" in x["nome"])
    datas = [d["vencimento"] for d in b["entrada"]["quadro"]["parcelas"]["lista"]]
    vals = split(imob["valor"], 3)
    pi = [{"valor": v, "vencimento": iso(d)} for v, d in zip(vals, datas)]
    return b, pi


def bot_imob(adm):
    b = calc(adm, BOT, BOT_P, lote_id=BOT_LOT)
    imob = next(x for x in b["entrada"]["partes"] if "ntermedia" in x["nome"])
    gc = next(x for x in b["entrada"]["partes"] if x["nome"] == "GRUPOCAP")
    d0, d1 = gc["parcelas"][0]["vencimento"], gc["parcelas"][1]["vencimento"]
    vals = split(imob["valor"], 2)
    return b, [{"valor": vals[0], "vencimento": iso(d0)}, {"valor": vals[1], "vencimento": iso(d1)}], vals


class TestCalcParcelas:
    def test_unique_structure_default(self, adm):
        q = uni_base(adm)["entrada"]["quadro"]
        ps = q["parcelas"]
        assert set(ps) >= {"ato", "lista", "total_entrada", "resumo"}
        assert set(ps["ato"]) >= {"vencimento", "loteadora", "imobiliaria", "total"}
        assert len(ps["lista"]) == 3 and [d["n"] for d in ps["lista"]] == [1, 2, 3]
        assert all(d["vencimento"].startswith("15/") for d in ps["lista"])
        assert ps["resumo"] and ps["resumo"].startswith("3 × ")
        assert abs(ps["total_entrada"] - q["total"]["valor"]) < 0.005

    def test_unique_imob_same_dates_summed(self, adm):
        b, pi = uni_imob(adm)
        lot0 = [d["loteadora"] for d in b["entrada"]["quadro"]["parcelas"]["lista"]]
        r = calc(adm, UNI, {**UNI_P, "parcelas_imob": pi}, valor_simulacao=199990)
        assert not r["erros"], r["erros"]
        q = r["entrada"]["quadro"]; ps = q["parcelas"]
        print(ps)
        assert len(ps["lista"]) == 3
        for d, l0, p in zip(ps["lista"], lot0, pi):
            assert d["loteadora"] == l0 and abs(d["imobiliaria"] - p["valor"]) < 0.005
            assert abs(d["total"] - (d["loteadora"] + d["imobiliaria"])) < 0.005
        assert ps["ato"]["imobiliaria"] == 0  # whole commission moved to the 3 parcels
        assert abs(ps["total_entrada"] - (ps["ato"]["total"] + sum(d["total"] for d in ps["lista"]))) < 0.005
        assert abs(ps["total_entrada"] - q["total"]["valor"]) < 0.005
        assert abs(ps["total_entrada"] - uni_base(adm)["entrada"]["quadro"]["total"]["valor"]) < 0.005

    def test_unique_resumo_none_when_different(self, adm):
        b, pi = uni_imob(adm)
        tot = sum(p["valor"] for p in pi)
        pi = [{**pi[0], "valor": 5000.0}, {**pi[1], "valor": 3000.0}, {**pi[2], "valor": round(tot - 8000, 2)}]
        ps = calc(adm, UNI, {**UNI_P, "parcelas_imob": pi}, valor_simulacao=199990)["entrada"]["quadro"]["parcelas"]
        assert ps["resumo"] is None and len(ps["lista"]) == 3

    def test_unique_imob_sum_mismatch_critique(self, adm):
        b, pi = uni_imob(adm)
        pi[0]["valor"] += 10
        r = calc(adm, UNI, {**UNI_P, "parcelas_imob": pi}, valor_simulacao=199990)
        assert any("soma das parcelas da imobiliária" in e for e in r["erros"])

    def test_botanico_imob_2x_merge(self, adm):
        b, pi, vals = bot_imob(adm)
        r = calc(adm, BOT, {**BOT_P, "parcelas_imob": pi}, lote_id=BOT_LOT)
        assert not r["erros"], r["erros"]
        ps = r["entrada"]["quadro"]["parcelas"]
        print(ps)
        gc = next(x for x in r["entrada"]["partes"] if x["nome"] == "GRUPOCAP")["parcelas"]
        assert ps["ato"]["vencimento"] == date.today().strftime("%d/%m/%Y")
        assert abs(ps["ato"]["total"] - (gc[0]["valor"] + vals[0])) < 0.005 and ps["ato"]["imobiliaria"] == vals[0]
        assert len(ps["lista"]) == 3
        assert ps["lista"][0]["vencimento"] == gc[1]["vencimento"]
        assert abs(ps["lista"][0]["imobiliaria"] - vals[1]) < 0.005 and abs(ps["lista"][0]["total"] - (gc[1]["valor"] + vals[1])) < 0.005
        assert all(d["imobiliaria"] == 0 for d in ps["lista"][1:])
        assert ps["resumo"] is None
        assert abs(ps["total_entrada"] - r["entrada"]["quadro"]["total"]["valor"]) < 0.005

    def test_botanico_different_dates_sorted(self, adm):
        # imob dates that do not coincide with GRUPOCAP dates -> listed in date order
        b, pi, vals = bot_imob(adm)
        gc = next(x for x in b["entrada"]["partes"] if x["nome"] == "GRUPOCAP")["parcelas"]
        y, mth, d = iso(gc[1]["vencimento"]).split("-")
        pi = [{"valor": vals[0], "vencimento": f"{y}-{mth}-05"}, {"valor": vals[1], "vencimento": f"{int(y)+1}-03-05"}]
        r = calc(adm, BOT, {**BOT_P, "parcelas_imob": pi}, lote_id=BOT_LOT)
        ps = r["entrada"]["quadro"]["parcelas"]
        print(r["erros"], [(d["n"], d["vencimento"], d["total"]) for d in ps["lista"]])
        assert len(ps["lista"]) == 5
        ks = [tuple(reversed(d["vencimento"].split("/"))) for d in ps["lista"]]
        assert ks == sorted(ks)
        assert abs(ps["total_entrada"] - r["entrada"]["quadro"]["total"]["valor"]) < 0.005


class TestPdfProposta:
    def _pdf_text(self, adm, oid):
        pdf = adm.get(f"{BASE}/orcamentos/{oid}/pdf")
        assert pdf.status_code == 200
        import pypdf
        return " ".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(pdf.content)).pages)

    def test_pdf_unique(self, adm, cli):
        _, pi = uni_imob(adm)
        body = {"cliente_id": cli, "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TEST U", "params": {**UNI_P, "parcelas_imob": pi}}]}
        r = adm.post(f"{BASE}/orcamentos", json=body)
        assert r.status_code == 200, r.text
        oid = r.json()["id"]; CREATED["orc"].append(oid); open('/tmp/orc51_uni', 'w').write(oid)
        txt = self._pdf_text(adm, oid)
        print(txt[:3000])
        assert "Ato (sinal à vista)" in txt and "TOTAL DA ENTRADA" in txt
        assert "Parcela 1 da entrada" in txt or "Parcelas da entrada" in txt
        assert "Entrada — parte" not in txt
        assert not re.search(r"Loteadora R\$.*\+ Imobili", txt)

    def test_pdf_botanico(self, adm, cli):
        _, pi, _ = bot_imob(adm)
        body = {"cliente_id": cli, "loteamento_id": BOT, "lote_id": BOT_LOT, "cenarios": [{"nome": "TEST B", "params": {**BOT_P, "parcelas_imob": pi}}]}
        r = adm.post(f"{BASE}/orcamentos", json=body)
        assert r.status_code == 200, r.text
        oid = r.json()["id"]; CREATED["orc"].append(oid); open('/tmp/orc51_bot', 'w').write(oid)
        o = adm.get(f"{BASE}/orcamentos/{oid}").json()
        ps = o["cenarios"][0]["resultado"]["entrada"]["quadro"]["parcelas"]
        assert ps["lista"][0]["imobiliaria"] > 0
        txt = self._pdf_text(adm, oid)
        print(txt[:3000])
        assert "Ato (sinal à vista)" in txt and "Parcela 1 da entrada" in txt and "Parcela 3 da entrada" in txt and "TOTAL DA ENTRADA" in txt
        assert "Entrada — parte" not in txt
        assert not re.search(r"Loteadora R\$.*\+ Imobili", txt)

    def test_proposta_validar_has_parcelas(self, adm, cli):
        _, pi, vals = bot_imob(adm)
        r = adm.post(f"{BASE}/propostas/validar", json={"cliente_id": cli, "loteamento_id": BOT, "lote_id": BOT_LOT, "params": {**BOT_P, "parcelas_imob": pi}})
        assert r.status_code == 200, r.text
        ps = r.json()["resultado"]["entrada"]["quadro"]["parcelas"]
        assert ps["ato"]["imobiliaria"] == vals[0] and len(ps["lista"]) == 3
