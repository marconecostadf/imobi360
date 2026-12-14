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
    return calc.calcular("unique", LOT, dict(calc.DEFAULT_RULES["unique"]), {**BASE, **p})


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
    print("OK", len(OK))
    print("FALHAS", FAIL)
