"""Ficha de AVALIAÇÃO do imóvel (Etapa 4): dados gerais, documentação, cômodos com fotos, endereço/mapa, preços, rascunho/concluir, envio sem duplicidade e PDF com o logo."""
import io
import re
from html import escape
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, store_file, read_file
from avaliacoes import _get, _pode_alterar, _fmt
from calc import brl

from aval_opcoes import resumo, GERAIS, PROBLEMAS  # noqa: E402
router = APIRouter()
TIPOS = ["Casa", "Apartamento", "Sobrado", "Lote/Terreno", "Chácara", "Comercial", "Outro"]
CONSERV = ["Novo", "Bom", "Regular", "Precisa de reforma"]
DOCS = [("quitado", "Quitado"), ("financiado", "Financiado"), ("escriturado", "Escriturado"), ("registrado", "Registrado em matrícula"), ("averbada", "Construção averbada"), ("pendencias", "Com pendências")]
COMODOS = [("sala_tv", "Sala de TV"), ("sala_estar", "Sala de estar"), ("sala_jantar", "Sala de jantar"), ("hall", "Hall"), ("cozinha", "Cozinha"), ("quartos", "Quartos"), ("suite", "Suíte"),
           ("banheiro", "Banheiro social"), ("lavabo", "Lavabo"), ("lavanderia", "Lavanderia"), ("varanda", "Varanda/Área gourmet"), ("escritorio", "Escritório"), ("quintal", "Quintal"),
           ("lazer", "Área de lazer"), ("garagem", "Garagem"), ("segunda_casa", "Segunda casa")]


def num(v):
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.-]", "", str(v))
    s = s.replace(".", "").replace(",", ".") if "," in s or re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s) else s
    try:
        return float(s)
    except ValueError:
        return None


def diferenca(pret, aval):
    """Pretendido × avaliação: R$, % e cor (verde até 10%, amarelo 10–20%, vermelho acima de 20%)."""
    p, a = num(pret), num(aval)
    if not p or not a:
        return None
    d = p - a
    pct = d / a * 100
    cor = "verde" if abs(pct) <= 10 else "amarelo" if abs(pct) <= 20 else "vermelho"
    txt = f"Pretendido {abs(pct):.0f}% {'acima' if d > 0 else 'abaixo'} da avaliação" if d else "Pretendido igual à avaliação"
    return {"valor": round(d, 2), "pct": round(pct, 1), "cor": cor, "texto": txt}


class FichaIn(BaseModel):
    dados: dict
    rev: int = 0  # carimbo do aparelho: envio repetido/antigo não sobrescreve o mais novo


async def _ficha(aid):
    return await db.aval_fichas.find_one({"avaliacao_id": aid}, {"_id": 0})


@router.get("/avaliacoes/{aid}/ficha")
async def ver(aid: str, user=Depends(require("avaliacoes.ver"))):
    await _get(aid, user)
    f = await _ficha(aid)
    if f:
        f["diferenca"] = diferenca(f["dados"].get("preco_pretendido"), f["dados"].get("preco_avaliacao"))
    return f or {"avaliacao_id": aid, "status": "nova", "dados": {}, "rev": 0}


@router.put("/avaliacoes/{aid}/ficha")
async def salvar(aid: str, body: FichaIn, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    _pode_alterar(a, user)
    f = await _ficha(aid)
    if f and body.rev and body.rev < int(f.get("rev") or 0):
        return {**f, "ignorado": True}  # versão antiga chegando depois (sincronização): mantém a mais nova
    if f and f["status"] == "concluida" and not body.dados.get("_reabrir"):
        raise HTTPException(400, "Avaliação já concluída")
    dados = {k: v for k, v in body.dados.items() if not k.startswith("_")}
    if f:
        reab = {"status": "rascunho"} if f["status"] == "concluida" else {}  # reaberta: precisa concluir de novo
        await db.aval_fichas.update_one({"avaliacao_id": aid}, {"$set": {"dados": dados, "rev": body.rev, "atualizado_em": iso(), "atualizado_por": user["name"], **reab}})
        if reab:
            await db.avaliacoes.update_one({"id": aid}, {"$set": {"ficha_status": "rascunho"}})
    else:
        await db.aval_fichas.insert_one({"id": new_id(), "avaliacao_id": aid, "status": "rascunho", "dados": dados, "rev": body.rev, "created_at": iso(), "criado_por": user["name"],
                                         "atualizado_em": iso(), "atualizado_por": user["name"]})
    return await ver(aid, user)


@router.post("/avaliacoes/{aid}/ficha/fotos")
async def foto(aid: str, uid: str = Form(...), file: UploadFile = File(...), user=Depends(require("avaliacoes.ver"))):
    """Foto da ficha. uid gerado no aparelho: reenvio (sem internet → voltou) devolve a MESMA foto, sem duplicar."""
    a = await _get(aid, user)
    _pode_alterar(a, user)
    ja = await db.files.find_one({"folder": "avaliacoes", "meta.foto_uid": uid, "meta.avaliacao_id": aid, "is_deleted": False}, {"_id": 0, "id": 1})
    if ja:
        return {"id": ja["id"], "uid": uid, "repetida": True}
    data = await file.read()
    if len(data) > 10 * 1024 * 1024 or not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Envie uma imagem de até 10MB")
    rec = await store_file(data, file.filename or f"{uid}.jpg", file.content_type, "avaliacoes", user["id"], {"foto_uid": uid, "avaliacao_id": aid})
    return {"id": rec["id"], "uid": uid}


def _faltas(d):
    f = []
    if not d.get("tipo"):
        f.append("tipo do imóvel")
    if not d.get("fachada"):
        f.append("foto da fachada")
    if not d.get("preco_estudar") and not num(d.get("preco_avaliacao")):
        f.append("preço de avaliação (ou marque Preço a estudar)")
    return f


@router.post("/avaliacoes/{aid}/ficha/concluir")
async def concluir(aid: str, body: FichaIn, user=Depends(require("avaliacoes.ver"))):
    await salvar(aid, body, user)
    f = await _ficha(aid)
    falt = _faltas(f["dados"])
    if falt:
        raise HTTPException(400, "Para concluir, falta: " + ", ".join(falt))
    a = await _get(aid, user)
    tel = re.sub(r"\D", "", a["proprietario"].get("telefone") or "")[-9:]
    import tenant
    so_teste = {"teste": True} if tenant.modo_teste.get() or (await db.avaliacoes.find_one({"id": aid}, {"_id": 0, "teste": 1}) or {}).get("teste") else {}
    lead = await db.leads.find_one({"telefone": {"$regex": tel + "$"}, **so_teste}, {"_id": 0, "id": 1}) if len(tel) == 9 else None
    await db.aval_fichas.update_one({"avaliacao_id": aid}, {"$set": {"status": "concluida", "avaliado_por": user["name"], "avaliado_por_id": user["id"], "avaliado_em": iso(),
                                                                     "lead_id": (lead or {}).get("id")}})
    from routes_leads import hist
    await db.avaliacoes.update_one({"id": aid}, {"$set": {"ficha_status": "concluida"}, "$push": {"historico": hist(user, "Ficha de avaliação concluída")}})
    if lead:
        await db.leads.update_one({"id": lead["id"]}, {"$push": {"historico": hist(user, f"Ficha de avaliação do imóvel concluída (avaliação {aid[:8]})")}})
    await audit(user, "avaliacao.ficha_concluida", "avaliacao", aid, {})
    if f["dados"].get("preco_estudar") and not num(f["dados"].get("preco_avaliacao")):
        from aval_tickets import abrir_ticket
        await abrir_ticket(a, await _ficha(aid), user)
    return await ver(aid, user)


async def _empresa():
    return await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}


@router.post("/avaliacoes/{aid}/ficha/pdf-link")
async def pdf_link(aid: str, user=Depends(require("avaliacoes.ver"))):
    """Link público (7 dias) do PDF para enviar por WhatsApp, sem expor o login."""
    import secrets
    from datetime import timedelta
    from core import now
    from routes_rodada2 import BASE
    await _get(aid, user)
    tok = secrets.token_urlsafe(20)
    await db.aval_fichas.update_one({"avaliacao_id": aid}, {"$set": {"pdf_token": tok, "pdf_expira": iso(now() + timedelta(days=7))}})
    return {"url": f"{BASE()}/api/public/avaliacao-pdf/{tok}"}


@router.get("/public/avaliacao-pdf/{tok}")
async def pdf_publico(tok: str):
    f = await db.aval_fichas.find_one({"pdf_token": tok}, {"_id": 0})
    if not f or f.get("pdf_expira", "") < iso():
        raise HTTPException(410, "Link expirado")
    a = await db.avaliacoes.find_one({"id": f["avaliacao_id"]}, {"_id": 0})
    if not a:
        raise HTTPException(410, "Link expirado")
    return await _gerar_pdf(a, f)


@router.get("/avaliacoes/{aid}/ficha/pdf")
async def pdf(aid: str, user=Depends(require("avaliacoes.ver"))):
    a = await _get(aid, user)
    f = await _ficha(aid)
    if not f:
        raise HTTPException(404, "Ficha ainda não preenchida")
    return await _gerar_pdf(a, f)


async def _gerar_pdf(a, f):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    aid = a["id"]
    d = f["dados"]
    st = getSampleStyleSheet()
    P = lambda t, s="Normal": Paragraph(t, st[s])  # noqa: E731
    el = []
    c = await _empresa()
    nome = c.get("nome_fantasia") or c.get("razao_social") or c.get("nome") or "Imobiliária"
    logo = None
    if c.get("logo_id"):  # logo SÓ neste PDF (pré-contrato e contrato de intermediação seguem sem logo)
        try:
            _, data, ct = await read_file(c["logo_id"])
            if "svg" not in (ct or ""):
                logo = Image(io.BytesIO(data)); logo._restrictSize(150, 55)
        except Exception:  # noqa: BLE001
            logo = None
    cab = Table([[logo or P(f"<b>{escape(nome)}</b>", "Heading2"), P(f"<b>FICHA DE AVALIAÇÃO DO IMÓVEL</b><br/>{escape(nome)}", "Normal")]], colWidths=[200, 300])
    el += [cab, Spacer(1, 8)]
    pr = a["proprietario"]
    el.append(P(f"<b>Cliente/proprietário:</b> {escape(pr.get('nome') or '')} · {escape(pr.get('telefone') or '')}"))
    el.append(P(f"<b>Tipo:</b> {escape(d.get('tipo') or '-')} · <b>Conservação:</b> {escape(d.get('conservacao') or '-')} · <b>Idade aprox.:</b> {escape(str(d.get('idade') or '-'))} anos"))
    doc = d.get("doc") or {}
    dl = [l + (f" (saldo devedor aprox. {brl(num(doc.get('saldo')) or 0)})" if k == "financiado" and doc.get("saldo") else "") + (f": {doc.get('pendencias_txt')}" if k == "pendencias" and doc.get("pendencias_txt") else "")
          for k, l in DOCS if doc.get(k)]
    el.append(P(f"<b>Documentação:</b> {escape(', '.join(dl) or '-')}"))
    el.append(P(f"<b>Área construída:</b> {escape(str(d.get('area_construida') or '-'))} m² · <b>Área total:</b> {escape(str(d.get('area_total') or '-'))} m²"))
    e = d.get("endereco") or {}
    end = ", ".join(x for x in [e.get("rua"), e.get("numero"), e.get("complemento"), e.get("bairro"), e.get("cidade"), e.get("uf"), e.get("cep")] if x)
    geo = d.get("geo") or {}
    el.append(P(f"<b>Endereço:</b> {escape(end or '-')}" + (f' · <link href="{escape(geo["maps"])}" color="blue">Ver no Google Maps</link>' if geo.get("maps") else "")))
    dif = diferenca(d.get("preco_pretendido"), d.get("preco_avaliacao"))
    cor = {"verde": colors.HexColor("#15803d"), "amarelo": colors.HexColor("#b45309"), "vermelho": colors.HexColor("#b91c1c")}
    pa = "PREÇO A ESTUDAR" if d.get("preco_estudar") and not num(d.get("preco_avaliacao")) else brl(num(d.get("preco_avaliacao")) or 0)
    el.append(P(f"<b>Preço pretendido:</b> {brl(num(d.get('preco_pretendido')) or 0)} · <b>Preço de avaliação:</b> {pa}"))
    if dif:
        pct_txt = f"{dif['pct']:+.1f}".replace(".", ",")
        el.append(Paragraph(f'<font color="{cor[dif["cor"]].hexval().replace("0x", "#")}"><b>Diferença: {brl(dif["valor"])} ({pct_txt}%) – {escape(dif["texto"])}</b></font>', st["Normal"]))
    el.append(Spacer(1, 6))

    async def fotos(ids, larg=120):
        out = []
        for fid in [x.get("fid") if isinstance(x, dict) else x for x in (ids or [])][:12]:
            if not fid:
                continue
            try:
                try:
                    _, data, ct = await read_file(fid)
                except Exception:  # noqa: BLE001 – armazenamento instável: tenta de novo uma vez
                    _, data, ct = await read_file(fid)
                im = Image(io.BytesIO(data)); im._restrictSize(larg, larg); out.append(im)
            except Exception as e:  # noqa: BLE001
                from core import logger
                logger.warning("PDF avaliação: foto %s não carregou: %s", fid, e)
        return Table([out[i:i + 4] for i in range(0, len(out), 4)]) if out else None

    fa = await fotos(d.get("fachada"), 160)
    if fa:
        el += [P("<b>Fachada</b>", "Heading4"), fa]
    el.append(P("<b>Cômodos e itens</b>", "Heading3"))
    for k, l in COMODOS:
        it = (d.get("comodos") or {}).get(k) or {}
        if not it.get("on"):
            continue
        linhas = it.get("linhas") or []
        el.append(P(f"<b>{l}</b>: {len(linhas)}" + (" vaga(s)" if k == "garagem" else "")))
        for i, ln in enumerate(linhas, 1):
            if ln.get("desc"):
                el.append(P(f"&nbsp;&nbsp;{i}. {escape(ln['desc'])}"))
            rs = resumo(k, ln.get("det"))
            if rs:
                el.append(P(f"&nbsp;&nbsp;&nbsp;&nbsp;<font size=8>{escape(rs)}</font>"))
            t = await fotos(ln.get("fotos"))
            if t:
                el.append(t)
    g = d.get("gerais") or {}
    gl = [f"{l}: {g[c]}" if t != "c" else l for c, l, t, _ in GERAIS if g.get(c) not in (None, "", False)]
    if gl:
        el += [P("<b>Itens gerais do imóvel</b>", "Heading4"), P(escape(" · ".join(gl)))]
    pr = d.get("problemas") or {}
    pl = [l for c, l in PROBLEMAS if pr.get(c)]
    if pl:
        el += [P("<font color='#B91C1C'><b>PROBLEMAS ENCONTRADOS</b></font>", "Heading4"), P(f"<font color='#B91C1C'><b>{escape(', '.join(pl))}</b></font>" + (f" – {escape(pr.get('obs') or '')}" if pr.get("obs") else ""))]
        t = await fotos(pr.get("fotos"))
        if t:
            el.append(t)
    if d.get("obs"):
        el += [P("<b>Observações</b>", "Heading4"), P(escape(d["obs"]).replace("\n", "<br/>"))]
    el += [Spacer(1, 10), P(f"Corretor: {escape(a['corretor_nome'])} · " + (f"Avaliado por: {escape(f.get('avaliado_por') or '-')} em {_fmt(f.get('avaliado_em')) or '-'} · Status: Concluída" if f["status"] == "concluida" else "Status: Rascunho"))]
    for t in el:
        if isinstance(t, Table) and t is not cab:
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title="Ficha de avaliação", leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=30).build(el)
    return Response(content=buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="avaliacao-{aid[:8]}.pdf"'})
