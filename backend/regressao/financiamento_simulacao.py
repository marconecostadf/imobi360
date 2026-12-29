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
    # Unique com entrada no ato: nenhum mês vazio entre ato, Plano Fácil e financiamento (dia 06 cai a menos de 30 dias do ato)
    ato = {"data_base": "2026-12-29", "dia_vencimento": 6}
    r = sim("unique", {**ato, "plano_facil": True})
    ini = {tuple(s["inicio"] for s in pl["series"]) for pl in r["planos"]}
    chk("Unique Plano Fácil 01/2027 a 12/2028: financiamento em 06/01/2029, sem pular janeiro", ini == {("06/01/2027", "06/01/2029")}, ini)
    r = sim("unique", ato)
    ini = {pl["series"][0]["inicio"] for pl in r["planos"]}
    chk("Unique plano normal, ato 29/12/2026: financiamento em 06/01/2027", ini == {"06/01/2027"}, ini)
    r = sim("unique", {**ato, "plano_facil": True, "primeiro_vencimento": "2027-03-06"})
    ini = {tuple(s["inicio"] for s in pl["series"]) for pl in r["planos"]}
    chk("Unique 1º vencimento digitado (06/03/2027): Plano Fácil começa nele e o financiamento logo depois", ini == {("06/03/2027", "06/03/2029")}, ini)
    r = sim("unique", {**ato, "primeiro_vencimento": "2027-03-06"})
    chk("Unique plano normal respeita o 1º vencimento digitado", r.get("data_financiamento") == "06/03/2027", r.get("data_financiamento"))
    print("OK", len(OK))
    print("FALHAS", FAIL)
