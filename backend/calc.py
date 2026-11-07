"""Motor de cálculo por loteamento. Todos os parâmetros vêm de `regras` (editáveis)."""
from decimal import Decimal, ROUND_HALF_UP
import math
import calendar
from datetime import date, datetime, timedelta
from num2words import num2words


def r2(x):
    return float(Decimal(str(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def brl(x):
    s = f"{r2(x):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x):
    return f"{x:.2f}".replace(".", ",") + "%"


def extenso(v):
    v = r2(v)
    reais = int(v)
    cent = int(round((v - reais) * 100))
    txt = num2words(reais, lang="pt_BR") + (" real" if reais == 1 else " reais")
    if cent:
        txt += " e " + num2words(cent, lang="pt_BR") + (" centavo" if cent == 1 else " centavos")
    return txt


def price(s, i, n):
    if n <= 0:
        return 0.0
    if i == 0:
        return s / n
    return s * i / (1 - (1 + i) ** -n)


def annuity_pv(pmt, i, n):
    return pmt * n if i == 0 else pmt * (1 - (1 + i) ** -n) / i


def fv_annuity(pmt, i, n):
    return pmt * n if i == 0 else pmt * ((1 + i) ** n - 1) / i


def add_months(d, m):
    y, mo = divmod(d.month - 1 + m, 12)
    y += d.year
    mo += 1
    import calendar
    day = min(d.day, calendar.monthrange(y, mo)[1])
    return date(y, mo, day)


def fmt_d(d):
    return d.strftime("%d/%m/%Y")


def parse_date(s):
    if not s:
        return None
    if isinstance(s, date):
        return s
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s[:10], f).date()
        except ValueError:
            pass
    return None


def vm(primeiro, k, dia=None):
    """k-ésimo vencimento após o primeiro: mês a mês no dia escolhido (último dia do mês quando não existir)."""
    if not k:
        return primeiro
    d = add_months(primeiro.replace(day=1), k)
    dia = dia or primeiro.day
    return d.replace(day=min(dia, calendar.monthrange(d.year, d.month)[1]))


def dia_venc(regras, p, pv, hoje, err):
    dias = [int(x) for x in (regras.get("dias_vencimento") or [])]
    d = int(p.get("dia_vencimento") or 0) or (next((x for x in sorted(dias) if x >= pv.day), sorted(dias)[0]) if dias else pv.day)
    if dias and d not in dias:
        err.append(f"Dia de vencimento {d:02d} não permitido. Dias deste loteamento: {', '.join(f'{x:02d}' for x in sorted(dias))}.")
    if not 1 <= d <= 31:
        err.append("Dia de vencimento deve estar entre 01 e 31.")
        d = pv.day
    if pv < hoje:
        err.append(f"O primeiro vencimento ({fmt_d(pv)}) não pode ser anterior à data do orçamento ({fmt_d(hoje)}).")
    return d


def parcelas(total, qtd, primeiro, tipo, periodo_meses=1, iguais=False, dia=None):
    qtd = max(1, int(qtd or 1))
    base = r2(total / qtd)
    out = []
    for k in range(qtd):
        v = base if (iguais or k < qtd - 1) else r2(total - base * (qtd - 1))
        out.append({"n": k + 1, "valor": v, "vencimento": fmt_d(vm(primeiro, k * periodo_meses, dia)), "tipo": tipo or "Boleto"})
    return out


def entrada_informada(p, base, default_pct):
    tipo = p.get("entrada_tipo") or "pct"
    v = p.get("entrada_valor")
    if v in (None, ""):
        return base * default_pct / 100
    v = float(v)
    return base * v / 100 if tipo == "pct" else v


def desconto_negociado(p, base):
    v = p.get("desconto_valor")
    if v in (None, "", 0):
        return 0.0
    v = float(v)
    return base * v / 100 if (p.get("desconto_tipo") or "valor") == "pct" else v


def _projecao(regras, parcela, n):
    idx = float(regras.get("projecao_indice_pct") or 0)
    if not idx or not n:
        return None
    anos = n / 12
    return {"indice": regras.get("indice"), "taxa_estimada_aa": idx,
            "ultima_parcela_estimada": r2(parcela * (1 + idx / 100) ** anos),
            "aviso": "Projeção apenas informativa; o valor contratado é o principal."}


def _result(**kw):
    base = {"alertas": [], "erros": [], "memoria": [], "planos": [], "entrada": {"total": 0, "partes": []}}
    base.update(kw)
    return base


# ---------------- BOTÂNICO ----------------
def calc_botanico(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    valor = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    mem.append(f"Valor do lote (tabela vigente): {brl(valor)}")
    camp = float(regras.get("desconto_campanha_valor") or 0)
    val = parse_date(regras.get("desconto_campanha_validade"))
    if camp and val and val < hoje:
        alert.append(f"Campanha {regras.get('desconto_campanha_nome')} vencida em {fmt_d(val)} — desconto não aplicado.")
        camp = 0
    promo = valor - camp
    if camp:
        mem.append(f"(−) Desconto de campanha {regras.get('desconto_campanha_nome', '')}: {brl(camp)} → valor promocional {brl(promo)}")
    dneg = desconto_negociado(p, promo)
    final = promo - dneg
    if dneg:
        mem.append(f"(−) Desconto negociado: {brl(dneg)} ({pct(dneg / promo * 100)}) → {brl(final)}")
    ent_min = float(regras.get("entrada_min_pct", 6))
    entrada = entrada_informada(p, final, float(regras.get("entrada_padrao_pct", 8)))
    if entrada < final * ent_min / 100 - 0.005:
        err.append(f"Entrada mínima do loteamento é {pct(ent_min)} ({brl(final * ent_min / 100)}).")
    if entrada >= final:
        err.append("Entrada não pode ser igual ou maior que o valor do lote.")
    inter = final * float(regras.get("intermediacao_pct", 4.5)) / 100
    grupocap = entrada - inter
    if grupocap < 0:
        err.append(f"Entrada deve cobrir ao menos a intermediação ({brl(inter)}).")
    mem.append(f"Entrada informada: {brl(entrada)} ({pct(entrada / final * 100)} do valor promocional)")
    mem.append(f"Intermediação = {pct(regras.get('intermediacao_pct', 4.5))} × {brl(final)} = {brl(inter)}")
    mem.append(f"{regras.get('loteadora_sigla', 'GRUPOCAP')} = entrada − intermediação = {brl(grupocap)}")
    div = {k: final * float(regras.get(k, 0)) / 100 for k in ("div_corretor_pct", "div_imobiliaria_pct", "div_gerente_pct")}
    pv = parse_date(p.get("primeiro_vencimento")) or hoje
    dia = dia_venc(regras, p, pv, hoje, err)
    q_l = min(int(p.get("parc_loteadora_qtd") or 1), int(regras.get("max_parc_loteadora", 6)))
    q_i = min(int(p.get("parc_inter_qtd") or 1), int(regras.get("max_parc_intermediacao", 8)))
    partes = [
        {"nome": regras.get("loteadora_sigla", "GRUPOCAP"), "valor": r2(grupocap), "extenso": extenso(max(grupocap, 0)),
         "parcelas": parcelas(max(grupocap, 0), q_l, pv, p.get("tipo_pagamento_loteadora") or "Boleto", dia=dia)},
        {"nome": "Intermediação imobiliária", "valor": r2(inter), "extenso": extenso(inter),
         "parcelas": parcelas(inter, q_i, pv, p.get("tipo_pagamento_inter") or "Pix", dia=dia),
         "divisao": {"corretor": r2(div["div_corretor_pct"]), "imobiliaria": r2(div["div_imobiliaria_pct"]), "gerente": r2(div["div_gerente_pct"])}},
    ]
    saldo = final - entrada
    mem.append(f"Saldo = {brl(final)} − {brl(entrada)} = {brl(saldo)}")
    i = float(regras.get("taxa_mensal_pct", 0.6)) / 100
    primeira = vm(pv, 1, dia)
    planos = []
    for n in regras.get("planos", [60, 190, 228]):
        n = int(n)
        pm = r2(price(saldo, i, n))
        planos.append({"id": str(n), "nome": f"{n}x mensais", "taxa_mensal": i * 100,
                       "series": [{"descricao": "Mensais (Price)", "qtd": n, "valor": pm, "inicio": fmt_d(primeira), "periodicidade": "mensal"}],
                       "total": r2(pm * n + entrada), "projecao": _projecao(regras, pm, n)})
        mem.append(f"Plano {n}x: {brl(saldo)} × {i:.4f} ÷ (1 − (1 + {i:.4f})^−{n}) = {brl(pm)}")
    qa, qm = int(regras.get("anual_qtd", 18)), int(regras.get("anual_mensal_qtd", 216))
    ref_saldo = final * (1 - float(regras.get("entrada_padrao_pct", 8)) / 100)
    anual = final * float(regras.get("anual_pct", 2.017)) / 100 * (saldo / ref_saldo if ref_saldo else 1)
    ia = float(regras.get("taxa_anuais_aa_pct") or i * 1200) / 100
    pv_an = annuity_pv(anual, ia, qa)
    mens = price(saldo - pv_an, i, qm)
    planos.append({"id": "anual", "nome": f"{qa} anuais + {qm} mensais", "taxa_mensal": i * 100,
                   "series": [{"descricao": "Mensais (Price)", "qtd": qm, "valor": r2(mens), "inicio": fmt_d(primeira), "periodicidade": "mensal"},
                              {"descricao": "Anuais", "qtd": qa, "valor": r2(anual), "inicio": fmt_d(vm(pv, 12, dia)), "periodicidade": "anual"}],
                   "total": r2(mens * qm + anual * qa + entrada), "projecao": _projecao(regras, mens, qm)})
    mem.append(f"Anuais = {pct(regras.get('anual_pct', 2.017))} × {brl(final)} × (saldo ÷ saldo padrão) = {brl(anual)}; "
               f"VP anuais a {pct(ia * 100)} a.a. = {brl(pv_an)}; mensais = Price({brl(saldo - pv_an)}, {qm}) = {brl(mens)}")
    impressos = lot.get("planos_impressos") or {}
    padrao = abs(entrada - final * float(regras.get("entrada_padrao_pct", 8)) / 100) < 0.01 and not dneg
    if impressos and padrao:
        for pl in planos:
            v = impressos.get(pl["id"])
            if v:
                pl["valor_tabela"] = float(v)
                pl["series"][0]["valor"] = float(v)
        alert.append("Sem desconto e com entrada padrão: valores dos planos conforme tabela impressa.")
    return _result(valor_base=r2(valor), valor_final=r2(final), desconto_total=r2(camp + dneg), desconto_negociado=r2(dneg),
                   desconto_negociado_pct=(dneg / promo * 100 if promo else 0), entrada={"total": r2(entrada), "pct": entrada / final * 100 if final else 0, "partes": partes},
                   saldo=r2(saldo), planos=planos, memoria=mem, alertas=alert, erros=err,
                   indice=f"{regras.get('indice', 'INCC')} {regras.get('periodicidade_correcao', 'anual')}")


# ---------------- RESERVA DO VALE ----------------
def calc_reserva_vale(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    valor = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    mem.append(f"Preço à vista do lote: {brl(valor)}")
    base = valor
    pre = float(regras.get("desconto_prevenda_pct") or 0)
    if pre:
        base = valor * (1 - pre / 100)
        mem.append(f"(−) Desconto de pré-venda {pct(pre)} → {brl(base)}")
    camp = float(regras.get("desconto_campanha_pct") or 0)
    if camp:
        base = base * (1 - camp / 100)
        mem.append(f"(−) Desconto de campanha {pct(camp)} → {brl(base)}")
    dneg = desconto_negociado(p, base)
    final = base - dneg
    if dneg:
        mem.append(f"(−) Desconto negociado: {brl(dneg)} → {brl(final)}")
    ent_pct = float(regras.get("entrada_pct", 10))
    entrada = entrada_informada(p, final, ent_pct)
    inter = final * float(regras.get("intermediacao_pct", 10)) / 100
    if entrada < final * ent_pct / 100 - 0.005:
        err.append(f"Entrada mínima é {pct(ent_pct)} ({brl(final * ent_pct / 100)}).")
    if entrada >= final:
        err.append("Entrada não pode ser igual ou maior que o valor do lote.")
    exced = max(entrada - inter, 0)
    mem.append(f"Intermediação = {pct(regras.get('intermediacao_pct', 10))} × {brl(final)} = {brl(inter)}")
    if exced:
        mem.append(f"Excedente de entrada pago ao proprietário: {brl(exced)} (abate o saldo)")
    ideal = inter * float(regras.get("div_ideal_pct", 50)) / 100
    luh = inter - ideal
    luh_c = luh * float(regras.get("luh_corretor_pct", 60)) / 100
    pv = parse_date(p.get("primeiro_vencimento")) or hoje
    dia = dia_venc(regras, p, pv, hoje, err)
    partes = [
        {"nome": regras.get("gestora_nome", "IDEAL"), "valor": r2(ideal), "extenso": extenso(ideal),
         "parcelas": parcelas(ideal, p.get("parc_ideal_qtd") or 1, pv, p.get("tipo_pagamento_ideal") or "Boleto", int(p.get("parc_ideal_periodo") or 1), dia=dia)},
        {"nome": "LUH IMÓVEIS", "valor": r2(luh), "extenso": extenso(luh),
         "parcelas": parcelas(luh, p.get("parc_luh_qtd") or 1, pv, p.get("tipo_pagamento_luh") or "Pix", int(p.get("parc_luh_periodo") or 1), dia=dia),
         "divisao": {"corretor": r2(luh_c), "gerente": r2(luh - luh_c)}},
    ]
    if exced:
        partes.append({"nome": "Proprietário (excedente)", "valor": r2(exced), "extenso": extenso(exced),
                       "parcelas": parcelas(exced, 1, pv, "Boleto", dia=dia)})
    saldo = final - entrada
    mem.append(f"Saldo a financiar (boleto com o proprietário) = {brl(final)} − {brl(entrada)} = {brl(saldo)}")
    i = float(regras.get("taxa_mensal_pct", 0.5)) / 100
    primeira = vm(pv, 1, dia)
    planos = []
    for n in regras.get("planos_sem_juros", [12]):
        n = int(n)
        pm = r2(saldo / n)
        planos.append({"id": str(n), "nome": f"{n}x sem juros", "taxa_mensal": 0,
                       "series": [{"descricao": "Mensais sem juros", "qtd": n, "valor": pm, "inicio": fmt_d(primeira), "periodicidade": "mensal"}],
                       "total": r2(pm * n + entrada)})
        mem.append(f"Plano {n}x sem juros: {brl(saldo)} ÷ {n} = {brl(pm)}")
    for n in regras.get("planos_price", [24, 36, 48, 60, 84, 120, 180, 240]):
        n = int(n)
        pm = r2(price(saldo, i, n))
        planos.append({"id": str(n), "nome": f"{n}x Price {pct(i * 100)} a.m.", "taxa_mensal": i * 100,
                       "series": [{"descricao": "Mensais (Price)", "qtd": n, "valor": pm, "inicio": fmt_d(primeira), "periodicidade": "mensal"}],
                       "total": r2(pm * n + entrada), "projecao": _projecao(regras, pm, n)})
        mem.append(f"Plano {n}x: Price({brl(saldo)}; {pct(i * 100)}; {n}) = {brl(pm)}")
    qb, qm = int(regras.get("baloes_qtd", 20)), int(regras.get("baloes_mensais_qtd", 220))
    if qb:
        ia = (1 + i) ** 12 - 1
        pv_b = saldo * float(regras.get("baloes_pct_saldo", 30)) / 100
        bal = price(pv_b, ia, qb)
        mens = price(saldo - pv_b, i, qm)
        planos.append({"id": "baloes", "nome": f"{qb} balões anuais + {qm} mensais", "taxa_mensal": i * 100,
                       "series": [{"descricao": "Mensais (Price)", "qtd": qm, "valor": r2(mens), "inicio": fmt_d(primeira), "periodicidade": "mensal"},
                                  {"descricao": "Balões anuais", "qtd": qb, "valor": r2(bal), "inicio": fmt_d(vm(pv, 12, dia)), "periodicidade": "anual"}],
                       "total": r2(mens * qm + bal * qb + entrada), "projecao": _projecao(regras, mens, qm)})
        mem.append(f"Balões: {pct(regras.get('baloes_pct_saldo', 30))} do saldo ({brl(pv_b)}) em {qb} balões a {pct(ia * 100)} a.a. = {brl(bal)}; "
                   f"mensais = Price({brl(saldo - pv_b)}; {qm}) = {brl(mens)}")
    return _result(valor_base=r2(valor), valor_final=r2(final), desconto_total=r2(valor - final), desconto_negociado=r2(dneg),
                   desconto_negociado_pct=(dneg / base * 100 if base else 0), entrada={"total": r2(entrada), "pct": entrada / final * 100 if final else 0, "partes": partes},
                   saldo=r2(saldo), planos=planos, memoria=mem, alertas=alert, erros=err,
                   indice=f"{regras.get('indice', 'IPCA')} {regras.get('periodicidade_correcao', 'anual')}")


# ---------------- UNIQUE (URBA) ----------------
def _taxa_prazo(regras, n):
    for f in sorted(regras.get("taxas_prazo", []), key=lambda x: x["ate"]):
        if n <= int(f["ate"]):
            return float(f["taxa"]) / 100
    return None


def _faixa_desconto(regras, e):
    d = 0.0
    for f in sorted(regras.get("faixas_desconto", []), key=lambda x: x["entrada"]):
        if e + 1e-9 >= float(f["entrada"]):
            d = float(f["desconto"])
    return d


def calc_unique(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    T = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    d_tab = 0
    impresso = lot.get("desconto_tabela") and lot.get("valor_tabela")
    mem.append(f"1. Valor de tabela (base Urba): {brl(T)}" + (f" (valor impresso {brl(lot['valor_tabela'])} já com desconto de tabela {brl(lot['desconto_tabela'])})" if impresso else ""))
    com_pct = float(regras.get("comissao_pct", 5))
    e_min = float(regras.get("entrada_min_pct", 8))
    tipo = p.get("entrada_tipo") or "pct"
    ev = p.get("entrada_valor")
    e = e_min if ev in (None, "") else (float(ev) if tipo == "pct" else float(ev) / T * 100)
    if e < e_min - 1e-9:
        err.append(f"Entrada mínima é de {pct(e_min)} do valor de tabela.")
    urba = (e - com_pct) / 100 * T
    ato_min = float(regras.get("ato_min_pct", 2)) / 100 * T
    if urba < ato_min - 0.005:
        err.append(f"Ato mínimo da Urba é {pct(regras.get('ato_min_pct', 2))} do valor de tabela ({brl(ato_min)}).")
    mem.append(f"2. Entrada da Urba (sinal) = ({pct(e)} − {pct(com_pct)}) × {brl(T)} (valor de tabela, antes do desconto) = {brl(urba)}")
    n_e = int(p.get("entrada_parcelas") or 0)
    avista_flag = p.get("urba_avista") not in (False, "false", 0, "0")
    av_in = p.get("urba_avista_valor")
    avista = (min(float(av_in), urba) if (av_in not in (None, "") and n_e) else urba) if avista_flag else 0.0
    if avista < 0:
        avista = 0.0
    urba_parc = r2(urba - avista) if n_e else 0.0
    d_pct = _faixa_desconto(regras, e) if regras.get("desconto_modo") == "faixas" else max(e - com_pct, 0)
    d_regra = T * d_pct / 100
    desc = r2(min(d_regra, avista)) if regras.get("desconto_avista_ativo", True) else 0.0
    extra = desconto_negociado(p, T)
    V = T - desc - extra
    if not avista:
        det = ["entrada da Urba não paga à vista → sem desconto (vale o valor de tabela)"]
    elif desc < d_regra - 0.005:
        det = [f"{pct(d_pct)} = {brl(d_regra)} limitado à parte da entrada da Urba paga à vista {brl(avista)}"]
    else:
        det = [f"entrada da Urba paga à vista: {pct(e)} − {pct(com_pct)} = {pct(d_pct)} × {brl(T)} = {brl(desc)}"]
    det += [f"negociado {brl(extra)}"] if extra else []
    mem.append(f"3. Desconto sobre o valor de tabela ({'; '.join(det)}) = {brl(desc + extra)}")
    mem.append(f"4. Valor final = {brl(T)} − {brl(desc + extra)} = {brl(V)}")
    com = r2(com_pct / 100 * V)
    mem.append(f"5. Comissão da imobiliária = {pct(com_pct)} × {brl(V)} (valor final, após o desconto) = {brl(com)}")
    ato = urba + com
    mem.append(f"6. Ato do cliente = entrada Urba {brl(urba)} + comissão {brl(com)} = {brl(ato)}")
    acres_bruto = T * float(regras.get("acrescimo_entrada_parcelada_pct", 0.5)) / 100 if n_e else 0
    pe = math.floor((acres_bruto + urba_parc) / n_e * 100 + 0.5 + 1e-6) / 100 if n_e else 0
    acres = round(pe * n_e, 2) - urba_parc
    dia = int(p.get("dia_vencimento") or 0)
    pv = parse_date(p.get("primeiro_vencimento"))
    if not pv:
        pv = vm(hoje, 1, dia or hoje.day)
        if (pv - hoje).days < 30:
            pv = vm(pv, 1, dia or hoje.day)
    dia = dia_venc(regras, {**p, "dia_vencimento": dia}, pv, hoje, err)
    urba_ato = r2(urba - urba_parc)
    ato = urba_ato + com
    if urba_parc:
        mem[-1] = f"6. Ato do cliente = entrada Urba à vista {brl(urba_ato)} + comissão {brl(com)} = {brl(ato)} (restante da entrada Urba {brl(urba_parc)} nas parcelas de entrada)"
    partes = [{"nome": "Entrada Urba (sinal)", "valor": r2(urba_ato), "extenso": extenso(max(urba_ato, 0)), "parcelas": parcelas(max(urba_ato, 0), 1, hoje, "Boleto")},
              {"nome": "Comissão imobiliária", "valor": r2(com), "extenso": extenso(com), "parcelas": parcelas(com, 1, hoje, "Pix")}]
    if n_e:
        partes.append({"nome": "Parcelas de entrada", "valor": r2(acres + urba_parc), "extenso": extenso(acres + urba_parc),
                       "parcelas": [{"n": k + 1, "valor": pe, "vencimento": fmt_d(vm(pv, k, dia)), "tipo": "Boleto"} for k in range(n_e)]})
        mem.append(f"6a. Entrada parcelada: acréscimo {pct(regras.get('acrescimo_entrada_parcelada_pct', 0.5))} × {brl(T)} = {brl(acres_bruto)} (arredondado para {brl(acres)})" + (f" + entrada Urba parcelada {brl(urba_parc)}" if urba_parc else "") + f" em {n_e} × {brl(pe)}")
    it = float(regras.get("inter_taxa_pct", 0.5)) / 100
    inters = p.get("intermediarias") or []
    pv_inter, tot_inter, cnt_inter = 0.0, 0.0, 0
    prazo_max = int(regras.get("prazo_max", 180))
    prazo = int(p.get("prazo") or prazo_max)
    pf = bool(p.get("plano_facil"))
    pf_q, pf_v = int(regras.get("pf_qtd", 24)), float(regras.get("pf_valor", 1299))
    for ib in inters:
        q, v = int(ib.get("qtd") or 0), float(ib.get("valor") or 0)
        step = 12 if (ib.get("periodicidade") or "anual") == "anual" else 6
        for k in range(q):
            m = n_e + (pf_q if pf else 0) + step * (k + 1)
            pv_inter += v / (1 + it) ** m
        tot_inter += q * v
        cnt_inter += q
        if q and (n_e + step * q) > prazo:
            err.append("As intermediárias devem estar dentro do período das parcelas mensais.")
    fin = r2(V - urba - com - acres) - pv_inter
    pf_txt = f" − Plano Fácil {pf_q} × {brl(pf_v)}" if p.get("plano_facil") else ""
    mem.append(f"7. Saldo a financiar = tabela {brl(T)} − desconto {brl(desc + extra)} − entrada Urba {brl(urba)} − comissão {brl(com)}" + (f" − entrada parcelada {brl(acres)}" if acres else "") +
               (f" − VP intermediárias {brl(pv_inter)}" if pv_inter else "") + pf_txt +
               f" = {brl(fin - (pf_q * pf_v if p.get('plano_facil') else 0))}")
    if prazo > prazo_max:
        err.append(f"Prazo máximo é de {prazo_max} meses.")
    if cnt_inter:
        if tot_inter > V * float(regras.get("inter_max_pct", 30)) / 100 + 0.005:
            err.append(f"O total das intermediárias não pode ultrapassar {pct(regras.get('inter_max_pct', 30))} do valor.")
        lim = 6 if prazo >= 72 else 4
        if cnt_inter > lim:
            err.append(f"Quantidade máxima de intermediárias para este prazo: {lim}.")

    def plano_regular(n):
        i = _taxa_prazo(regras, n)
        if i is None:
            return None
        s = fin * (1 + i) ** n_e if n_e else fin
        nm = n - n_e
        pm = r2(price(s, i, nm))
        m = [f"Prazo {n}x → taxa {pct(i * 100)} a.m."]
        if n_e:
            m.append(f"Saldo capitalizado por {n_e} meses da entrada: {brl(s)}")
        m.append(f"Price({brl(s)}; {pct(i * 100)}; {nm}) = {brl(pm)}")
        return {"id": str(n), "nome": f"{n}x ({pct(i * 100)} a.m.)", "taxa_mensal": i * 100, "memoria": m,
                "series": [{"descricao": "Mensais (Price)", "qtd": nm, "valor": pm, "inicio": fmt_d(vm(pv, n_e, dia)), "periodicidade": "mensal"}],
                "total": r2(pm * nm + urba + com + acres + tot_inter), "_pm": pm, "_n": nm}

    def plano_facil():
        ipf = float(regras.get("taxa_plano_facil_pct", 0.65)) / 100
        nm = int(regras.get("pf_parcelas_financiamento", prazo_max - pf_q))
        base = fin - pf_q * pf_v
        k = n_e + pf_q
        s = base * (1 + ipf) ** k
        pm = r2(price(s, ipf, nm))
        m = [f"Plano Fácil: financiamento {brl(fin)} − {pf_q} × {brl(pf_v)} = {brl(base)}",
             f"Saldo capitalizado a {pct(ipf * 100)} a.m. durante o período da entrada ({n_e} parcelas de entrada + {pf_q} do Plano Fácil = {k} meses) = {brl(s)}",
             f"Price({brl(s)}; {pct(ipf * 100)}; {nm}) = {brl(pm)}"]
        return {"id": "plano_facil", "nome": f"Plano Fácil {pf_q}x + {nm}x ({pct(ipf * 100)} a.m.)", "taxa_mensal": ipf * 100, "memoria": m, "financiamento": r2(base),
                "series": [{"descricao": "Plano Fácil", "qtd": pf_q, "valor": r2(pf_v), "inicio": fmt_d(vm(pv, n_e, dia)), "periodicidade": "mensal"},
                           {"descricao": "Mensais (Price)", "qtd": nm, "valor": pm, "inicio": fmt_d(vm(pv, k, dia)), "periodicidade": "mensal"}],
                "total": r2(pm * nm + pf_v * pf_q + urba + com + acres + tot_inter), "_pm": pm, "_n": nm + k}

    planos = []
    prazos = sorted(set([int(x) for x in regras.get("prazos_exibir", [36, 48, 60, 120, 180])] + ([] if pf else [prazo])))
    for n in prazos:
        if n <= prazo_max:
            pl = plano_regular(n)
            if pl:
                planos.append(pl)
    if regras.get("plano_facil_ativo", True):
        planos.append(plano_facil())
    sel = next((x for x in planos if x["id"] == ("plano_facil" if pf else str(prazo))), None)
    if sel:
        mem.extend(sel["memoria"])
        if inters:
            for ib in inters:
                if float(ib.get("valor") or 0) > 6 * sel["_pm"] + 0.005:
                    err.append(f"Cada intermediária pode ser de no máximo 6× a parcela mensal ({brl(6 * sel['_pm'])}).")
            st0 = 12 if (inters[0].get("periodicidade") or "anual") == "anual" else 6
            sel["series"].append({"descricao": "Intermediárias", "qtd": cnt_inter, "valor": r2(tot_inter / cnt_inter) if cnt_inter else 0,
                                  "inicio": fmt_d(vm(pv, n_e + (pf_q if pf else 0) + st0, dia)), "periodicidade": "/".join(sorted({i.get('periodicidade', 'anual') for i in inters}))})
        nasc = parse_date(p.get("cliente_nascimento"))
        if nasc:
            fim = add_months(pv, n_e + sel["_n"])
            idade = fim.year - nasc.year - ((fim.month, fim.day) < (nasc.month, nasc.day))
            if idade > int(regras.get("idade_max", 80)):
                err.append(f"O cliente não pode ultrapassar {regras.get('idade_max', 80)} anos ao fim do financiamento (teria {idade}).")
    for pl in planos:
        pl.pop("_pm", None); pl.pop("_n", None)
    return _result(valor_base=r2(T), valor_final=r2(V), desconto_total=r2(desc + extra), desconto_negociado=r2(extra), loteadora_nome="URBA",
                   desconto_negociado_pct=(extra / T * 100 if T else 0), desconto_faixa_pct=(desc / T * 100 if T else 0), urba_avista=r2(avista),
                   entrada={"total": r2(ato), "pct": e, "urba": r2(urba), "comissao": r2(com), "ato": r2(ato), "partes": partes},
                   saldo=r2(sel["financiamento"]) if (pf and sel and sel.get("financiamento") is not None) else r2(fin), planos=planos, memoria=mem, alertas=alert, erros=err,
                   indice=f"{regras.get('indice', 'IPCA')} {regras.get('periodicidade_correcao', 'mensal')}",
                   cri=lot.get("cri") or regras.get("cri_operacoes"))


def calc_casas_vale(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    modelos = regras.get("modelos") or []
    if not modelos:
        return _result(erros=["Cadastre os modelos de casa nas regras do Casas do Vale."])
    nome = p.get("modelo") or lot.get("modelo") or modelos[0]["nome"]
    m = next((x for x in modelos if x["nome"] == nome), modelos[0])
    cond_key = p.get("condicao") or "normal"
    cond = (regras.get("condicoes") or {}).get(cond_key) or {"sinal_pct": 10, "entrada_pct": 10, "entrada_min_pct": 5}
    base_m2 = float(regras.get("lote_base_m2", 200))
    area = float(lot.get("area") or base_m2)
    adic = max(area - base_m2, 0) * float(regras.get("valor_m2_adicional", 600))
    V0 = float(m["valor_200"]) + adic
    mem.append(f"Casa {m['nome']} ({m.get('area_construida', '-')} m² construídos) em lote de {base_m2:g} m²: {brl(m['valor_200'])}")
    if area < base_m2:
        alert.append(f"Lote com {area:g} m², menor que {base_m2:g} m²: confira o valor da casa.")
    if adic:
        mem.append(f"(+) Lote maior: ({area:g} − {base_m2:g}) m² × {brl(regras.get('valor_m2_adicional', 600))} = {brl(adic)} → {brl(V0)}")
    com_desc = bool(p.get("desconto_promocional"))
    V = V0 - (float(m.get("desconto") or 0) if com_desc else 0)
    if com_desc:
        mem.append(f"(−) Desconto promocional ({regras.get('desconto_vagas', 10)} primeiras casas): {brl(m.get('desconto') or 0)} → {brl(V)}")
    dneg = desconto_negociado(p, V)
    V -= dneg
    if dneg:
        mem.append(f"(−) Desconto negociado: {brl(dneg)} → {brl(V)}")
    sinal = V * float(cond["sinal_pct"]) / 100
    g_pct, i_pct = float(regras.get("gestao_pct", 5)), float(regras.get("intermediacao_pct", 5))
    gest = sinal * g_pct / (g_pct + i_pct)
    luh = sinal - gest
    luh_c = luh * float(regras.get("luh_corretor_pct", 60)) / 100
    ns = min(max(int(p.get("sinal_parcelas") or 1), 1), int(regras.get("sinal_parcelas_max", 3)))
    mem.append(f"Sinal ({cond_key}) {pct(cond['sinal_pct'])} × {brl(V)} = {brl(sinal)} → {regras.get('gestora_nome', 'IDEAL')} {brl(gest)} + LUH IMÓVEIS {brl(luh)} em {ns}x")
    partes = [
        {"nome": regras.get("gestora_nome", "IDEAL"), "valor": r2(gest), "extenso": extenso(gest), "parcelas": parcelas(gest, ns, hoje, p.get("tipo_pagamento_ideal") or "Boleto")},
        {"nome": "LUH IMÓVEIS", "valor": r2(luh), "extenso": extenso(luh), "parcelas": parcelas(luh, ns, hoje, p.get("tipo_pagamento_luh") or "Pix"),
         "divisao": {"corretor": r2(luh_c), "gerente": r2(luh - luh_c)}},
    ]
    n_ent = int(p.get("parc_entrada_qtd") or regras.get("parc_entrada_qtd", 24))
    n_ch = int(p.get("chaves_qtd") or m.get("chaves_qtd") or regras.get("chaves_qtd", 1))
    n_m = int(regras.get("mensais_qtd_desconto", 220) if com_desc else regras.get("mensais_qtd", 215))
    prev = parse_date(regras.get("previsao_chaves")) or add_months(hoje, n_ent + 1)
    ini_ent, ini_m = add_months(hoje, 1), add_months(hoje, n_ent + 1)
    em = float(p.get("entrada_maior_valor") or m.get("entrada_maior") or 0) if p.get("entrada_maior") else 0
    serie = lambda d, q, v, ini, per="mensal": {"descricao": d, "qtd": q, "valor": r2(v), "inicio": fmt_d(ini), "periodicidade": per}
    planos = []
    ent_pct, min_pct, ch_pct = float(cond["entrada_pct"]), float(cond["entrada_min_pct"]), float(regras.get("entrada_chaves_pct", 5))
    if em:
        if em <= sinal:
            err.append(f"Entrada maior ({brl(em)}) deve superar o sinal ({brl(sinal)}).")
        if com_desc:
            ent = em - sinal
            fin = V - em
            planos.append({"id": "em_unica", "nome": "Entrada maior em parcela única", "series": [serie("Entrada (INCC)", 1, ent, ini_ent), serie("Mensais (1% a.m. + IPCA)", n_m, fin / n_m, ini_m)]})
            mn = V * min_pct / 100
            planos.append({"id": "em_minima", "nome": "Entrada mínima + chaves", "series": [serie("Entrada mínima (INCC)", 1, mn, ini_ent), serie("Chaves/intermediária (INCC)", 1, ent - mn, prev, "única"),
                                                                                              serie("Mensais (1% a.m. + IPCA)", n_m, fin / n_m, ini_m)]})
            mem.append(f"Entrada maior {brl(em)}: entrada = {brl(em)} − sinal {brl(sinal)} = {brl(ent)}; mensais = ({brl(V)} − {brl(em)}) ÷ {n_m} = {brl(fin / n_m)}")
        else:
            ent = V * ent_pct / 100
            adic_ch = em - sinal - ent
            fin = V - sinal - ent - adic_ch
            planos.append({"id": "em_24", "nome": f"Entrada em {n_ent}x + chaves adicional", "series": [serie("Entrada (INCC)", n_ent, ent / n_ent, ini_ent), serie("Chaves adicional (INCC)", 1, adic_ch, prev, "única"),
                                                                                                    serie("Mensais (1% a.m. + IPCA)", n_m, fin / n_m, ini_m)]})
            mem.append(f"Entrada {pct(ent_pct)} = {brl(ent)} em {n_ent}x; chaves adicional = {brl(em)} − {brl(sinal)} − {brl(ent)} = {brl(adic_ch)}; mensais = {brl(fin)} ÷ {n_m} = {brl(fin / n_m)}")
            if adic_ch < 0:
                err.append("Entrada maior menor que sinal + entrada normal.")
    else:
        ent = V * ent_pct / 100
        fin = V - sinal - ent
        mn, ch = V * min_pct / 100, V * ch_pct / 100
        planos.append({"id": "entrada_total", "nome": f"Entrada total em {n_ent}x", "series": [serie("Entrada (INCC)", n_ent, ent / n_ent, ini_ent), serie("Mensais (1% a.m. + IPCA)", n_m, fin / n_m, ini_m)]})
        planos.append({"id": "entrada_minima", "nome": f"Entrada mínima {n_ent}x + chaves", "series": [serie("Entrada mínima (INCC)", n_ent, mn / n_ent, ini_ent), serie("Chaves/intermediária (INCC)", n_ch, ch / n_ch, prev, "única" if n_ch == 1 else "mensal"),
                                                                                                    serie("Mensais (1% a.m. + IPCA)", n_m, fin / n_m, ini_m)]})
        mem.append(f"Entrada {pct(ent_pct)} = {brl(ent)} ({n_ent} × {brl(ent / n_ent)}) ou mínima {pct(min_pct)} ({n_ent} × {brl(mn / n_ent)}) + chaves {pct(ch_pct)} ({n_ch} × {brl(ch / n_ch)})")
        mem.append(f"Mensais = ({brl(V)} − {brl(sinal)} − {brl(ent)}) ÷ {n_m} = {brl(fin / n_m)}")
    for pl in planos:
        pl["taxa_mensal"] = float(regras.get("taxa_mensal_pct", 1))
        pl["total"] = r2(sum(s["qtd"] * s["valor"] for s in pl["series"]) + sinal)
    return _result(valor_base=r2(V0), valor_final=r2(V), desconto_total=r2(V0 - V), desconto_negociado_pct=(dneg / (V + dneg) * 100) if dneg else 0,
                   entrada={"total": r2(sinal), "partes": partes}, saldo=r2(V - sinal), planos=planos, memoria=mem, alertas=alert, erros=err,
                   indice=regras.get("indice", "INCC até as chaves; IPCA + 1% a.m. após"), modelo=m)


ENGINES = {"botanico": calc_botanico, "reserva_vale": calc_reserva_vale, "unique": calc_unique, "casas_vale": calc_casas_vale}


IMOB_PARTES = ("ntermedia", "omissão", "LUH")


def _grp(parcelas):
    out = []
    for x in parcelas:
        if out and abs(out[-1]["valor"] - x["valor"]) < 0.005:
            out[-1]["qtd"] += 1
        else:
            out.append({"qtd": 1, "valor": x["valor"], "vencimento": x["vencimento"]})
    return out


def composicao(res, regras, plano_id=None, loteadora=None):
    """Separa o que o cliente paga à loteadora/construtora e à imobiliária para o plano escolhido."""
    pl = next((x for x in res.get("planos", []) if x["id"] == plano_id), None) or (res.get("planos") or [None])[0]
    gest = regras.get("gestora_nome")
    lado = {"loteadora": [], "imobiliaria": []}
    for pa in res.get("entrada", {}).get("partes", []):
        imob = any(k in pa["nome"] for k in IMOB_PARTES) or (gest and pa["nome"] == gest)
        for g in _grp(pa["parcelas"]):
            lado["imobiliaria" if imob else "loteadora"].append({"descricao": pa["nome"], "qtd": g["qtd"], "valor": g["valor"], "vencimento": g["vencimento"],
                                                                 "total": r2(g["qtd"] * g["valor"]), **({"divisao": pa["divisao"]} if pa.get("divisao") else {})})
    for s in (pl or {}).get("series", []):
        lado["loteadora"].append({"descricao": s["descricao"], "qtd": s["qtd"], "valor": s["valor"], "vencimento": s.get("inicio") or "-",
                                  "periodicidade": s.get("periodicidade"), "total": r2(s["qtd"] * s["valor"])})
    nome = loteadora or res.get("loteadora_nome") or regras.get("loteadora_sigla") or regras.get("proprietaria_nome") or "Loteadora / proprietária"
    out = {"plano_id": (pl or {}).get("id"),
           "loteadora": {"nome": nome, "itens": lado["loteadora"], "subtotal": r2(sum(x["total"] for x in lado["loteadora"]))},
           "imobiliaria": {"nome": "Intermediação imobiliária", "itens": lado["imobiliaria"], "subtotal": r2(sum(x["total"] for x in lado["imobiliaria"]))}}
    out["total"] = r2(out["loteadora"]["subtotal"] + out["imobiliaria"]["subtotal"])
    return out


def calcular(motor, lot, regras, p):
    fn = ENGINES.get(motor)
    if not fn:
        return _result(erros=["Regras de cálculo deste loteamento ainda não foram configuradas."])
    res = fn(lot, regras, p or {})
    res["composicoes"] = {pl["id"]: composicao(res, regras, pl["id"], lot.get("_loteadora")) for pl in res["planos"]}
    lim = float(regras.get("limite_desconto_corretor_pct", 0) or 0)
    res["desconto_acima_limite"] = bool(res.get("desconto_negociado_pct", 0) > lim + 1e-9)
    if res["desconto_acima_limite"]:
        res["alertas"].append(f"Desconto negociado acima do limite do corretor ({pct(lim)}): exige aprovação do gerente.")
    return res


DEFAULT_RULES = {
    "botanico": {
        "dias_vencimento": [5, 10, 18, 24],
        "loteadora_sigla": "GRUPOCAP", "desconto_campanha_nome": "Black Friday", "desconto_campanha_valor": 35000,
        "desconto_campanha_validade": "", "entrada_min_pct": 6, "entrada_padrao_pct": 8, "atalhos_entrada": [6, 8],
        "taxa_mensal_pct": 0.6, "planos": [60, 190, 228], "anual_qtd": 18, "anual_mensal_qtd": 216, "anual_pct": 2.0170438, "taxa_anuais_aa_pct": 7.2,
        "intermediacao_pct": 4.5, "div_corretor_pct": 2.5, "div_imobiliaria_pct": 1.5, "div_gerente_pct": 0.5,
        "max_parc_loteadora": 6, "max_parc_intermediacao": 8, "indice": "INCC", "periodicidade_correcao": "anual",
        "projecao_indice_pct": 5.0},
    "reserva_vale": {
        "dias_vencimento": [],
        "gestora_nome": "IDEAL", "desconto_prevenda_pct": 0, "desconto_campanha_pct": 0, "entrada_pct": 10,
        "intermediacao_pct": 10, "div_ideal_pct": 50, "luh_corretor_pct": 60, "planos_sem_juros": [12],
        "planos_price": [24, 36, 48, 60, 84, 120, 180, 240], "taxa_mensal_pct": 0.5, "baloes_qtd": 20,
        "baloes_mensais_qtd": 220, "baloes_pct_saldo": 28, "indice": "IPCA", "periodicidade_correcao": "anual",
        "projecao_indice_pct": 4.5},
    "unique": {
        "dias_vencimento": [5, 6, 9, 25],
        "entrada_min_pct": 8, "ato_min_pct": 2, "comissao_pct": 5,
        "desconto_modo": "entrada_menos_comissao", "desconto_avista_ativo": True,
        "faixas_desconto": [{"entrada": 8, "desconto": 3}, {"entrada": 9, "desconto": 4}, {"entrada": 10, "desconto": 5}, {"entrada": 15, "desconto": 10}],
        "taxas_prazo": [{"ate": 36, "taxa": 0}, {"ate": 48, "taxa": 0.5}, {"ate": 180, "taxa": 0.6}],
        "taxa_plano_facil_pct": 0.65, "plano_facil_ativo": True, "pf_qtd": 24, "pf_valor": 1299, "prazo_max": 180,
        "prazos_exibir": [36, 48, 60, 120, 180], "acrescimo_entrada_parcelada_pct": 0.5, "max_faixas_entrada": 3,
        "inter_taxa_pct": 0.5, "inter_max_pct": 30, "inter_max_mult": 6, "idade_max": 80, "indice": "IPCA",
        "periodicidade_correcao": "mensal", "projecao_indice_pct": 4.5},
    "padrao": {},
    "casas_vale": {
        "dias_vencimento": [],
        "gestora_nome": "IDEAL", "lote_base_m2": 200, "valor_m2_adicional": 600, "gestao_pct": 5, "intermediacao_pct": 5,
        "sinal_parcelas_max": 3, "entrada_chaves_pct": 5, "parc_entrada_qtd": 24, "chaves_qtd": 1, "mensais_qtd": 215,
        "mensais_qtd_desconto": 220, "taxa_mensal_pct": 1, "luh_corretor_pct": 60, "desconto_vagas": 10, "previsao_chaves": "",
        "indice": "INCC até as chaves; IPCA + 1% a.m. após",
        "condicoes": {"normal": {"sinal_pct": 10, "entrada_pct": 10, "entrada_min_pct": 5},
                      "especial": {"sinal_pct": 6.5, "entrada_pct": 13.5, "entrada_min_pct": 8.5}},
        "modelos": [
            {"nome": "Buriti (térrea)", "area_construida": 109.72, "valor_200": 901010, "desconto": 20000, "entrada_maior": 300000, "chaves_qtd": 2},
            {"nome": "Ipê (térrea)", "area_construida": 127.20, "valor_200": 1064970, "desconto": 50000, "entrada_maior": 400000, "chaves_qtd": 1},
            {"nome": "Jacarandá (sobrado)", "area_construida": 146.21, "valor_200": 1166040, "desconto": 20000, "entrada_maior": 300000, "chaves_qtd": 2},
            {"nome": "Copaíba", "area_construida": 189.30, "valor_200": 1396600, "desconto": 50000, "entrada_maior": 400000, "chaves_qtd": 1}]},
}

COMMON_RULES = {"prazo_reserva_h": 48, "limite_reservas": 0, "limite_desconto_corretor_pct": 2, "validade_orcamento_dias": 7,
                "prazo_resposta_extra_h": 12, "aviso_vencimento_h": 6}
