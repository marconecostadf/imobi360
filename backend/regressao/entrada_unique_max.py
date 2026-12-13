"""Regressão UNIQUE – prazo máximo da entrada parcelada vem do cadastro do produto (0 = sem limite)."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    lot = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 185400.0, "valor_final": 185400.0}
    c = lambda mx, **p: calc.calcular("unique", lot, {**calc.DEFAULT_RULES["unique"], "max_parc_entrada": mx}, {"data_base": "2026-12-13", "urba_avista": True, **p})  # noqa: E731
    chk("padrão do cadastro = 0 (sem limite)", calc.DEFAULT_RULES["unique"]["max_parc_entrada"] == 0)
    chk("sem limite: 30 parcelas sem erro", not c(0, entrada_parcelas=30)["erros"], c(0, entrada_parcelas=30)["erros"])
    chk("máximo 6: 6 parcelas sem erro", not c(6, entrada_parcelas=6)["erros"])
    chk("máximo 6: 7 parcelas dá erro", "Parcelas da entrada: no máximo 6 (cadastro do produto)." in c(6, entrada_parcelas=7)["erros"])
    r = c(0)
    chk("caso padrão (ato 3%, à vista, 180×) = R$ 1.504,16", next(p for p in r["planos"] if p["id"] == "180")["series"][0]["valor"] == 1504.16)
    print("OK", len(OK))
    print("FALHAS", FAIL)
