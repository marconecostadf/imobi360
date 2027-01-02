"""Regressão – valor informado com o lote escolhido (params.valor_calculo): base de toda a conta; menor que o lote conta no limite de desconto."""
import sys
sys.path.insert(0, "/app/backend")
import calc
from routes_comercial import exigir_aprovacao

OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


SEM = {"role": "CORRETOR", "permissions": ["orcamento.criar"]}
ESP = {"role": "CORRETOR", "permissions": ["orcamento.criar", "desconto.especial"]}
COM = {"role": "CORRETOR", "permissions": ["orcamento.criar", "orcamento.autorizar"]}


def lote(v=300000.0, **x):
    return {"id": "TEST_lot", "quadra": "1", "lote": "1", "area": 200, "valor_tabela": v, "valor_final": v, **x}


def sim(motor, v=None, user=SEM, lot=None, **p):
    r = {**calc.DEFAULT_RULES[motor], "limite_desconto_corretor_pct": 2}
    return exigir_aprovacao(calc.calcular(motor, lot or lote(), r, {"data_base": "2026-12-10", **p, **({"valor_calculo": v} if v is not None else {})}), user)


CONTA = ("valor_base", "valor_final", "desconto_total", "saldo", "entrada", "planos", "composicoes", "entrada_pct_tabela")


async def main():
    extra = {"unique": {"entrada_tipo": "pct", "entrada_valor": 4, "urba_avista": True, "plano_facil": True}, "botanico": {"parc_loteadora_qtd": 3, "parc_inter_qtd": 2}}
    for m in ("botanico", "reserva_vale", "padrao", "unique"):
        for v in (320000, 297000):
            a, b = sim(m, v, **extra.get(m, {})), sim(m, lot=lote(float(v)), **extra.get(m, {}))
            dif = [k for k in CONTA if a.get(k) != b.get(k)]
            chk(f"{m}: valor informado {v} dá a mesma conta de um lote com esse valor", not dif, dif)
            chk(f"{m}: mostra valor do lote e diferença ({v})", (a["valor_lote"], a["valor_calculo"], a["diferenca_valor"]) == (300000, v, v - 300000), a["diferenca_valor"])
        a, b = sim(m, 300000, **extra.get(m, {})), sim(m, **extra.get(m, {}))
        chk(f"{m}: igual ao valor do lote não muda nada", a == b and a["valor_calculo"] is None)
        chk(f"{m}: valor maior não pede autorização", not sim(m, 320000, **extra.get(m, {}))["desconto_requer_aprovacao"])
    chk("aceita valor em texto", sim("botanico", "320.000,00")["valor_base"] == 320000)
    chk("zero ou negativo é erro", sim("botanico", 0)["erros"] and sim("botanico", -5)["erros"])
    # desconto impresso na tabela: o valor informado compara com o valor final do lote
    r = sim("padrao", 290000, lot={**lote(), "valor_tabela": 310000.0, "desconto_tabela": 10000.0})
    chk("tabela com desconto impresso: diferença contra o valor final", r["diferenca_valor"] == -10000 and r["valor_final"] == 290000 and not r["descontos_tabela"], r["valor_final"])
    # menor que o lote: conta no limite do corretor (2% de 300.000 = 6.000), sobre o valor do lote
    chk("6.000 abaixo (limite exato): não pede", not sim("botanico", 294000)["desconto_requer_aprovacao"])
    r = sim("botanico", 293999)
    chk("6.001 abaixo: pede autorização e explica", r["desconto_requer_aprovacao"] and "abaixo do valor do lote" in r["desconto_aviso"], r["desconto_aviso"])
    r = sim("botanico", 296000, desconto_tipo="valor", desconto_valor=3000)
    chk("4.000 abaixo + 3.000 digitados: soma e pede", r["desconto_requer_aprovacao"] and r["desconto_limite_valor"] == 7000 and "R$ 7.000,00" in r["desconto_aviso"], r["desconto_aviso"])
    chk("4.000 abaixo + 2.000 digitados: no limite, não pede", not sim("botanico", 296000, desconto_tipo="valor", desconto_valor=2000)["desconto_requer_aprovacao"])
    chk("desconto do corretor mostrado continua só o digitado", r["desconto_corretor"] == 3000)
    chk("quem autoriza não pede", not sim("botanico", 250000, COM)["desconto_requer_aprovacao"])
    # Unique: qualquer valor menor segue a regra do desconto especial
    r = sim("unique", 299000)
    chk("Unique, valor menor pede autorização", r["desconto_requer_aprovacao"] and not r["erros"], r["erros"])
    chk("Unique, corretor com desconto especial liberado não pede", not sim("unique", 299000, ESP)["desconto_requer_aprovacao"])
    k = lambda v: sim("unique", v)["criticas"][0]["chave"]  # noqa: E731
    chk("Unique, autorização só para o valor aprovado", k(299000) == k("299000.00") != k(298000))
    # Casas do Vale: o valor vem do modelo da casa
    base = sim("casas_vale")
    r = sim("casas_vale", base["valor_lote"] + 10000)
    chk("Casas do Vale: valor informado no lugar do valor do modelo", r["valor_base"] == base["valor_base"] + 10000 and r["diferenca_valor"] == 10000, r["valor_base"])
    chk("Casas do Vale: 3% abaixo pede", sim("casas_vale", calc.r2(base["valor_lote"] * 0.97))["desconto_requer_aprovacao"] and not sim("casas_vale", calc.r2(base["valor_lote"] * 0.985))["desconto_requer_aprovacao"])
    print("OK", len(OK))
    print("FALHAS", FAIL)
