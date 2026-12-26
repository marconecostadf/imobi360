"""Regressão – desconto do corretor SOMA com o desconto da construtora (campanha/promoção); o corretor segue limitado ao % do produto."""
import sys
sys.path.insert(0, "/app/backend")
import calc

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    lot = {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": 300000.0, "valor_final": 300000.0}
    hoje = "2026-12-10"
    # campanha da tabela (Black Friday R$ 35.000) + corretor 2% (R$ 6.000)
    regras = {**calc.DEFAULT_RULES["botanico"], "limite_desconto_corretor_pct": 2}
    r = calc.calcular("botanico", lot, regras, {"data_base": hoje, "desconto_tipo": "pct", "desconto_valor": 2})
    chk("campanha + corretor: valor final = 300.000 − 35.000 − 6.000", abs(r["valor_final"] - 259000) < 0.01, r["valor_final"])
    chk("campanha + corretor: desconto total ao cliente 41.000", r["desconto_cliente_total"] == 41000 and r["desconto_construtora"] == 35000 and r["desconto_corretor"] == 6000, r.get("desconto_cliente_total"))
    chk("limite do corretor 2% = 6.000; máximo ao cliente 41.000", r["desconto_corretor_max"] == 6000 and r["desconto_cliente_max"] == 41000)
    chk("2% dentro do limite: sem aprovação", not r["desconto_acima_limite"])
    chk("3% passa do limite do produto", calc.calcular("botanico", lot, regras, {"data_base": hoje, "desconto_tipo": "pct", "desconto_valor": 3})["desconto_acima_limite"])
    # promoção do produto (R$ 35.000) + máximo do corretor 2%: antes valia só o maior, agora soma
    promo = {"ativa": True, "nome": "Black Friday", "tipo": "valor", "valor": 35000, "inicio": "2026-12-01", "fim": "2026-12-31"}
    regras = {**regras, "desconto_campanha_valor": 0, "promocao": promo, "desconto_max_corretor": {"tipo": "pct", "valor": 2}}
    r = calc.calcular("botanico", lot, regras, {"data_base": hoje, "desconto_tipo": "valor", "desconto_valor": 6000})
    chk("promoção + corretor: somam (259.000)", abs(r["valor_final"] - 259000) < 0.01, r["valor_final"])
    chk("promoção + corretor: sem aviso 'vale só o maior'", not any("maior" in a for a in r["alertas"]), r["alertas"])
    chk("promoção + corretor: corretor dentro do máximo, sem bloqueio", not r["desconto_acima_limite"])
    r = calc.calcular("botanico", lot, regras, {"data_base": hoje, "desconto_tipo": "valor", "desconto_valor": 40000})
    chk("corretor acima do máximo do produto: pede aprovação mesmo com promoção", r["desconto_acima_limite"])
    r = calc.calcular("botanico", lot, regras, {"data_base": hoje, "desconto_tipo": "pct", "desconto_valor": 2, "aplicar_desconto_tabela": False})
    chk("desconto de tabela desligado: só o corretor", abs(r["valor_final"] - 294000) < 0.01 and r["desconto_construtora"] == 0, r["valor_final"])
    # só o desconto de tabela, ou o corretor exatamente no limite: nunca acusa excesso (arredondamento em centavos)
    promo_max = {**regras, "promocao": {**promo, "inicio": "2026-12-01", "fim": "2026-12-31"}}
    campanha = {**calc.DEFAULT_RULES["botanico"], "limite_desconto_corretor_pct": 2}
    falsos, passou = [], []
    for nome, rg in (("campanha", campanha), ("promoção", promo_max)):
        for k in range(200):
            v = round(150000 + k * 1234.57, 2)
            lt = {**lot, "valor_tabela": v, "valor_final": v}
            for p in ({}, {"desconto_tipo": "pct", "desconto_valor": "2"}, {"desconto_tipo": "valor", "desconto_valor": calc.r2(v * 0.02)}):
                if calc.calcular("botanico", lt, rg, {"data_base": hoje, **p})["desconto_acima_limite"]:
                    falsos.append((nome, v, p))
            if not calc.calcular("botanico", lt, rg, {"data_base": hoje, "desconto_tipo": "valor", "desconto_valor": calc.r2(v * 0.02) + 0.05})["desconto_acima_limite"]:
                passou.append((nome, v))
    chk("só desconto de tabela ou 2% exato: sem aviso de limite", not falsos, falsos[:3])
    chk("5 centavos acima do limite: avisa", not passou, passou[:3])
    r = calc.calcular("botanico", lot, promo_max, {"data_base": hoje, "desconto_tipo": "valor", "desconto_valor": 35000})
    msg = calc.msg_desconto_acima(r)
    chk("valor da tabela digitado no campo do corretor: aviso explica que já entra sozinho", r["desconto_acima_limite"] and "R$ 35.000,00) já entra sozinho" in msg, msg)
    # limite zerado no produto: qualquer desconto do corretor precisa de aprovação
    lim = calc.limite_corretor
    chk("limite: % do produto, valor em R$ e zerado", lim({"desconto_max_corretor": {"tipo": "pct", "valor": 3}, "limite_desconto_corretor_pct": 2}) == ("pct", 3.0)
        and lim({"limite_desconto_corretor_pct": 2}) == ("pct", 2.0) and lim({"desconto_max_corretor": {"tipo": "valor", "valor": 0}, "limite_desconto_corretor_pct": 2}) == ("valor", 0.0))
    zero = {**calc.DEFAULT_RULES["botanico"], "limite_desconto_corretor_pct": 0, "desconto_max_corretor": {"tipo": "pct", "valor": 0}}
    chk("limite zerado sem desconto: segue normal", not calc.calcular("botanico", lot, zero, {"data_base": hoje})["desconto_acima_limite"])
    chk("limite zerado com desconto: acima do limite", calc.calcular("botanico", lot, zero, {"data_base": hoje, "desconto_tipo": "valor", "desconto_valor": 100})["desconto_acima_limite"])
    print("OK", len(OK))
    print("FALHAS", FAIL)
