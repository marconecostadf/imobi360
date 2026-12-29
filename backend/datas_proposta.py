"""Emissão da proposta: datas orientadas pelo DIA DE VENCIMENTO e DATA DO 1º PAGAMENTO DO FINANCIAMENTO (só datas; valores intactos)."""
from calc import parse_date, fmt_d, vm


def _meses(a, b):
    return (b.year - a.year) * 12 + b.month - a.month


def _dia_ajustado(partes, dias):
    """Dia da data que o usuário mudou à mão e que a última parcela da entrada acompanha (None = nada mudado)."""
    com = [pa["parcelas"] for pa in partes if pa.get("parcelas") and parse_date(pa["parcelas"][-1].get("vencimento"))]
    if not com:
        return None
    ps = max(com, key=lambda l: (parse_date(l[-1]["vencimento"]), bool(l[-1].get("data_ajustada") or l[-1].get("data_seguida"))))
    ult = ps[-1]
    if not (ult.get("data_ajustada") or ult.get("data_seguida")):
        return None
    d = parse_date(next((x for x in reversed(ps) if x.get("data_ajustada")), ult)["vencimento"]).day
    if dias and d not in dias:
        d = parse_date(ult["vencimento"]).day
    return d if not dias or d in dias else None


def ajustar_datas(res, params, regras, hoje):
    partes = (res.get("entrada") or {}).get("partes") or []
    datas = [parse_date(x["vencimento"]) for pa in partes for x in pa.get("parcelas") or [] if parse_date(x.get("vencimento"))]
    ultima = max(datas + [hoje])
    dias = sorted(int(x) for x in regras.get("dias_vencimento") or [])
    pedida = parse_date(params.get("data_financiamento"))
    # 1º vencimento digitado pelo usuário vale como início mínimo; o sugerido pelo motor não (no Unique ele pula um mês para dar 30 dias do ato)
    livre = parse_date(params.get("primeiro_vencimento"))
    out = None
    for pl in res.get("planos") or []:
        series = pl.get("series") or []
        pf = next((s for s in series if s.get("descricao") == "Plano Fácil"), None)
        outras = [s for s in series if s is not pf and parse_date(s.get("inicio"))]
        if not outras:
            continue
        base = parse_date(outras[0]["inicio"])
        dia = int(params.get("dia_vencimento") or 0) or _dia_ajustado(partes, dias) or base.day
        fim_ent = ultima
        if pf:
            pf_ini = max(vm(ultima, 1, dia), livre or ultima)
            pf["inicio"] = fmt_d(pf_ini)
            fim_ent = vm(pf_ini, int(pf["qtd"]) - 1, dia)
        # sempre o mês seguinte à última parcela da entrada/Plano Fácil, sem mês vazio no meio
        sugerida = max(vm(fim_ent, 1, dia), livre or fim_ent)
        fin = pedida or sugerida
        offs = [_meses(base, parse_date(s["inicio"])) for s in outras]
        for s, k in zip(outras, offs):
            s["inicio"] = fmt_d(vm(fin, k, dia) if k else fin)
        if out is None:
            out = {"data_financiamento": fmt_d(fin), "data_financiamento_sugerida": fmt_d(sugerida), "ultima_entrada": fmt_d(fim_ent), "dia_vencimento": dia}
    if not out:
        return
    res.update(out)
    if pedida:
        lim = parse_date(out["ultima_entrada"])
        if pedida <= lim:
            res["erros"].append(f"A data do 1º pagamento do financiamento ({fmt_d(pedida)}) deve ser posterior à última parcela da entrada/Plano Fácil ({out['ultima_entrada']}).")
        elif dias and pedida.day not in dias:
            msg = f"Dia não permitido para este produto – dias permitidos: {', '.join(f'{d:02d}' for d in dias)}"
            res["erros"].append(msg)
            res.setdefault("criticas", []).append({"msg": msg, "chave": f"{msg}|{fmt_d(pedida)}"})


def datas_simulacao(res, params, regras, loteadora=None):
    """Simulação: mesma regra da proposta – 1º pagamento do financiamento no mês seguinte à última parcela da entrada,
    no mesmo dia, com a data editável (params.data_financiamento)."""
    from datetime import date
    from calc import parse_date as _pd
    if not res or not res.get("planos"):
        return res
    res.setdefault("erros", [])
    ajustar_datas(res, params or {}, regras, _pd((params or {}).get("data_base")) or date.today())
    if res.get("composicoes"):
        from calc import composicao
        res["composicoes"] = {pl["id"]: composicao(res, regras, pl["id"], loteadora) for pl in res["planos"]}
    return res
