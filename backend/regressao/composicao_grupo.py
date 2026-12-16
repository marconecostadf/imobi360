"""Regressão – Composição dos pagamentos: parcelas da mesma parte num grupo só ("4 × valor"), com as datas abaixo.
A última parcela que difere só pelos centavos do arredondamento entra no grupo como "última"."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


LOT = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 199990.0, "valor_final": 199990.0, "_loteadora": None}


async def main():
    p = {"data_base": "2026-12-10", "entrada_tipo": "pct", "entrada_valor": 8, "parc_inter_qtd": 4, "parc_loteadora_qtd": 4,
         "primeiro_vencimento": "2026-12-18", "dia_vencimento": 18}
    r = calc.calcular("botanico", LOT, dict(calc.DEFAULT_RULES["botanico"]), p)
    c = r["composicoes"][r["planos"][0]["id"]]
    im = c["imobiliaria"]["itens"]
    parte = next(x for x in r["entrada"]["partes"] if calc.is_imob(x.get("nome"), calc.DEFAULT_RULES["botanico"]))
    chk("imobiliária em um item só (4 parcelas)", len(im) == 1 and im[0]["qtd"] == 4, im)
    chk("datas das 4 parcelas no item", len(im[0].get("datas") or []) == 4 and im[0]["datas"] == [x["vencimento"] for x in parte["parcelas"]], im)
    chk("total do item = soma das parcelas", abs(im[0]["total"] - sum(x["valor"] for x in parte["parcelas"])) < 0.005, im)
    chk("subtotal da imobiliária = soma da parte", abs(c["imobiliaria"]["subtotal"] - parte["valor"]) < 0.005, (c["imobiliaria"]["subtotal"], parte["valor"]))
    lt = [x for x in c["loteadora"]["itens"] if x["descricao"] == parte["nome"] or "GRUPOCAP" in x["descricao"]]
    chk("GrupoCap também em um item só", len(lt) == 1 and lt[0]["qtd"] == 4, lt)
    print("OK", len(OK))
    print("FALHAS", FAIL)
