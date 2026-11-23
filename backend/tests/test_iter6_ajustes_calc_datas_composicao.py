# Iteration 6 ("Rodada: ajustes"): Unique 7-step calc, dias de vencimento, composição loteadora x imobiliária, orçamento PDF
# Run serially: pytest tests/test_iter6_ajustes_calc_datas_composicao.py -n 0
import io
import os
import sys
from datetime import date, timedelta

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calc import calcular, DEFAULT_RULES, COMMON_RULES  # noqa: E402
from test_central_vendas import API, ADMIN, gen_cpf, login, H  # noqa: E402

DB = "2026-01-15"


def R(m):
    return {**COMMON_RULES, **DEFAULT_RULES[m]}


# ---------- Unique (pure calc) ----------
class TestUniqueCalc:
    def test_case1_8pct_180(self):
        r = calcular("unique", {"valor_tabela": 299990}, R("unique"), {"entrada_valor": 8, "entrada_tipo": "pct", "prazo": 180, "data_base": DB})
        assert r["erros"] == []
        e = r["entrada"]
        assert e["urba"] == 8999.70 and e["comissao"] == 14999.50 and e["ato"] == 23999.20
        assert r["desconto_total"] == 0
        assert r["saldo"] == 275990.80
        pl = next(p for p in r["planos"] if p["id"] == "180")
        assert pl["series"][0]["qtd"] == 180 and pl["series"][0]["valor"] == 2511.65

    def test_case2_15pct_2parc_plano_facil(self):
        r = calcular("unique", {"valor_tabela": 210390}, R("unique"),
                     {"entrada_valor": 15, "entrada_tipo": "pct", "entrada_parcelas": 2, "plano_facil": True, "prazo": 180, "data_base": DB})
        assert r["erros"] == []
        e = r["entrada"]
        assert e["urba"] == 21039 and e["comissao"] == 9467.55 and e["ato"] == 30506.55
        assert r["desconto_total"] == 21039 and r["valor_final"] == 189351
        pe = next(p for p in e["partes"] if p["nome"] == "Parcelas de entrada")
        assert [x["valor"] for x in pe["parcelas"]] == [525.98, 525.98]
        assert r["saldo"] == 126616.49
        pf = next(p for p in r["planos"] if p["id"] == "plano_facil")
        assert (pf["series"][0]["qtd"], pf["series"][0]["valor"]) == (24, 1299)
        assert (pf["series"][1]["qtd"], pf["series"][1]["valor"]) == (156, 1531.35)
        steps = [m for m in r["memoria"] if m[:2] in ("1.", "2.", "3.", "4.", "5.", "6.", "7.")]
        assert [s[:2] for s in steps] == ["1.", "2.", "3.", "4.", "5.", "6.", "7."]
        assert "Plano Fácil" in steps[6] and "126.616,49" in steps[6]


# ---------- Dias de vencimento ----------
class TestDiaVencimento:
    def test_unique_dia_7_rejected(self):
        r = calcular("unique", {"valor_tabela": 299990}, R("unique"), {"dia_vencimento": 7, "data_base": DB})
        assert any(x.startswith("Dia de vencimento 07 não permitido") for x in r["erros"]), r["erros"]

    def test_botanico_pv_31dec_dia18(self):
        r = calcular("botanico", {"valor_final": 300000}, R("botanico"),
                     {"primeiro_vencimento": "2026-12-31", "dia_vencimento": 18, "parc_loteadora_qtd": 3, "data_base": DB})
        assert r["erros"] == []
        venc = [x["vencimento"] for x in r["entrada"]["partes"][0]["parcelas"]]
        assert venc == ["31/12/2026", "18/01/2027", "18/02/2027"]
        assert r["planos"][0]["series"][0]["inicio"] == "18/01/2027"

    def test_botanico_no_dia_uses_next_allowed(self):
        r = calcular("botanico", {"valor_final": 300000}, R("botanico"), {"primeiro_vencimento": "2026-03-12", "parc_loteadora_qtd": 2, "data_base": DB})
        assert r["entrada"]["partes"][0]["parcelas"][1]["vencimento"] == "18/04/2026"
        r = calcular("botanico", {"valor_final": 300000}, R("botanico"), {"primeiro_vencimento": "2026-03-31", "parc_loteadora_qtd": 2, "data_base": DB})
        assert r["entrada"]["partes"][0]["parcelas"][1]["vencimento"] == "05/04/2026"

    def test_pv_before_data_base_error(self):
        r = calcular("botanico", {"valor_final": 300000}, R("botanico"), {"primeiro_vencimento": "2026-01-10", "data_base": DB})
        assert any("não pode ser anterior" in x for x in r["erros"])

    def test_reserva_vale_any_day_and_short_month(self):
        r = calcular("reserva_vale", {"valor_final": 200000}, R("reserva_vale"),
                     {"primeiro_vencimento": "2026-01-31", "dia_vencimento": 31, "parc_ideal_qtd": 3, "data_base": DB})
        assert r["erros"] == []
        assert [x["vencimento"] for x in r["entrada"]["partes"][0]["parcelas"]] == ["31/01/2026", "28/02/2026", "31/03/2026"]
        r = calcular("reserva_vale", {"valor_final": 200000}, R("reserva_vale"), {"dia_vencimento": 7, "data_base": DB})
        assert not any("não permitido" in x for x in r["erros"])


# ---------- Composição (pure calc) ----------
class TestComposicao:
    def _chk(self, r):
        for c in r["composicoes"].values():
            assert abs(c["loteadora"]["subtotal"] + c["imobiliaria"]["subtotal"] - c["total"]) < 0.011
            assert abs(sum(x["total"] for x in c["loteadora"]["itens"]) - c["loteadora"]["subtotal"]) < 0.011

    def test_botanico(self):
        r = calcular("botanico", {"valor_final": 300000}, R("botanico"), {"data_base": DB})
        c = r["composicoes"]["60"]
        assert c["loteadora"]["nome"] == "GRUPOCAP"
        assert [x["descricao"] for x in c["loteadora"]["itens"]][0] == "GRUPOCAP"
        assert all("ntermedia" in x["descricao"] for x in c["imobiliaria"]["itens"])
        self._chk(r)

    def test_unique(self):
        r = calcular("unique", {"valor_tabela": 210390}, R("unique"), {"entrada_valor": 15, "entrada_parcelas": 2, "plano_facil": True, "data_base": DB})
        c = r["composicoes"]["plano_facil"]
        assert c["loteadora"]["nome"] == "URBA"
        d = [x["descricao"] for x in c["loteadora"]["itens"]]
        assert "Entrada Urba (sinal)" in d and "Parcelas de entrada" in d and "Plano Fácil" in d
        assert [x["descricao"] for x in c["imobiliaria"]["itens"]] == ["Comissão imobiliária"]
        self._chk(r)

    def test_reserva_vale(self):
        r = calcular("reserva_vale", {"valor_final": 200000, "_loteadora": "PROP LTDA"}, R("reserva_vale"), {"data_base": DB})
        c = r["composicoes"]["12"]
        assert c["loteadora"]["nome"] == "PROP LTDA"
        assert {x["descricao"] for x in c["imobiliaria"]["itens"]} == {"IDEAL", "LUH IMÓVEIS"}
        self._chk(r)


# ---------- API with real loteamentos (read-only calc) + orçamento PDF ----------
S = {}


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


def _lot(admin, nome):
    ls = requests.get(f"{API}/loteamentos", headers=admin).json()
    l = next(x for x in ls if x["nome"].startswith(nome))
    lots = requests.get(f"{API}/lots", params={"loteamento_id": l["id"]}, headers=admin).json()
    return l, lots


class TestAPI:
    def test_lot_mirror_counts(self, admin):
        for nome, n in (("Condomínio Unique", 130), ("Residencial Horizontal Botânico", 70), ("Mirante do Vale", 3), ("Vista do Vale", 61)):
            assert len(_lot(admin, nome)[1]) == n, nome

    def test_calc_api_composicoes(self, admin):
        pv = (date.today() + timedelta(days=10)).isoformat()
        for nome, nm in (("Condomínio Unique", "URBA"), ("Residencial Horizontal Botânico", "GRUPOCAP"), ("Vista do Vale", None)):
            l, lots = _lot(admin, nome)
            lo = next(x for x in lots if x["status"] == "disponivel")
            r = requests.post(f"{API}/calc", json={"loteamento_id": l["id"], "lote_id": lo["id"], "params": {"primeiro_vencimento": pv}}, headers=admin)
            assert r.status_code == 200, r.text
            d = r.json()
            assert set(d["composicoes"]) == {p["id"] for p in d["planos"]}
            c = next(iter(d["composicoes"].values()))
            assert c["loteadora"]["nome"] == (nm or l["proprietaria"])
            S.setdefault("lots", {})[nome] = (l["id"], lo["id"])

    def test_calc_api_invalid_day(self, admin):
        l, lots = _lot(admin, "Condomínio Unique")
        r = requests.post(f"{API}/calc", json={"loteamento_id": l["id"], "lote_id": lots[0]["id"], "params": {"dia_vencimento": 7}}, headers=admin)
        assert any("Dia de vencimento 07" in e for e in r.json()["erros"])

    @pytest.mark.skip(reason="layout antigo do PDF substituído pela rodada Orçamento impresso simplificado (test_iter106)")

    def test_orcamento_pdf_composicao(self, admin):
        p = requests.post(f"{API}/people", json={"nome": "TEST_I6 Cliente", "doc_numero": gen_cpf(), "tipos": ["cliente"], "data_nascimento": "1985-05-05"}, headers=admin)
        assert p.status_code == 200, p.text
        S["cli"] = p.json()["id"]
        lid, loid = S["lots"]["Residencial Horizontal Botânico"]
        pv = (date.today() + timedelta(days=10)).isoformat()
        o = requests.post(f"{API}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": lid, "lote_id": loid,
                                                    "cenarios": [{"nome": "TEST_I6", "params": {"primeiro_vencimento": pv, "dia_vencimento": 10}, "plano_id": "60"}]}, headers=admin)
        assert o.status_code == 200, o.text
        S["orc"] = o.json()["id"]
        pdf = requests.get(f"{API}/orcamentos/{S['orc']}/pdf", headers=admin)
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        from pypdf import PdfReader
        txt = "\n".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages)
        assert "Composição dos pagamentos" in txt
        low = txt.lower()
        assert "corretor r$" not in low and "gerente r$" not in low and "divisão" not in low
        print("orc", S["orc"], "cli", S["cli"])
