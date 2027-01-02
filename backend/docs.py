"""Geração dos documentos de proposta (layout padrão; modelo .docx do administrador via mala direta)."""
import io
import os
import subprocess
import tempfile
from datetime import date
from calc import brl, fmt_d, parse_date, extenso
from texto_cliente import sem_correcao


def _d(s):
    d = parse_date(s)
    return fmt_d(d) if d else (s or "-")


def _v(x):
    return x if x not in (None, "", []) else "-"


def _cpf(c):
    c = "".join(ch for ch in (c or "") if ch.isdigit())
    if len(c) == 11:
        return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}"
    if len(c) == 14:
        return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}"
    return _v(c)


def _tel(t):
    t = "".join(ch for ch in (t or "") if ch.isdigit())
    return f"({t[:2]}) {t[2:7]}-{t[7:]}" if len(t) == 11 else _v(t)


def plano_sel(p):
    return next((x for x in p["resultado"]["planos"] if x["id"] == p.get("plano_id")), (p["resultado"]["planos"] or [None])[0])


def _pretendida(r):
    it = next((x for x in ((r.get("entrada") or {}).get("quadro") or {}).get("itens") or [] if x.get("pretendida")), None)
    return f"{it['rotulo']}. {it['detalhe']}." if it else ""


def campos(p):
    """Campos de mala direta (nomes do modelo Botânico; usados também nos demais layouts)."""
    c, cj, e = p["cliente"], p["cliente"].get("conjuge") or {}, p["cliente"].get("endereco") or {}
    r = p["resultado"]
    pl = plano_sel(p) or {"series": []}
    f = {
        "LOCAL": (p.get("empresa") or {}).get("foro") or "Valparaíso de Goiás/GO", "DATA_CONTRATO": _d(p["created_at"]),
        "LOTEAMENTO": p["loteamento"]["nome"], "QUADRA": p["lote"]["quadra"], "LOTE": p["lote"]["lote"],
        "AREA": f'{p["lote"].get("area") or "-"} m²'.replace(".", ","), "CORRETOR": p["corretor"].get("name") or "-", "CPF_CORRETOR": _cpf(p["corretor"].get("cpf")),
        "CORRETOR_GERENTE": (p.get("gerente") or {}).get("name") or "-",
        "CLIENTE": c.get("nome") or "-", "CPF_CLIENTE": _cpf(c.get("doc_numero")), "NASC_CLIENTE": _d(c.get("data_nascimento")),
        "PROFISSAO_CLIENTE": _v(c.get("profissao")), "CELULAR_CLIENTE": _tel(c.get("whatsapp")), "ESTADO_CIVIL_CLIENTE": _v(c.get("estado_civil")),
        "EMAIL_CLIENTE": _v(c.get("email")), "CAPTACAO": _v(c.get("origem")),
        "CONJUGE": _v(cj.get("nome")), "CPF_CONJUGE": _cpf(cj.get("cpf")), "NASC_CONJUGE": _d(cj.get("data_nascimento")) if cj.get("data_nascimento") else "-",
        "PROFISSAO_CONJUGE": _v(cj.get("profissao")), "CELULAR_CONJUGE": _tel(cj.get("whatsapp")), "ESTADO_CIVIL_CONJUGE": _v(cj.get("estado_civil")),
        "EMAIL_CONJUGE": _v(cj.get("email")), "REGIME_CASAMENTO": _v(c.get("regime_casamento") or cj.get("regime_casamento")),
        "ENDERECO": _v(", ".join(x for x in [e.get("logradouro"), e.get("numero"), e.get("complemento")] if x)),
        "BAIRRO": _v(e.get("bairro")), "CIDADE": _v(e.get("cidade")), "UF": _v(e.get("uf")), "CEP": _v(e.get("cep")),
        "TOTAL_ENTRADA": brl(r["entrada"]["total"]), "TOTAL_ENTRADA_EXTENSO": extenso(r["entrada"]["total"]),
    }
    partes = r["entrada"]["partes"]
    lot_p = partes[0] if partes else {"valor": 0, "parcelas": []}
    inter = next((x for x in partes if "ntermedia" in (x.get("nome") or "") or x.get("nome") == "LUH IMÓVEIS"), None) or {"valor": 0, "parcelas": [], "divisao": {}}
    f["TOTAL_GRUPOCAP"] = brl(lot_p["valor"])
    for i in range(6):
        x = lot_p["parcelas"][i] if i < len(lot_p["parcelas"]) else None
        f[f"CAP_P{i + 1}_VALOR"] = brl(x["valor"]) if x else "-"
        f[f"CAP_P{i + 1}_VENC"] = x["vencimento"] if x else "-"
    men = next((s for s in pl["series"] if "Mensais" in (s.get("descricao") or "")), None)
    an = next((s for s in pl["series"] if "nua" in (s.get("descricao") or "") or "Bal" in (s.get("descricao") or "")), None)
    f.update(FIN_QTD_PARCELAS=str(men["qtd"]) if men else "-", FIN_VALOR_PARCELA=brl(men["valor"]) if men else "-", FIN_1_VENC=men.get("inicio") or "-" if men else "-",
             ANUAL_QTD=str(an["qtd"]) if an else "-", ANUAL_VALOR=brl(an["valor"]) if an else "-", ANUAL_1_VENC=an.get("inicio") or "-" if an else "-")
    div = inter.get("divisao") or {}
    f.update(TOTAL_INTERMEDIACAO=brl(inter["valor"]), INTERMEDIACAO_EXTENSO=extenso(inter["valor"]),
             VALOR_IMOB=brl(div.get("imobiliaria")) if div.get("imobiliaria") is not None else "-",
             VALOR_CORRETOR=brl(div.get("corretor")) if div.get("corretor") is not None else "-",
             VALOR_GERENTE=brl(div.get("gerente")) if div.get("gerente") is not None else "-")
    for i in range(8):
        x = inter["parcelas"][i] if i < len(inter["parcelas"]) else None
        f[f"INT_P{i + 1}_VALOR"] = brl(x["valor"]) if x else "-"
        f[f"INT_P{i + 1}_VENC"] = x["vencimento"] if x else "-"
        f[f"INT_P{i + 1}_TIPO"] = x.get("tipo") or "Boleto" if x else "-"
    f.update({"DATA": f["DATA_CONTRATO"], "PROFISSÃO": f["PROFISSAO_CLIENTE"], "CONJUGE__2º_PROPONENTE": f["CONJUGE"],
              "CPF_CONJUGE__2º_PROPONENTE": f["CPF_CONJUGE"], "CELULAR_CONJUGE__2º_PROPONENTE": f["CELULAR_CONJUGE"],
              "VALOR_TOTAL_INTERMEDIAÇÃO": f["TOTAL_INTERMEDIACAO"], "INTERMEDIAÇÃO_POR_EXTENSO": f["INTERMEDIACAO_EXTENSO"]})
    for i in range(1, 9):
        f[f"INTERMEDIAÇÃO_PARCELA_{i}__VALOR"] = f[f"INT_P{i}_VALOR"]
        f[f"INTERMEDIAÇÃO_PARCELA_{i}__DATA_VENCIMENT"] = f[f"INT_P{i}_VENC"]
        f[f"INTERMEDIAÇÃO_PARCELA_{i}__TIPO"] = f[f"INT_P{i}_TIPO"]
    return f


TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
INTERMEDIACAO_PADRAO = ("intermediacao_luh_imoveis.pdf", "padrao_intermediacao_luh.docx")
BOTANICO_PADRAO = [("pre_contrato.pdf", "padrao_botanico_pre_contrato.docx")]


def docx_to_pdf(docx_bytes):
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "doc.docx")
        with open(src, "wb") as fh:
            fh.write(docx_bytes)
        subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{d}/lo", "--convert-to", "pdf", "--outdir", d, src],
                       check=True, capture_output=True, timeout=120)
        with open(os.path.join(d, "doc.pdf"), "rb") as fh:
            return fh.read()


RV_MODELOS = {"Mirante do Vale": "rv_mirante.xlsx", "Brisas do Vale": "rv_brisas.xlsx", "Vista do Vale": "rv_vista.xlsx"}


def _dt(s):
    from datetime import datetime
    d = parse_date(s) if s and s != "-" else None
    return datetime(d.year, d.month, d.day) if d else None


def _grupos(parte):
    out = []
    for x in parte["parcelas"]:
        if out and out[-1]["valor"] == x["valor"]:
            out[-1]["qtd"] += 1
        else:
            out.append({"qtd": 1, "valor": x["valor"], "venc": x["vencimento"]})
    nome = "LUH IMÓVEIS" if "LUH" in parte["nome"].upper() else parte["nome"].upper()
    return [[g["qtd"], g["valor"], "ÚNICA" if g["qtd"] == 1 else "MENSAIS", _dt(g["venc"]), nome] for g in out]


def fill_rv(xlsx_bytes, p):
    """Preenche a planilha PROPOSTA DE COMPRA (Reserva do Vale) mantendo o layout original."""
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb.active
    f, c = campos(p), p["cliente"]
    cj, r = c.get("conjuge") or {}, p["resultado"]
    pl = plano_sel(p) or {"series": []}
    corr, ger = p["corretor"], p.get("gerente") or {}
    nd = lambda v: "" if v in (None, "-") else v
    hoje = _dt(f["DATA_CONTRATO"])
    vals = {
        "E5": f["CLIENTE"], "AP5": f["CELULAR_CLIENTE"], "H6": f["ENDERECO"], "AP6": _tel(c.get("telefone_fixo")),
        "D7": f["BAIRRO"], "AA7": f["CIDADE"], "AK7": f["UF"], "AO7": f["CEP"],
        "F8": _v(c.get("nacionalidade")), "R8": f["ESTADO_CIVIL_CLIENTE"], "AB8": f["PROFISSAO_CLIENTE"], "AO8": _v(c.get("sexo")),
        "H9": f["REGIME_CASAMENTO"], "T9": _v(c.get("naturalidade_cidade")), "AH9": _v(c.get("naturalidade_uf")), "AR9": _dt(c.get("data_nascimento")),
        "C10": f["CPF_CLIENTE"], "R10": _v(c.get("rg")), "AK10": _v(c.get("orgao_expedidor")), "C11": f["EMAIL_CLIENTE"],
        "AP11": float(c["renda"]) if c.get("renda") else "",
        "K13": f["CONJUGE"], "AP13": f["CELULAR_CONJUGE"], "F14": _v(cj.get("nacionalidade")), "R14": f["ESTADO_CIVIL_CONJUGE"],
        "AB14": f["PROFISSAO_CONJUGE"], "AO14": _v(cj.get("sexo")), "H15": _v(cj.get("regime_casamento") or (f["REGIME_CASAMENTO"] if cj.get("nome") else None)),
        "T15": _v(cj.get("naturalidade_cidade")), "AK15": _v(cj.get("naturalidade_uf")), "AR15": _dt(cj.get("data_nascimento")),
        "C16": f["CPF_CONJUGE"], "R16": _v(cj.get("rg")), "AO16": _v(cj.get("orgao_expedidor")), "C17": f["EMAIL_CONJUGE"],
        "AP17": float(cj["renda"]) if cj.get("renda") else "",
        "F19": f"{_v(c.get('recado1_nome'))} {_tel(c.get('recado1_numero'))}", "AD19": f"{_v(c.get('recado2_nome'))} {_tel(c.get('recado2_numero'))}",
        "F21": p["empresa"].get("razao_social") or "LUH IMÓVEIS", "F24": _v(p["loteamento"].get("endereco")),
        "Y24": float(p["lote"].get("area") or 0) or "", "AI24": p["lote"]["quadra"], "AR24": p["lote"]["lote"],
        "F26": r["valor_final"], "E41": p.get("observacoes") or "",
        "A39": "", "F39": "", "V39": f"{pl.get('taxa_mensal', 0):.2f}% AO MÊS".replace(".", ","), "AL39": _v(c.get("motivo_compra")),
        "A50": corr["name"], "J50": _v(corr.get("creci")), "P50": _tel(corr.get("phone")),
        "A52": _v(ger.get("name")), "J52": _v(ger.get("creci")), "P52": _tel(ger.get("phone")),
        "E55": hoje.day if hoje else "", "G55": hoje.month if hoje else "", "J55": hoje.year if hoje else "",
    }
    if p["loteamento"].get("proprietaria"):
        vals["F22"] = p["loteamento"]["proprietaria"]
    if p["loteamento"]["nome"] not in RV_MODELOS and p["loteamento"]["motor"] != "casas_vale":
        vals["F23"] = p["loteamento"]["nome"].upper()
    inter = [x for x in r["entrada"]["partes"] if "excedente" not in x["nome"].lower() and not x.get("loteadora")]
    vals["X26"] = sum(x["valor"] for x in inter)
    vals["AL26"] = r["saldo"]
    casas = p["loteamento"]["motor"] == "casas_vale"
    linhas = [g for parte in inter for g in _grupos(parte)]
    for i, row in enumerate(range(29, 33 if casas else 34)):
        g = linhas[i] if i < len(linhas) else [""] * 5
        for col, v in zip(["A", "H", "R", "AA", "AL"], g):
            vals[f"{col}{row}"] = v
    for i, row in enumerate(range(35, 38) if casas else range(36, 38)):
        s = pl["series"][i] if i < len(pl["series"]) else None
        g = [s["qtd"], s["valor"], (s.get("periodicidade") or "").upper(), _dt(s.get("inicio")), ""] if s else [""] * 5
        for col, v in zip(["A", "H", "R", "AA", "AL"], g):
            vals[f"{col}{row}"] = v
    br = lambda v: f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if isinstance(v, (int, float)) and not isinstance(v, bool) else v
    for k in [f"H{i}" for i in (29, 30, 31, 32, 33, 35, 36, 37) if f"H{i}" in vals] + ["AP11", "AP17"]:
        vals[k] = br(vals[k])
    if vals["Y24"]:
        vals["Y24"] = br(vals["Y24"]) + " m²"
    for k in ("F26", "X26", "AL26"):
        vals[k] = "R$ " + br(vals[k])
    vals["U45"] = vals["X45"] = ""
    if casas:
        ren = {"A39": "A40", "F39": "F40", "V39": "V40", "AL39": "AL40", "E41": "E42", "A50": "A51", "J50": "J51", "P50": "P51", "A52": "A53", "J52": "J53",
               "P52": "P53", "E55": "E56", "G55": "G56", "J55": "J56", "U45": "U46", "X45": "X46"}
        vals = {ren.get(k, k): v for k, v in vals.items() if k != "F23"}
        mod = r.get("modelo") or {}
        vals.update({"Q23": (mod.get("nome") or "").upper(), "AE23": f"{br(mod['area_construida'])} m²" if mod.get("area_construida") else ""})
    vals["AL34" if casas else "AL35"] = ""
    for k in ("F19", "AD19"):
        vals[k] = vals[k].strip(" -") or ""
    for k, v in vals.items():
        ws[k] = nd(v) if not hasattr(v, "year") else v
        if hasattr(v, "year"):
            ws[k].number_format = "dd/mm/yyyy"
    from openpyxl.worksheet.properties import PageSetupProperties
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 1
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def xlsx_to_pdf(xlsx_bytes):
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "doc.xlsx")
        with open(src, "wb") as fh:
            fh.write(xlsx_bytes)
        subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{d}/lo", "--convert-to", "pdf", "--outdir", d, src],
                       check=True, capture_output=True, timeout=120)
        with open(os.path.join(d, "doc.pdf"), "rb") as fh:
            return fh.read()


def _with_sigs(pdf, p, sig_images):
    from pypdf import PdfWriter, PdfReader
    w = PdfWriter()
    for b in (pdf, _pdf("REGISTRO DE ASSINATURAS ELETRÔNICAS", f"{p['loteamento']['nome']} · Proposta nº {p['numero']}", [], p, sig_images)):
        for pg in PdfReader(io.BytesIO(b)).pages:
            w.add_page(pg)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def rv_pdf(p, sig_images):
    fn = "rv_casas_vista.xlsx" if p["loteamento"]["motor"] == "casas_vale" else RV_MODELOS.get(p["loteamento"]["nome"], "rv_mirante.xlsx")
    with open(os.path.join(TEMPLATES_DIR, fn), "rb") as fh:
        return _with_sigs(xlsx_to_pdf(fill_rv(fh.read(), p)), p, sig_images)


def unique_pdf(p, sig_images):
    """Preenche a Ficha de Fluxo de Pagamento (modelo URBA/Unique) e anexa o registro de assinaturas."""
    from datetime import timedelta
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import NameObject
    r, c, corr = p["resultado"], p["cliente"], p["corretor"]
    ent, pl = r["entrada"], plano_sel(p) or {"series": []}
    m = lambda v: brl(v) if v not in (None, "") else "-"
    series_e = [x["parcelas"] for x in ent["partes"] if x["nome"] == "Parcelas de entrada" or x["nome"].startswith("Parcelas da diferença")]
    ps_q = (ent.get("quadro") or {}).get("parcelas") or {}
    pz = [{"vencimento": d["vencimento"], "valor": d["total"]} for d in ps_q.get("lista") or []] or ([{**g[0], "valor": round(sum(x["valor"] for x in g), 2)} for g in zip(*series_e)] if series_e else [])
    ser = [s for s in pl["series"] if s.get("descricao") != "Intermediárias"]
    inter = next((s for s in pl["series"] if s.get("descricao") == "Intermediárias"), None)
    qv = lambda s: f"{s['qtd']} x {brl(s['valor'])}" if s else "-"
    dia = int((p.get("params") or {}).get("dia_vencimento") or (ser[0]["inicio"][:2] if ser and ser[0].get("inicio") else 0) or 0)
    hoje = parse_date(f_data := campos(p)["DATA_CONTRATO"]) or date.today()
    valid = (p.get("params") or {}).get("validade_dias") or 7
    vt = float(r.get("valor_calculo") or p["lote"].get("valor_tabela") or r.get("valor_base") or r["valor_final"])
    vals = {
        "imobiliaria": p["empresa"].get("nome_fantasia") or p["empresa"].get("razao_social") or "LUH IMÓVEIS",
        "corretor": f"{corr['name']}{' · CRECI ' + corr['creci'] if corr.get('creci') else ''}",
        "empreendimento": p["loteamento"]["nome"], "cliente": c.get("nome", ""), "cpf": _cpf(c.get("doc_numero")),
        "telefone": _tel(c.get("whatsapp") or c.get("telefone")), "email": _v(c.get("email")),
        "quadra": p["lote"]["quadra"], "lote": p["lote"]["lote"], "metragem": f"{float(p['lote'].get('area') or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        "valor_tabela": m(vt), "desconto": m(vt - r["valor_final"]), "liquido": m(r["valor_final"]),
        "ato": m(ent.get("urba")), "comissao": m(ent.get("comissao")), "entrada_total": m((ent.get("ato") or 0) + sum(x["valor"] for x in pz)),
        "parc_entrada": f"{len(pz)} x {brl(pz[0]['valor'])}" + (f" (última {brl(pz[-1]['valor'])})" if abs(pz[-1]["valor"] - pz[0]["valor"]) >= 0.005 else "") if pz else "-", "venc_entrada": pz[0]["vencimento"] if pz else "-",
        "saldo": m(r["saldo"]), "serie1": qv(ser[0] if ser else None), "venc1": ser[0].get("inicio") or "-" if ser else "-",
        "serie2": qv(ser[1] if len(ser) > 1 else None), "venc2": ser[1].get("inicio") or "-" if len(ser) > 1 else "-",
        "inter": qv(inter), "venc_inter": (inter or {}).get("inicio") or "-",
        "obs": " ".join(x for x in [f"Plano: {sem_correcao(pl.get('nome', ''))}{' ' + pl['subtitulo'] if pl.get('subtitulo') else ''}.", _pretendida(r), p.get("observacoes") or ""] if x).strip(),
        "responsavel": corr["name"], "data_simulacao": f_data, "validade": (hoje + timedelta(days=int(valid))).strftime("%d/%m/%Y"),
    }
    checks = {"vista": not pz, "parcelado": bool(pz), "d06": dia == 6, "d09": dia == 9, "d15": dia == 15, "d25": dia == 25,
              "anual": bool(inter) and "anual" in (inter.get("periodicidade") or ""), "semestral": bool(inter) and "semestral" in (inter.get("periodicidade") or ""),
              "efetivada": p.get("status") == "aprovada", "aguardando": p.get("status") != "aprovada"}
    with open(os.path.join(TEMPLATES_DIR, "unique_ficha.pdf"), "rb") as fh:
        w = PdfWriter(clone_from=PdfReader(io.BytesIO(fh.read())))
    w.update_page_form_field_values(w.pages[0], {**{k: str(v) for k, v in vals.items()}, **{k: "/Yes" for k, on in checks.items() if on}}, auto_regenerate=False, flatten=True)
    w.remove_annotations(subtypes="/Widget")
    if "/AcroForm" in w._root_object:
        del w._root_object[NameObject("/AcroForm")]
    out = io.BytesIO()
    w.write(out)
    return _with_sigs(out.getvalue(), p, sig_images)


def word_pdf(template_bytes, p, sig_images):
    return _with_sigs(docx_to_pdf(merge_docx(template_bytes, campos(p))), p, sig_images)


def merge_docx(template_bytes, fields):
    from mailmerge import MailMerge
    doc = MailMerge(io.BytesIO(template_bytes))
    doc.merge(**{k: v for k, v in fields.items() if k in doc.get_merge_fields()})
    out = io.BytesIO()
    doc.write(out)
    return out.getvalue()


def _pdf(title, subtitle, blocks, p, sig_images):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=34, rightMargin=34, topMargin=30, bottomMargin=30, title=title)
    ss = getSampleStyleSheet()
    green = colors.HexColor("#0D5C3A")
    h = ParagraphStyle("h", parent=ss["Title"], textColor=green, fontSize=15, alignment=1, spaceAfter=2)
    sub = ParagraphStyle("s", parent=ss["Normal"], fontSize=8.5, alignment=1, textColor=colors.HexColor("#475569"))
    sec = ParagraphStyle("sec", parent=ss["Normal"], fontSize=9, textColor=colors.white, backColor=green, leftIndent=0, borderPadding=(3, 4, 3, 4), spaceBefore=8, spaceAfter=4)
    cell = ParagraphStyle("c", parent=ss["Normal"], fontSize=7.8, leading=9.5)
    body = ParagraphStyle("b", parent=ss["Normal"], fontSize=8.5, leading=11)
    el = [Paragraph(title, h), Paragraph(subtitle, sub), Spacer(1, 6)]
    if p.get("_logo"):
        try:
            el.insert(0, Image(io.BytesIO(p["_logo"]), width=120, height=44, kind="proportional"))
        except Exception:
            pass
    for b in blocks:
        if b[0] == "sec":
            el.append(Paragraph(b[1], sec))
        elif b[0] == "grid":
            rows, cols = b[1], b[2] if len(b) > 2 else 3
            data, line = [], []
            for lbl, val in rows:
                line.append(Paragraph(f'<font size="6.5" color="#64748b">{lbl.upper()}</font><br/>{val}', cell))
                if len(line) == cols:
                    data.append(line); line = []
            if line:
                data.append(line + [""] * (cols - len(line)))
            t = Table(data, colWidths=[(A4[0] - 68) / cols] * cols)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
            el.append(t)
        elif b[0] == "table":
            data = [[Paragraph(f"<b>{x}</b>", cell) for x in b[1]]] + [[Paragraph(str(x), cell) for x in r] for r in b[2]]
            t = Table(data, repeatRows=1)
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECFDF5"))]))
            el.append(t)
        elif b[0] == "p":
            el.append(Paragraph(b[1], body))
            el.append(Spacer(1, 3))
    el.append(Paragraph("ASSINATURAS", sec))
    rows = []
    for a in p.get("assinaturas", []):
        img = sig_images.get(a["papel"])
        cellimg = Image(io.BytesIO(img), width=150, height=50) if img else Paragraph('<font color="#94a3b8">pendente</font>', cell)
        info = Paragraph(f"<b>{a['rotulo']}</b>: {a['nome']}<br/>" + (f"Assinado eletronicamente em {a['signed_at'][:16].replace('T', ' ')} UTC · IP {a.get('ip', '-')}" if a.get("signed_at") else "Aguardando assinatura"), cell)
        rows.append([cellimg, info])
    if rows:
        t = Table(rows, colWidths=[170, A4[0] - 68 - 170])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        el.append(t)
    el.append(Spacer(1, 6))
    el.append(Paragraph(f"{p['empresa'].get('razao_social') or 'LUH IMÓVEIS'} · CNPJ {p['empresa'].get('cnpj') or '-'} · Proposta nº {p['numero']}", sub))
    doc.build(el)
    return buf.getvalue()


def _pessoa_blocks(f, c):
    return [("sec", "PROPONENTE / ADQUIRENTE"), ("grid", [("Nome", f["CLIENTE"]), ("CPF/CNPJ", f["CPF_CLIENTE"]), ("RG / Órgão", f"{(c.get('doc_tipo') or 'RG') + ' ' if c.get('rg') else ''}{_v(c.get('rg'))} {_v(c.get('orgao_expedidor'))}"),
             ("Nascimento", f["NASC_CLIENTE"]), ("Nacionalidade", _v(c.get("nacionalidade"))), ("Naturalidade", f"{_v(c.get('naturalidade_cidade'))}/{_v(c.get('naturalidade_uf'))}"),
             ("Estado civil", f["ESTADO_CIVIL_CLIENTE"]), ("Regime", f["REGIME_CASAMENTO"]), ("Profissão", f["PROFISSAO_CLIENTE"]),
             ("Renda", brl(float(c["renda"])) if c.get("renda") else "-"), ("E-mail", f["EMAIL_CLIENTE"]), ("WhatsApp", f["CELULAR_CLIENTE"]),
             ("Telefone fixo", _tel(c.get("telefone_fixo"))), ("Recado 1", f"{_v(c.get('recado1_nome'))} {_tel(c.get('recado1_numero'))}"), ("Recado 2", f"{_v(c.get('recado2_nome'))} {_tel(c.get('recado2_numero'))}")]),
            ("sec", "CÔNJUGE / 2º PROPONENTE"), ("grid", [("Nome", f["CONJUGE"]), ("CPF", f["CPF_CONJUGE"]), ("Nascimento", f["NASC_CONJUGE"]), ("Profissão", f["PROFISSAO_CONJUGE"]),
                                                           ("Estado civil", f["ESTADO_CIVIL_CONJUGE"]), ("E-mail", f["EMAIL_CONJUGE"]), ("WhatsApp", f["CELULAR_CONJUGE"])]),
            ("sec", "ENDEREÇO"), ("grid", [("Endereço", f["ENDERECO"]), ("Bairro", f["BAIRRO"]), ("Cidade/UF", f"{f['CIDADE']}/{f['UF']}"), ("CEP", f["CEP"])], 4)]


def _parcelas_rows(parte):
    return [[parte.get("nome") or "", x.get("n"), brl(x.get("valor")), x.get("vencimento") or "-", x.get("tipo") or "Boleto"] for x in parte.get("parcelas") or []]


def gerar_documentos(p, sig_images):
    """Retorna lista de (nome_arquivo, bytes) em PDF no layout padrão do loteamento."""
    f = campos(p)
    c = p["cliente"]
    r = p["resultado"]
    pl = plano_sel(p) or {"nome": "-", "series": []}
    motor = p["loteamento"]["motor"]
    corr = p["corretor"]
    ger = p.get("gerente") or {}
    equipe = [("Corretor", f"{corr['name']} · CRECI {_v(corr.get('creci'))} · {_tel(corr.get('phone'))}"),
              ("Gerente", f"{_v(ger.get('name'))} · CRECI {_v(ger.get('creci'))} · {_tel(ger.get('phone'))}"),
              ("Local e data", f"{f['LOCAL']}, {f['DATA_CONTRATO']}")]
    plano_rows = [[s.get("descricao") or "", s.get("qtd"), brl(s.get("valor")), s.get("inicio") or "-", s.get("periodicidade") or ""] for s in pl["series"]]
    imovel = [("Empreendimento", p["loteamento"]["nome"]), ("Proprietária", _v(p["loteamento"].get("proprietaria"))),
              ("Logradouro", _v(p["loteamento"].get("endereco"))), (p["loteamento"]["organizacao"], f["QUADRA"]), ("Lote", f["LOTE"]), ("Área", f["AREA"])]
    obs = " ".join(x for x in [_pretendida(r), p.get("observacoes") or ""] if x) or "-"
    plano_cli = [[sem_correcao(x[0])] + x[1:] for x in plano_rows]
    docs = []
    if motor == "botanico":
        b = _pessoa_blocks(f, c) + [("sec", "IMÓVEL"), ("grid", imovel),
             ("sec", "VALORES E CONDIÇÕES"), ("grid", [("Valor do lote", brl(r["valor_base"])), ("Valor promocional/final", brl(r["valor_final"])), ("Desconto total", brl(r["desconto_total"])),
                                                      ("Total da entrada", f"{f['TOTAL_ENTRADA']} ({f['TOTAL_ENTRADA_EXTENSO']})"), ("Entrada loteadora", f["TOTAL_GRUPOCAP"]), ("Saldo", brl(r["saldo"]))]),
             ("table", ["Entrada", "Nº", "Valor", "Vencimento", "Tipo"], _parcelas_rows(r["entrada"]["partes"][0])),
             ("p", f"<b>Plano:</b> {pl['nome']} · Correção: {r.get('indice')}"),
             ("table", ["Série", "Qtd", "Valor", "1º venc.", "Periodicidade"], plano_rows),
             ("sec", "OBSERVAÇÕES"), ("p", obs), ("grid", equipe)]
        docs.append(("pre_contrato.pdf", _pdf("PRÉ-CONTRATO DE COMPRA E VENDA", f"{p['loteamento']['nome']} · {p['loteamento'].get('loteadora') or ''}", b, p, sig_images)))
        inter = r["entrada"]["partes"][1]
        b2 = [("sec", "CONTRATANTE"), ("grid", [("Nome", f["CLIENTE"]), ("CPF", f["CPF_CLIENTE"]), ("Cônjuge", f["CONJUGE"]), ("CPF cônjuge", f["CPF_CONJUGE"]), ("Endereço", f"{f['ENDERECO']} - {f['BAIRRO']} - {f['CIDADE']}/{f['UF']}"), ("E-mail", f["EMAIL_CLIENTE"])]),
              ("sec", "CONTRATADA"), ("grid", [("Imobiliária", p["empresa"].get("razao_social") or "LUH IMÓVEIS"), ("CNPJ", _v(p["empresa"].get("cnpj"))), ("CRECI", _v(p["empresa"].get("creci")))] + equipe[:2]),
              ("sec", "OBJETO"), ("p", f"Prestação de serviço de corretagem/intermediação na compra do lote {f['LOTE']}, {p['loteamento']['organizacao']} {f['QUADRA']}, do {f['LOTEAMENTO']}."),
              ("sec", "INTERMEDIAÇÃO"), ("grid", [("Total", f"{f['TOTAL_INTERMEDIACAO']} ({f['INTERMEDIACAO_EXTENSO']})"), ("Imobiliária", f["VALOR_IMOB"]), ("Corretor", f["VALOR_CORRETOR"]), ("Gerente", f["VALOR_GERENTE"])], 4),
              ("table", ["Parte", "Nº", "Valor", "Vencimento", "Tipo"], _parcelas_rows(inter)),
              ("sec", "RECIBO"), ("p", f"Recebemos de {f['CLIENTE']} a importância de {f['TOTAL_INTERMEDIACAO']} ({f['INTERMEDIACAO_EXTENSO']}), referente à intermediação imobiliária, conforme parcelas acima, cuja quitação se dará com a compensação de cada pagamento."),
              ("p", f"Foro: {f['LOCAL']}. {f['LOCAL']}, {f['DATA_CONTRATO']}.")]
        docs.append(("contrato_corretagem_recibo.pdf", _pdf("CONTRATO DE PRESTAÇÃO DE SERVIÇO DE CORRETAGEM / RECIBO", p["empresa"].get("razao_social") or "LUH IMÓVEIS", b2, p, sig_images)))
    elif motor in ("reserva_vale", "casas_vale"):
        rows = []
        for parte in r["entrada"]["partes"]:
            rows += _parcelas_rows(parte)
        b = _pessoa_blocks(f, c) + [("sec", "IMOBILIÁRIA / PROPRIETÁRIO / EMPREENDIMENTO"), ("grid", [("Imobiliária", p["empresa"].get("razao_social") or "LUH IMÓVEIS")] + imovel),
             ("sec", "VALORES"), ("grid", [("Valor de venda", brl(r["valor_final"])), ("Valor da intermediação", brl(r["entrada"]["partes"][0]["valor"] + r["entrada"]["partes"][1]["valor"])), ("Saldo a financiar", brl(r["saldo"]))]),
             ("sec", "FORMA DE PAGAMENTO DA INTERMEDIAÇÃO"), ("table", ["Favorecido", "Nº", "Valor", "Vencimento", "Tipo"], rows),
             ("sec", "SALDO A FINANCIAR VIA BOLETO (PROPRIETÁRIO)"), ("table", ["Série", "Qtd", "Valor", "1º venc.", "Periodicidade"], plano_cli),
             ("grid", [("Plano", sem_correcao(pl["nome"]) + (f" {pl['subtitulo']}" if pl.get("subtitulo") else "")), ("Juros", f"{pl.get('taxa_mensal', 0):.2f}% a.m.".replace(".", ",")), ("Motivo da compra", _v(c.get("motivo_compra")))], 4),
             ("sec", "OBSERVAÇÕES"), ("p", obs), ("grid", equipe)]
        docs.append(("proposta_de_compra.pdf", _pdf("PROPOSTA DE COMPRA", f"{p['loteamento']['nome']} · {_v(p['loteamento'].get('proprietaria'))}", b, p, sig_images)))
    else:
        rows = []
        for parte in r["entrada"]["partes"]:
            rows += _parcelas_rows(parte)
        b = _pessoa_blocks(f, c) + [("sec", "IMÓVEL"), ("grid", imovel),
             ("sec", "VALORES"), ("grid", [("Valor de tabela", brl(r["valor_base"])), ("Desconto", brl(r["desconto_total"])), ("Valor final", brl(r["valor_final"])),
                                          ("Ato / entrada", brl(r["entrada"]["total"])), ("Financiamento", brl(r["saldo"]))]),
             ("table", ["Entrada", "Nº", "Valor", "Vencimento", "Tipo"], rows),
             ("p", f"<b>Plano:</b> {sem_correcao(pl['nome'])}"), ("table", ["Série", "Qtd", "Valor", "1º venc.", "Periodicidade"], plano_cli),
             ("sec", "OBSERVAÇÕES"), ("p", obs), ("grid", equipe)]
        docs.append(("proposta.pdf", _pdf("PROPOSTA DE COMPRA", f"{p['loteamento']['nome']} · {_v(p['loteamento'].get('proprietaria'))}", b, p, sig_images)))
    return docs
