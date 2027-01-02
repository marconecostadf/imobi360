"""Motor de cálculo por loteamento. Todos os parâmetros vêm de `regras` (editáveis)."""
from decimal import Decimal, ROUND_HALF_UP
import calendar
import re
import math
from datetime import date, datetime
from num2words import num2words


def num(v):
    """Número tolerante a dados antigos: None, "", "R$ 50.000,00", "5,5" ou "300000.00"."""
    if isinstance(v, (int, float)):
        return float(v)
    t = re.sub(r"[^\d,.\-]", "", str(v or ""))
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t) if t not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


CAMPOS_NUM = {"valor", "valor_final", "valor_base", "valor_tabela", "desconto_tabela", "total", "saldo", "valor_lote", "valor_calculo", "diferenca_valor", "desconto_total", "desconto_negociado", "ultima", "ato", "urba",
              "comissao", "subtotal", "entrada_valor", "valor_parcela", "pct", "area", "total_entrada", "loteadora", "imobiliaria"}


def normaliza_numeros(o):
    """Converte para número os campos monetários gravados como texto em propostas/simulações antigas."""
    if isinstance(o, dict):
        return {k: (num(v) if k in CAMPOS_NUM and isinstance(v, str) else normaliza_numeros(v)) for k, v in o.items()}
    if isinstance(o, list):
        return [normaliza_numeros(x) for x in o]
    return o


def r2(x):
    if not isinstance(x, (int, float)):
        x = num(x)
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


class Critica(str):
    """Erro por regra comercial do produto (entrada mínima, prazo máximo...): o cálculo fecha, então o gerente pode autorizar.
    Erro de preenchimento ou conta que não fecha continua texto comum e não tem autorização.
    detalhe = valor informado: a autorização vale só para ele (ver chave).
    funcao = permissão que dispensa o pedido só nesta crítica (além de "orcamento.autorizar", que dispensa em todas)."""
    def __new__(cls, msg, detalhe="", funcao=None):
        o = super().__new__(cls, msg)
        o.funcao = funcao
        o.chave = f"{msg}|{detalhe}"
        return o


MAX_PARC_AUTORIZAVEL = 60  # acima disso é erro de digitação, não pedido ao gerente
MAX_PRAZO_AUTORIZAVEL = 600


def dia_permitido(d, dias):
    """Dia de vencimento aceito no produto; no fim do mês curto vale o último dia (dia 30 vira 28 em fevereiro)."""
    return not dias or d.day in dias or (d.day == calendar.monthrange(d.year, d.month)[1] and max(dias) > d.day)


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
        msg = f"Dia de vencimento {d:02d} não permitido. Dias deste loteamento: {', '.join(f'{x:02d}' for x in sorted(dias))}."
        err.append(Critica(msg) if 1 <= d <= 31 else msg)
    if not 1 <= d <= 31:
        err.append("Dia de vencimento deve estar entre 01 e 31.")
        d = pv.day
    if pv < hoje:
        err.append(f"O primeiro vencimento ({fmt_d(pv)}) não pode ser anterior à data da simulação ({fmt_d(hoje)}).")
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


# ---------------- REGRA GERAL PRICE (Botânico, Reserva do Vale, Vale do Sol) ----------------
def _apurar(lot, regras, p, hoje, mem, alert):
    valor = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    mem.append(f"1. Valor do lote (tabela vigente): {brl(valor)}")
    base = valor
    camp = float(regras.get("desconto_campanha_valor") or 0)
    val = parse_date(regras.get("desconto_campanha_validade"))
    if camp and val and val < hoje:
        alert.append(f"Campanha {regras.get('desconto_campanha_nome')} vencida em {fmt_d(val)} — desconto não aplicado.")
        camp = 0
    if camp:
        base = r2(base - camp)
        mem.append(f"   (−) Desconto {regras.get('desconto_campanha_nome') or 'de campanha'}: {brl(camp)}")
    for k, nome in (("desconto_prevenda_pct", "pré-venda"), ("desconto_campanha_pct", "campanha")):
        pc = float(regras.get(k) or 0)
        if pc:
            d = r2(base * pc / 100)
            base = r2(base - d)
            mem.append(f"   (−) Desconto de {nome} {pct(pc)}: {brl(d)}")
    dneg = r2(desconto_negociado(p, valor))
    apurado = r2(base - dneg)
    if dneg:
        mem.append(f"   (−) Desconto informado: {brl(dneg)} ({pct(dneg / valor * 100) if valor else '0%'} do valor do lote)")
    mem.append(f"2. VALOR APURADO = {brl(valor)} − desconto {brl(valor - apurado)} = {brl(apurado)}")
    return valor, base, dneg, apurado


def _entrada(regras, p, apurado, mem, err):
    padrao, minimo = float(regras.get("entrada_padrao_pct") or 0), float(regras.get("entrada_min_pct") or 0)
    entrada = r2(entrada_informada(p, apurado, padrao))
    if entrada < r2(apurado * minimo / 100) - 0.005:
        msg = f"Entrada mínima do loteamento é {pct(minimo)} ({brl(apurado * minimo / 100)}). Informada: {pct(entrada / apurado * 100 if apurado else 0)} ({brl(entrada)})."
        err.append(Critica(msg, entrada) if entrada > 0 else msg)
    if entrada >= apurado:
        err.append("Entrada não pode ser igual ou maior que o valor apurado.")
    mem.append(f"3. ENTRADA = {brl(apurado)} × {pct(entrada / apurado * 100 if apurado else 0)} = {brl(entrada)}")
    return entrada


def _planos_price(regras, p, apurado, entrada, pv, dia, mem, err, anual_id="anual"):
    fin = r2(apurado - entrada)
    mem.append(f"4. VALOR A FINANCIAR = {brl(apurado)} − {brl(entrada)} = {brl(fin)}")
    i = float(regras.get("taxa_mensal_pct") or 0) / 100
    primeira = vm(pv, 1, dia)
    planos, passo = [], 5
    for n in regras.get("planos_sem_juros") or []:
        n = int(n)
        pm = r2(fin / n)
        planos.append({"id": str(n), "nome": f"{n}x sem juros", "taxa_mensal": 0,
                       "series": [{"descricao": "Mensais sem juros", "qtd": n, "valor": pm, "inicio": fmt_d(primeira), "periodicidade": "mensal"}],
                       "total": r2(pm * n + entrada)})
        mem.append(f"{passo}. Plano sem juros {n}x: {brl(fin)} ÷ {n} = {brl(pm)}")
        passo += 1
    pmax = int(regras.get("prazo_max") or 0)
    prazos = [int(x) for x in regras.get("planos") or []]
    extra = int(p.get("prazo_direto") or 0)
    if extra and extra not in prazos and extra not in [int(x) for x in regras.get("planos_sem_juros") or []]:
        if pmax and extra > pmax:
            msg = f"Prazo máximo do plano direto é de {pmax} meses. Pedido: {extra} meses."
            err.append(Critica(msg, extra) if extra <= MAX_PRAZO_AUTORIZAVEL else msg)
        if 0 < extra <= MAX_PRAZO_AUTORIZAVEL:
            prazos.append(extra)
    for n in sorted(set(prazos)):
        pm = r2(price(fin, i, n))
        planos.append({"id": str(n), "nome": f"{n}x mensais" + (f" ({pct(i * 100)} a.m.)" if i else " (0% a.m.)"), "taxa_mensal": i * 100,
                       "series": [{"descricao": "Mensais (Price)" if i else "Mensais", "qtd": n, "valor": pm, "inicio": fmt_d(primeira), "periodicidade": "mensal"}],
                       "total": r2(pm * n + entrada), "projecao": _projecao(regras, pm, n)})
        mem.append(f"{passo}. Plano direto {n}x: " + (f"Price({brl(fin)}; {pct(i * 100)} a.m.; {n}) = {brl(pm)}" if i else f"{brl(fin)} ÷ {n} = {brl(pm)} (taxa 0%)"))
        passo += 1
    qa, qm = int(regras.get("anual_qtd") or 0), int(regras.get("anual_mensal_qtd") or 0)
    if qa and qm:
        sobre_apurado = (regras.get("anual_base") or "valor_apurado") == "valor_apurado"
        base = apurado if sobre_apurado else fin
        ap = float(regras.get("anual_pct") or 0)
        anuais = r2(base * ap / 100)
        fin_m = r2(fin - anuais)
        ia = float(regras.get("taxa_anual_pct") or 0) / 100
        mens, anual = r2(price(fin_m, i, qm)), r2(price(anuais, ia, qa))
        planos.append({"id": anual_id, "nome": f"{qm} mensais + {qa} anuais", "taxa_mensal": i * 100, "taxa_anual": ia * 100,
                       "series": [{"descricao": "Mensais (Price)", "qtd": qm, "valor": mens, "inicio": fmt_d(primeira), "periodicidade": "mensal"},
                                  {"descricao": "Anuais (Price)", "qtd": qa, "valor": anual, "inicio": fmt_d(vm(pv, 12, dia)), "periodicidade": "anual"}],
                       "total": r2(mens * qm + anual * qa + entrada), "projecao": _projecao(regras, mens, qm)})
        mem.append(f"{passo}. Plano com anuais: VALOR DAS ANUAIS = {pct(ap)} × {'VALOR APURADO' if sobre_apurado else 'SALDO APÓS A ENTRADA'} {brl(base)} = {brl(anuais)}")
        mem.append(f"   VALOR A FINANCIAR (mensais) = {brl(apurado)} − {brl(anuais)} − {brl(entrada)} = {brl(fin_m)}" if sobre_apurado
                   else f"   VALOR A FINANCIAR (mensais) = {brl(fin)} − {brl(anuais)} = {brl(fin_m)}")
        mem.append(f"   PARCELA MENSAL = Price({brl(fin_m)}; {pct(i * 100)} a.m.; {qm}) = {brl(mens)}")
        mem.append(f"   PARCELA ANUAL = Price({brl(anuais)}; {regras.get('taxa_anual_pct')}% a.a.; {qa}) = {brl(anual)}")
    return fin, planos


def _indice(regras):
    return " ".join(x for x in (regras.get("indice"), regras.get("periodicidade_correcao")) if x)


# ---------------- BOTÂNICO ----------------
MAX_PARC_ENTRADA_BOTANICO = 6  # GRUPOCAP e imobiliária: de 1 a 6 parcelas


def _qtd_parc_entrada(p, chave, max_regra, rotulo, err):
    """Quantidade de parcelas da entrada: só positiva, de 1 até 6 (ou o máximo menor da regra)."""
    lim = max(1, min(int(float(max_regra or MAX_PARC_ENTRADA_BOTANICO)), MAX_PARC_ENTRADA_BOTANICO))
    v = p.get(chave)
    try:
        n = int(float(v)) if v not in (None, "", 0, "0") else 1  # vazio/0 = 1 parcela (comportamento antigo)
    except (TypeError, ValueError):
        n = 1
    if n < 1 or n > lim:
        msg = f"Parcelas da {rotulo}: informe de 1 a {lim}."
        if lim < n <= MAX_PARC_AUTORIZAVEL:
            err.append(Critica(msg, n))
            return n
        err.append(msg)
    return max(1, min(n, lim))


def calc_botanico(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    valor, base, dneg, final = _apurar(lot, regras, p, hoje, mem, alert)
    entrada = _entrada(regras, p, final, mem, err)
    pv = parse_date(p.get("primeiro_vencimento")) or hoje
    dia = dia_venc(regras, p, pv, hoje, err)
    saldo, planos = _planos_price(regras, p, final, entrada, pv, dia, mem, err, "anual")
    inter = r2(final * float(regras.get("intermediacao_pct", 4.5)) / 100)
    grupocap = r2(entrada - inter)
    if grupocap < 0:
        err.append(f"Entrada deve cobrir ao menos a intermediação ({brl(inter)}).")
    sig = regras.get("loteadora_sigla", "GRUPOCAP")
    mem.append(f"Divisão da entrada: intermediação imobiliária = {pct(regras.get('intermediacao_pct', 4.5))} × {brl(final)} = {brl(inter)}; {sig} = {brl(entrada)} − {brl(inter)} = {brl(grupocap)}")
    div = {k: r2(final * float(regras.get(k, 0)) / 100) for k in ("div_corretor_pct", "div_imobiliaria_pct", "div_gerente_pct")}
    q_l = _qtd_parc_entrada(p, "parc_loteadora_qtd", regras.get("max_parc_loteadora"), sig, err)
    q_i = _qtd_parc_entrada(p, "parc_inter_qtd", regras.get("max_parc_intermediacao"), "intermediação", err)
    partes = [
        {"nome": sig, "valor": grupocap, "extenso": extenso(max(grupocap, 0)),
         "parcelas": parcelas(max(grupocap, 0), q_l, pv, p.get("tipo_pagamento_loteadora") or "Boleto", dia=dia)},
        {"nome": "Intermediação imobiliária", "valor": inter, "extenso": extenso(inter),
         "parcelas": parcelas(inter, q_i, pv, p.get("tipo_pagamento_inter") or "Pix", dia=dia),
         "divisao": {"corretor": div["div_corretor_pct"], "imobiliaria": div["div_imobiliaria_pct"], "gerente": div["div_gerente_pct"]}},
    ]
    return _result(valor_base=r2(valor), valor_final=final, desconto_total=r2(valor - final), desconto_negociado=dneg,
                   desconto_negociado_pct=(dneg / valor * 100 if valor else 0), entrada={"total": entrada, "pct": entrada / final * 100 if final else 0, "partes": partes},
                   saldo=saldo, planos=planos, memoria=mem, alertas=alert, erros=err, indice=_indice(regras))


# ---------------- RESERVA DO VALE ----------------
def calc_reserva_vale(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    valor, base, dneg, final = _apurar(lot, regras, p, hoje, mem, alert)
    entrada = _entrada(regras, p, final, mem, err)
    pv = parse_date(p.get("primeiro_vencimento")) or hoje
    dia = dia_venc(regras, p, pv, hoje, err)
    saldo, planos = _planos_price(regras, p, final, entrada, pv, dia, mem, err, "baloes")
    inter = r2(final * float(regras.get("intermediacao_pct", 10)) / 100)
    if entrada < inter - 0.005:
        err.append(f"Entrada deve cobrir ao menos a intermediação ({brl(inter)}).")
    ideal = math.floor(round(inter * float(regras.get("div_ideal_pct", 50)), 6)) / 100
    luh = r2(inter - ideal)
    prop = r2(entrada - inter)
    luh_c = r2(luh * float(regras.get("luh_corretor_pct", 60)) / 100)
    g = regras.get("gestora_nome", "IDEAL")
    pn = regras.get("proprietaria_nome") or "Proprietária"
    mem.append(f"Divisão da entrada: intermediação imobiliária = {pct(regras.get('intermediacao_pct', 10))} × {brl(final)} = {brl(inter)} "
               f"({g} {pct(regras.get('div_ideal_pct', 50))} = {brl(ideal)}; LUH IMÓVEIS = {brl(luh)}); {pn} = {brl(entrada)} − {brl(inter)} = {brl(max(prop, 0))}")
    partes = [
        {"nome": g, "valor": ideal, "extenso": extenso(ideal),
         "parcelas": parcelas(ideal, p.get("parc_ideal_qtd") or 1, pv, p.get("tipo_pagamento_ideal") or "Boleto", int(p.get("parc_ideal_periodo") or 1), dia=dia)},
        {"nome": "LUH IMÓVEIS", "valor": luh, "extenso": extenso(luh),
         "parcelas": parcelas(luh, p.get("parc_luh_qtd") or 1, pv, p.get("tipo_pagamento_luh") or "Pix", int(p.get("parc_luh_periodo") or 1), dia=dia),
         "divisao": {"corretor": luh_c, "gerente": r2(luh - luh_c)}},
    ]
    if prop > 0.005:
        partes.append({"nome": pn, "valor": prop, "extenso": extenso(prop), "loteadora": True,
                       "parcelas": parcelas(prop, 1, pv, p.get("tipo_pagamento_ideal") or "Boleto", dia=dia)})
    return _result(valor_base=r2(valor), valor_final=final, desconto_total=r2(valor - final), desconto_negociado=dneg,
                   desconto_negociado_pct=(dneg / valor * 100 if valor else 0), entrada={"total": entrada, "pct": entrada / final * 100 if final else 0, "partes": partes},
                   saldo=saldo, planos=planos, memoria=mem, alertas=alert, erros=err, indice=_indice(regras))


# ---------------- VALE DO SOL (regra simples) ----------------
def calc_simples(lot, regras, p):
    hoje = parse_date(p.get("data_base")) or date.today()
    mem, alert, err = [], [], []
    valor, base, dneg, final = _apurar(lot, regras, p, hoje, mem, alert)
    entrada = _entrada(regras, p, final, mem, err)
    pv = parse_date(p.get("primeiro_vencimento")) or hoje
    dia = dia_venc(regras, p, pv, hoje, err)
    saldo, planos = _planos_price(regras, p, final, entrada, pv, dia, mem, err)
    planos += _planos_anuais_fixos(lot, regras, saldo, entrada, pv, dia, mem, len(mem), alert)
    nome = regras.get("loteadora_sigla") or "Entrada"
    partes = [{"nome": nome, "valor": entrada, "extenso": extenso(entrada), "parcelas": parcelas(entrada, 1, pv, "Boleto", dia=dia)}]
    cp = float(regras.get("coordenacao_pct") or 0)
    coord = {"pct": cp, "valor": r2(final * cp / 100)} if cp else None
    if coord:
        mem.append(f"Coordenação {pct(cp)} × {brl(final)} = {brl(coord['valor'])} (cobrada à parte; não reduz o saldo a parcelar)")
    return _result(valor_base=r2(valor), valor_final=final, desconto_total=r2(valor - final), desconto_negociado=dneg,
                   desconto_negociado_pct=(dneg / valor * 100 if valor else 0), entrada={"total": entrada, "pct": entrada / final * 100 if final else 0, "partes": partes},
                   saldo=saldo, planos=planos, memoria=mem, alertas=alert, erros=err, indice=_indice(regras), coordenacao=coord)


def _planos_anuais_fixos(lot, regras, fin, entrada, pv, dia, mem, passo, alert):
    """Planos com 1 parcela anual fixa por ano (13ª parcela); valor da anual vem da tabela do lote."""
    out, imp = [], lot.get("planos_impressos") or {}
    i = float(regras.get("taxa_mensal_pct") or 0) / 100
    for n in regras.get("planos_anuais") or []:
        n, q = int(n), int(n) // 12
        av = float(imp.get(f"anual_{n}_b") or 0)
        if not av:
            continue
        resto = r2(fin - av * q)
        if resto <= 0:
            alert.append(f"Plano {n}x + {q} anuais não disponível: o saldo ({brl(fin)}) não cobre as anuais da tabela ({q} × {brl(av)}).")
            continue
        pm = r2(price(resto, i, n))
        out.append({"id": f"anual_{n}", "nome": f"{n} mensais + {q} anuais", "taxa_mensal": i * 100,
                    "series": [{"descricao": "Mensais", "qtd": n, "valor": pm, "inicio": fmt_d(vm(pv, 1, dia)), "periodicidade": "mensal"},
                               {"descricao": "Anuais (13ª parcela)", "qtd": q, "valor": av, "inicio": fmt_d(vm(pv, 12, dia)), "periodicidade": "anual"}],
                    "total": r2(pm * n + av * q + entrada), "projecao": _projecao(regras, pm, n)})
        mem.append(f"{passo + 1}. Plano {n}x + {q} anuais: anuais da tabela {q} × {brl(av)} = {brl(av * q)}; mensal = ({brl(fin)} − {brl(av * q)}) ÷ {n} = {brl(pm)}" + (f" (Price {pct(i * 100)} a.m.)" if i else " (taxa 0%)"))
        passo += 1
    return out


# ---------------- UNIQUE (URBA) ----------------
def _taxa_prazo(regras, n):
    for f in sorted(regras.get("taxas_prazo", []), key=lambda x: x["ate"]):
        if n <= int(f["ate"]):
            return float(f["taxa"]) / 100
    return None


def desconto_especial(p, base):
    """Unique: desconto digitado à mão (R$ ou % do valor do lote sem desconto). Entra no lugar do automático (entrada menor ou
    condição combinada na hora) e fica fora do padrão:
    pede autorização ao gerente, menos para quem tem a função "desconto.especial" (só vê o alerta)."""
    if p.get("desconto_especial") not in (True, "true", 1, "1"):
        return 0.0
    try:
        v = float(str(p.get("desconto_especial_valor") or 0).replace(",", "."))
    except ValueError:
        return 0.0
    return r2(base * v / 100 if (p.get("desconto_especial_tipo") or "valor") == "pct" else v)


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
    impresso = lot.get("desconto_tabela") and lot.get("valor_tabela")
    mem.append(f"1. VALOR DO LOTE SEM DESCONTO (tabela vigente Urba): {brl(T)}" + (f" (valor impresso, já com o desconto de tabela de {brl(lot['desconto_tabela'])})" if impresso else ""))
    com_pct = float(regras.get("comissao_pct", 5))
    d_esp = desconto_especial(p, T)
    if p.get("desconto_especial") in (True, "true", 1, "1"):
        p = {**p, "urba_avista": False}  # o especial substitui o desconto automático da faixa
    if d_esp < 0 or (d_esp and d_esp >= T):
        err.append("Desconto especial inválido: informe um valor maior que zero e menor que o valor do lote.")
        d_esp = 0.0
    u_def = float(regras.get("entrada_urba_pct", 3))
    ev = p.get("entrada_valor")
    urba = r2(T * u_def / 100 if ev in (None, "") else (T * float(ev) / 100 if (p.get("entrada_tipo") or "pct") == "pct" else float(ev)))
    ep = urba if ev not in (None, "") and (p.get("abater_comissao") in (True, "true", 1, "1") or abs(urba - r2(T * u_def / 100)) > 0.005) else 0.0
    ab_lim = r2(T * max([float(f["entrada"]) for f in regras.get("faixas_desconto", [])] or [10]) / 100)
    ab_disp = ev not in (None, "") and urba > ab_lim + 0.005
    abater = p.get("abater_comissao") in (True, "true", 1, "1") and ab_disp
    if not abater and abs(urba - r2(T * u_def / 100)) <= 0.005:
        ep = 0.0
    if ep > 0 and T:
        if abater:
            avq = p.get("urba_avista") in (True, "true", 1, "1")
            cands = sorted({float(f["desconto"]) for f in regras.get("faixas_desconto", [])} | {0.0}, reverse=True) if avq else [0.0]
            for lim_c in cands:
                com_c = r2(r2(T - r2(T * lim_c / 100) - d_esp) * com_pct / 100)
                u_c = r2(ep - com_c)
                up = u_c / T * 100
                lim_real = _faixa_desconto(regras, up) if avq and up >= u_def - 1e-9 else 0.0
                if abs(lim_real - lim_c) < 1e-9:
                    break
            urba = u_c
        if urba <= 0:
            err.append("Entrada pretendida menor ou igual à comissão da imobiliária: não sobra valor para o Ato Urba.")
        mem.insert(0, f"0. ENTRADA PRETENDIDA PELO CLIENTE = {brl(ep)} " + ("(comissão abatida deste valor: Ato Urba = entrada pretendida − comissão da imobiliária; faixa de desconto conferida)" if abater else "(somente Urba: Ato Urba = entrada pretendida; comissão da imobiliária cobrada à parte)"))
    u_pct = urba / T * 100 if T else 0
    ato_min = r2(T * float(regras.get("ato_min_pct", 1)) / 100)
    if urba < ato_min - 0.005:
        err.append(Critica(f"Ato Urba mínimo é {pct(regras.get('ato_min_pct', 1))} do valor do lote sem desconto ({brl(ato_min)}). Informado: {brl(urba)}.", urba))
    e_min = float(regras.get("entrada_min_pct", 8))
    # entrada mínima considera o total pago à Urba (Ato Urba + diferença parcelada até 3%) + comissão
    if max(u_pct, float(regras.get("entrada_urba_pct", 3))) + com_pct < e_min - 1e-6:
        err.append(Critica(f"Entrada mínima é {pct(e_min)} (Ato Urba + diferença até 3% + comissão de {pct(com_pct)}).", urba))
    n_e = int(p.get("entrada_parcelas") or 0)
    max_e = int(float(regras.get("max_parc_entrada") or 0))  # cadastro do produto; 0 = sem limite
    if n_e < 0 or (max_e and n_e > max_e):
        msg = f"Parcelas da entrada: no máximo {max_e} (cadastro do produto)." if max_e else "Parcelas da entrada não podem ser negativas."
        err.append(Critica(msg, n_e) if 0 < n_e <= MAX_PARC_AUTORIZAVEL else msg)
    u_ref = float(regras.get("entrada_urba_pct", 3))
    dif = r2(T * u_ref / 100 - urba) if u_pct < u_ref - 1e-9 else 0.0
    if dif and not n_e:
        err.append(f"Ato Urba menor que {pct(u_ref)}: informe o nº de parcelas da entrada para parcelar a diferença ({brl(dif)}).")
    if dif and n_e:
        alert.append(f"Ato abaixo de {pct(u_ref)} – diferença de {brl(dif)} parcelada em {n_e} vezes de {brl(r2(dif / n_e))}")
    mem.append(f"2. ATO URBA = {brl(T)} × {pct(u_pct)} = {brl(urba)} (sempre sobre o valor do lote sem desconto)")
    avista, abaixo = p.get("urba_avista") in (True, "true", 1, "1"), False
    if avista and u_pct < u_ref - 1e-9:
        faixa_min = _faixa_desconto(regras, u_ref) or min([float(f["desconto"]) for f in regras.get("faixas_desconto", [])] or [0.0])
        if p.get("desconto_abaixo_min") in (True, "true", 1, "1") and faixa_min:
            # marcado à mão com a entrada abaixo do padrão: vale a menor faixa, só com autorização
            abaixo = True
            err.append(Critica(f"Desconto Urba de {pct(faixa_min)} com Ato Urba de {pct(u_pct)}, abaixo do padrão de {pct(u_ref)}.", f"{urba}|{faixa_min}"))
        else:
            alert.append(f"À VISTA desligado: Ato Urba abaixo de {u_ref:g}%")
            avista = False
    lim = faixa_min if abaixo else _faixa_desconto(regras, u_pct) if avista else 0.0
    d_auto = r2(T * lim / 100)
    d = r2(d_auto + d_esp)  # automático (faixa) ou especial (digitado): nunca os dois
    mem.append(f"3. DESCONTO URBA = " + (f"{pct(lim)} × {brl(T)} = {brl(d_auto)} (" + ("menor faixa, com autorização" if abaixo else f"À VISTA ligado; faixa do Ato Urba de {pct(u_pct)}") + ")" if avista else "R$ 0,00 (À VISTA desligado)"))
    if d_esp:
        esp_pct = pct(d_esp / T * 100)
        mem.append(f"3a. DESCONTO ESPECIAL (informado) = {brl(d_esp)} ({esp_pct} de {brl(T)}), no lugar do desconto automático")
        err.append(Critica(f"Desconto especial de {brl(d_esp)} ({esp_pct} do valor do lote), com Ato Urba de {pct(u_pct)}.", f"{d_esp}|{urba}", "desconto.especial"))
    if dif:
        mem.append(f"   Diferença até {pct(u_ref)} = ({pct(u_ref)} − {pct(u_pct)}) × {brl(T)} = {brl(dif)}, parcelada junto com a entrada")
    V = r2(T - d)
    mem.append(f"4. VALOR COM DESCONTO = {brl(T)} − {brl(d)} = {brl(V)}")
    com = r2(V * com_pct / 100)
    mem.append(f"5. COMISSÃO DA IMOBILIÁRIA = {brl(V)} × {pct(com_pct)} = {brl(com)}")
    n_e0 = int(p.get("entrada_parcelas") or 0)
    com_parc = []
    # Urba parcelada: "Parcelar também a entrada da imobiliária?" (SIM padrão) – NÃO = comissão integral no ato
    parc_disp = bool(n_e0) and com > 0
    parc_imob = parc_disp and p.get("parcelar_imob") not in (False, "false", 0, "0", "nao")
    ai_vis = parc_imob or (not n_e0 and u_pct < float(regras.get("entrada_urba_pct", 3)) - 1e-9 and com > 0)
    ai, ai_trav, ai_aj = com, False, False
    if ai_vis:
        # Ato Urba abaixo de 3%: ATO IMOB (0 até a comissão) no ato; o restante da comissão vai parcelado junto com a entrada da Urba (mesma qtd e datas)
        if not n_e0:
            ai_trav = True
            alert.append("Sem parcelamento da entrada da Urba: comissão da imobiliária paga integralmente no ato")
        else:
            raw = p.get("ato_imob_valor")
            try:
                v = float(str(raw).replace(",", ".")) if raw not in (None, "") else None
            except ValueError:
                v = None
            ai = r2(V * u_pct / 100) if v is None else r2(V * v / 100 if (p.get("ato_imob_tipo") or "pct") == "pct" else v)
            ai = max(ai, 0.0)
            if ai > com + 0.005:
                ai_aj = v is not None
                if ai_aj:
                    alert.append(f"Ato Imob ajustado para o máximo: a comissão da imobiliária é {brl(com)}")
                ai = com
            rest = r2(com - ai)
            if rest > 0:
                pc = r2(rest / n_e0)
                com_parc = [pc] * (n_e0 - 1) + [r2(rest - pc * (n_e0 - 1))]
            mem.append(f"5a. ATO IMOB = {brl(ai)} ({pct(ai / V * 100 if V else 0)} do valor final; máximo = comissão {brl(com)})" +
                       (f"; restante da comissão {brl(rest)} em {n_e0} × {brl(com_parc[0])} nas mesmas datas da entrada da Urba" if com_parc else ""))
    ato = r2(urba + ai)
    mem.append(f"6. ATO DO CLIENTE = Ato Urba {brl(urba)} + " + (f"Ato Imob {brl(ai)} = {brl(ato)}" if ai_vis else f"comissão {brl(com)} = {brl(ato)}"))
    acr_pct = float(regras.get("acrescimo_entrada_parcelada_pct", 0.5))
    acres = T * acr_pct / 100 if n_e and not dif else 0
    pe = r2(acres / n_e) if n_e else 0
    acres_tot = r2(pe * n_e) if n_e else 0
    pd = r2(dif / n_e) if n_e and dif else 0.0
    dif_parc = [pd] * n_e if pd else []
    dif_tot = r2(pd * n_e) if pd else dif
    if n_e and dif_parc:
        mem.append(f"7. ENTRADA PARCELADA (sem acréscimo, Ato Urba abaixo de {pct(u_ref)}) = diferença do Ato Urba {brl(dif)} ÷ {n_e} = {n_e} × {brl(pd)} = {brl(dif_tot)}")
    elif n_e:
        mem.append(f"7. ENTRADA PARCELADA = {brl(T)} × {pct(acr_pct)} = {brl(acres)} ÷ {n_e} = {n_e} × {brl(pe)}")
    pf = bool(p.get("plano_facil")) and regras.get("plano_facil_ativo", True)
    pf_q, pf_v = int(regras.get("pf_qtd", 24)), float(regras.get("pf_valor", 1299))
    pf_tot = r2(pf_q * pf_v)
    ipf = float(regras.get("taxa_plano_facil_pct", 0.65)) / 100
    nf = int(regras.get("pf_parcelas_financiamento", 156))
    pf_todos = regras.get("pf_taxa_modo", "todos") != "faixa"
    if pf:
        regra_taxa = f"taxa do Plano Fácil {pct(ipf * 100)} a.m. em todos os prazos" if pf_todos else f"{pf_q} + {nf} a {pct(ipf * 100)} a.m., demais prazos à taxa da faixa"
        mem.append(f"8. PLANO FÁCIL (em todos os planos; {regra_taxa}) = {pf_q} × {brl(pf_v)} = {brl(pf_tot)}")
    def _num(x, f):
        try:
            return f(float(str(x).replace(",", ".")))
        except (TypeError, ValueError):
            return 0
    inters = [{**x, "qtd": _num(x.get("qtd"), int), "total": _num(x.get("total"), float)} for x in (p.get("intermediarias") or [])]
    inters = [x for x in inters if x["qtd"] > 0 and x["total"] > 0]
    tot_inter = r2(sum(float(x["total"]) for x in inters))
    cnt_inter = sum(int(x["qtd"]) for x in inters)
    saldo = r2(T - d - urba - dif_tot - com - acres_tot - tot_inter)
    mem.append(f"9. SALDO A FINANCIAR = {brl(T)} − {'Desconto especial' if d_esp else 'Desconto Urba'} {brl(d)} − Ato Urba {brl(urba)}" + (f" − diferença até 3% parcelada {brl(dif_tot)}" if dif else "") + f" − comissão {brl(com)}" + (f" − entrada parcelada {brl(acres_tot)}" if acres_tot else "") +
               (f" − intermediárias {brl(tot_inter)}" if tot_inter else "") + f" = {brl(saldo)}")
    if d_esp and saldo - (pf_tot if pf else 0) <= 0:
        err.append("Desconto especial maior que o saldo a financiar: a conta não fecha. Reduza o desconto.")
    prazo_max = int(regras.get("prazo_max", 180))
    prazo = int(p.get("prazo") or prazo_max)
    if prazo > prazo_max or prazo < 1:
        err.append(f"Prazo do plano direto deve ser de 1 a {prazo_max} meses (Prazo Máximo das Configurações).")
        prazo = min(max(prazo, 1), prazo_max)
    it = float(regras.get("inter_taxa_pct", 0.5)) / 100
    if cnt_inter and tot_inter > r2(V * float(regras.get("inter_max_pct", 30)) / 100) + 0.005:
        msg = f"O total das intermediárias não pode ultrapassar {pct(regras.get('inter_max_pct', 30))} do valor de venda."
        err.append(Critica(msg, tot_inter) if saldo - (pf_tot if pf else 0) > 0 else msg)  # maior que o saldo: a conta não fecha
    dia = int(p.get("dia_vencimento") or 0)
    pv = parse_date(p.get("primeiro_vencimento"))
    if not pv:
        pv = vm(hoje, 1, dia or hoje.day)
        if (pv - hoje).days < 30:
            pv = vm(pv, 1, dia or hoje.day)
    dia = dia_venc(regras, {**p, "dia_vencimento": dia}, pv, hoje, err)
    if dia and dia != pv.day and not p.get("primeiro_vencimento"):
        alvo = vm(pv.replace(day=1), 0).replace(day=min(dia, calendar.monthrange(pv.year, pv.month)[1]))
        pv = alvo if alvo > pv else vm(pv.replace(day=1), 1, dia)
    ipca = float(regras.get("ipca_estimado_am_pct") or 0) / 100

    def plano(pid, nome, n, i, com_pf):
        k = n_e + (pf_q if com_pf else 0)
        base = r2(saldo - pf_tot) if com_pf else saldo
        m = [f"    Saldo do plano = {brl(saldo)} − Plano Fácil {brl(pf_tot)} = {brl(base)}"] if com_pf else []
        if k:
            fator = (1 + i) ** k
            juros = r2(base * (fator - 1))
            s = r2(base + juros)
            m.append(f"10. CAPITALIZAÇÃO: {k} meses a {pct(i * 100)} a.m. (fator {fator:.6f}) = {brl(juros)} → SALDO CAPITALIZADO {brl(s)}")
        else:
            s = base
            m.append("10. Sem entrada parcelada nem Plano Fácil: sem capitalização")
        pm = r2(price(s, i, n))
        m.append(f"11. PARCELA DO FINANCIAMENTO = Price({brl(s)}; {pct(i * 100)} a.m.; {n}) = {brl(pm)}")
        series = []
        if com_pf:
            series.append({"descricao": "Plano Fácil", "qtd": pf_q, "valor": r2(pf_v), "inicio": fmt_d(vm(pv, n_e, dia)), "periodicidade": "mensal"})
        series.append({"descricao": "Mensais (Price)", "qtd": n, "valor": pm, "inicio": fmt_d(vm(pv, k, dia)), "periodicidade": "mensal"})
        tot_int_parc = 0.0
        for ib in inters:
            q, step = int(ib["qtd"]), 12 if (ib.get("periodicidade") or "anual") == "anual" else 6
            v = r2(price(float(ib["total"]), (1 + it) ** step - 1, q))
            tot_int_parc += v * q
            series.append({"descricao": f"Intermediárias ({ib.get('periodicidade') or 'anual'})", "qtd": q, "valor": v, "inicio": fmt_d(vm(pv, k + step, dia)), "periodicidade": ib.get("periodicidade") or "anual"})
            m.append(f"    Intermediárias: Price({brl(ib['total'])}; {pct(((1 + it) ** step - 1) * 100)} por período; {q}) = {q} × {brl(v)}")
        proj = None
        if ipca:
            proj = {"indice": regras.get("indice"), "taxa_estimada_am": ipca * 100, "periodicidade": regras.get("periodicidade_correcao") or "mensal", "ultima_parcela_estimada": r2(pm * (1 + ipca) ** (k + n)),
                    "aviso": "Projeção com IPCA estimado, apenas informativa; não entra na capitalização nem na parcela contratada."}
        return {"id": pid, "nome": nome, "taxa_mensal": i * 100, "memoria": m, "series": series, "saldo_capitalizado": s,
                "capitalizacao": {"meses": k, "taxa_mensal": i * 100, "saldo_capitalizado": s}, "projecao": proj,
                "total": r2(pm * n + (pf_tot if com_pf else 0) + ato + sum(com_parc) + pe * n_e + dif_tot + tot_int_parc), "_pm": pm, "_n": k + n, "_k": k}

    planos = []
    if pf and prazo > prazo_max - pf_q:
        alert.append(f"Com o Plano Fácil ligado o prazo do financiamento é de no máximo {prazo_max - pf_q} meses ({pf_q} do Plano Fácil + {prazo_max - pf_q} = {prazo_max}).")
        prazo = prazo_max - pf_q
    for n in sorted({int(x) for x in regras.get("prazos_exibir", [36, 48, 60, 120, 180])} | {prazo} | ({nf} if pf else set())):
        i = ipf if pf and (pf_todos or n == nf) else _taxa_prazo(regras, n)
        if (n + pf_q if pf else n) <= prazo_max and i is not None:
            planos.append({**plano(str(n), f"{n}x", n, i, pf), **({"subtitulo": "+ Plano Fácil"} if pf else {})})
    pid = str(p.get("plano_id") or "")
    pid = str(nf) if pid == "plano_facil" and pf else pid
    sel = next((x for x in planos if x["id"] == (pid or str(prazo))), None) or next((x for x in planos if x["id"] == str(prazo)), None)
    if sel:
        mem.extend(sel["memoria"])
        mem.append("12. Ordem das parcelas: ato → parcelas da entrada → Plano Fácil → financiamento" + (" (com intermediárias)" if inters else ""))
        if ipca:
            mem.append(f"13. Correção: {regras.get('indice', 'IPCA')} {regras.get('periodicidade_correcao', 'mensal')} sobre as parcelas (projeção com {pct(ipca * 100)} a.m., informativa)")
        n_fin = sel["_n"] - sel["_k"]
        mult = float(regras.get("inter_max_mult", 6))
        lim_q = int(regras.get("inter_max_qtd_longo", 6)) if n_fin >= int(regras.get("inter_prazo_corte", 72)) else int(regras.get("inter_max_qtd_curto", 4))
        if cnt_inter > lim_q:
            err.append(Critica(f"Quantidade máxima de intermediárias para este prazo: {lim_q}.", cnt_inter))
        for s in sel["series"]:
            if s["descricao"].startswith("Intermediárias") and s["valor"] > mult * sel["_pm"] + 0.005:
                err.append(Critica(f"Cada intermediária pode ser de no máximo {mult:g}× a parcela mensal ({brl(mult * sel['_pm'])}).", s["valor"]))
        for ib in inters:
            step = 12 if (ib.get("periodicidade") or "anual") == "anual" else 6
            if step * int(ib["qtd"]) > n_fin:
                err.append(Critica("As intermediárias devem estar dentro do período das parcelas mensais.", f"{step}x{ib['qtd']}/{n_fin}"))
        nasc = parse_date(p.get("cliente_nascimento"))
        if nasc:
            fim = add_months(pv, sel["_n"])
            idade = fim.year - nasc.year - ((fim.month, fim.day) < (nasc.month, nasc.day))
            if idade > int(regras.get("idade_max", 80)):
                err.append(Critica(f"O cliente não pode ultrapassar {regras.get('idade_max', 80)} anos ao fim do financiamento (teria {idade})."))
    for pl in planos:
        for k in ("_pm", "_n", "_k"):
            pl.pop(k, None)
    partes = [{"nome": "Ato Urba", "valor": urba, "extenso": extenso(urba), "parcelas": parcelas(urba, 1, hoje, "Boleto")},
              {"nome": "Comissão imobiliária", "valor": com, "extenso": extenso(com),
               "parcelas": (([{**x, "serie": "ato_imob", "descricao": "Ato Imob"} for x in parcelas(ai, 1, hoje, "Pix")] if ai > 0 else []) + [{"n": k + 2 if ai > 0 else k + 1, "valor": x, "vencimento": fmt_d(vm(pv, k, dia)), "tipo": "Boleto", "serie": "com"} for k, x in enumerate(com_parc)]) if com_parc else parcelas(com, 1, hoje, "Pix")}]
    if dif_parc:
        partes.append({"nome": f"Parcelas da diferença até {u_ref:g}%", "valor": dif_tot, "extenso": extenso(dif_tot),
                       "parcelas": [{"n": k + 1, "valor": x, "vencimento": fmt_d(vm(pv, k, dia)), "tipo": "Boleto", "serie": "dif"} for k, x in enumerate(dif_parc)]})
    if n_e and acres_tot:
        partes.append({"nome": "Parcelas de entrada", "valor": acres_tot, "extenso": extenso(acres_tot),
                       "parcelas": [{"n": k + 1, "valor": pe, "vencimento": fmt_d(vm(pv, k, dia)), "tipo": "Boleto"} for k in range(n_e)]})
    u_txt = f"{u_pct:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "% do valor do lote sem desconto"
    # com Ato Imob, o Ato Urba entra só dentro do "Ato do cliente" (antes aparecia em duas linhas)
    itens = [{"rotulo": "Ato do cliente (Urba + Imob)", "valor": ato, "detalhe": f"Ato: Urba {brl(urba)} + Imob {brl(ai)} = Total {brl(ato)} (Ato Urba = {u_txt})", "ato_imob": True}] if ai_vis \
        else [{"rotulo": "Ato Urba", "valor": urba, "detalhe": u_txt}]
    if avista:
        itens.append({"rotulo": "Desconto Urba (À VISTA)", "valor": d_auto, "detalhe": f"{pct(lim)} do valor do lote sem desconto"})
    if d_esp:
        itens.append({"rotulo": "Desconto especial", "valor": d_esp, "detalhe": f"{esp_pct} do valor do lote sem desconto"})
    if dif_parc and com_parc:
        itens.append({"rotulo": f"Parcelas da entrada (Urba + imobiliária)", "valor": r2(dif_tot + sum(com_parc)), "detalhe": f"{n_e} × (Urba {brl(pd)} + Imob {brl(com_parc[0])}) = {brl(r2(pd + com_parc[0]))} por parcela" + (f" (última {brl(r2(pd + com_parc[-1]))})" if com_parc[-1] != com_parc[0] else ""),
                      "nota": f"Ato Urba abaixo de {pct(u_ref)}: cada parcela soma a diferença da Urba ({brl(pd)}) e a comissão da imobiliária ({brl(com_parc[0])}), nas mesmas datas. Urba e imobiliária continuam cobradas separadamente."})
    if dif_parc:
        itens.append({"rotulo": f"Parcelas da diferença até {u_ref:g}%", "valor": dif_tot, "detalhe": f"{n_e} × {brl(pd)}",
                      "nota": f"Sem o acréscimo de {pct(acr_pct)}: com Ato Urba abaixo de {pct(u_ref)}, a entrada parcelada é só a diferença até {pct(u_ref)}, dividida em parcelas iguais. O acréscimo de {pct(acr_pct)} vale apenas com Ato Urba a partir de {pct(u_ref)}."})
    if n_e and acres_tot:
        itens.append({"rotulo": "Parcelas da entrada parcelada", "valor": acres_tot, "detalhe": f"{n_e} × {brl(pe)}"})
    itens.append({"rotulo": "Comissão da imobiliária", "valor": com, "detalhe": f"{pct(com_pct)} do valor com desconto" + (f" – Ato Imob {brl(ai)} + {n_e} × {brl(com_parc[0])} junto com a Urba" if com_parc else " – cobrada à parte, paga à imobiliária" if ep > 0 else "")})
    if ep > 0:
        itens.insert(0, {"rotulo": f"Entrada pretendida: {brl(ep)} " + ("(comissão abatida deste valor)" if abater else "(somente Urba)"), "valor": None,
                         "detalhe": (f"No ato: Ato Urba {brl(urba)} + Ato Imob {brl(ai)}; o restante da comissão (imobiliária) vai parcelado junto com a Urba em {n_e} vezes, pagas separadamente" if com_parc else f"Total no ato {brl(ato)} = Ato Urba {brl(urba)} (Urba) + comissão {brl(com)} (imobiliária), pagos separadamente"), "pretendida": True})
    return _result(valor_base=r2(T), valor_final=V, desconto_total=d, desconto_negociado=0.0, loteadora_nome="URBA",
                   desconto_negociado_pct=0.0, desconto_faixa_pct=(d_auto / T * 100 if T else 0), desconto_max_pct=lim, urba_avista=avista,
                   desconto_automatico=d_auto, desconto_especial=d_esp, desconto_especial_pct=(d_esp / T * 100 if T else 0),
                   entrada={"total": r2(urba + com), "comissao_parcelada": bool(com_parc), "pct": u_pct + com_pct, "urba": urba, "urba_pct": u_pct, "comissao": com, "ato": ato, "diferenca_urba": dif_tot, "ato_imob_visivel": ai_vis, "ato_imob": ai if ai_vis else None, "ato_imob_pct": r2(ai / V * 100) if ai_vis and V else None,
                           "ato_imob_max": com, "ato_imob_base": V, "ato_imob_travado": ai_trav, "ato_imob_ajustado": ai_aj, "comissao_parcelas": com_parc,
                           "parcelar_imob_disponivel": parc_disp, "parcelar_imob": parc_imob,
                           "abater_disponivel": ab_disp, "abater_limite": ab_lim, "abater_aplicado": abater,
                            "partes": partes, "itens_unique": itens},
                   saldo=r2(saldo - pf_tot) if pf else saldo, planos=planos, memoria=mem, alertas=alert, erros=err, indice=_indice(regras))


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
    V0 = valor_modelo = float(m["valor_200"]) + adic
    mem.append(f"Casa {m['nome']} ({m.get('area_construida', '-')} m² construídos) em lote de {base_m2:g} m²: {brl(m['valor_200'])}")
    if area < base_m2:
        alert.append(f"Lote com {area:g} m², menor que {base_m2:g} m²: confira o valor da casa.")
    if adic:
        mem.append(f"(+) Lote maior: ({area:g} − {base_m2:g}) m² × {brl(regras.get('valor_m2_adicional', 600))} = {brl(adic)} → {brl(V0)}")
    if lot.get("_valor_informado"):
        V0 = lot["_valor_informado"]
        mem.append(f"Valor informado para o cálculo: {brl(V0)} (no lugar de {brl(valor_modelo)})")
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
    return _result(valor_lote=r2(valor_modelo), valor_base=r2(V0), valor_final=r2(V), desconto_total=r2(V0 - V), desconto_negociado_pct=(dneg / (V + dneg) * 100) if dneg else 0,
                   entrada={"total": r2(sinal), "partes": partes}, saldo=r2(V - sinal), planos=planos, memoria=mem, alertas=alert, erros=err,
                   indice=regras.get("indice", "INCC até as chaves; IPCA + 1% a.m. após"), modelo=m)


ENGINES = {"botanico": calc_botanico, "reserva_vale": calc_reserva_vale, "unique": calc_unique, "casas_vale": calc_casas_vale, "padrao": calc_simples}


IMOB_PARTES = ("ntermedia", "omissão", "LUH")


def _grp(parcelas):
    out = []
    for x in parcelas:
        if out and x.get("serie") and out[-1].get("serie") == x["serie"]:
            out[-1]["qtd"] += 1
            out[-1]["ultima"] = x["valor"] if abs(out[-1]["valor"] - x["valor"]) >= 0.005 else out[-1].get("ultima")
            out[-1]["soma"] = r2(out[-1]["soma"] + x["valor"])
        elif out and not x.get("serie") and not out[-1].get("serie") and abs(out[-1]["valor"] - x["valor"]) < 0.005:
            out[-1]["qtd"] += 1
        else:
            out.append({"qtd": 1, "valor": x["valor"], "vencimento": x["vencimento"], "serie": x.get("serie"), "soma": x["valor"]})
    return out


def _qv(g):
    return f"{g['qtd']} × {brl(g['valor'])}" + (f" (última {brl(g['ultima'])})" if g.get("ultima") is not None else "")


def _grp_comp(parcelas):
    """Grupos da composição: a última parcela que só difere por centavos de arredondamento entra no mesmo grupo
    ("4 × R$ x (última R$ y)") e cada grupo leva a lista das datas de vencimento."""
    out = []
    for x in parcelas:
        g = out[-1] if out else None
        mesma = g and ((x.get("serie") and g.get("serie") == x["serie"]) or (not x.get("serie") and not g.get("serie") and g.get("ultima") is None and abs(g["valor"] - x["valor"]) < 0.005))
        if mesma:
            g["qtd"] += 1
            if x.get("serie") and abs(g["valor"] - x["valor"]) >= 0.005:
                g["ultima"] = x["valor"]
        else:
            out.append({"qtd": 1, "valor": x["valor"], "vencimento": x["vencimento"], "serie": x.get("serie"), "soma": 0.0, "datas": [], "_vals": []})
            g = out[-1]
        g["soma"] = r2(g["soma"] + x["valor"])
        g["datas"].append(x["vencimento"])
        g["_vals"].append(x["valor"])
    # junta a parcela final de arredondamento (diferença de centavos) ao grupo anterior
    i = 1
    while i < len(out):
        a, b = out[i - 1], out[i]
        if b["qtd"] == 1 and i == len(out) - 1 and not a.get("serie") and not b.get("serie") and a["qtd"] >= 1 and a.get("ultima") is None \
                and abs(a["valor"] - b["valor"]) < 0.01 * max(a["qtd"] + 1, 2):
            a["qtd"] += 1
            a["ultima"] = b["valor"]
            a["soma"] = r2(a["soma"] + b["valor"])
            a["datas"] += b["datas"]
            out.pop(i)
        else:
            i += 1
    for g in out:
        g.pop("_vals", None)
    return out


def composicao(res, regras, plano_id=None, loteadora=None):
    """Separa o que o cliente paga à loteadora/construtora e à imobiliária para o plano escolhido."""
    pl = next((x for x in res.get("planos", []) if x["id"] == plano_id), None) or (res.get("planos") or [None])[0]
    gest = regras.get("gestora_nome")
    lado = {"loteadora": [], "imobiliaria": []}
    for pa in res.get("entrada", {}).get("partes", []):
        imob = any(k in pa["nome"] for k in IMOB_PARTES) or (gest and pa["nome"] == gest)
        for g in _grp_comp(pa["parcelas"]):
            lado["imobiliaria" if imob else "loteadora"].append({"descricao": "Ato Imob" if g.get("serie") == "ato_imob" else pa["nome"], "qtd": g["qtd"], "valor": g["valor"], "vencimento": g["vencimento"],
                                                                 "total": g["soma"], **({"ultima": g["ultima"]} if g.get("ultima") is not None else {}),
                                                                 **({"datas": g["datas"]} if g["qtd"] > 1 else {}), **({"divisao": pa["divisao"]} if pa.get("divisao") else {})})
    for s in (pl or {}).get("series", []):
        lado["loteadora"].append({"descricao": s["descricao"], "qtd": s["qtd"], "valor": s["valor"], "vencimento": s.get("inicio") or "-",
                                  "periodicidade": s.get("periodicidade"), "total": r2(s["qtd"] * s["valor"])})
    nome = loteadora or res.get("loteadora_nome") or regras.get("loteadora_sigla") or regras.get("proprietaria_nome") or "Loteadora / proprietária"
    out = {"plano_id": (pl or {}).get("id"),
           "loteadora": {"nome": nome, "itens": lado["loteadora"], "subtotal": r2(sum(x["total"] for x in lado["loteadora"]))},
           "imobiliaria": {"nome": "Intermediação imobiliária", "itens": lado["imobiliaria"], "subtotal": r2(sum(x["total"] for x in lado["imobiliaria"]))}}
    out["total"] = r2(out["loteadora"]["subtotal"] + out["imobiliaria"]["subtotal"])
    return out


def _forma(parcelas_, hoje_s):
    if not parcelas_:
        return []
    ato = [x for x in parcelas_ if x["vencimento"] == hoje_s]
    resto = [x for x in parcelas_ if x["vencimento"] != hoje_s]
    out = []
    if ato:
        out.append(f"{brl(sum(x['valor'] for x in ato))} à vista no ato")
    for g in _grp(resto):
        out.append(_qv(g) + (f" a partir de {g['vencimento']}" if g.get("vencimento") else ""))
    return out


def quadro_entrada(motor, res, regras, hoje_s=None):
    """Quadro da entrada em 3 linhas: total, loteadora e imobiliária (loteadora absorve o centavo)."""
    hoje_s = hoje_s or fmt_d(date.today())
    partes = res.get("entrada", {}).get("partes", [])
    total = r2(res.get("entrada", {}).get("total") or 0)
    if motor == "unique":  # entrada total = Urba (ato + parcelas da entrada) + comissão; Plano Fácil fica no plano
        total = r2(sum(x["valor"] for x in partes))
    gest = regras.get("gestora_nome")
    imob_p, lot_p, aviso = [], [], None
    if motor == "padrao":
        ip = str(regras.get("entrada_imobiliaria_pct") or "").replace(",", ".").strip()
        try:
            ip = float(ip) if ip else None
        except ValueError:
            ip = None
        if ip is None:
            aviso = "Divisão da entrada não configurada"
        else:
            iv = r2((res.get("valor_final") or 0) * ip / 100)
            imob_p = [{"nome": "Intermediação imobiliária", "valor": iv, "parcelas": []}]
    elif motor == "casas_vale":
        imob_p = [x for x in partes if x["nome"] == "LUH IMÓVEIS"]
        lot_p = [x for x in partes if x not in imob_p]
    else:
        for x in partes:
            eh_imob = not x.get("loteadora") and (any(k in x["nome"] for k in IMOB_PARTES) or (motor == "reserva_vale" and gest and x["nome"] == gest))
            (imob_p if eh_imob else lot_p).append(x)
    imob = r2(sum(x["valor"] for x in imob_p))
    lote = r2(total - imob)
    nome_l = res.get("loteadora_nome") or regras.get("loteadora_sigla") or regras.get("proprietaria_nome") or ("Proprietária" if motor == "reserva_vale" else "")
    q = {"total": {"rotulo": "Entrada total (loteadora + imobiliária)", "valor": total, "forma": _forma([p for x in partes for p in x["parcelas"]], hoje_s)},
         "loteadora": {"rotulo": f"Entrada da loteadora ({nome_l})" if nome_l else "Entrada da loteadora", "valor": lote if not aviso else None,
                       "forma": _forma([p for x in lot_p for p in x["parcelas"]], hoje_s), "partes": [{"nome": x["nome"], "valor": x["valor"]} for x in lot_p]},
         "imobiliaria": {"rotulo": "Entrada da imobiliária", "valor": imob if not aviso else None,
                         "forma": _forma([p for x in imob_p for p in x["parcelas"]], hoje_s),
                         "partes": [{"nome": x["nome"], "valor": x["valor"]} for x in imob_p] if len(imob_p) > 1 else [],
                         "divisao_interna": next((x["divisao"] for x in imob_p if x.get("divisao")), None)},
         "aviso": aviso}
    if res.get("entrada", {}).get("itens_unique"):
        q["itens"] = res["entrada"].pop("itens_unique")
    ps = q["parcelas"] = parcelas_somadas(lot_p, imob_p, hoje_s)
    if ps:
        forma = [f"{brl(ps['ato']['total'])} à vista no ato"] if ps.get("ato") else []
        i, lst = 0, ps["lista"]
        while i < len(lst):
            j = i
            while j + 1 < len(lst) and lst[j + 1]["total"] == lst[i]["total"]:
                j += 1
            forma.append(f"{j - i + 1} × {brl(lst[i]['total'])} a partir de {lst[i]['vencimento']}")
            i = j + 1
        q["total"]["forma"] = forma
        for it in q.get("itens") or []:
            if it.get("pretendida") and ps.get("ato"):
                it["detalhe"] = f"Total no ato {brl(ps['ato']['total'])}"
    return q


def parcelas_somadas(lot_p, imob_p, hoje_s):
    """Parcelas da entrada com o VALOR TOTAL (loteadora + imobiliária), somando o que vence no mesmo dia; ato em linha própria."""
    dias = {}
    for lado, ps in (("loteadora", lot_p), ("imobiliaria", imob_p)):
        for p in (x for pa in ps for x in pa.get("parcelas") or []):
            d = dias.setdefault(p["vencimento"], {"vencimento": p["vencimento"], "loteadora": 0.0, "imobiliaria": 0.0})
            d[lado] = r2(d[lado] + float(p["valor"] or 0))
    if not dias:
        return None
    for d in dias.values():
        d["total"] = r2(d["loteadora"] + d["imobiliaria"])
    ato = dias.pop(hoje_s, None)
    lst = sorted(dias.values(), key=lambda d: parse_date(d["vencimento"]) or date.max)
    for i, d in enumerate(lst, 1):
        d["n"] = i
    tot = r2((ato or {}).get("total", 0) + sum(d["total"] for d in lst))
    iguais = len(lst) > 1 and len({d["total"] for d in lst}) == 1
    return {"ato": ato, "lista": lst, "total_entrada": tot, "resumo": f"{len(lst)} × {brl(lst[0]['total'])}" if iguais else None}


_TAXA = [re.compile(r"\s*\(\d+(?:[.,]\d+)?% a\.[ma]\.\)"), re.compile(r";\s*\d+(?:[.,]\d+)?% (?:a\.[ma]\.|por período)"),
         re.compile(r"\s+a\s+\d+(?:[.,]\d+)?% a\.[ma]\."), re.compile(r"\s*\(taxa 0%\)")]


def _limpa(t):
    for rx in _TAXA:
        t = rx.sub("", t)
    return t


def _sem_taxa(res):
    """Taxas de juros não são exibidas (só nas Configurações); os valores continuam calculados com elas."""
    for pl in res.get("planos") or []:
        pl["nome"] = _limpa(pl["nome"])
        pl["memoria"] = [_limpa(m) for m in pl.get("memoria") or []]
    res["memoria"] = [_limpa(m) for m in res.get("memoria") or []]
    if isinstance(res.get("indice"), str):
        res["indice"] = re.sub(r"\s*\+\s*juros\s+\d+(?:[.,]\d+)?% a\.[ma]\.", "", res["indice"])


def _descontos_tabela(motor, lot, regras, hoje):
    out = []
    dt = float(lot.get("desconto_tabela") or 0)
    if dt:
        out.append({"rotulo": f"Desconto da tabela – {brl(dt)}", "valor": r2(dt)})
    if motor not in ("botanico", "reserva_vale", "padrao"):
        return out
    base = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    camp = float(regras.get("desconto_campanha_valor") or 0)
    val = parse_date(regras.get("desconto_campanha_validade"))
    if camp and not (val and val < hoje):
        nome = regras.get("desconto_campanha_nome")
        out.append({"rotulo": f"Desconto {nome or 'de campanha'} – {brl(camp)}", "valor": r2(camp), "validade": fmt_d(val) if val else None})
        base = r2(base - camp)
    for k, nome in (("desconto_prevenda_pct", "pré-venda"), ("desconto_campanha_pct", "de campanha")):
        pc = float(regras.get(k) or 0)
        if pc:
            d = r2(base * pc / 100)
            base = r2(base - d)
            rot = f"Desconto {regras.get('desconto_campanha_nome') or nome}" if k == "desconto_campanha_pct" else f"Desconto {nome}"
            out.append({"rotulo": f"{rot} {pc:g}%".replace(".", ",") + f" – {brl(d)}", "valor": d})
    return out


def _entrada_pct_tabela(motor, lot, regras, res):
    if motor == "unique":
        return float(regras.get("entrada_urba_pct", 3))
    v = regras.get("entrada_padrao_pct")
    padrao = float(v) if v not in (None, "") else None
    atalhos = []
    for a in regras.get("atalhos_entrada") or []:
        try:
            atalhos.append(float(str(a).replace(",", ".")))
        except (TypeError, ValueError):
            pass
    # Um único % de entrada no produto (ex.: Botânico só 6%): é esse, fixo. Não deduzir da tabela impressa,
    # que pode estar em outra base (Black Friday, promoção, desconto do corretor) e gerar 5,4% etc.
    if len(atalhos) == 1:
        return atalhos[0]
    ent = (lot.get("planos_impressos") or {}).get("entrada")
    vf = res.get("valor_final")
    if ent and vf:
        x = float(ent) / float(vf) * 100
        if atalhos:  # vários atalhos: o mais próximo da tabela; se nenhum bater, o padrão (ou o primeiro atalho)
            perto = min(atalhos, key=lambda a: abs(a - x))
            if abs(perto - x) < 0.25:
                return perto
            return padrao if padrao in atalhos else atalhos[0]
        return round(x * 2) / 2 if abs(round(x * 2) / 2 - x) < 0.05 else round(x, 2)
    if atalhos:
        return padrao if padrao in atalhos else atalhos[0]
    return padrao


def is_imob(nome, regras):
    partes = regras.get("boletos_partes")
    if partes:
        return nome in partes
    n = (nome or "").lower()
    return ("imobili" in n or "intermedia" in n or "luh" in n) and "ideal" not in n


def parte_loteadora(partes, regras):
    cands = [x for x in partes if not is_imob(x.get("nome"), regras) and "ideal" not in (x.get("nome") or "").lower() and x.get("parcelas")]
    return max(cands, key=lambda x: len(x["parcelas"]), default=None)


def _parcelas_edit(res, parte, ps, rotulo, max_qtd=None, dias=None):
    """Parcelas editadas pelo usuário: soma deve bater com a parte."""
    if not ps or not parte:
        return
    if max_qtd and len(ps) > max_qtd:
        msg = f"Parcelas da {rotulo}: no máximo {max_qtd}."
        res["erros"].append(Critica(msg, len(ps)) if len(ps) <= MAX_PARC_AUTORIZAVEL else msg)
        res.setdefault("erros_parcelas", []).append(res["erros"][-1])
    soma = r2(sum(float(x.get("valor") or 0) for x in ps))
    dif = r2(soma - parte["valor"])
    n0 = len(res["erros"])
    if any(float(x.get("valor") or 0) <= 0 for x in ps):
        res["erros"].append(f"Parcelas da {rotulo}: não use valor zero ou negativo.")
    datas = [x.get("vencimento") or "" for x in ps]
    if any(not d for d in datas) or datas != sorted(datas):
        res["erros"].append(f"Parcelas da {rotulo}: informe as datas em ordem crescente.")
    # data escolhida pelo corretor fora dos dias do produto (a 1ª parcela é livre: pode ser no ato)
    fora = [d for x, d in zip(ps[1:], (parse_date(x.get("vencimento")) for x in ps[1:])) if d and x.get("data_ajustada") and not dia_permitido(d, dias)]
    if fora:
        res["erros"].append(Critica(f"Parcelas da {rotulo}: vencimento em dia não permitido ({', '.join(fmt_d(d) for d in fora)}). Dias permitidos: {', '.join(f'{x:02d}' for x in sorted(dias))}."))
    # Unique, entrada toda no ato: a 1ª parcela É o Ato Urba, não pode ser reduzida nem dividida aqui
    if parte.get("nome") == "Ato Urba" and float(ps[0].get("valor") or 0) < parte["valor"] - 0.005:
        res["erros"].append(Critica(f"O valor da entrada ({brl(float(ps[0].get('valor') or 0))}) não pode ser menor que o Ato Urba ({brl(parte['valor'])})."))
    if abs(dif) >= 0.01:
        res["erros"].append(f"A soma das parcelas da {rotulo} ({brl(soma)}) difere da parte da {rotulo} ({brl(parte['valor'])}) em {brl(abs(dif))} {'a mais' if dif > 0 else 'a menos'}.")
    res.setdefault("erros_parcelas", []).extend(res["erros"][n0:])
    tipo = (parte["parcelas"] or [{}])[-1].get("tipo", "Boleto")
    ato_imob = next((x for x in parte["parcelas"][:1] if x.get("serie") == "ato_imob"), None)
    parte["parcelas"] = [{"n": i + 1, "valor": r2(float(x["valor"] or 0)), "vencimento": "/".join(reversed((x.get("vencimento") or "").split("-"))), "tipo": tipo, "editada": bool(x.get("editada")), **{k: True for k in ("data_ajustada", "data_seguida") if x.get(k)}} for i, x in enumerate(ps)]
    if ato_imob and parte["parcelas"][0]["vencimento"] == ato_imob["vencimento"] and abs(parte["parcelas"][0]["valor"] - ato_imob["valor"]) < 0.005:
        parte["parcelas"][0].update(serie="ato_imob", descricao=ato_imob.get("descricao"), tipo=ato_imob.get("tipo"))  # Unique: o Ato Imob não mexido continua no ato
    parte["editadas"] = True


def _alinhar_imob_unique(partes, regras, hoje_s):
    """Unique: parcelas da imobiliária vencem nas MESMAS datas das parcelas da Urba (uma linha só por parcela).
    Data ajustada à mão pelo usuário (data_ajustada), e as seguintes que a acompanharam mês a mês (data_seguida), são mantidas."""
    imob = next((x for x in partes if is_imob(x.get("nome"), regras)), None)
    urba = sorted({x["vencimento"] for pa in partes if pa is not imob for x in pa.get("parcelas") or [] if x["vencimento"] != hoje_s}, key=parse_date)
    ps = [x for x in (imob or {}).get("parcelas") or [] if x.get("serie") != "ato_imob"]  # o Ato Imob fica no ato
    if not urba or not ps or (len(ps) == 1 and ps[0]["vencimento"] == hoje_s):
        return
    u0, dia = parse_date(urba[0]), parse_date(urba[-1]).day
    datas = urba + [fmt_d(vm(u0, k, dia)) for k in range(len(urba), len(ps))]
    for x, d in zip(ps, datas):
        if not (x.get("data_ajustada") or x.get("data_seguida")):
            x["vencimento"] = d
    imob["datas_urba"] = True


SEM_DESC_TABELA = {"desconto_campanha_valor": 0, "desconto_prevenda_pct": 0, "desconto_campanha_pct": 0}


def promocao_vigente(regras, hoje):
    pr = regras.get("promocao") or {}
    ini, fim = parse_date(pr.get("inicio")), parse_date(pr.get("fim"))
    if not pr.get("ativa") or not float(pr.get("valor") or 0) or not ini or not fim or not (ini <= hoje <= fim):
        return None
    return pr


def _aplicar_promocao(motor, lot, regras, p, hoje, aplicar, avisos):
    """Promoção do cadastro do loteamento: substitui a campanha da tabela e SOMA com o desconto do corretor
    (o corretor continua limitado ao percentual do produto; o desconto da construtora vem por cima)."""
    pr = promocao_vigente(regras, hoje)
    if not pr:
        return lot, regras, p
    base = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    val = float(pr["valor"])
    d_promo = r2(base * val / 100) if pr["tipo"] == "pct" else val
    nome = pr.get("nome") or "promocional"
    camp = {"desconto_campanha_nome": nome, "desconto_campanha_validade": pr["fim"], "desconto_campanha_valor": 0, "desconto_prevenda_pct": 0, "desconto_campanha_pct": 0}
    camp["desconto_campanha_pct" if pr["tipo"] == "pct" else "desconto_campanha_valor"] = val
    regras = {**regras, **camp}
    if motor not in ("botanico", "reserva_vale", "padrao") and aplicar:
        vt = lot.get("valor_tabela") or lot.get("valor_final")
        lot = {**lot, "valor_tabela": vt, "valor_final": r2(float(lot.get("valor_final") or vt) - d_promo), "desconto_tabela": r2(float(lot.get("desconto_tabela") or 0) + d_promo)}
    return lot, regras, p


def limite_corretor(regras):
    """Desconto máximo que o corretor pode dar neste produto: (tipo, valor). Valor 0 = o corretor não dá desconto."""
    mx = regras.get("desconto_max_corretor") or {}
    if mx.get("tipo") == "valor":
        return "valor", float(mx.get("valor") or 0)
    return "pct", float(mx.get("valor") or 0) or float(regras.get("limite_desconto_corretor_pct") or 0)


def desconto_no_limite(res):
    """Desconto que conta no limite do corretor: o digitado no campo + o quanto o valor informado ficou abaixo do valor do lote."""
    v = res.get("desconto_limite_valor")
    return float((res.get("desconto_corretor") if v is None else v) or 0)


def msg_desconto_acima(res):
    """Aviso de desconto acima do limite: diz qual desconto passou (só o do corretor; o de tabela não conta)."""
    constr, corr = res.get("desconto_construtora") or 0, res.get("desconto_corretor") or 0
    dif = -(res.get("diferenca_valor") or 0)
    if dif > 0:
        soma = f", que somado ao desconto digitado de {brl(corr)} dá {brl(desconto_no_limite(res))}" if corr else ""
        return (f"Você extrapolou o limite de desconto. O valor informado ({brl(res['valor_base'])}) está {brl(dif)} abaixo do valor do lote ({brl(res['valor_lote'])}){soma}. "
                f"O máximo permitido neste loteamento é {res['desconto_max_txt']}. Aumente o valor ou peça a aprovação do gerente.")
    txt = "Você extrapolou o limite de desconto. " + (f"O desconto digitado pelo corretor é {brl(corr)} e o" if corr else "O") + f" máximo permitido neste loteamento é {res['desconto_max_txt']}. "
    if constr:
        return txt + f"O desconto de tabela ({brl(constr)}) já entra sozinho e não conta nesse limite: não digite ele no campo Desconto do corretor."
    return txt + "Reduza o desconto ou peça a aprovação do gerente."


def _valor_informado(lot, p, err):
    """Valor digitado pelo corretor com o lote escolhido (params.valor_calculo): vira a base de toda a rotina no lugar do valor do lote.
    Devolve o valor informado, ou None quando vazio ou igual ao valor do lote."""
    v = p.get("valor_calculo")
    if v in (None, "") or lot.get("simulacao"):
        return None
    v = r2(num(v))
    if v <= 0:
        err.append("Informe um valor para cálculo maior que zero.")
        return None
    return v


def _base_informada(lot, v):
    """Lote com o valor informado no lugar do valor de tabela; a entrada impressa acompanha na mesma proporção (o % da tabela não muda)."""
    ref = float(lot.get("valor_final") or lot.get("valor_tabela") or 0)
    imp = dict(lot.get("planos_impressos") or {})
    if imp.get("entrada") and ref:
        imp["entrada"] = r2(float(imp["entrada"]) * v / ref)
    return {**lot, "valor_tabela": v, "valor_final": v, "desconto_tabela": 0, "planos_impressos": imp, "_valor_informado": v}


def calcular(motor, lot, regras, p):
    fn = ENGINES.get(motor)
    if not fn:
        return _result(erros=["Regras de cálculo deste loteamento ainda não foram configuradas."])
    p = p or {}
    hoje = parse_date(p.get("data_base")) or date.today()
    aplicar = p.get("aplicar_desconto_tabela") not in (False, "false", 0, "0")
    avisos_promo, err_valor = [], []
    valor_lote = None if lot.get("simulacao") else r2(float(lot.get("valor_final") or lot.get("valor_tabela") or 0))
    informado = _valor_informado(lot, p, err_valor)
    if informado and motor != "casas_vale" and informado == valor_lote:
        informado = None
    if informado:
        lot = _base_informada(lot, informado)
    lot, regras, p = _aplicar_promocao(motor, lot, regras, p, hoje, aplicar, avisos_promo)
    descs = _descontos_tabela(motor, lot, regras, hoje)
    lot0, regras0 = lot, regras
    if descs and not aplicar:
        lot = {**lot, "desconto_tabela": 0, **({"valor_final": lot["valor_tabela"]} if lot.get("desconto_tabela") and lot.get("valor_tabela") else {})}
        regras = {**regras, **SEM_DESC_TABELA}
    res = fn(lot, regras, p)
    res["erros"] = err_valor + res["erros"]
    res["valor_lote"] = valor_lote = res.get("valor_lote") or valor_lote  # Casas do Vale: o valor vem do modelo, não da tabela
    dif_valor = r2(informado - valor_lote) if informado and valor_lote else 0.0
    res["valor_calculo"], res["diferenca_valor"] = (informado, dif_valor) if dif_valor else (None, 0.0)
    abaixo = max(-dif_valor, 0.0)
    if dif_valor:
        res["memoria"].insert(0, f"VALOR INFORMADO PARA O CÁLCULO = {brl(informado)}; valor do lote {brl(valor_lote)}; diferença {brl(abs(dif_valor))} {'a menos' if abaixo else 'a mais'}. Toda a conta usa o valor informado.")
    if abaixo and motor == "unique":  # sem campo de desconto do corretor: valor menor segue a regra do desconto especial
        res["erros"].append(Critica(f"Valor informado de {brl(informado)}, {brl(abaixo)} abaixo do valor do lote ({brl(valor_lote)}).",
                                    f"{informado}|{valor_lote}|{res['desconto_total']}|{res['entrada'].get('urba')}", "desconto.especial"))
    partes = res["entrada"]["partes"]
    mx = MAX_PARC_ENTRADA_BOTANICO if motor == "botanico" else None
    dias = [int(x) for x in regras.get("dias_vencimento") or []]
    _parcelas_edit(res, next((x for x in partes if is_imob(x.get("nome"), regras)), None), p.get("parcelas_imob"), "imobiliária", mx, dias)
    _parcelas_edit(res, parte_loteadora(partes, regras), p.get("parcelas_lot"), "loteadora/construtora", mx, dias)
    # criticas = os erros que o gerente pode autorizar (quem pede e quem libera: routes_comercial.exigir_aprovacao)
    res["criticas"] = [{"msg": str(e), "chave": e.chave, **({"funcao": e.funcao} if e.funcao else {})} for e in res["erros"] if isinstance(e, Critica)]
    for k in ("erros", "erros_parcelas"):
        if k in res:
            res[k] = [str(e) for e in res[k]]
    if motor == "unique":
        _alinhar_imob_unique(partes, regras, fmt_d(hoje))
    res["entrada"]["quadro"] = quadro_entrada(motor, res, regras, fmt_d(hoje))
    res["entrada"]["quadro"]["descontos"] = res["descontos_tabela"] = [{**d, "aplicado": aplicar} for d in descs] if not aplicar else descs
    res["desconto_tabela_aplicado"] = aplicar
    res["entrada_pct_tabela"] = _entrada_pct_tabela(motor, lot, regras, res)
    _sem_taxa(res)
    res["composicoes"] = {pl["id"]: composicao(res, regras, pl["id"], lot.get("_loteadora")) for pl in res["planos"]}
    res["alertas"] = avisos_promo + res["alertas"]
    # desconto do cliente = desconto da construtora (tabela/campanha/promoção) + desconto do corretor (limitado ao % do produto)
    d_constr = r2(sum(float(d.get("valor") or 0) for d in descs)) if aplicar else 0.0
    d_corr = r2(float(res.get("desconto_negociado") or 0))
    # valor informado menor que o do lote também é desconto do corretor: soma no limite, calculado sobre o valor do lote
    conta_dif = abaixo if motor != "unique" else 0.0
    base_lim = valor_lote if conta_dif else float(res.get("valor_base") or 0)
    pct_lim = res.get("desconto_negociado_pct", 0)
    if conta_dif:
        pct_lim = (pct_lim / 100 * informado + conta_dif) / valor_lote * 100
    res["desconto_limite_valor"], res["desconto_limite_pct"] = r2(d_corr + conta_dif), pct_lim
    tipo_lim, lim = limite_corretor(regras)
    lim_corr = lim if tipo_lim == "valor" else base_lim * lim / 100
    res["desconto_construtora"], res["desconto_corretor"] = d_constr, d_corr
    res["desconto_corretor_max"] = r2(lim_corr)
    res["desconto_cliente_total"] = r2(d_constr + d_corr)
    res["desconto_cliente_max"] = r2(d_constr + lim_corr)
    if d_constr and d_corr:
        res["memoria"].append(f"Desconto total ao cliente = construtora {brl(d_constr)} + corretor {brl(d_corr)} = {brl(d_constr + d_corr)}")
    # o desconto é arredondado em centavos: 1 centavo de folga para o limite exato (ex.: 2%) não acusar excesso
    folga_pct = 1 / base_lim if base_lim else 0
    if tipo_lim == "valor":
        acima = d_corr + conta_dif > lim + 0.005
    else:
        acima = pct_lim > lim + folga_pct + 1e-9
    # acima do máximo do produto: só segue com a aprovação do gerente (quem precisa pedir é decidido em routes_comercial.exigir_aprovacao)
    res["desconto_acima_limite"] = bool(acima)
    res["desconto_max_txt"] = brl(lim) if tipo_lim == "valor" else pct(lim)
    return res


DEFAULT_RULES = {
    "botanico": {
        "dias_vencimento": [5, 10, 18, 24], "loteadora_sigla": "GRUPOCAP", "desconto_campanha_nome": "Black Friday", "desconto_campanha_valor": 35000,
        "desconto_campanha_validade": "", "taxa_mensal_pct": 0.6, "taxa_anual_pct": 7.2, "anual_pct": 20, "anual_base": "valor_apurado",
        "entrada_padrao_pct": 8, "atalhos_entrada": [6, 8], "entrada_min_pct": 6, "planos": [60, 190, 228], "prazo_max": 228,
        "anual_mensal_qtd": 216, "anual_qtd": 18, "intermediacao_pct": 4.5, "div_corretor_pct": 2.5, "div_imobiliaria_pct": 1.5, "div_gerente_pct": 0.5,
        "max_parc_loteadora": 6, "max_parc_intermediacao": 6, "indice": "INCC", "periodicidade_correcao": "anual", "projecao_indice_pct": 5.0},
    "reserva_vale": {
        "dias_vencimento": [], "gestora_nome": "IDEAL", "taxa_mensal_pct": 0.5, "taxa_anual_pct": 6.16778, "anual_pct": 28, "anual_base": "saldo_apos_entrada",
        "entrada_padrao_pct": 10, "entrada_min_pct": 10, "planos_sem_juros": [12], "planos": [24, 36, 48, 60, 84, 120, 180, 240], "prazo_max": 240,
        "anual_mensal_qtd": 220, "anual_qtd": 20, "intermediacao_pct": 10, "div_ideal_pct": 50, "luh_corretor_pct": 60, "desconto_prevenda_pct": 0, "desconto_campanha_pct": 0,
        "indice": "IPCA", "periodicidade_correcao": "anual", "projecao_indice_pct": 4.5},
    "unique": {
        "dias_vencimento": [6, 9, 15, 25], "entrada_urba_pct": 3, "comissao_pct": 5, "comissao_base": "valor_com_desconto", "entrada_min_pct": 8, "ato_min_pct": 1,
        "faixas_desconto": [{"entrada": 3, "desconto": 3}, {"entrada": 4, "desconto": 4}, {"entrada": 5, "desconto": 5}, {"entrada": 10, "desconto": 10}],
        "acrescimo_entrada_parcelada_pct": 0.5, "taxas_prazo": [{"ate": 36, "taxa": 0}, {"ate": 48, "taxa": 0.5}, {"ate": 180, "taxa": 0.6}],
        "plano_facil_ativo": True, "pf_qtd": 24, "pf_valor": 1299, "taxa_plano_facil_pct": 0.65, "pf_taxa_modo": "todos", "pf_parcelas_financiamento": 156,
        "capitalizacao": "mensal, juros compostos, à taxa do plano", "prazo_max": 180, "prazos_exibir": [36, 48, 60, 120, 180],
        "inter_periodicidades": ["anual", "semestral"], "inter_taxa_pct": 0.5, "inter_max_pct": 30, "inter_max_mult": 6,
        "inter_max_qtd_longo": 6, "inter_max_qtd_curto": 4, "inter_prazo_corte": 72, "idade_max": 80,
        "indice": "IPCA", "periodicidade_correcao": "mensal", "ipca_estimado_am_pct": 0.3634623, "max_parc_entrada": 0},
    "padrao": {
        "dias_vencimento": [], "taxa_mensal_pct": 0, "entrada_padrao_pct": 5, "entrada_min_pct": 5, "planos": [300], "prazo_max": 300,
        "indice": "", "periodicidade_correcao": "", "divisao_entrada": "", "entrada_imobiliaria_pct": ""},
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

RESERVA_RULES = {"prazo_reserva_sem_cliente_min": 30, "prazo_reserva_com_cliente_min": 120,
                 "aviso_reserva_sem_cliente_min": 10, "aviso_reserva_com_cliente_min": 30}
# Prazo normal da reserva em dias (0 = ilimitado). Nos dias de lançamento valem os prazos em minutos/horas acima, com prioridade.
RESERVA_DIAS_RULES = {"prazo_reserva_dias": 3, "datas_lancamento": []}
COMMON_RULES = {**RESERVA_RULES, **RESERVA_DIAS_RULES, "limite_reservas": 0, "limite_desconto_corretor_pct": 2, "validade_orcamento_dias": 7,
                "prazo_resposta_extra_h": 12}
