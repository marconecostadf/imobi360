"""Gera o modelo padrão do Botânico com os campos de mala direta que faltam no Word enviado."""
import re
import sys
import zipfile
from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}
q = lambda t: f"{{{W}}}{t}"


def txt(el):
    return "".join(el.itertext()).strip()


def has_field(p):
    return any("MERGEFIELD" in (x.text or "") for x in p.iter(q("instrText"))) or p.find(".//w:fldSimple", NS) is not None


def add_field(p, name, sep=" "):
    rpr = p.find(".//w:r/w:rPr", NS)
    f = etree.SubElement(p, q("fldSimple"))
    f.set(q("instr"), f" MERGEFIELD {name} ")
    r = etree.SubElement(f, q("r"))
    if rpr is not None:
        r.append(etree.fromstring(etree.tostring(rpr)))
    t = etree.SubElement(r, q("t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = f"{sep}«{name}»"


def set_cell(tc, name):
    p = tc.find("w:p", NS)
    for r in p.findall("w:r", NS):
        if txt(r) in ("-", ""):
            p.remove(r)
    add_field(p, name, "")


def remove_field(p):
    inside, out = False, []
    for r in p.findall("w:r", NS):
        fc = r.find("w:fldChar", NS)
        if fc is not None and fc.get(q("fldCharType")) == "begin":
            inside = True
        if inside:
            out.append(r)
        if fc is not None and fc.get(q("fldCharType")) == "end":
            inside = False
    for r in out:
        p.remove(r)


def fill_underscores(p, names, sep=" "):
    """Troca cada grupo de runs só com '_' pelos campos, em ordem."""
    runs, groups, cur = p.findall("w:r", NS), [], []
    for r in runs:
        if re.fullmatch(r"\s*_+\s*", txt_raw(r) or "x"):
            cur.append(r)
        elif cur:
            groups.append(cur); cur = []
    if cur:
        groups.append(cur)
    for g, name in zip(groups, names):
        if not name:
            continue
        for r in g[1:]:
            p.remove(r)
        for t in g[0].findall("w:t", NS):
            t.text = ""
        f = etree.Element(q("fldSimple")); f.set(q("instr"), f" MERGEFIELD {name} ")
        r = etree.SubElement(f, q("r"))
        rpr = g[0].find("w:rPr", NS)
        if rpr is not None:
            r.append(etree.fromstring(etree.tostring(rpr)))
        t = etree.SubElement(r, q("t")); t.text = f"«{name}»"
        g[0].addnext(f)
        f.addprevious(_sp()); f.addnext(_sp())


def _sp(text=" "):
    r = etree.Element(q("r"))
    t = etree.SubElement(r, q("t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return r


def txt_raw(el):
    return "".join(el.itertext())


def _save(z, root, dst):
    out = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
    for it in z.infolist():
        out.writestr(it, etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if it.filename == "word/document.xml" else z.read(it.filename))
    out.close()


def prep_intermediacao(src, dst):
    z = zipfile.ZipFile(src)
    root = etree.fromstring(z.read("word/document.xml"))
    for tbl in root.iter(q("tbl")):
        rows = tbl.findall("w:tr", NS)
        for ri, tr in enumerate(rows):
            cells = tr.findall("w:tc", NS)
            ct = [txt(c) for c in cells]
            if ct[:4] == ["EMPREENDIMENTO", "QUADRA", "LOTE", "ÁREA (m²)"]:
                nxt = rows[ri + 1].findall("w:tc", NS)
                p0 = nxt[0].find("w:p", NS)
                for r in p0.findall("w:r", NS):
                    p0.remove(r)
                for c, n in zip(nxt, ["LOTEAMENTO", "QUADRA", "LOTE", "AREA"]):
                    set_cell(c, n)
            if ct and re.fullmatch(r"[1-8]", ct[0]) and len(cells) == 4:
                n = ct[0]
                for c, f in zip(cells[1:], [f"INT_P{n}_VALOR", f"INT_P{n}_VENC", f"INT_P{n}_TIPO"]):
                    set_cell(c, f)
            if ct and ct[0].startswith("LUH IMÓVEISR$"):
                for c, f in zip(cells, ["VALOR_IMOB", "VALOR_CORRETOR"]):
                    for p in c.findall("w:p", NS):
                        if "R$" in txt(p):
                            for t in p.findall(".//w:t", NS):
                                t.text = ""
                            add_field(p, f, "")
    for p in root.iter(q("p")):
        t = txt_raw(p)
        if t.startswith("A LUH IMÓVEIS e o CORRETOR"):
            fill_underscores(p, ["CORRETOR", "CPF_CORRETOR", "CLIENTE", "CPF_CLIENTE", "CONJUGE", "CPF_CONJUGE"])
        elif t.startswith("TOTAL DA INTERMEDIAÇÃO:"):
            rs = p.findall("w:r", NS)
            for x in rs[1].findall("w:t", NS):
                x.text = ""
            add_field(p, "TOTAL_INTERMEDIACAO", "")
            p.append(_sp(" ("))
            add_field(p, "INTERMEDIACAO_EXTENSO", "")
        elif t.startswith("__________________________, ______ de"):
            rs = p.findall("w:r", NS)
            for x in rs[0].findall("w:t", NS):
                x.text = ", "
            f = etree.Element(q("fldSimple")); f.set(q("instr"), " MERGEFIELD LOCAL ")
            r = etree.SubElement(f, q("r")); etree.SubElement(r, q("t")).text = "«LOCAL»"
            rs[0].addprevious(f)
    _save(z, root, dst)


def prep(src, dst):
    z = zipfile.ZipFile(src)
    root = etree.fromstring(z.read("word/document.xml"))
    body = root.find("w:body", NS)
    paras = list(body.iter(q("p")))
    seen = {}
    labels = {"Nome:": ["CLIENTE"], "CPF/CNPJ:": ["CPF_CLIENTE"], "Nasc:": ["NASC_CLIENTE", "NASC_CONJUGE"], "Cel.:": ["CELULAR_CLIENTE", None],
              "Estado Civil:": ["ESTADO_CIVIL_CLIENTE"], "E-mail:": ["EMAIL_CLIENTE", "EMAIL_CONJUGE"], "Profissão:": [None, "PROFISSAO_CONJUGE"],
              "CAPTAÇÃO:": ["CAPTACAO"], "Endereço:": ["ENDERECO"], "Bairro:": ["BAIRRO"], "Cidade:": ["CIDADE"], "UF:": ["UF"], "CEP:": ["CEP"],
              "Cônjuge/2º Comprador:": ["CONJUGE", "CONJUGE"], "CPF:": ["CPF_CONJUGE"], "Regime de casamento:": ["REGIME_CASAMENTO"],
              "Entrada:": ["TOTAL_ENTRADA"], "Adquirente:": ["CLIENTE"], "DATA:": ["DATA"]}
    for p in paras:
        t = txt(p)
        base = re.sub(r"«.*", "", t).strip()
        if t.startswith("E-mail:") and has_field(p) and seen.get("E-mail:", 0) == 0:
            remove_field(p)
            base = "E-mail:"
        if base in labels:
            i = seen.get(base, 0)
            seen[base] = i + 1
            lst = labels[base]
            name = lst[i] if i < len(lst) else None
            if name and not has_field(p):
                add_field(p, name)
        elif re.fullmatch(r"\(\s*\)", t) and "ext" not in seen:
            seen["ext"] = 1
            for r in p.findall("w:r", NS):
                for tt in r.findall("w:t", NS):
                    tt.text = tt.text.replace(" ", "") if tt.text else tt.text
            ts = p.findall(".//w:t", NS)
            ts[0].text = "("
            add_field(p, "TOTAL_ENTRADA_EXTENSO", "")
            last = etree.SubElement(p, q("r"))
            etree.SubElement(last, q("t")).text = ")"
            ts[-1].text = ts[-1].text.replace(")", "")
    for tbl in body.iter(q("tbl")):
        rows = tbl.findall("w:tr", NS)
        for ri, tr in enumerate(rows):
            cells = tr.findall("w:tc", NS)
            ct = [txt(c) for c in cells]
            if ct[:3] == ["Quadra", "Lote", "Área (m²)"] and ri + 1 < len(rows):
                nxt = rows[ri + 1].findall("w:tc", NS)
                for c, n in zip(nxt, ["QUADRA", "LOTE", "AREA"]):
                    set_cell(c, n)
            if ct[:4] == ["EMPREENDIMENTO", "QUADRA", "LOTE", "ÁREA (m²)"] and ri + 1 < len(rows):
                nxt = rows[ri + 1].findall("w:tc", NS)
                for c, n in zip(nxt[1:4], ["QUADRA", "LOTE", "AREA"]):
                    if not has_field(c):
                        set_cell(c, n)
            m = re.fullmatch(r"Parcela (\d)", ct[0]) if ct else None
            js = [k for k, x in enumerate(ct) if re.fullmatch(r"Parcela \d", x)]
            if m and len(js) == 2 and len(cells) >= js[1] + 3:
                n, j = m.group(1), js[1]
                for c, f in zip([cells[1], cells[2], cells[j + 1], cells[j + 2]], [f"CAP_P{n}_VALOR", f"CAP_P{n}_VENC", f"INT_P{n}_VALOR", f"INT_P{n}_VENC"]):
                    if not has_field(c):
                        set_cell(c, f)
            if ct and ct[0] in ("Financiamento:", "Anuais:") and len(cells) >= 4:
                pre = "FIN" if ct[0] == "Financiamento:" else "ANUAL"
                names = ["FIN_QTD_PARCELAS", "FIN_VALOR_PARCELA", "FIN_1_VENC"] if pre == "FIN" else ["ANUAL_QTD", "ANUAL_VALOR", "ANUAL_1_VENC"]
                for c, f in zip(cells[1:4], names):
                    if not has_field(c):
                        set_cell(c, f)
    _save(z, root, dst)


if __name__ == "__main__":
    d = "/app/backend/templates/"
    prep(d + "botanico_corretagem.docx", d + "padrao_botanico_pre_contrato.docx")
    prep_intermediacao(d + "botanico_intermediacao.docx", d + "padrao_intermediacao_luh.docx")
