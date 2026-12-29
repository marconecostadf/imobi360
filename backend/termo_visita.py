"""Termo de visita: o corretor abre o termo já preenchido (cliente, corretor, imobiliária, imóvel, data e hora)
e o cliente assina com o dedo na tela do celular. Gera o PDF com a assinatura, data/hora, IP e a localização do
aparelho (quando liberada), guarda no lead e marca a visita da agenda como realizada.

A assinatura é feita por link com token (/visita/<token>), como na assinatura de propostas: funciona no navegador
do celular do corretor e também no app (que abre o link)."""
import asyncio
import base64
import io
import secrets
from datetime import datetime
from typing import Optional
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from core import db, iso, new_id, store_file, read_file, audit, notify, only_digits, valid_cpf, manager_of
from routes_leads import require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}


def _br(s):
    return datetime.fromisoformat(s).astimezone(TZ).strftime("%d/%m/%Y às %H:%M")


def _cpf_fmt(c):
    c = only_digits(c)
    return f"{c[:3]}.{c[3:6]}.{c[6:9]}-{c[9:]}" if len(c) == 11 else c


def _tel_fmt(t):
    t = only_digits(t)
    if t.startswith("55") and len(t) in (12, 13):
        t = t[2:]
    if len(t) == 11:
        return f"({t[:2]}) {t[2:7]}-{t[7:]}"
    if len(t) == 10:
        return f"({t[:2]}) {t[2:6]}-{t[6:]}"
    return t


def _end_txt(e, cidade="", uf=""):
    if isinstance(e, dict):
        rua = ", ".join(x for x in (e.get("logradouro"), e.get("numero")) if x)
        partes = [rua, e.get("complemento"), e.get("condominio"), e.get("bairro")]
        cid = " / ".join(x for x in (e.get("cidade") or cidade, e.get("uf") or uf) if x)
        return " – ".join(x for x in partes + [cid] if x)
    cid = " / ".join(x for x in (cidade, uf) if x)
    return " – ".join(x for x in ((e or "").strip(), cid) if x)


async def _imovel_do_lead(ld):
    """Nome, unidade e endereço do imóvel de interesse do lead (loteamento ou imóvel de terceiros)."""
    pr = ld.get("produto") or {}
    if pr.get("imovel_id"):
        im = await db.imoveis.find_one({"id": pr["imovel_id"]}, {"_id": 0, "titulo": 1, "codigo": 1, "endereco": 1}) or {}
        nome = im.get("titulo") or pr.get("imovel_nome") or "Imóvel"
        return {"nome": nome + (f" (cód. {im['codigo']})" if im.get("codigo") and im.get("titulo") else ""), "unidade": "", "endereco": _end_txt(im.get("endereco") or {})}
    lo = await db.loteamentos.find_one({"id": pr.get("id")}, {"_id": 0, "nome": 1, "endereco": 1, "cidade": 1, "uf": 1}) if pr.get("id") else None
    if lo:
        return {"nome": lo.get("nome") or pr.get("nome"), "unidade": ld.get("interesse_detalhe") or "", "endereco": _end_txt(lo.get("endereco"), lo.get("cidade") or "", lo.get("uf") or "")}
    return {"nome": pr.get("nome") or "", "unidade": ld.get("interesse_detalhe") or "", "endereco": ""}


async def _empresa():
    from core import nome_marca
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    return {"nome": await nome_marca(), "razao_social": c.get("razao_social") or "", "cnpj": c.get("cnpj") or "", "creci": c.get("creci") or ""}


def _texto(t):
    """Declaração que o cliente assina (fica gravada no termo)."""
    e, c, i = t["empresa"], t["corretor"], t["imovel"]
    imovel = i["nome"] + (f", {i['unidade']}" if i.get("unidade") else "")
    return (f"Declaro, para os devidos fins, que nesta data visitei o imóvel {imovel}"
            + (f", localizado em {i['endereco']}," if i.get("endereco") else ",")
            + f" que me foi apresentado pela {e['nome']}" + (f" (CRECI {e['creci']})" if e.get("creci") else "")
            + f", por intermédio do(a) corretor(a) {c['nome']}" + (f", CRECI {c['creci']}" if c.get("creci") else "") + ". "
            "Declaro também que tomei conhecimento deste imóvel e das suas condições por meio desta imobiliária e que, "
            "caso venha a negociá-lo, direta ou indiretamente, inclusive por meio de terceiros, a intermediação será "
            "reconhecida como realizada por ela, nos termos dos artigos 722 a 729 do Código Civil. "
            "Autorizo o registro dos meus dados, desta assinatura, da data, da hora e da localização do aparelho para comprovar a visita (LGPD).")


def _publico(t):
    return {k: t.get(k) for k in ("status", "cliente", "corretor", "empresa", "imovel", "acompanhantes", "criado_em", "assinado_em")} | {"texto": _texto(t), "pdf": bool(t.get("pdf_id"))}


# ---------- corretor ----------
def _resp(t):
    import tenant
    from routes_rodada2 import BASE
    tid = tenant.atual()
    url = f"/visita/{t['token']}"
    return {"id": t["id"], "token": t["token"], "url": url, "link": f"{BASE()}{url}" + (f"?imob={tid}" if tid and tid != tenant.LUH else "")}


class NovoTermoIn(BaseModel):
    lead_id: Optional[str] = None
    agenda_id: Optional[str] = None


@router.post("/termos-visita")
async def criar(body: NovoTermoIn, user=Depends(require_any("leads.ver", "leads.gerenciar", "agenda.ver"))):
    from routes_leads import get_lead, get_ag
    a = await get_ag(body.agenda_id, user) if body.agenda_id else None
    lid = (a or {}).get("lead_id") or body.lead_id
    if not lid:
        raise HTTPException(400, "Informe o lead ou a visita")
    ld = await get_lead(lid, user) if not a else (await db.leads.find_one({"id": lid}, P))
    if not ld:
        raise HTTPException(404, "Lead não encontrado")
    if a and a.get("tipo") != "visita":
        raise HTTPException(400, "O termo de visita só vale para agendamentos de visita")
    # reaproveita um termo ainda não assinado do mesmo lead/visita
    q = {"lead_id": lid, "status": "pendente", **({"agenda_id": a["id"]} if a else {})}
    ex = await db.termos_visita.find_one(q, P)
    if ex:
        return _resp(ex)
    cid = ld.get("corretor_id") or user["id"]
    cor = await db.users.find_one({"id": cid}, {"_id": 0, "id": 1, "name": 1, "creci": 1, "phone": 1}) or {"id": user["id"], "name": user["name"]}
    pessoa = await db.people.find_one({"id": ld["cliente_id"]}, {"_id": 0, "cpf": 1, "nome": 1}) if ld.get("cliente_id") else None
    t = {"id": new_id(), "token": secrets.token_urlsafe(24), "status": "pendente", "lead_id": lid, "agenda_id": (a or {}).get("id"),
         "cliente": {"nome": (pessoa or {}).get("nome") or ld["nome"], "cpf": only_digits((pessoa or {}).get("cpf") or ""), "telefone": ld.get("telefone") or "", "email": ld.get("email") or ""},
         "corretor": {"id": cor["id"], "nome": cor.get("name") or "", "creci": cor.get("creci") or "", "telefone": cor.get("phone") or ""},
         "empresa": await _empresa(), "imovel": await _imovel_do_lead(ld), "acompanhantes": "",
         "criado_por": user["id"], "criado_por_nome": user["name"], "criado_em": iso()}
    if a and a.get("descricao") and not t["imovel"]["unidade"] and a["descricao"].strip() != t["imovel"]["nome"]:
        t["imovel"]["unidade"] = a["descricao"].strip()[:120]
    await db.termos_visita.insert_one(dict(t))
    return _resp(t)


@router.get("/termos-visita")
async def listar(lead_id: str, user=Depends(require_any("leads.ver", "leads.gerenciar", "agenda.ver"))):
    from routes_leads import get_lead
    await get_lead(lead_id, user)
    rows = await db.termos_visita.find({"lead_id": lead_id}, {"_id": 0, "id": 1, "token": 1, "status": 1, "agenda_id": 1, "imovel": 1, "corretor.nome": 1,
                                                              "criado_em": 1, "assinado_em": 1, "pdf_id": 1}).sort("criado_em", -1).to_list(100)
    for r in rows:
        r["pdf"] = bool(r.pop("pdf_id", None))
        if user["role"] == "CORRETOR" and (r.get("corretor") or {}).get("nome") not in (None, user["name"]):
            r["corretor"] = {"nome": "Atendimento anterior"}
    return rows


@router.delete("/termos-visita/{tid}")
async def descartar(tid: str, user=Depends(require_any("leads.ver", "leads.gerenciar", "agenda.ver"))):
    from routes_leads import get_lead
    t = await db.termos_visita.find_one({"id": tid}, P)
    if not t:
        raise HTTPException(404, "Termo não encontrado")
    await get_lead(t["lead_id"], user)
    if t["status"] != "pendente":
        raise HTTPException(400, "Termo assinado não pode ser descartado")
    await db.termos_visita.delete_one({"id": tid})
    return {"ok": True}


# ---------- assinatura (link com token, no celular do corretor) ----------
async def _by_token(token):
    t = await db.termos_visita.find_one({"token": token}, P)
    if not t:
        raise HTTPException(404, "Link do termo inválido")
    return t


@router.get("/public/termo-visita/{token}")
async def ver(token: str):
    return _publico(await _by_token(token))


class AssinarIn(BaseModel):
    imagem: str
    aceite: bool
    cpf: str = ""
    imovel: str = ""
    unidade: str = ""
    endereco: str = ""
    acompanhantes: str = ""
    lat: Optional[float] = None
    lng: Optional[float] = None
    precisao: Optional[float] = None


@router.post("/public/termo-visita/{token}")
async def assinar(token: str, body: AssinarIn, request: Request):
    t = await _by_token(token)
    if t["status"] != "pendente":
        raise HTTPException(400, "Este termo já foi assinado")
    if not body.aceite or not body.imagem.startswith("data:image/png;base64,"):
        raise HTTPException(400, "Peça ao cliente para assinar na tela e marcar a confirmação")
    cpf = only_digits(body.cpf)
    if cpf and not valid_cpf(cpf):
        raise HTTPException(400, "CPF inválido")
    if not body.imovel.strip() and not t["imovel"]["nome"]:
        raise HTTPException(400, "Informe o imóvel visitado")
    data = base64.b64decode(body.imagem.split(",", 1)[1])
    if len(data) < 500 or len(data) > 2 * 1024 * 1024:
        raise HTTPException(400, "Assinatura inválida: peça ao cliente para assinar de novo")
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    ua = request.headers.get("user-agent", "")[:300]
    imovel = {"nome": body.imovel.strip()[:200] or t["imovel"]["nome"], "unidade": body.unidade.strip()[:200], "endereco": body.endereco.strip()[:300]}
    geo = {"lat": body.lat, "lng": body.lng, "precisao": body.precisao} if body.lat is not None and body.lng is not None else None
    agora = iso()
    t.update(cliente={**t["cliente"], "cpf": cpf}, imovel=imovel, acompanhantes=body.acompanhantes.strip()[:300], assinado_em=agora, ip=ip, user_agent=ua, geo=geo)
    # trava o termo antes de gerar o PDF (evita assinatura dupla com dois toques)
    r = await db.termos_visita.update_one({"id": t["id"], "status": "pendente"}, {"$set": {"status": "assinando"}})
    if not r.modified_count:
        raise HTTPException(400, "Este termo já foi assinado")
    try:
        sig = await store_file(data, "assinatura_cliente.png", "image/png", f"termos_visita/{t['id']}", None)
        pdf = await asyncio.to_thread(_pdf, t, data, await _logo())
        rec = await store_file(pdf, f"Termo de visita - {t['cliente']['nome']}.pdf", "application/pdf", f"termos_visita/{t['id']}", None)
    except Exception:
        await db.termos_visita.update_one({"id": t["id"]}, {"$set": {"status": "pendente"}})
        raise
    await db.termos_visita.update_one({"id": t["id"]}, {"$set": {"status": "assinado", "cliente": t["cliente"], "imovel": imovel, "acompanhantes": t["acompanhantes"], "assinado_em": agora,
                                                                 "ip": ip, "user_agent": ua, "geo": geo, "assinatura_id": sig["id"], "pdf_id": rec["id"], "texto": _texto(t)}})
    cor = {"id": t["corretor"]["id"], "name": t["corretor"]["nome"], "role": "CORRETOR", "permissions": ["agenda.ver"]}
    desc = f"Termo de visita assinado pelo cliente ({imovel['nome']}{', ' + imovel['unidade'] if imovel['unidade'] else ''})"
    await db.leads.update_one({"id": t["lead_id"]}, {"$push": {"historico": {"data": agora, "usuario": t["corretor"]["nome"], "descricao": desc}}})
    await _marcar_visitou(t, cor)
    await audit({"id": None, "name": t["cliente"]["nome"]}, "termo_visita.assinado", "termo_visita", t["id"], {"lead_id": t["lead_id"], "ip": ip, "geo": geo})
    g = await manager_of(t["corretor"]["id"])
    if g:
        await notify("visita.termo", "Termo de visita assinado", f"{t['cliente']['nome']} assinou o termo de visita de {imovel['nome']} com {t['corretor']['nome']}", None,
                     extra_users=[g["id"]], link="/agenda", admins=False)
    return {"ok": True}


async def _marcar_visitou(t, cor):
    """A visita da agenda (se houver e ainda estiver aberta) passa para Visitou, como no botão da agenda."""
    if not t.get("agenda_id"):
        return
    a = await db.agenda.find_one({"id": t["agenda_id"]}, {"_id": 0, "status": 1})
    if not a or a["status"] not in ("agendado", "confirmado"):
        return
    from routes_leads import ag_status, AgStatusIn
    try:
        await ag_status(t["agenda_id"], AgStatusIn(status="visitou", observacao="Visita confirmada com termo de visita assinado pelo cliente"), cor)
    except Exception as e:  # o termo vale mesmo se a agenda não puder ser atualizada
        from core import logger
        logger.warning(f"termo de visita {t['id']}: agenda não marcada: {e}")


@router.get("/public/termo-visita/{token}/pdf")
async def pdf_publico(token: str):
    from urllib.parse import quote
    t = await _by_token(token)
    if not t.get("pdf_id"):
        raise HTTPException(404, "O termo ainda não foi assinado")
    rec, data, ct = await read_file(t["pdf_id"])
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": f"inline; filename=\"termo-visita.pdf\"; filename*=UTF-8''{quote(rec['filename'])}"})


async def _logo():
    c = await db.settings.find_one({"id": "company"}, {"_id": 0, "logo_id": 1}) or {}
    if not c.get("logo_id"):
        return None
    try:
        b = (await read_file(c["logo_id"]))[1]
        return None if b[:200].lstrip().startswith((b"<svg", b"<?xml")) else b
    except Exception:
        return None


def _pdf(t, assinatura, logo):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=36, title="Termo de visita", author=t["empresa"]["nome"])
    ss = getSampleStyleSheet()
    n = ParagraphStyle("n", parent=ss["Normal"], fontSize=10, leading=14)
    peq = ParagraphStyle("p", parent=n, fontSize=8, leading=11, textColor=colors.HexColor("#475569"))
    h = ParagraphStyle("h", parent=ss["Title"], fontSize=16, textColor=colors.HexColor("#0D5C3A"))
    e, c, cor, i = t["empresa"], t["cliente"], t["corretor"], t["imovel"]
    el = []
    if logo:
        try:
            el.append(Image(io.BytesIO(logo), width=120, height=44, kind="proportional"))
        except Exception:
            pass
    el += [Paragraph("TERMO DE VISITA", h)]
    emp = " · ".join(x for x in (e.get("razao_social") or e["nome"], f"CNPJ {e['cnpj']}" if e.get("cnpj") else "", f"CRECI {e['creci']}" if e.get("creci") else "") if x)
    el += [Paragraph(escape(emp), ParagraphStyle("c", parent=peq, alignment=1)), Spacer(1, 12)]

    def lin(k, v):
        return [Paragraph(f"<b>{escape(k)}</b>", n), Paragraph(escape(v or "-"), n)]
    rows = [lin("Cliente", c["nome"]), lin("CPF", _cpf_fmt(c.get("cpf")) or "não informado"), lin("Telefone", _tel_fmt(c.get("telefone"))),
            *([lin("E-mail", c["email"])] if c.get("email") else []), *([lin("Acompanhantes", t["acompanhantes"])] if t.get("acompanhantes") else []),
            lin("Imóvel visitado", i["nome"]), *([lin("Unidade / lote", i["unidade"])] if i.get("unidade") else []), *([lin("Endereço", i["endereco"])] if i.get("endereco") else []),
            lin("Corretor(a)", cor["nome"] + (f" – CRECI {cor['creci']}" if cor.get("creci") else "")), lin("Imobiliária", e["nome"]),
            lin("Data e hora da visita", _br(t["assinado_em"]))]
    tb = Table(rows, colWidths=[130, 385])
    tb.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    el += [tb, Spacer(1, 14), Paragraph(escape(_texto(t)), ParagraphStyle("j", parent=n, alignment=4)), Spacer(1, 18)]
    try:
        img = Image(io.BytesIO(assinatura), width=260, height=90, kind="proportional")
    except Exception:
        img = Spacer(1, 90)
    sig = Table([[img], [Paragraph(f"<b>{escape(c['nome'])}</b>" + (f"<br/>CPF {_cpf_fmt(c['cpf'])}" if c.get("cpf") else ""), ParagraphStyle("s", parent=n, alignment=1))]], colWidths=[300])
    sig.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("LINEABOVE", (0, 1), (0, 1), 0.8, colors.black)]))
    el += [sig, Spacer(1, 18)]
    g = t.get("geo")
    reg = [f"Assinado eletronicamente na tela do celular em {_br(t['assinado_em'])} (horário de Brasília).", f"IP: {t.get('ip') or '-'}."]
    if g:
        reg.append(f"Localização do aparelho na assinatura: {g['lat']:.6f}, {g['lng']:.6f}" + (f" (precisão de {round(g['precisao'])} m)" if g.get("precisao") else "")
                   + f" – https://www.google.com/maps?q={g['lat']:.6f},{g['lng']:.6f}")
    else:
        reg.append("Localização do aparelho: não liberada no momento da assinatura.")
    reg.append(f"Código do termo: {t['id']}.")
    el += [Paragraph("<br/>".join(escape(x) for x in reg), peq)]
    doc.build(el)
    return buf.getvalue()
