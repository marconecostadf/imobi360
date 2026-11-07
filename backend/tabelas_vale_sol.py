"""Leitura determinística das tabelas do Vale do Sol (Etapa 1/2, com e sem parcela anual)."""
import io
import re

MONEY = re.compile(r"^\d{1,3}(?:\.\d{3})*,\d{2}$")
AREA = re.compile(r"^\d+,\d{2}$")
LOTE = re.compile(r"^\d{1,3}$")
QLAB = re.compile(r"^(?:Q[DS]|QUADRA) ?(\d+)$")


def _n(s):
    return float(s.replace(".", "").replace(",", "."))


def _pieces(page):
    out, st = [], {"re": 99.0, "clip": 99.0}

    def op(o, args, cm, tm):
        if o == b"re":
            st["re"] = min(abs(float(args[2])), abs(float(args[3])))
        elif o in (b"W", b"W*"):
            st["clip"] = st["re"]
        elif o == b"Q":
            st["clip"] = 99.0

    def v(text, cm, tm, fd, fs):
        if st["clip"] < 2:  # linha oculta na planilha (célula com altura ~0)
            return
        for t in (text or "").split("\n"):
            t = t.strip()
            if t:
                out.append((tm[4] * cm[0] + cm[4], tm[5] * cm[3] + cm[5], abs(tm[1]) > 0.5, t))
    page.extract_text(visitor_operand_before=op, visitor_text=v)
    return out


def _layout(texto):
    t = texto.upper()
    if "ETAPA" not in t or "ENTREGA" not in t or ("VALE DO SOL" not in t and "ETAPA 2 - QD" not in t and "LOTES COMERCIAS" not in t):
        return None
    anual = "ANUAL TOTAL" in t or "COM PARCELA" in t
    m = re.search(r"\b(24(?: (?:36|48|60|84|120|180|240|300))+)\b", texto)
    prazos = [int(x) for x in m.group(1).split()] if m and not anual else []
    return {"etapa": "2" if "ETAPA 2" in t else "1", "anual": anual, "prazos": prazos}


def _lines(pieces):
    rows = {}
    labels = []
    for x, y, rot, t in pieces:
        if rot or QLAB.match(t):
            m = QLAB.match(t.replace("  ", " "))
            if m:
                labels.append((y, m.group(1).zfill(2)))
            continue
        rows.setdefault(round(y), []).append((x, t))
    return [(y, " ".join(t for _, t in sorted(rows[y])).split()) for y in sorted(rows, reverse=True)], labels


def _parse_line(toks):
    toks = [t for t in toks if t != "R$" and t != "-"]
    if not toks or not all(LOTE.match(t) or MONEY.match(t) or AREA.match(t) for t in toks):
        return None
    lotes, areas, money = [], [], []
    i = 0
    while i < len(toks) and LOTE.match(toks[i]):
        lotes.append(toks[i])
        i += 1
    while i < len(toks) and AREA.match(toks[i]) and len(areas) < max(len(lotes), 1) and not (len(toks[i]) > 6):
        areas.append(toks[i])
        i += 1
    money = toks[i:]
    if not all(MONEY.match(t) for t in money):
        return None
    return lotes, areas, [_n(t) for t in money]


def ler(data):
    from pypdf import PdfReader
    pages = PdfReader(io.BytesIO(data)).pages
    lay = _layout("\n".join(p.extract_text() or "" for p in pages[:1]))
    if not lay:
        return None
    ncol = 13 if lay["anual"] else 4 + len(lay["prazos"])
    grupos = []
    for pi, page in enumerate(pages):
        lines, labels = _lines(_pieces(page))
        lots, vals = [], []
        for y, toks in lines:
            r = _parse_line(toks)
            if not r:
                continue
            lotes, areas, money = r
            k = len(lotes)
            if k and len(areas) == k and len(money) == ncol * k:
                cols = [money[c * k:(c + 1) * k] for c in range(ncol)] if k > 1 else [[m] for m in money]
                for j in range(k):
                    lots.append([y, lotes[j], areas[j], [c[j] for c in cols]])
            else:
                if len(areas) != k or len(money) % ncol:
                    continue
                for j in range(k):
                    lots.append([y, lotes[j], areas[j], None])
                kk = len(money) // ncol
                if kk:
                    cols = [money[c * kk:(c + 1) * kk] for c in range(ncol)]
                    vals.append([y, [[c[j] for c in cols] for j in range(kk)]])
        for vy, sets in vals:
            cand = sorted((x for x in lots if x[3] is None and abs(x[0] - vy) <= 7), key=lambda x: abs(x[0] - vy))[:len(sets)]
            if len(cand) == len(sets):
                for x, v in zip(sorted(cand, key=lambda x: -x[0]), sets):
                    x[3] = v
        lots.sort(key=lambda x: -x[0])
        g = None
        for x in lots:
            n = int(x[1])
            if g is None or n <= g["ult"]:
                g = {"page": pi, "itens": [], "ult": n, "ymax": x[0], "ymin": x[0]}
                grupos.append(g)
            g["itens"].append(x)
            g["ult"], g["ymin"] = n, x[0]
        for g2 in [g2 for g2 in grupos if g2["page"] == pi]:
            for ly, q in labels:
                if g2["ymin"] - 8 <= ly <= g2["ymax"] + 8:
                    g2.setdefault("quadra", q)
    for i, g in enumerate(grupos):
        if "quadra" not in g and i + 1 < len(grupos) and grupos[i + 1]["page"] == g["page"] + 1 and grupos[i + 1].get("quadra") \
                and int(grupos[i + 1]["itens"][0][1]) > g["ult"]:
            g["quadra"] = grupos[i + 1]["quadra"]
    items, pend = [], []
    for g in grupos:
        for y, lote, area, v in g["itens"]:
            if not g.get("quadra") or v is None:
                p = {"pagina": g["page"] + 1, "quadra": g.get("quadra"), "lote": lote, "area": _n(area), "motivo": "sem quadra" if not g.get("quadra") else "sem valores"}
                if p not in pend:
                    pend.append(p)
                continue
            items.append(_item(g["quadra"], lote, _n(area), v, lay))
    return {"layout": lay, "items": items, "pendentes": pend}


def _item(q, lote, area, v, lay):
    pi = {"entrada": v[1], "coordenacao": v[2], "a_parcelar": v[3]}
    if lay["anual"]:
        for j, (anos, n) in enumerate(((15, 180), (20, 240), (25, 300))):
            tot, anual, mens = v[4 + 3 * j:7 + 3 * j]
            pi[f"anual_{n}"], pi[f"anual_{n}_b"], pi[f"anual_{n}_total"] = mens, anual, tot
    else:
        for n, x in zip(lay["prazos"], v[4:]):
            pi[str(n)] = x
    return {"quadra": q, "lote": lote.zfill(2), "area": area, "valor_tabela": v[0], "desconto_tabela": 0.0, "valor_final": v[0], "planos_impressos": pi}
