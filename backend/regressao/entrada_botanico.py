"""Regressão BOTÂNICO – entrada: parcelas de 1 a 6 (GRUPOCAP e intermediação, também no parcelamento manual)."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    regras = {**calc.DEFAULT_RULES["botanico"], "max_parc_intermediacao": 8}  # regra salva antiga (8) também fica limitada a 6
    lot = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 200000.0, "valor_final": 200000.0}
    c = lambda **p: calc.calcular("botanico", lot, regras, {"data_base": "2026-11-30", **p})  # noqa: E731
    r = c(parc_loteadora_qtd=6, parc_inter_qtd=6)
    chk("6 parcelas GRUPOCAP e 6 da intermediação: sem erro", not r["erros"] and [len(x["parcelas"]) for x in r["entrada"]["partes"]] == [6, 6], r["erros"])
    chk("7 parcelas GRUPOCAP: erro 'informe de 1 a 6'", "Parcelas da GRUPOCAP: informe de 1 a 6." in c(parc_loteadora_qtd=7)["erros"])
    chk("8 parcelas da intermediação: erro (antes aceitava)", "Parcelas da intermediação: informe de 1 a 6." in c(parc_inter_qtd=8)["erros"])
    chk("parcela negativa: erro", "Parcelas da GRUPOCAP: informe de 1 a 6." in c(parc_loteadora_qtd=-1)["erros"])
    chk("vazio ou 0 = 1 parcela, sem erro", not c(parc_loteadora_qtd="", parc_inter_qtd=0)["erros"])
    r = c()
    imob = next(x for x in r["entrada"]["partes"] if calc.is_imob(x["nome"], regras))
    v = round(imob["valor"] / 7, 2)
    ps = [{"valor": v, "vencimento": "30/12/2026"} for _ in range(6)] + [{"valor": round(imob["valor"] - v * 6, 2), "vencimento": "30/12/2026"}]
    chk("parcelamento manual com 7 parcelas no Botânico: erro", any("no máximo 6" in e for e in c(parcelas_imob=ps)["erros"]))
    chk("DEFAULT_RULES Botânico: intermediação até 6", calc.DEFAULT_RULES["botanico"]["max_parc_intermediacao"] == 6)
    print("OK", len(OK))
    print("FALHAS", FAIL)
