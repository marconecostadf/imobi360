"""Regressão – % de entrada já trazido na simulação: com um só % no produto (ex.: Botânico 6%) vem esse, fixo, e não um % deduzido da tabela impressa (5,4%)."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    hoje = "2026-12-10"
    # tabela impressa com entrada em outra base: 17.010 / 315.000 = 5,4%
    lot = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 350000.0, "valor_final": 350000.0, "planos_impressos": {"entrada": 17010.0}}
    base = calc.DEFAULT_RULES["botanico"]
    for at in ([6], ["6"], [6.0]):
        r = calc.calcular("botanico", lot, {**base, "atalhos_entrada": at}, {"data_base": hoje})
        chk(f"um só % ({at!r}): traz 6, não 5,4", r["entrada_pct_tabela"] == 6, r["entrada_pct_tabela"])
    r = calc.calcular("botanico", lot, {**base, "atalhos_entrada": [6]}, {"data_base": hoje, "desconto_tipo": "pct", "desconto_valor": 2})
    chk("um só %: desconto do corretor não muda o % trazido", r["entrada_pct_tabela"] == 6, r["entrada_pct_tabela"])
    r = calc.calcular("botanico", lot, {**base, "atalhos_entrada": [6, 8], "entrada_padrao_pct": 8}, {"data_base": hoje})
    chk("6% e 8%, tabela fora dos dois: usa o padrão 8", r["entrada_pct_tabela"] == 8, r["entrada_pct_tabela"])
    lot6 = {**lot, "planos_impressos": {"entrada": 18900.0}}  # 6% de 315.000
    r = calc.calcular("botanico", lot6, {**base, "atalhos_entrada": [6, 8]}, {"data_base": hoje, "desconto_tipo": "pct", "desconto_valor": 2})
    chk("6% e 8%, tabela 6% com desconto do corretor: 6 (não 6,14)", r["entrada_pct_tabela"] == 6, r["entrada_pct_tabela"])
    print("OK", len(OK))
    print("FALHAS", FAIL)
