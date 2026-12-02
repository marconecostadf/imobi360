"""Impressão direta: PDFs A4 prontos para a impressão nativa (Android/Mopria, AirPrint, navegador) com rodapé "Impresso em … por … · Página X de Y"."""
import asyncio
import io
from datetime import datetime
from typing import Optional
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response
from core import db, iso, new_id, require
from calc import brl, composicao, fmt_d, parse_date
from texto_cliente import sem_correcao

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}
STATUS = {"disponivel": "Disponível", "reservado": "Reservado", "vendido": "Vendido", "indisponivel": "Indisponível", "bloqueado": "Bloqueado"}
COR = {"disponivel": "#D1FAE5", "reservado": "#FEF3C7", "vendido": "#FEE2E2", "indisponivel": "#E2E8F0", "bloqueado": "#E2E8F0"}


def _agora():
    return datetime.now(TZ).strftime("%d/%m/%Y %H:%M")


def carimbar(pdf, user):
    """Rodapé em todas as páginas: data/hora, usuário e "Página X de Y"."""
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    w = PdfWriter(clone_from=io.BytesIO(pdf))
    n, ag = len(w.pages), _agora()
    for i, pg in enumerate(w.pages):
        W, H = float(pg.mediabox.width), float(pg.mediabox.height)
        b = io.BytesIO()
        c = canvas.Canvas(b, pagesize=(W, H))
        c.setFont("Helvetica", 7)
        c.setFillGray(0.35)
        c.drawString(28, 12, f"Impresso em {ag} por {user['name']}")
        c.drawRightString(W - 28, 12, f"Página {i + 1} de {n}")
        c.save()
        pg.merge_page(PdfReader(b).pages[0])
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


async def registrar(tipo, ref_id, user, desc, colecao=None):
    await db.impressoes.insert_one({"id": new_id(), "tipo": tipo, "ref_id": ref_id, "usuario_id": user["id"], "usuario": user["name"], "data": iso(), "descricao": desc})
    if colecao and ref_id:
        await db[colecao].update_one({"id": ref_id}, {"$push": {"historico": {"data": iso(), "acao": "impresso", "descricao": f"Impresso por {user['name']}", "usuario": user["name"]}}})


def _resp(pdf, nome):
    from urllib.parse import quote
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename=\"impressao.pdf\"; filename*=UTF-8''{quote(nome)}",
                                                                "Access-Control-Expose-Headers": "Content-Disposition"})


def _doc(buf, paisagem, titulo):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate
    return SimpleDocTemplate(buf, pagesize=landscape(A4) if paisagem else A4, leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=30, title=titulo, author="LUH Imóveis")


def _cab(company, titulo, sub, user):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import Image, Paragraph, Spacer
    ss = getSampleStyleSheet()
    el = []
    if company.get("_logo"):
        try:
            el.append(Image(io.BytesIO(company["_logo"]), width=110, height=40, kind="proportional"))
        except Exception:
            pass
    h = ParagraphStyle("h", parent=ss["Title"], textColor=colors.HexColor("#0D5C3A"), fontSize=15, alignment=0)
    el += [Paragraph(escape(f"{company.get('nome_fantasia') or 'LUH IMÓVEIS'} — {titulo}"), h)]
    if sub:
        el.append(Paragraph(sub, ss["Normal"]))
    el += [Paragraph(f"Impresso em {_agora()} por {escape(user['name'])}", ParagraphStyle("s", parent=ss["Normal"], fontSize=8, textColor=colors.HexColor("#475569"))), Spacer(1, 8)]
    return el


def _tstyle(extra=None):
    from reportlab.lib import colors
    from reportlab.platypus import TableStyle
    return TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0D5C3A")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 8),
                       ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "TOP")] + (extra or []))


# ---------- simulação ----------
@router.get("/imprimir/orcamento/{oid}")
async def imp_orc(oid: str, cenarios: Optional[str] = None, user=Depends(require("orcamento.criar"))):
    from routes_comercial import orc_pdf
    r = await orc_pdf(oid, cenarios, user)
    pdf = await asyncio.to_thread(carimbar, r.body, user)
    await registrar("orcamento", oid, user, "Simulação impressa", "orcamentos")
    return Response(pdf, media_type="application/pdf", headers={k: v for k, v in r.headers.items() if k.lower() in ("content-disposition", "access-control-expose-headers")})


@router.post("/imprimir/orcamento")
async def imp_orc_previa(body: dict, user=Depends(require("orcamento.criar"))):
    from routes_comercial import orc_preview_pdf, OrcIn
    r = await orc_preview_pdf(OrcIn(**body), user)
    pdf = await asyncio.to_thread(carimbar, r.body, user)
    await registrar("orcamento_previa", None, user, "Simulação (prévia) impresso")
    return Response(pdf, media_type="application/pdf", headers={k: v for k, v in r.headers.items() if k.lower() in ("content-disposition", "access-control-expose-headers")})


# ---------- proposta ----------
def _proposta_pdf(p, company, user, interno):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, Spacer, Table
    ss = getSampleStyleSheet()
    n = ss["Normal"]
    buf = io.BytesIO()
    doc = _doc(buf, False, f"Proposta {p.get('numero')}")
    lt, lo, cli = p.get("loteamento") or {}, p.get("lote") or {}, p.get("cliente") or {}
    el = _cab(company, f"Proposta nº {p.get('numero')}" + ("" if interno else " · Via do cliente"), f"Emitida em {fmt_d(parse_date(p['created_at']))} · Corretor: {escape((p.get('corretor') or {}).get('name') or '')}", user)
    cj = cli.get("conjuge") or {}
    rows = [["Proponente(s)", ""], ["Nome", cli.get("nome") or "—"], ["CPF", cli.get("doc_numero") or "—"]]
    if cli.get("rg"):
        rows.append([cli.get("doc_tipo") or "RG", f"{cli['rg']} {cli.get('orgao_expedidor') or ''}".strip()])
    if cj.get("nome"):
        rows += [["Cônjuge / 2º proponente", cj["nome"]], ["CPF do cônjuge", cj.get("cpf") or "—"]]
    t = Table(rows, colWidths=[160, 380]); t.setStyle(_tstyle()); el += [t, Spacer(1, 8)]
    rows = [["Produto e lote", ""], ["Produto", lt.get("nome") or "—"], [f"{lt.get('organizacao') or 'Quadra'} / Lote", f"{lo.get('quadra')} / {lo.get('lote')}"],
            ["Área", f"{str(lo.get('area') or '—').replace('.', ',')} m²"], ["Valor de tabela", brl(lo.get("valor_tabela"))],
            ["Desconto", brl(lo.get("desconto_tabela")) if lo.get("desconto_tabela") else "—"], ["Valor final", brl((p.get("resultado") or {}).get("valor_final") or lo.get("valor_final"))]]
    t = Table(rows, colWidths=[160, 380]); t.setStyle(_tstyle([("FONTNAME", (0, 1), (-1, 2), "Helvetica-Bold"), ("FONTSIZE", (0, 1), (-1, 2), 10)])); el += [t, Spacer(1, 8)]
    r = p.get("resultado") or {}
    pl = next((x for x in r.get("planos") or [] if x["id"] == p.get("plano_id")), (r.get("planos") or [None])[0])
    if pl:
        rows = [["Plano escolhido", "Parcelas"], [sem_correcao(pl["nome"]), Paragraph(" + ".join(f"{s['qtd']} × {brl(s['valor'])} ({escape(sem_correcao(s['descricao']))})" for s in pl.get("series") or []), n)]]
        t = Table(rows, colWidths=[160, 380]); t.setStyle(_tstyle()); el += [t, Spacer(1, 8)]
    try:
        comp = (r.get("composicoes") or {}).get(p.get("plano_id")) or composicao(r, {}, p.get("plano_id"))
    except Exception:
        comp = None
    if comp:
        rows = [["Composição dos pagamentos", "Parcelas", "1º vencimento"]]
        for lado in ("loteadora", "imobiliaria"):
            b = comp.get(lado) or {}
            rows.append([(b.get("nome") or lado).upper(), "", ""])
            for x in b.get("itens") or []:
                linha = f"{x['qtd']} × {brl(x['valor'])}" + (f" (última {brl(x['ultima'])})" if x.get("ultima") is not None else "")
                if interno and x.get("divisao"):
                    linha += " · divisão: " + ", ".join(f"{k} {v}" for k, v in x["divisao"].items())
                rows.append([Paragraph(f"&nbsp;&nbsp;{escape(sem_correcao(x.get('descricao') or ''))}", n), Paragraph(linha, n), x.get("vencimento") or ""])
        t = Table(rows, colWidths=[200, 240, 100], repeatRows=1); t.setStyle(_tstyle()); el += [t, Spacer(1, 18)]
    sig = [("Adquirente", cli.get("nome"))] + ([("Cônjuge / 2º proponente", cj["nome"])] if cj.get("nome") else []) + [("Corretor", (p.get("corretor") or {}).get("name")), ("Imobiliária", company.get("nome_fantasia") or "LUH Imóveis")]
    rows = [[f"______________________________\n{a}: {b or ''}"] for a, b in sig]
    t = Table(rows, colWidths=[540], rowHeights=[46] * len(rows)); el.append(t)
    doc.build(el)
    return buf.getvalue()


@router.get("/imprimir/proposta/{pid}")
async def imp_prop(pid: str, via_cliente: bool = True, user=Depends(require("propostas.emitir"))):
    from routes_propostas import _get
    from routes_comercial import _company
    p = await _get(pid, user)
    interno = "comissao.ver" in user["permissions"] and not via_cliente
    pdf = await asyncio.to_thread(_proposta_pdf, p, await _company(), user, interno)
    pdf = await asyncio.to_thread(carimbar, pdf, user)
    await registrar("proposta", pid, user, "Proposta impressa" + (" (via interna)" if interno else " (via do cliente)"), "propostas")
    return _resp(pdf, f"Proposta {p.get('numero')}.pdf")


# ---------- espelho e tabela ----------
async def _lotes(loteamento_id, status, quadra, faixa=None):
    l = await db.loteamentos.find_one({"id": loteamento_id}, P)
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    from routes_loteamentos import natkey, arquivar_saidos, VISIVEL
    await arquivar_saidos(loteamento_id)
    todos = await db.lots.find({"loteamento_id": loteamento_id, **VISIVEL}, P).to_list(20000)
    todos.sort(key=lambda x: (natkey(x["quadra"]), natkey(x["lote"])))
    mn, mx, amn, amx = faixa or (None, None, None, None)
    sel = [x for x in todos if (not status or x["status"] == status) and (not quadra or x["quadra"] == quadra)
           and (mn is None or (x.get("valor_final") or 0) >= mn) and (mx is None or (x.get("valor_final") or 0) <= mx)
           and (amn is None or (x.get("area") or 0) >= amn) and (amx is None or (x.get("area") or 0) <= amx)]
    return l, todos, sel


def _espelho_pdf(l, todos, sel, company, user, status, quadra, formato):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, Spacer, Table
    ss = getSampleStyleSheet()
    org = l.get("organizacao") or "Quadra"
    buf = io.BytesIO()
    doc = _doc(buf, True, f"Espelho {l['nome']}")
    filtro = f"Situação: {STATUS.get(status, 'Todos')}" + (f" · {org} {quadra}" if quadra else "")
    el = _cab(company, f"Espelho — {l['nome']}", f"Disponibilidade em {_agora()} – sujeita a alteração · {escape(filtro)}", user)
    cont = {k: sum(1 for x in todos if x["status"] == k) for k in STATUS}
    leg = Table([[f"{STATUS[k]}: {v}" for k, v in cont.items()]], colWidths=[150] * 5)
    leg.setStyle(_tstyle([("BACKGROUND", (i, 0), (i, 0), colors.HexColor(COR[k])) for i, k in enumerate(STATUS)] + [("TEXTCOLOR", (0, 0), (-1, 0), colors.black)]))
    el += [leg, Spacer(1, 8)]
    if not sel:
        el.append(Paragraph("Nenhum lote para os filtros.", ss["Normal"]))
    elif formato == "lista":
        rows = [[org, "Lote", "Área (m²)", "Valor", "Situação"]] + [[x["quadra"], x["lote"], str(x.get("area") or "—").replace(".", ","), brl(x.get("valor_final")), STATUS.get(x["status"], x["status"])] for x in sel]
        t = Table(rows, colWidths=[110, 90, 110, 150, 140], repeatRows=1)
        t.setStyle(_tstyle([("BACKGROUND", (0, i), (-1, i), colors.HexColor(COR.get(x["status"], "#FFFFFF"))) for i, x in enumerate(sel, 1)]))
        el.append(t)
    else:
        grupos = {}
        for x in sel:
            grupos.setdefault(x["quadra"], []).append(x)
        por_linha = 12
        for q, ls in grupos.items():
            cel = [f"{x['lote']}\n{brl(x.get('valor_final'))}" if x["status"] == "disponivel" else x["lote"] for x in ls]
            rows = [cel[i:i + por_linha] + [""] * (por_linha - len(cel[i:i + por_linha])) for i in range(0, len(cel), por_linha)]
            sty = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("FONTSIZE", (0, 0), (-1, -1), 7), ("ALIGN", (0, 0), (-1, -1), "CENTER")]
            for k, x in enumerate(ls):
                sty.append(("BACKGROUND", (k % por_linha, k // por_linha), (k % por_linha, k // por_linha), colors.HexColor(COR.get(x["status"], "#FFFFFF"))))
            from reportlab.platypus import KeepTogether, TableStyle
            t = Table(rows, colWidths=[64] * por_linha)
            t.setStyle(TableStyle(sty))
            el.append(KeepTogether([Paragraph(f"<b>{escape(org)} {escape(q)}</b> · {len(ls)} lote(s)", ss["Normal"]), Spacer(1, 2), t, Spacer(1, 8)]))
    doc.build(el)
    return buf.getvalue()


@router.get("/imprimir/espelho")
async def imp_espelho(loteamento_id: str, status: Optional[str] = "disponivel", quadra: Optional[str] = None, formato: str = "grade", min: Optional[float] = None, max: Optional[float] = None,
                      amin: Optional[float] = None, amax: Optional[float] = None, user=Depends(require("espelho.ver"))):
    from routes_comercial import _company
    l, todos, sel = await _lotes(loteamento_id, status or None, quadra or None, (min, max, amin, amax))
    pdf = await asyncio.to_thread(_espelho_pdf, l, todos, sel, await _company(), user, status or None, quadra or None, formato)
    pdf = await asyncio.to_thread(carimbar, pdf, user)
    await registrar("espelho", loteamento_id, user, f"Espelho impresso ({formato})")
    return _resp(pdf, f"Espelho - {l['nome']}.pdf")


def _tabela_pdf(l, t, sel, company, user, status, quadra):
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, Table
    ss = getSampleStyleSheet()
    org = l.get("organizacao") or "Quadra"
    planos = list(dict.fromkeys(k for x in sel for k in (x.get("planos_impressos") or {})))
    nome_p = lambda k: k.replace("_", " ").replace("pf", "PF").replace("ato", "Ato").replace("plano facil", "Plano Fácil").title()
    cols = [org, "Lote", "Área (m²)", "Valor tabela", "Desconto", "Valor final", "Situação"] + [nome_p(k) for k in planos]
    buf = io.BytesIO()
    doc = _doc(buf, len(cols) > 7, f"Tabela {l['nome']}")
    vig = f"Versão {t.get('versao')} · vigência desde {fmt_d(parse_date(t['vigencia_inicio']))}" if t and t.get("vigencia_inicio") else "Tabela vigente"
    filtro = f"Situação: {STATUS.get(status, 'Todas')}" + (f" · {org} {quadra}" if quadra else "")
    el = _cab(company, f"Tabela de preços — {l['nome']}", f"{escape(vig)} · {escape(filtro)}", user)
    if not sel:
        el.append(Paragraph("Nenhum lote para os filtros.", ss["Normal"]))
    else:
        rows = [cols] + [[x["quadra"], x["lote"], str(x.get("area") or "—").replace(".", ","), brl(x.get("valor_tabela")), brl(x.get("desconto_tabela")) if x.get("desconto_tabela") else "—",
                          brl(x.get("valor_final")), STATUS.get(x["status"], x["status"])] + [brl((x.get("planos_impressos") or {}).get(k)) if (x.get("planos_impressos") or {}).get(k) else "—" for k in planos] for x in sel]
        tb = Table(rows, repeatRows=1)
        tb.setStyle(_tstyle())
        el.append(tb)
    doc.build(el)
    return buf.getvalue()


@router.get("/imprimir/tabela")
async def imp_tabela(loteamento_id: str, status: Optional[str] = "disponivel", quadra: Optional[str] = None, min: Optional[float] = None, max: Optional[float] = None,
                     amin: Optional[float] = None, amax: Optional[float] = None, user=Depends(require("espelho.ver"))):
    from routes_comercial import _company
    l, _, sel = await _lotes(loteamento_id, status or None, quadra or None, (min, max, amin, amax))
    t = await db.price_tables.find_one({"loteamento_id": loteamento_id, "status": "publicada"}, {"_id": 0, "items": 0, "diff": 0}, sort=[("created_at", -1)])
    pdf = await asyncio.to_thread(_tabela_pdf, l, t, sel, await _company(), user, status or None, quadra or None)
    pdf = await asyncio.to_thread(carimbar, pdf, user)
    await registrar("tabela", loteamento_id, user, "Tabela de preços impressa")
    return _resp(pdf, f"Tabela - {l['nome']}.pdf")
