from calc import COMMON_RULES, DEFAULT_RULES, calcular


def R(m, **k):
    return {**COMMON_RULES, **DEFAULT_RULES[m], **k}


def series(res, pid):
    return next([(s["qtd"], s["valor"]) for s in p["series"]] for p in res["planos"] if p["id"] == pid)


def test_b4_botanico():
    rb = R("botanico", desconto_campanha_valor=0)
    r = calcular("botanico", {"valor_final": 149963.48}, rb, {"desconto_valor": 35000})
    assert (r["valor_final"], r["entrada"]["total"], r["saldo"]) == (114963.48, 9197.08, 105766.40)
    assert series(r, "228") == [(228, 852.56)]
    assert series(r, "anual") == [(216, 684.73), (18, 2318.87)]
    exp = {6: [3435.60, 1525.69, 1391.95, 1124.53, 3705.37], 8: [3362.50, 1493.23, 1362.33, 1094.14, 3705.37]}
    for e, v in exp.items():
        r = calcular("botanico", {"valor_final": 183702.73}, rb, {"entrada_valor": e})
        assert [series(r, x)[0][1] for x in ("60", "190", "228")] + [y for _, y in series(r, "anual")] == v


def test_c4_reserva():
    rr = R("reserva_vale")
    r = calcular("reserva_vale", {"valor_final": 294370.89}, rr, {})
    assert (r["entrada"]["total"], r["saldo"]) == (29437.09, 264933.80)
    assert series(r, "240") == [(240, 1898.07)]
    assert series(r, "baloes") == [(220, 1431.61), (20, 6555.85)]
    r = calcular("reserva_vale", {"valor_final": 179000}, rr, {})
    assert r["saldo"] == 161100.0
    assert [series(r, x) for x in ("12", "24", "240", "baloes")] == [[(12, 13425.0)], [(24, 7140.05)], [(240, 1154.17)], [(220, 870.53), (20, 3986.46)]]


def test_d1_vale_do_sol():
    r = calcular("padrao", {"valor_final": 215160}, R("padrao"), {})
    assert (r["entrada"]["total"], r["saldo"]) == (10758.0, 204402.0)
    assert series(r, "300") == [(300, 681.34)]


def test_e6_unique():
    ru = R("unique")
    casos = [
        (199990, {"plano_facil": True}, (15999.20, None, 152814.80, 178523.80, 1824.41)),
        (199990, {"plano_facil": True, "entrada_parcelas": 3}, (15999.20, 333.32, 151814.84, 180836.57, 1848.05)),
        (199990, {"plano_facil": True, "entrada_parcelas": 3, "desconto_tipo": "pct", "desconto_valor": 3}, (15699.22, 333.32, 146115.12, 174047.26, 1778.67)),
        (299990, {"prazo": 180}, (23999.20, None, 275990.80, 275990.80, 2511.65)),
        (299990, {"prazo": 180, "desconto_tipo": "pct", "desconto_valor": 3}, (23549.22, None, 267441.08, 267441.08, 2433.84)),
        (210390, {"plano_facil": True, "entrada_parcelas": 2, "entrada_valor": 10, "desconto_tipo": "pct", "desconto_valor": 10}, (30506.55, 525.98, 126616.49, 149847.16, 1531.35)),
    ]
    for v, p, (ato, pe, saldo, cap, parc) in casos:
        r = calcular("unique", {"valor_final": v}, ru, {**p, "data_base": "2026-11-10"})
        assert not r["erros"], r["erros"]
        sel = next(x for x in r["planos"] if x["id"] == ("plano_facil" if p.get("plano_facil") else "180"))
        ent = [x["parcelas"][0]["valor"] for x in r["entrada"]["partes"] if x["nome"].startswith("Parcelas")]
        assert r["entrada"]["ato"] == ato and (ent[0] if ent else None) == pe and r["saldo"] == saldo
        assert sel["capitalizacao"]["saldo_capitalizado"] == cap and sel["series"][-1] == {**sel["series"][-1], "valor": parc}


def test_unique_validacoes():
    ru = R("unique")
    r = calcular("unique", {"valor_final": 199990}, ru, {"desconto_tipo": "pct", "desconto_valor": 4, "data_base": "2026-11-10"})
    assert any("Desconto máximo" in e for e in r["erros"])
    r = calcular("unique", {"valor_final": 199990}, ru, {"entrada_valor": 2, "data_base": "2026-11-10"})
    assert any("Entrada mínima" in e for e in r["erros"])
    r = calcular("unique", {"valor_final": 199990}, ru, {"entrada_parcelas": 2, "urba_avista": False, "desconto_tipo": "pct", "desconto_valor": 3, "data_base": "2026-11-10"})
    assert any("à vista" in e for e in r["erros"])
