"""Regressão – Unique: datas das parcelas da imobiliária seguem as da Urba, mas a data ajustada à mão é mantida."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


LOT = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 199990.0, "valor_final": 199990.0, "_loteadora": None}
BASE = {"data_base": "2026-12-10", "entrada_tipo": "pct", "entrada_valor": 4, "entrada_parcelas": 3, "primeiro_vencimento": "2026-12-15", "dia_vencimento": 15}


def sim(**p):
    return calc.calcular("unique", LOT, {**calc.DEFAULT_RULES["unique"], "dias_vencimento": [6, 8, 9, 15, 20, 25]}, {**BASE, **p})


def imob(r):
    return next(x for x in r["entrada"]["partes"] if calc.is_imob(x.get("nome"), calc.DEFAULT_RULES["unique"]))


def split(v, n):
    c = round(v * 100)
    out = [c // n] * n
    out[-1] += c - (c // n) * n
    return [x / 100 for x in out]


async def main():
    b = sim()
    vals = split(imob(b)["valor"], 3)
    pi = [{"valor": v, "vencimento": d, "editada": True} for v, d in zip(vals, ["2026-12-10", "2027-01-10", "2027-02-10"])]
    r = sim(parcelas_imob=pi)
    datas = [x["vencimento"] for x in imob(r)["parcelas"]]
    chk("sem ajuste: imobiliária nas datas da Urba", datas == ["15/12/2026", "15/01/2027", "15/02/2027"] and imob(r).get("datas_urba"), (datas, r["erros"]))
    pi[1] = {**pi[1], "vencimento": "2027-01-20", "data_ajustada": True}
    r = sim(parcelas_imob=pi)
    datas = [x["vencimento"] for x in imob(r)["parcelas"]]
    chk("data ajustada à mão é mantida (20/01/2027) e as outras seguem a Urba", datas == ["15/12/2026", "20/01/2027", "15/02/2027"] and not r["erros"], (datas, r["erros"]))
    lst = [x["vencimento"] for x in r["entrada"]["quadro"]["parcelas"]["lista"]]
    chk("quadro mostra a parcela da imobiliária na data ajustada", "20/01/2027" in lst, lst)
    # mudou a 1ª: as seguintes (data_seguida) ficam no mesmo dia mês a mês e o financiamento vem no mês seguinte
    seg = [{**x, "vencimento": d, "data_ajustada": k == 0, "data_seguida": k > 0} for k, (x, d) in enumerate(zip(pi, ["2027-01-20", "2027-02-20", "2027-03-20"]))]
    r = sim(parcelas_imob=seg)
    datas = [x["vencimento"] for x in imob(r)["parcelas"]]
    chk("seguintes no mesmo dia em meses consecutivos", datas == ["20/01/2027", "20/02/2027", "20/03/2027"] and not r["erros"], (datas, r["erros"]))
    import datas_proposta
    lot = [{"valor": x["valor"], "vencimento": d, "data_ajustada": k == 0, "data_seguida": k > 0} for k, (x, d) in enumerate(zip(calc.parte_loteadora(sim()["entrada"]["partes"], calc.DEFAULT_RULES["unique"])["parcelas"], ["2027-01-09", "2027-02-09", "2027-03-09"]))]
    pr = {**BASE, "dia_vencimento": "", "primeiro_vencimento": "", "parcelas_lot": lot}
    r = datas_proposta.datas_simulacao(sim(**pr), pr, calc.DEFAULT_RULES["unique"])
    chk("financiamento segue o novo dia no mês seguinte à última parcela", r.get("data_financiamento") == "09/04/2027" and not r["erros"], (r.get("data_financiamento"), r["erros"]))
    # Ato Imob não mexido continua no ato quando outra parcela muda de data
    ai = {"parcelar_imob": True, "ato_imob_tipo": "valor", "ato_imob_valor": 2000}
    b = imob(sim(**ai))["parcelas"]
    chk("cenário com Ato Imob", b[0].get("serie") == "ato_imob" and len(b) > 2, b)
    if b[0].get("serie") == "ato_imob":
        ps = [{"valor": x["valor"], "vencimento": "-".join(reversed(x["vencimento"].split("/")))} for x in b]
        ps[1].update(vencimento="2027-01-08", data_ajustada=True)
        for k, x in enumerate(ps[2:], 2):
            x.update(vencimento=f"2027-{k:02d}-08", data_seguida=True)
        r = sim(**ai, parcelas_imob=ps)
        datas = [x["vencimento"] for x in imob(r)["parcelas"]]
        chk("Ato Imob continua na data do ato", datas[:3] == ["10/12/2026", "08/01/2027", "08/02/2027"] and not r["erros"], (datas, r["erros"]))
    print("OK", len(OK))
    print("FALHAS", FAIL)
