"""Regressão – Unique: nas parcelas editáveis do fim da simulação, o valor da entrada não pode ficar menor que o Ato Urba."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


LOT = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 200000.0, "valor_final": 200000.0, "_loteadora": None}
BASE = {"data_base": "2026-12-10", "entrada_tipo": "pct", "entrada_valor": 4, "entrada_parcelas": 0, "primeiro_vencimento": "2027-01-15", "dia_vencimento": 15}
MSG = "não pode ser menor que o Ato Urba"


def sim(*valores, **p):
    datas = ["2026-12-10", "2027-01-15", "2027-02-15"]
    ps = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(valores, datas)]
    return calc.calcular("unique", LOT, dict(calc.DEFAULT_RULES["unique"]), {**BASE, **p, **({"parcelas_lot": ps} if ps else {})})


def critica(r):
    return any(MSG in e for e in r["erros"]) and any(MSG in e for e in r["erros_parcelas"])


async def main():
    r = sim()
    chk("Ato Urba de 4% = R$ 8.000,00 sem edição não dá erro", r["entrada"]["urba"] == 8000 and not r["erros"], r["erros"])
    chk("valor igual ao Ato Urba é aceito", not sim(8000)["erros"], sim(8000)["erros"])
    chk("valor menor que o Ato Urba é criticado", critica(sim(7000)), sim(7000)["erros"])
    chk("1 centavo a menos é criticado", critica(sim(7999.99)), sim(7999.99)["erros"])
    r = sim(4000, 4000)
    chk("dividir o Ato Urba (soma certa, 1ª menor) é criticado", critica(r), r["erros"])
    r = sim(9000)
    chk("valor maior: segue a crítica da soma, não a do Ato Urba", r["erros"] and not critica(r), r["erros"])
    # entrada parcelada: as parcelas são a diferença até 3%, menores que o Ato por natureza
    r = sim(2000, 2000, entrada_valor=1, entrada_parcelas=2)
    chk("parcelas da diferença (Ato abaixo de 3%) não são comparadas com o Ato Urba", not r["erros"], r["erros"])
    print("OK", len(OK))
    print("FALHAS", FAIL)
