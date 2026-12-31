"""Regressão – simulação fora das regras do produto: crítica que o gerente pode autorizar x erro de preenchimento."""
import sys
sys.path.insert(0, "/app/backend")
import calc
from datas_proposta import datas_simulacao
from routes_comercial import exigir_aprovacao

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


LOT = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 200000.0, "valor_final": 200000.0, "_loteadora": None}
SEM = {"role": "CORRETOR", "permissions": ["orcamento.criar"]}
COM = {"role": "CORRETOR", "permissions": ["orcamento.criar", "orcamento.autorizar"]}


def sim(motor, user=SEM, regras=None, **p):
    r = {**calc.DEFAULT_RULES[motor], **(regras or {})}
    p = {"data_base": "2026-12-10", **p}
    return exigir_aprovacao(datas_simulacao(calc.calcular(motor, LOT, r, p), p, r), user)


def pede(r, trecho):
    return r["desconto_requer_aprovacao"] and not r["erros"] and any(trecho in a for a in r["avisos_aprovacao"])


async def main():
    U = {"entrada_tipo": "pct", "entrada_valor": 4, "entrada_parcelas": 0, "primeiro_vencimento": "2027-01-15", "dia_vencimento": 15}
    r = sim("unique", **U)
    chk("dentro das regras: não pede", not r["desconto_requer_aprovacao"] and not r["erros"], r["erros"])
    r = sim("botanico", entrada_tipo="pct", entrada_valor=5)
    chk("entrada abaixo do mínimo pede autorização", pede(r, "Entrada mínima"), r)
    r = sim("botanico", COM, entrada_tipo="pct", entrada_valor=5)
    chk("quem tem a função não pede, mas a crítica fica registrada", not r["desconto_requer_aprovacao"] and not r["erros"] and r["criticas"], r["erros"])
    r = sim("botanico", entrada_tipo="pct", entrada_valor=3)
    chk("entrada menor que a intermediação: a conta não fecha, ninguém autoriza", any("cobrir" in e for e in r["erros"]), r["erros"])
    r = sim("botanico", prazo_direto=300)
    chk("prazo acima do máximo pede e já mostra o plano pedido", pede(r, "Prazo máximo") and any(p["id"] == "300" for p in r["planos"]), r["erros"])
    r = sim("botanico", parc_loteadora_qtd=8)
    chk("8 parcelas da entrada: pede e calcula com 8", pede(r, "informe de 1 a 6") and len(r["entrada"]["partes"][0]["parcelas"]) == 8, r["erros"])
    chk("parcela negativa segue erro", sim("botanico", parc_loteadora_qtd=-1)["erros"])
    ps = [{"valor": 4000, "vencimento": "2026-12-10", "editada": True}, {"valor": 4000, "vencimento": "2027-01-15"}]
    chk("Ato Urba dividido (soma certa) pede", pede(sim("unique", **U, parcelas_lot=ps), "Ato Urba"))
    r = sim("unique", **U, parcelas_lot=ps[:1])
    chk("Ato Urba menor sem dividir o resto: soma não fecha, erro", any("difere" in e for e in r["erros"]), r["erros"])
    ps2 = [{**ps[0], "valor": 8000 / 2}, {**ps[1], "vencimento": "2027-01-17", "data_ajustada": True}]
    chk("dia fora dos permitidos pede", pede(sim("unique", **U, parcelas_lot=ps2), "dia não permitido"))
    r = sim("unique", **U, parcelas_lot=[ps[0], {"valor": 4000, "vencimento": "2026-12-01"}])
    chk("datas fora de ordem seguem erro", any("ordem crescente" in e for e in r["erros"]), r["erros"])
    chk("financiamento em dia não permitido pede", pede(sim("unique", **U, data_financiamento="2027-03-17"), "Dia não permitido"))
    B = {**U, "entrada_valor": 2, "entrada_parcelas": 2, "urba_avista": True}
    r = sim("unique", **B)
    chk("Unique, Ato 2% sem marcar à mão: sem desconto e sem pedido", r["desconto_total"] == 0 and not r["criticas"], r["criticas"])
    r = sim("unique", **B, desconto_abaixo_min=True)
    chk("Unique, Ato 2% com desconto marcado: menor faixa (3%) e pede", r["desconto_total"] == 6000 and pede(r, "Desconto Urba de 3,00%"), (r["desconto_total"], r["erros"]))
    r = sim("unique", **{**B, "entrada_valor": 4, "entrada_parcelas": 0}, desconto_abaixo_min=True)
    chk("Unique, Ato 4%: a marca não muda a faixa normal", r["desconto_total"] == 8000 and not r["criticas"], r["criticas"])
    D = {**U, "urba_avista": True, "desconto_especial": True}
    r = sim("unique", **D, desconto_especial_valor="5000")
    chk("Unique, desconto especial em R$ entra no lugar do automático e pede", (r["desconto_automatico"], r["desconto_especial"], r["desconto_total"], r["valor_final"]) == (0, 5000, 5000, 195000) and pede(r, "Desconto especial de R$ 5.000,00"), (r["desconto_total"], r["erros"]))
    chk("Unique, desconto especial: comissão e saldo sobre o valor com desconto", r["entrada"]["comissao"] == 9750 and r["saldo"] == 200000 - 5000 - 8000 - 9750, r["saldo"])
    r = sim("unique", **{**D, "entrada_valor": 2, "entrada_parcelas": 2}, desconto_especial_tipo="pct", desconto_especial_valor="2,5")
    chk("Unique, desconto especial em % com entrada menor que o padrão", r["desconto_total"] == 5000 and len(r["criticas"]) == 1 and pede(r, "Ato Urba de 2,00%"), (r["desconto_total"], r["criticas"]))
    chk("Unique, desconto especial: quem tem a função não pede", not sim("unique", COM, **D, desconto_especial_valor=5000)["desconto_requer_aprovacao"])
    ESP = {"role": "CORRETOR", "permissions": ["orcamento.criar", "desconto.especial"]}
    r = sim("unique", ESP, **D, desconto_especial_valor=5000)
    chk("Unique, corretor autorizado no desconto especial: não pede e fica o alerta", not r["desconto_requer_aprovacao"] and not r["erros"] and r["criticas"] and r["desconto_especial_livre"], r["avisos_aprovacao"])
    r = sim("unique", ESP, **{**D, "entrada_valor": 0.5, "entrada_parcelas": 2}, desconto_especial_valor=5000)
    chk("Unique, autorizado só no desconto especial: outra crítica continua pedindo", pede(r, "Ato Urba mínimo") and not any("especial" in a for a in r["avisos_aprovacao"]), r["avisos_aprovacao"])
    r = sim("unique", **{**D, "desconto_especial": False}, desconto_especial_valor=5000)
    chk("Unique, desconto especial desligado ou vazio não muda nada", r["desconto_total"] == 8000 and not r["criticas"] and not sim("unique", **D)["criticas"], r["criticas"])
    chk("Unique, desconto especial negativo ou maior que o lote é erro", all(sim("unique", **D, desconto_especial_valor=v)["erros"] for v in (-1, 200000, 199000)))
    k = lambda v, **x: sim("unique", **{**D, **x}, desconto_especial_valor=v)["criticas"][0]["chave"]  # noqa: E731
    chk("Unique, desconto especial: autorização só para o valor aprovado", k(5000) == k("5000") != k(5001) and k(5000) != k(5000, entrada_valor=5))
    c = lambda v: sim("botanico", entrada_tipo="pct", entrada_valor=v)["criticas"][0]["chave"]  # noqa: E731
    chk("a autorização vale só para o valor aprovado", c(5) == c(5) and c(5) != c(5.5))
    r = sim("botanico", desconto_tipo="pct", desconto_valor=3)
    chk("desconto acima do limite continua pedindo", r["desconto_requer_aprovacao"] and "extrapolou" in r["desconto_aviso"])
    chk("desconto acima do limite: quem tem a função não pede", not sim("botanico", COM, desconto_tipo="pct", desconto_valor=3)["desconto_requer_aprovacao"])
    print("OK", len(OK))
    print("FALHAS", FAIL)
