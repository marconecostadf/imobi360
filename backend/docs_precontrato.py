"""PDF do Pré-contrato Botânico (frente/verso) e do Contrato de Corretagem (páginas 001/002). Sem logos, sem status do sistema."""
import io
import re
from html import escape
from calc import brl, extenso, fmt_d, parse_date, r2

UF_NOME = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo",
           "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
           "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima",
           "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}


def _dig(s):
    return "".join(c for c in str(s or "") if c.isdigit())


def _cpf(c):
    c = _dig(c)
    if len(c) == 11:
        return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"
    if len(c) == 14:
        return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"
    return ""


def _tel(t):
    t = _dig(t)
    t = t[2:] if len(t) == 13 and t.startswith("55") else t
    return f"({t[:2]}) {t[2:7]}-{t[7:]}" if len(t) == 11 else (f"({t[:2]}) {t[2:6]}-{t[6:]}" if len(t) == 10 else "")


def _area(a):
    try:
        return f"{float(a):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if a not in (None, "") else ""
    except (TypeError, ValueError):
        return str(a)


def _d(s):
    d = parse_date(s)
    return fmt_d(d) if d else ""


def divisao(inter, regras_comissao, regras, exc=None):
    """Divisão Imobiliária × Corretor da intermediação: corretor = pontos do corretor ÷ % total; centavos ficam com a imobiliária."""
    if exc and exc.get("corretor") is not None:
        c = r2(float(exc["corretor"]))
    else:
        tot = float(regras.get("intermediacao_pct") or regras.get("comissao_pct") or 0)
        rc = (regras_comissao or {}).get("corretor") or {}
        pc = float((rc.get("valor") if rc.get("tipo", "pct") == "pct" else 0) or regras.get("div_corretor_pct") or 0)
        if not (tot and pc):  # produto sem divisão cadastrada (aba "Comissão / Intermediação")
            return {"corretor": None, "imobiliaria": inter, "corretor_pct": None}
        c = r2(inter * pc / tot)
    c = min(max(c, 0.0), inter)
    return {"corretor": c, "imobiliaria": r2(inter - c), "corretor_pct": round(c / inter * 100, 2) if inter else 0}


def dados(p, empresa, lot_cad, lote_cad):
    """Todos os dados variáveis vêm do sistema; faltando → '-' + lista de avisos."""
    c, cj = p["cliente"], p["cliente"].get("conjuge") or {}
    e = c.get("endereco") or {}
    r = p["resultado"]
    falta = []

    def v(val, rot=None):
        if val in (None, "", []):
            if rot:
                falta.append(rot)
            return "-"
        return str(val)
    partes = r["entrada"]["partes"]
    cap = partes[0] if partes else {"valor": 0, "parcelas": []}
    emp_nome = (empresa.get("razao_social") or empresa.get("nome_fantasia") or "").lower()
    imob = next((x for x in partes if re.search(r"ntermedia|imob|imóveis|imoveis", (x.get("nome") or "").lower()) or (emp_nome and (x.get("nome") or "").lower() == emp_nome)),
                partes[1] if len(partes) > 1 else {"valor": 0, "parcelas": []})
    cap = next((x for x in partes if x is not imob), cap)
    pl = next((x for x in r.get("planos") or [] if x["id"] == p.get("plano_id")), (r.get("planos") or [None])[0]) or {"series": []}
    men = next((s for s in pl["series"] if "Mensais" in (s.get("descricao") or "")), None)
    an = next((s for s in pl["series"] if re.search(r"nua|Bal|Interm", s.get("descricao") or "")), None)
    rg = lot_cad.get("regras") or {}
    div = p.get("divisao_doc") or divisao(imob["valor"], lot_cad.get("regras_comissao"), rg, p.get("divisao_exc"))
    uf = lot_cad.get("uf") or ""
    foro_c, foro_uf = lot_cad.get("foro_cidade") or lot_cad.get("cidade"), lot_cad.get("foro_uf") or uf
    corr = p.get("corretor") or {}
    tem_cj = bool(cj.get("nome"))
    d = {
        "imob_nome": v(empresa.get("razao_social") or empresa.get("nome_fantasia"), "nome da imobiliária"), "imob_cnpj": v(_cpf(empresa.get("cnpj")), "CNPJ da imobiliária"),
        "imob_email": v(empresa.get("email"), "e-mail da imobiliária"),
        "corretor_nome": v(corr.get("name"), "nome do corretor"), "corretor_cpf": v(_cpf(corr.get("cpf")), "CPF do corretor"),
        "adquirente_nome": v(c.get("nome"), "nome do adquirente"), "adquirente_cpf": v(_cpf(c.get("doc_numero") or c.get("cpf")), "CPF/CNPJ do adquirente"),
        "adq_nasc": v(_d(c.get("data_nascimento"))), "adq_cel": v(_tel(c.get("whatsapp"))), "adq_civil": v(c.get("estado_civil")), "adq_email": v(c.get("email")),
        "adq_prof": v(c.get("profissao")), "captacao": v(c.get("origem")),
        "end": v(", ".join(x for x in [e.get("logradouro"), e.get("complemento")] if x)), "end_n": v(e.get("numero")), "bairro": v(e.get("bairro")),
        "end_cidade": v(e.get("cidade")), "end_uf": v(e.get("uf")), "cep": v(f"{_dig(e.get('cep'))[:5]}-{_dig(e.get('cep'))[5:]}" if len(_dig(e.get("cep"))) == 8 else e.get("cep")),
        "conjuge_nome": v(cj.get("nome")), "conjuge_cpf": v(_cpf(cj.get("cpf")), "CPF do cônjuge/2º comprador" if tem_cj else None), "cj_nasc": v(_d(cj.get("data_nascimento"))),
        "cj_cel": v(_tel(cj.get("whatsapp"))), "cj_email": v(cj.get("email")), "cj_prof": v(cj.get("profissao")),
        "regime": v(c.get("regime_casamento") or cj.get("regime_casamento")) if tem_cj else "-",
        "empreendimento": v((lot_cad.get("nome") or "").upper(), "nome do empreendimento"), "cidade": v((lot_cad.get("cidade") or "").upper(), "cidade do empreendimento"), "cidade_nome": lot_cad.get("cidade") or "-",
        "uf": v(uf.upper(), "UF do empreendimento"), "coligada": v((lot_cad.get("coligada") or "").upper(), "coligada do produto"),
        "foro_cidade": v(foro_c, "cidade do foro"), "foro_estado": v(UF_NOME.get((foro_uf or "").upper(), foro_uf), "estado do foro"),
        "quadra": v(p["lote"].get("quadra")), "lote": v(p["lote"].get("lote")), "area": v(_area(p["lote"].get("area") or lote_cad.get("area")), "área do lote"),
        "dimensoes": v(lote_cad.get("dimensoes"), "dimensões do lote"), "confrontacoes": v(lote_cad.get("confrontacoes"), "confrontações do lote"),
        "entrada": brl(r["entrada"]["total"]), "entrada_extenso": extenso(r["entrada"]["total"]),
        "total_cap": brl(cap["valor"]), "total_intermediacao": brl(imob["valor"]), "total_intermediacao_extenso": extenso(imob["valor"]),
        "valor_imobiliaria": brl(div["imobiliaria"]) if div["corretor"] is not None or v(None, "divisão da intermediação (cadastre em Comissão / Intermediação do produto)") else "",
        "_inter_valor": float(imob.get("valor") or 0),
        "valor_corretor": brl(div["corretor"]) if div["corretor"] is not None else "-",
        "fin_qtd": str(men["qtd"]) if men else "-", "fin_valor": brl(men["valor"]) if men else "-", "fin_venc": (men.get("inicio") or "-") if men else "-",
        "an_qtd": str(an["qtd"]) if an else "-", "an_valor": brl(an["valor"]) if an else "-", "an_venc": (an.get("inicio") or "-") if an else "-",
        "correcao": v(" ".join(x for x in [rg.get("indice"), {"anual": "a. a.", "mensal": "a. m."}.get(rg.get("periodicidade_correcao"), rg.get("periodicidade_correcao"))] if x), "índice de correção"),
        "data_proposta": _d(p.get("created_at")) or "-", "tem_conjuge": tem_cj,
        "cap_parcelas": cap.get("parcelas") or [], "imob_parcelas": imob.get("parcelas") or [],
    }
    return d, sorted(set(falta))


def _texto(html, d, style):
    """HTML do modelo → parágrafos ReportLab; campos [[x]] substituídos (escapados); trecho de cônjuge condicional."""
    from reportlab.platypus import Paragraph
    if not d.get("tem_conjuge"):
        html = re.sub(r"\[\[se_conjuge\]\].*?\[\[/se_conjuge\]\]", "", html, flags=re.S)
    html = html.replace("[[se_conjuge]]", "").replace("[[/se_conjuge]]", "")
    html = re.sub(r"\[\[([a-z_]+)\]\]", lambda m: escape(str(d.get(m.group(1), f"[{m.group(1)}]"))), html)
    html = re.sub(r"<(/?)strong\b[^>]*>", r"<\1b>", html)
    html = re.sub(r"<(/?)em\b[^>]*>", r"<\1i>", html)
    from reportlab.lib.styles import ParagraphStyle
    AL = {"left": 0, "center": 1, "right": 2, "justify": 4}
    out, buf, tipo, al = [], [], "p", None

    def flush():
        txt = "".join(buf).strip()
        buf.clear()
        if not re.sub(r"<[^>]+>|&nbsp;|\s", "", txt):
            return
        st = ParagraphStyle(f"x{len(out)}", parent=style, alignment=AL[al]) if al in AL else style
        txt = ("• " if tipo == "li" else "") + _inline(txt)
        try:
            out.append(Paragraph(txt, st))
        except Exception:
            out.append(Paragraph(escape(re.sub(r"<[^>]+>", "", txt)), st))
    for tok in re.split(r"(<(?:p|li|div)\b[^>]*>|</(?:p|li|div)>|</?(?:ul|ol)\b[^>]*>)", html):
        m = re.match(r"<(p|li|div)\b([^>]*)>", tok or "")
        if m:
            flush()
            tipo = "li" if m.group(1) == "li" else "p"
            a = re.search(r"data-al=\"(\w+)\"", m.group(2))
            al = a.group(1) if a else None
        elif re.match(r"</?(p|li|div|ul|ol)\b", tok or ""):
            flush()
            tipo, al = "p", None
        else:
            buf.append(tok or "")
    flush()
    return out


def _inline(t):
    """Só <b>/<i>/<u>/<br/>, com tags balanceadas (o ReportLab dá erro com HTML quebrado)."""
    t = re.sub(r"<br\b[^>]*>", "\x00", t)
    res, pilha = [], []
    for tok in re.split(r"(<[^>]*>)", t):
        m = re.match(r"<(/?)(b|i|u)\s*>$", tok)
        if m:
            if not m.group(1):
                pilha.append(m.group(2))
                res.append(f"<{m.group(2)}>")
            elif m.group(2) in pilha:
                while pilha:
                    x = pilha.pop()
                    res.append(f"</{x}>")
                    if x == m.group(2):
                        break
        elif not tok.startswith("<"):
            res.append(re.sub(r"&(?!(amp|lt|gt|nbsp|quot|#\d+);)", "&amp;", tok).replace("&nbsp;", " "))
    res += [f"</{x}>" for x in reversed(pilha)]
    return "".join(res).replace("\x00", "<br/>")


def _caber(build, tamanhos):
    """Gera com a maior fonte que cabe em 1 página (até um limite legível)."""
    from pypdf import PdfReader
    pdf = None
    for fs in tamanhos:
        pdf = build(fs)
        if len(PdfReader(io.BytesIO(pdf)).pages) == 1:
            return pdf
    return pdf


def _merge(pdfs):
    from pypdf import PdfWriter, PdfReader
    w = PdfWriter()
    for b in pdfs:
        for pg in PdfReader(io.BytesIO(b)).pages:
            w.add_page(pg)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def _parc_rows(ps, n, com_tipo=False):
    rows = []
    for i in range(n):
        x = ps[i] if i < len(ps) else None
        row = [f"Parcela {i + 1}" if not com_tipo else str(i + 1), brl(x["valor"]) if x else "-", (x.get("vencimento") or "-") if x else "-"]
        if com_tipo:
            row.append(((x.get("tipo") or "Boleto").upper()) if x else "-")
        rows.append(row)
    return rows


def frente(d):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    W = A4[0] - 56

    def build(fs):
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=28, rightMargin=28, topMargin=24, bottomMargin=20, title="PRÉ-CONTRATO")
        c = ParagraphStyle("c", fontName="Helvetica", fontSize=fs, leading=fs * 1.25)
        hd = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=fs + 1.5, leading=(fs + 1.5) * 1.3, alignment=1)
        g = TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)])
        L = lambda rot, val: Paragraph(f"<b>{rot}</b> {escape(str(val))}", c)  # noqa: E731
        sec = lambda t: Table([[Paragraph(f"<b>{t}</b>", hd)]], colWidths=[W], style=TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#E5E7EB"))]))  # noqa: E731

        def linhas(rows):
            t = []
            for cols in rows:
                ws = [W * f for f, _, _ in cols]
                t.append(Table([[L(a, b) for _, a, b in cols]], colWidths=ws, style=g))
            return t
        el = [Table([["", Paragraph("<b>PRÉ-CONTRATO</b>", ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=fs + 7, leading=fs + 10, alignment=1)),
                      Paragraph("<b>VISTO APROVAÇÃO VENDA:</b><br/><br/><br/>", c)]], colWidths=[W * 0.25, W * 0.45, W * 0.30],
                    style=TableStyle([("BOX", (2, 0), (2, 0), 0.8, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP")])), Spacer(1, 6),
              sec("Informações do Adquirente")]
        el += linhas([[(1, "Nome:", d["adquirente_nome"])],
                      [(0.4, "CPF/CNPJ:", d["adquirente_cpf"]), (0.25, "Nasc:", d["adq_nasc"]), (0.35, "Cel.:", d["adq_cel"])],
                      [(0.4, "Estado Civil:", d["adq_civil"]), (0.6, "E-mail:", d["adq_email"])],
                      [(0.5, "Profissão:", d["adq_prof"]), (0.5, "CAPTAÇÃO:", d["captacao"])],
                      [(0.8, "Endereço:", d["end"]), (0.2, "Nº:", d["end_n"])],
                      [(0.35, "Bairro:", d["bairro"]), (0.3, "Cidade:", d["end_cidade"]), (0.12, "UF:", d["end_uf"]), (0.23, "CEP:", d["cep"])],
                      [(1, "Cônjuge/2º Comprador:", d["conjuge_nome"])],
                      [(0.4, "CPF:", d["conjuge_cpf"]), (0.25, "Nasc:", d["cj_nasc"]), (0.35, "Cel.:", d["cj_cel"])],
                      [(0.6, "E-mail:", d["cj_email"]), (0.4, "Profissão:", d["cj_prof"])],
                      [(1, "Regime de casamento:", d["regime"])]])
        el += [Spacer(1, 5), sec("Informações do imóvel")]
        el += linhas([[(0.45, "Empreendimento:", d["empreendimento"]), (0.27, "Cidade:", d["cidade"]), (0.28, "Coligada:", d["coligada"])]])
        im = Table([[Paragraph(f"<b>{x}</b>", c) for x in ("Quadra", "Lote", "Área (m²)", "Dimensões", "Confrontações")],
                    [Paragraph(escape(d[k]), c) for k in ("quadra", "lote", "area", "dimensoes", "confrontacoes")]], colWidths=[W * x for x in (0.1, 0.1, 0.14, 0.26, 0.4)], style=g)
        el += [im, Spacer(1, 5), sec("Forma de Pagamento"), Table([[L("Entrada:", f"{d['entrada']} ({d['entrada_extenso']})")]], colWidths=[W], style=g)]

        def quadro(tit, ps, tot):
            hdr = [[Paragraph(f"<b>{tit}</b>", c), "", ""], [Paragraph(f"<b>{x}</b>", c) for x in ("Parcela", "Valor (R$)", "Data de Vencimento")]]
            t = Table(hdr + [[Paragraph(x, c) for x in r] for r in _parc_rows(ps, 6)] + [[Paragraph(f"<b>{tot}</b>", c), "", ""]], colWidths=[W * 0.49 * f for f in (0.3, 0.35, 0.35)],
                      style=TableStyle(list(g.getCommands()) + [("SPAN", (0, 0), (-1, 0)), ("SPAN", (0, 8), (-1, 8))]))
            return t
        el.append(Table([[quadro("Forma de pagamento - Entrada GRUPOCAP", d["cap_parcelas"], f"TOTAL GRUPOCAP {d['total_cap']}"), "",
                          quadro("Forma de pagamento - Comissão IMOBILIÁRIA", d["imob_parcelas"], f"TOTAL IMOBILIÁRIA {d['total_intermediacao']}")]],
                        colWidths=[W * 0.49, W * 0.02, W * 0.49], style=TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 4)])))
        el += [Spacer(1, 5), sec("Financiamento"),
               Table([[Paragraph(f"<b>{x}</b>", c) for x in ("", "Qtd de Parcelas", "1ª parcela (R$)", "1º vcto. mensal", "Correção")],
                      [Paragraph("<b>Financiamento:</b>", c), d["fin_qtd"], d["fin_valor"], d["fin_venc"], d["correcao"]],
                      [Paragraph("<b>Anuais:</b>", c), d["an_qtd"], d["an_valor"], d["an_venc"], d["correcao"] if d["an_qtd"] != "-" else "-"]],
                     colWidths=[W * x for x in (0.2, 0.18, 0.22, 0.2, 0.2)], style=TableStyle(list(g.getCommands()) + [("FONTSIZE", (0, 0), (-1, -1), fs)]))]
        el += [Spacer(1, 34), Table([["", "", ""], [Paragraph(f"<para alignment='center'>{x}</para>", c) for x in ("Adquirente", "Cônjuge/2º Comprador", "Corretor(a)")]],
                                     colWidths=[W / 3] * 3, style=TableStyle([("LINEABOVE", (0, 1), (0, 1), 0.6, colors.black), ("LINEABOVE", (1, 1), (1, 1), 0.6, colors.black),
                                                                         ("LINEABOVE", (2, 1), (2, 1), 0.6, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10)]))]
        doc.build(el)
        return buf.getvalue()
    return _caber(build, (9, 8.5, 8, 7.5, 7, 6.5))


def verso(d, html):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    W = A4[0] - 56

    def build(fs):
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=28, rightMargin=28, topMargin=24, bottomMargin=20, title="PRÉ-CONTRATO – Cláusulas")
        body = ParagraphStyle("b", fontName="Helvetica", fontSize=fs, leading=fs * 1.3, alignment=4, spaceAfter=fs * 0.45)
        c = ParagraphStyle("c", fontName="Helvetica", fontSize=fs, leading=fs * 1.3)
        cc = ParagraphStyle("cc", parent=c, alignment=1)
        top = Table([[Paragraph("<b>Cláusulas</b>", ParagraphStyle("l", fontName="Helvetica-Bold", fontSize=fs + 3)), Paragraph("<b>PRÉ-CONTRATO</b>", ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=fs + 5, alignment=1)), ""]],
                    colWidths=[W * 0.25, W * 0.5, W * 0.25])
        sig = lambda txt: [Spacer(1, fs * 2.6), Table([[Paragraph(txt, cc)]], colWidths=[W * 0.31], style=TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.black)]))]  # noqa: E731
        col1 = sig(f"Adquirente: {escape(d['adquirente_nome'])}") + sig(f"Cônjuge/2º Comprador: {escape(d['conjuge_nome'])}")
        col2 = sig(f"Corretor(a): {escape(d['corretor_nome'])}<br/>CPF: {escape(d['corretor_cpf'])}") + [Spacer(1, fs), Paragraph(f"Imobiliária: {escape(d['imob_nome'])}<br/>CNPJ/MF: {escape(d['imob_cnpj'])}", cc)]
        col3 = [Spacer(1, fs * 2.6), Paragraph(f"<b>DATA:</b> {escape(d['data_proposta'])}", cc)]
        assin = Table([[col1, col2, col3]], colWidths=[W * 0.33] * 3, style=TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        box = Table([[_texto(html, d, body) + [assin]]], colWidths=[W], style=TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)]))
        test = Table([["", ""], [Paragraph("CPF:", c), Paragraph("CPF:", c)]], colWidths=[W * 0.45, W * 0.45], hAlign="CENTER",
                     style=TableStyle([("LINEABOVE", (0, 1), (0, 1), 0.6, colors.black), ("LINEABOVE", (1, 1), (1, 1), 0.6, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12)]))
        doc.build([top, Spacer(1, 6), box, Spacer(1, 8), Paragraph("<b>Testemunhas</b>", c), Spacer(1, fs * 2.4), test])
        return buf.getvalue()
    return _caber(build, (8.5, 8, 7.5, 7.2, 7, 6.8, 6.5))


def _cab_corretagem(d, pag, W, fs):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import Paragraph, Table, TableStyle
    cc = ParagraphStyle("cab", fontName="Times-Roman", fontSize=fs + 1, leading=(fs + 1) * 1.3, alignment=1)
    return Table([[Paragraph(f"<b>{escape(d['imob_nome'])}</b><br/>CNPJ/MF {escape(d['imob_cnpj'])}<br/>{escape(d['imob_email'])}", cc), Paragraph(f"PÁGINA<br/><b>{pag}</b>", cc)]],
                 colWidths=[W * 0.78, W * 0.22], style=TableStyle([("GRID", (0, 0), (-1, -1), 0.8, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))


def corretagem_p1(d, secoes):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    W = A4[0] - 64

    def build(fs):
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=32, rightMargin=32, topMargin=26, bottomMargin=22, title="CONTRATO DE CORRETAGEM – PÁGINA 001")
        body = ParagraphStyle("b", fontName="Times-Roman", fontSize=fs, leading=fs * 1.3, alignment=4, spaceAfter=fs * 0.4)
        c = ParagraphStyle("c", fontName="Times-Roman", fontSize=fs, leading=fs * 1.3)
        cc = ParagraphStyle("cc", parent=c, alignment=1)
        big = ParagraphStyle("big", parent=cc, fontSize=fs + 3, leading=(fs + 3) * 1.3)
        box = lambda flow, ws=None: Table([[flow]], colWidths=ws or [W], style=TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)]))  # noqa: E731
        g = TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")])
        emp = f"{d['empreendimento']}-{d['cidade']}/{d['uf']}"
        imv = Table([[Paragraph(f"<b>{x}</b>", cc) for x in ("EMPREENDIMENTO", "QUADRA", "LOTE", "ÁREA (m²)")],
                     [Paragraph(f"<b>{escape(emp)}</b>", cc)] + [Paragraph(f"<b>{escape(d[k])}</b>", big) for k in ("quadra", "lote", "area")]],
                    colWidths=[W * 0.55, W * 0.15, W * 0.15, W * 0.15], style=g)
        tot = Paragraph(f"<b>TOTAL DA INTERMEDIAÇÃO: </b><font size='{fs + 3}'><b>R$ {escape(d['total_intermediacao'].replace('R$', '').strip())}</b></font> <u>({escape(d['total_intermediacao_extenso'])})</u>", cc)
        dv = Table([[Paragraph(f"<b>{escape(d['imob_nome'])}</b>", cc), Paragraph("<b>CORRETOR</b>", cc)],
                    [Paragraph(f"<b><u>{escape(d['valor_imobiliaria'])}</u></b>", big), Paragraph(f"<b><u>{escape(d['valor_corretor'])}</u></b>", big)]], colWidths=[W * 0.45, W * 0.45], hAlign="CENTER")
        rows = [[Paragraph(f"<b>{x}</b>", cc) for x in ("Nº de Parcelas", "Valor (R$)", "Vencimento", "Observação")]] + [[Paragraph(x, cc) for x in r] for r in _parc_rows(d["imob_parcelas"], 8, True)]
        par = Table(rows, colWidths=[W * 0.2, W * 0.27, W * 0.25, W * 0.28], style=g)
        sig = Table([["", "", ""], [Paragraph(x, cc) for x in ("Adquirente", "Cônjuge/2º Comprador", "Corretor(a)")]], colWidths=[W / 3] * 3,
                    style=TableStyle([("LINEABOVE", (i, 1), (i, 1), 0.6, colors.black) for i in range(3)] + [("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10)]))
        el = [_cab_corretagem(d, "001", W, fs), Spacer(1, 6),
              box(Paragraph("<b>CONTRATO DE PRESTAÇÃO DE SERVIÇOS DE CORRETAGEM DE IMÓVEIS</b>", ParagraphStyle("tt", parent=cc, fontSize=fs + 2.5, leading=(fs + 2.5) * 1.3))), Spacer(1, 6),
              box(_texto(secoes["pagina1"], d, body)), Spacer(1, 6), imv, Spacer(1, 6),
              box(_texto(secoes["declaracao"], d, body)), Spacer(1, 6), box(tot), Spacer(1, 6),
              box([Paragraph(f"O valor total da corretagem contratada será dividido entre a {escape(d['imob_nome'])}, e o CORRETOR na seguinte forma:", body), dv]), Spacer(1, 6),
              par, Spacer(1, 36), sig]
        doc.build(el)
        return buf.getvalue()
    return _caber(build, (10.5, 10, 9.5, 9, 8.5, 8, 7.5, 7))


def corretagem_p2(d, secoes):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    W = A4[0] - 64

    def build(fs):
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=32, rightMargin=32, topMargin=26, bottomMargin=22, title="CONTRATO DE CORRETAGEM – PÁGINA 002")
        body = ParagraphStyle("b", fontName="Times-Roman", fontSize=fs, leading=fs * 1.35, alignment=4, spaceAfter=fs * 0.5)
        c = ParagraphStyle("c", fontName="Times-Roman", fontSize=fs, leading=fs * 1.3)
        cc = ParagraphStyle("cc", parent=c, alignment=1)
        line = lambda txt: [Spacer(1, fs * 3), Table([[Paragraph(txt, cc)]], colWidths=[W * 0.6], hAlign="CENTER", style=TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.6, colors.black)]))]  # noqa: E731
        el = [_cab_corretagem(d, "002", W, fs), Spacer(1, 8),
              Table([[_texto(secoes["pagina2"], d, body)]], colWidths=[W], style=TableStyle([("BOX", (0, 0), (-1, -1), 0.8, colors.black), ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8)])),
              Spacer(1, 10), Paragraph(f"{escape(d.get('cidade_nome') or d['cidade'])}/{escape(d['uf'])}, {escape(d['data_proposta'])}", ParagraphStyle("r", parent=c, alignment=2)),
              Spacer(1, 6), Paragraph("De acordo:", c)]
        el += line(escape(d["imob_nome"])) + line(f"<b>{escape(d['adquirente_nome'])} – PROPONENTE</b>")
        if d["tem_conjuge"]:
            el += line(f"<b>{escape(d['conjuge_nome'])} CÔNJUGE / 2ºPROPONENTE</b>")
        el += [Spacer(1, 12), Paragraph("<b>Testemunhas:</b>", c)] + line("CPF:") + line("CPF:")
        doc.build(el)
        return buf.getvalue()
    return _caber(build, (11, 10.5, 10, 9.5, 9, 8.5, 8))


def gerar(d, verso_html, corret_secoes, tipo):
    """tipo: precontrato | intermediacao | ambos → PDF (frente+verso / 001+002 / 4 páginas)."""
    pdfs = []
    if tipo in ("precontrato", "ambos"):
        pdfs += [frente(d), verso(d, verso_html)]
    if tipo in ("intermediacao", "ambos"):
        pdfs += [corretagem_p1(d, corret_secoes), corretagem_p2(d, corret_secoes)]
    return _merge(pdfs)
