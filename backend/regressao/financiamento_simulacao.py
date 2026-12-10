"""Regressão – simulação mostra a data do 1º pagamento do financiamento: mês seguinte à última parcela da entrada, mesmo dia, editável."""
import sys
sys.path.insert(0, "/app/backend")
import calc
from datas_proposta import datas_simulacao

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def sim(motor, p):
    lot = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 300000.0, "valor_final": 300000.0, "_loteadora": None}
    regras = dict(calc.DEFAULT_RULES[motor])
    return datas_simulacao(calc.calcular(motor, lot, regras, {"data_base": "2026-12-10", **p}), {"data_base": "2026-12-10", **p}, regras)


async def main():
    r = sim("botanico", {})
    chk("Botânico entrada à vista (ato 10/12/2026): financiamento 10/01/2027", r.get("data_financiamento") == "10/01/2027", r.get("data_financiamento"))
    r = sim("botanico", {"parc_loteadora_qtd": 6, "dia_vencimento": 10})
    ult = r.get("ultima_entrada")
    chk("Botânico GrupoCap em 6: última parcela da entrada 10/05/2027", ult == "10/05/2027", ult)
    chk("Botânico GrupoCap em 6: financiamento no mês seguinte, mesmo dia (10/06/2027)", r.get("data_financiamento") == "10/06/2027", r.get("data_financiamento"))
    chk("série mensal do plano começa na data do financiamento", all(pl["series"][0]["inicio"] == "10/06/2027" for pl in r["planos"]), [pl["series"][0]["inicio"] for pl in r["planos"]])
    r = sim("botanico", {"parc_loteadora_qtd": 6, "dia_vencimento": 10, "data_financiamento": "2027-08-10"})
    chk("data editada vale (10/08/2027) e a sugerida segue 10/06/2027", r.get("data_financiamento") == "10/08/2027" and r.get("data_financiamento_sugerida") == "10/06/2027" and not r["erros"], (r.get("data_financiamento"), r["erros"]))
    r = sim("botanico", {"parc_loteadora_qtd": 6, "dia_vencimento": 10, "data_financiamento": "2027-03-10"})
    chk("data editada antes do fim da entrada dá erro", any("posterior à última parcela" in e for e in r["erros"]), r["erros"])
    for m in ("unique", "reserva_vale", "padrao"):
        r = sim(m, {})
        chk(f"{m}: simulação traz a data do financiamento", bool(r.get("data_financiamento")) and not r["erros"], (r.get("data_financiamento"), r["erros"]))
    print("OK", len(OK))
    print("FALHAS", FAIL)
