"""Etapa 6 – IMÓVEIS DE TERCEIROS: código, vitrine, autorização de venda (exclusividade), parceiro, publicar no site, aviso a todos os corretores e "Tenho cliente"."""
import io
from datetime import date, datetime, timedelta
from html import escape
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from pydantic import BaseModel

from core import db, iso, now, new_id, require, audit, notify, manager_of, store_file, read_file
from calc import brl

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
CFG0 = {"comissao_pct": 6.0, "exclusividade_dias": 180, "prazo_dias": 180}
PAPEIS_AVISO = ["CORRETOR", "SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR"]


async def cfg():
    return {**CFG0, **(await db.settings.find_one({"id": "imoveis_terceiros"}, {"_id": 0}) or {})}


async def garantir_codigo(i):
    if i.get("codigo"):
        return i["codigo"]
    import tenant
    teste = i.get("teste") or tenant.modo_teste.get()
    s = await db.settings.find_one_and_update({"id": "imovel_codigo_seq_teste" if teste else "imovel_codigo_seq"}, {"$inc": {"n": 1}}, upsert=True, return_document=True)
    cod = f"{'TESTE-' if teste else ''}IMV-{int(s['n']):04d}"
    await db.imoveis.update_one({"id": i["id"], "codigo": {"$exists": False}}, {"$set": {"codigo": cod}})
    i["codigo"] = cod
    return cod


def descricao_sugerida(i, ficha=None):
    d = (ficha or {}).get("dados") or {}
    com = d.get("comodos") or {}
    n = lambda k: len((com.get(k) or {}).get("linhas") or []) if (com.get(k) or {}).get("on") else 0  # noqa: E731
    partes = [d.get("tipo") or i.get("tipo") or "Imóvel"]
    if n("quartos") or n("suite"):
        partes.append(f"{n('quartos') + n('suite')} quarto(s)" + (f", {n('suite')} suíte(s)" if n("suite") else ""))
    if n("garagem"):
        partes.append(f"{n('garagem')} vaga(s)")
    e = i.get("endereco") or {}
    lugar = "/".join(x for x in [e.get("bairro"), e.get("cidade")] if x)
    from aval_opcoes import destaques
    partes += destaques(d)
    return ", ".join(partes) + (f" – {lugar}" if lugar else "")


def excl_info(i, hoje=None):
    a = i.get("autorizacao") or {}
    if not a.get("exclusividade") or not a.get("excl_fim"):
        return None
    falta = (date.fromisoformat(a["excl_fim"]) - (hoje or now().astimezone(TZ).date())).days
    return {"fim": a["excl_fim"], "faltam": falta, "vencida": falta < 0, "cor": "verde" if falta > 30 else "amarelo" if falta >= 15 else "vermelho"}


def liberado(i):
    a, p = i.get("autorizacao") or {}, i.get("parceiro") or {}
    return bool(a.get("assinada") or (p.get("on") and p.get("confirmada")))


def selos(i):
    a, p = i.get("autorizacao") or {}, i.get("parceiro") or {}
    s = []
    if a:
        s.append("AUTORIZAÇÃO ASSINADA" if a.get("assinada") else "AUTORIZAÇÃO EMITIDA")
    x = excl_info(i)
    if x:
        s.append("EXCLUSIVIDADE VENCIDA" if x["vencida"] else "EXCLUSIVIDADE")
    if p.get("on"):
        s.append("PARCEIRO")
    if (i.get("site") or {}).get("on"):
        s.append("NO SITE")
    return s


def enriquecer(i):
    i["selos"] = selos(i)
    i["exclusividade"] = excl_info(i)
    i["liberado"] = liberado(i)
    return i


async def _imovel(iid, user, editar=True):
    from routes_imoveis import _get, _can_edit
    i = await _get(iid, user)
    if editar and not _can_edit(i, user):
        raise HTTPException(403, "Sem permissão para alterar este imóvel")
    await garantir_codigo(i)
    return i


def _h(user, txt):
    return {"data": iso(), "usuario": (user or {}).get("name") or "Sistema", "descricao": txt}


def preco(i):
    return ((i.get("autorizacao") or {}).get("preco")) or (i.get("situacao") or {}).get("valor_venda") or 0


def texto_aviso(i, titulo="Novo imóvel"):
    x = excl_info(i)
    t = f"{titulo} {i['codigo']}: {i.get('descricao_curta') or i.get('titulo') or ''} – {brl(preco(i))}"
    if x and not x["vencida"]:
        t += f" – COM EXCLUSIVIDADE até {date.fromisoformat(x['fim']).strftime('%d/%m/%Y')}"
    if (i.get("parceiro") or {}).get("on"):
        t += " – PARCEIRO"
    return t


async def avisar_todos(i, motivo="novo"):
    """Push + painel para corretores, supervisores, gerentes, Gerente Adm. e Diretor. Imóvel TESTE → só usuários TESTE."""
    q = {"role": {"$in": PAPEIS_AVISO}, "active": True}
    if i.get("teste"):
        q["teste"] = True  # nunca avisa usuário real por imóvel de teste
    else:
        q["teste"] = {"$ne": True}
    ids = [u["id"] for u in await db.users.find(q, {"_id": 0, "id": 1}).to_list(5000)]
    tit = {"novo": "Novo imóvel", "reativado": "Imóvel disponível novamente", "exclusividade": "Imóvel com exclusividade"}[motivo]
    msg = texto_aviso(i, tit)
    await notify(f"imovel.{motivo}", tit, msg, extra_users=ids, admins=False, link=f"/imoveis/resumo/{i['id']}", chave=f"imovel|{i['id']}|{motivo}|{(i.get('autorizacao') or {}).get('excl_fim', '')}",
                 extra={"imovel_id": i["id"], "foto_id": i.get("foto_principal_id")})
    await db.imoveis.update_one({"id": i["id"]}, {"$push": {"avisos": {"motivo": motivo, "em": iso(), "destinatarios": ids, "texto": msg}, "historico": _h(None, f"Aviso a todos: {msg} ({len(ids)} usuários)")}})
    return ids


async def ao_liberar(i, user):
    """Autorização assinada / parceria confirmada: sai de 'Aguardando autorização' e avisa todos UMA única vez."""
    upd = {"publicacao": "aprovado"}
    if i.get("status") == "aguardando_autorizacao":
        upd["status"] = "disponivel"
    await db.imoveis.update_one({"id": i["id"]}, {"$set": upd})
    i = {**i, **upd}
    if (await db.imoveis.update_one({"id": i["id"], "aviso_novo_em": {"$exists": False}}, {"$set": {"aviso_novo_em": iso()}})).modified_count:
        await avisar_todos(i, "novo")


class VitrineIn(BaseModel):
    descricao_curta: Optional[str] = None
    foto_principal_id: Optional[str] = None
    fotos_site: Optional[list] = None


@router.put("/imoveis/{iid}/vitrine")
async def vitrine(iid: str, body: VitrineIn, user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    upd = {k: v for k, v in body.model_dump().items() if v is not None}
    if upd.get("foto_principal_id") and upd["foto_principal_id"] not in (i.get("fotos") or []):
        raise HTTPException(400, "Escolha uma das fotos do imóvel")
    await db.imoveis.update_one({"id": iid}, {"$set": upd})
    return {"ok": True}


class AutIn(BaseModel):
    preco: float
    comissao_pct: float
    condicoes: str = ""
    inicio: str
    prazo_dias: int = 180
    matricula: str = ""
    exclusividade: bool = False
    excl_dias: Optional[int] = None
    excl_fim: Optional[str] = None


@router.post("/imoveis/{iid}/autorizacao")
async def emitir(iid: str, body: AutIn, user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    if body.preco <= 0 or not (0 < body.comissao_pct <= 100):
        raise HTTPException(400, "Informe preço de venda e % de comissão")
    ini = date.fromisoformat(body.inicio)
    fim = None
    if body.exclusividade:
        fim = date.fromisoformat(body.excl_fim) if body.excl_fim else ini + timedelta(days=body.excl_dias or (await cfg())["exclusividade_dias"])
        if fim <= ini:
            raise HTTPException(400, "Data final da exclusividade inválida")
    ant = i.get("autorizacao") or {}
    a = {**body.model_dump(), "excl_fim": fim.isoformat() if fim else None, "excl_dias": (fim - ini).days if fim else None, "numero": (ant.get("numero") or 0) + 1,
         "emitida_em": iso(), "emitida_por": user["name"], "assinada": bool(ant.get("assinada")), "nova_pendente_assinatura": bool(ant.get("assinada")), "avisos_excl": []}
    hist = (i.get("autorizacoes_anteriores") or []) + ([ant] if ant else [])
    await db.imoveis.update_one({"id": iid}, {"$set": {"autorizacao": a, "autorizacoes_anteriores": hist},
                                              "$push": {"historico": _h(user, f"Autorização de venda nº {a['numero']} emitida{' com exclusividade até ' + a['excl_fim'] if fim else ''}")}})
    if ant.get("assinada") and fim and not (ant.get("exclusividade") and not excl_info({"autorizacao": ant})["vencida"]):
        await avisar_todos({**i, "autorizacao": a}, "exclusividade")  # imóvel já liberado ganhou exclusividade nova
    return {"ok": True, "autorizacao": a}


@router.post("/imoveis/{iid}/autorizacao/assinada")
async def assinada(iid: str, file: UploadFile = File(...), user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    if not i.get("autorizacao"):
        raise HTTPException(400, "Emita a autorização de venda antes")
    rec = await store_file(await file.read(), file.filename or "autorizacao.pdf", file.content_type, "imoveis_docs", user["id"], {"imovel_id": iid, "tipo": "autorizacao_assinada"})
    await db.imoveis.update_one({"id": iid}, {"$set": {"autorizacao.assinada": True, "autorizacao.nova_pendente_assinatura": False, "autorizacao.assinada_em": iso(), "autorizacao.assinada_por": user["name"], "autorizacao.arquivo_id": rec["id"]},
                                              "$push": {"historico": _h(user, "AUTORIZAÇÃO ASSINADA anexada")}})
    await ao_liberar(await db.imoveis.find_one({"id": iid}, {"_id": 0}), user)
    return {"ok": True}


class ParcIn(BaseModel):
    on: bool
    nome: str = ""
    creci: str = ""
    telefone: str = ""
    email: str = ""
    div_imobiliaria: Optional[float] = None
    div_parceiro: Optional[float] = None


@router.put("/imoveis/{iid}/parceiro")
async def parceiro(iid: str, body: ParcIn, user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    if body.on and not body.nome.strip():
        raise HTTPException(400, "Informe o parceiro")
    if body.div_imobiliaria is not None and body.div_parceiro is not None and abs(body.div_imobiliaria + body.div_parceiro - 100) > 0.01:
        raise HTTPException(400, "A divisão de comissão precisa somar 100%")
    from core import only_digits
    p = {**(i.get("parceiro") or {}), **body.model_dump(), "telefone": only_digits(body.telefone)}
    await db.imoveis.update_one({"id": iid}, {"$set": {"parceiro": p}})
    if body.on and body.nome.strip():  # cadastro reaproveitável
        tst = bool(i.get("teste"))
        await db.parceiros.update_one({"nome": body.nome.strip(), "teste": True if tst else {"$ne": True}}, {"$set": {k: p[k] for k in ("nome", "creci", "telefone", "email")}, "$setOnInsert": {"id": new_id(), "teste": tst}}, upsert=True)
    return {"ok": True}


@router.get("/imoveis-parceiros")
async def parceiros(user=Depends(require("imoveis.ver"))):
    return await db.parceiros.find({}, {"_id": 0}).sort("nome", 1).to_list(500)


@router.post("/imoveis/{iid}/parceria/confirmada")
async def parceria(iid: str, file: UploadFile = File(...), user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    if not (i.get("parceiro") or {}).get("on"):
        raise HTTPException(400, "Marque IMÓVEL DE PARCEIRO antes")
    rec = await store_file(await file.read(), file.filename or "acordo.pdf", file.content_type, "imoveis_docs", user["id"], {"imovel_id": iid, "tipo": "acordo_parceria"})
    await db.imoveis.update_one({"id": iid}, {"$set": {"parceiro.confirmada": True, "parceiro.confirmada_em": iso(), "parceiro.acordo_id": rec["id"]},
                                              "$push": {"historico": _h(user, "PARCERIA CONFIRMADA (acordo anexado)")}})
    await ao_liberar(await db.imoveis.find_one({"id": iid}, {"_id": 0}), user)
    return {"ok": True}


class SiteIn(BaseModel):
    on: bool


@router.post("/imoveis/{iid}/site")
async def site(iid: str, body: SiteIn, user=Depends(require("imoveis.ver"))):
    i = await _imovel(iid, user)
    if body.on and not liberado(i):
        raise HTTPException(400, "Só é possível publicar no site com a autorização ASSINADA (ou parceria confirmada)")
    s = {**(i.get("site") or {}), "on": body.on, "status": "aguardando_integracao" if body.on else "marcado_para_sair", "por": user["name"], "em": iso()}
    await db.imoveis.update_one({"id": iid}, {"$set": {"site": s}, "$push": {"site_historico": {"on": body.on, "por": user["name"], "em": iso()}}})
    return {"ok": True, "site": s}


@router.get("/imoveis/{iid}/site-dados")
async def site_dados(iid: str, user=Depends(require("imoveis.ver"))):
    """Dados preparados para a futura integração com o site (sem número e sem proprietário)."""
    i = await _imovel(iid, user, editar=False)
    e = i.get("endereco") or {}
    return {"codigo": i["codigo"], "foto_principal_id": i.get("foto_principal_id"), "fotos": i.get("fotos_site") or [], "descricao": i.get("descricao_curta"), "tipo": i.get("tipo"),
            "areas": i.get("dados") or {}, "bairro": e.get("bairro"), "cidade": e.get("cidade"), "preco": preco(i)}


@router.get("/imoveis/resumo/{iid}")
async def resumo(iid: str, user=Depends(require("imoveis.ver"))):
    """O que o aviso mostra: SOMENTE foto principal, código, descrição, valor e selos."""
    i = await db.imoveis.find_one({"id": iid}, {"_id": 0})
    if not i or not liberado(i):
        raise HTTPException(404, "Imóvel não encontrado")
    await db.imoveis.update_one({"id": iid, "aberto_por.user_id": {"$ne": user["id"]}}, {"$push": {"aberto_por": {"user_id": user["id"], "nome": user["name"], "em": iso()}}})
    return {"id": iid, "codigo": i["codigo"], "descricao": i.get("descricao_curta") or i.get("titulo"), "valor": preco(i), "foto_principal_id": i.get("foto_principal_id"), "selos": selos(i),
            "texto": f"Para ver mais detalhes, acesse o menu Imóveis de terceiros e busque pelo código {i['codigo']}."}


class ClienteIn(BaseModel):
    lead_id: Optional[str] = None
    obs: str = ""


@router.post("/imoveis/{iid}/tenho-cliente")
async def tenho_cliente(iid: str, body: ClienteIn, user=Depends(require("imoveis.ver"))):
    i = await db.imoveis.find_one({"id": iid}, {"_id": 0})
    if not i or not liberado(i):
        raise HTTPException(404, "Imóvel não encontrado")
    ld = None
    if body.lead_id:
        from routes_leads import lead_scope
        ld = await db.leads.find_one({"$and": [{"id": body.lead_id}, await lead_scope(user)]}, {"_id": 0, "id": 1, "nome": 1})
        if not ld:
            raise HTTPException(404, "Lead não encontrado")
    it = {"id": new_id(), "corretor_id": user["id"], "corretor_nome": user["name"], "lead_id": (ld or {}).get("id"), "lead_nome": (ld or {}).get("nome"), "obs": body.obs, "em": iso()}
    await db.imoveis.update_one({"id": iid}, {"$push": {"interessados": it}})
    g = await manager_of(i.get("captador_id")) if i.get("captador_id") else None
    para = [x for x in {i.get("captador_id"), (g or {}).get("id"), i.get("gerente_id")} if x and x != user["id"]]
    await notify("imovel.tenho_cliente", "Cliente para imóvel", f"{user['name']} tem cliente para o imóvel {i['codigo']} – {i.get('descricao_curta') or ''}",
                 extra_users=para, admins=False, link=f"/imoveis/{iid}")
    return {"ok": True, "avisados": para}


async def _empresa():
    return await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}


@router.get("/imoveis/{iid}/autorizacao/pdf")
async def aut_pdf(iid: str, user=Depends(require("imoveis.ver"))):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table
    i = await _imovel(iid, user, editar=False)
    a = i.get("autorizacao")
    if not a:
        raise HTTPException(404, "Autorização não emitida")
    st = getSampleStyleSheet()
    P = lambda t, s="Normal": Paragraph(t, st[s])  # noqa: E731
    c = await _empresa()
    nome = c.get("nome_fantasia") or c.get("razao_social") or "Imobiliária"
    logo = None
    if c.get("logo_id"):
        try:
            _, data, ct = await read_file(c["logo_id"])
            if "svg" not in (ct or ""):
                logo = Image(io.BytesIO(data)); logo._restrictSize(150, 55)
        except Exception:  # noqa: BLE001
            logo = None
    e = i.get("endereco") or {}
    end = ", ".join(x for x in [e.get("logradouro"), e.get("numero"), e.get("complemento"), e.get("bairro"), e.get("cidade"), e.get("uf"), e.get("cep")] if x)
    props = "; ".join(f"{escape(p.get('nome') or '')}" + (f", CPF {escape(p.get('cpf') or p.get('doc_numero') or '')}" if p.get("cpf") or p.get("doc_numero") else "") for p in i.get("proprietarios") or [])
    dd = i.get("dados") or {}
    ini = date.fromisoformat(a["inicio"])
    el = [Table([[logo or P(f"<b>{escape(nome)}</b>", "Heading2"), P(f"<b>AUTORIZAÇÃO DE VENDA nº {a['numero']}</b><br/>Imóvel {i['codigo']}")]], colWidths=[200, 300]), Spacer(1, 10),
          P(f"<b>Proprietário(s):</b> {props or '-'}"), P(f"<b>Imóvel:</b> {i['codigo']} – {escape(i.get('descricao_curta') or i.get('titulo') or '')}"), P(f"<b>Endereço:</b> {escape(end or '-')}"),
          P(f"<b>Matrícula:</b> {escape(a.get('matricula') or '-')} · <b>Áreas:</b> construída {escape(str(dd.get('area_construida') or '-'))} m², total {escape(str(dd.get('area_terreno') or '-'))} m²"),
          Spacer(1, 6), P(f"<b>PREÇO DE VENDA:</b> {brl(a['preco'])} · <b>COMISSÃO:</b> {str(a['comissao_pct']).replace('.', ',')}%"),
          P(f"<b>Início:</b> {ini.strftime('%d/%m/%Y')} · <b>Prazo:</b> {a['prazo_dias']} dias (até {(ini + timedelta(days=a['prazo_dias'])).strftime('%d/%m/%Y')})")]
    if a.get("exclusividade"):
        el.append(P(f"<b>COM EXCLUSIVIDADE</b> por {a['excl_dias']} dias, até {date.fromisoformat(a['excl_fim']).strftime('%d/%m/%Y')}."))
    if a.get("condicoes"):
        el.append(P(f"<b>Condições:</b> {escape(a['condicoes'])}"))
    el += [Spacer(1, 40), P("_______________________________ &nbsp;&nbsp;&nbsp; _______________________________"), P(f"Proprietário(s) &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; {escape(nome)}"),
           Spacer(1, 10), P(f"Emitida em {datetime.fromisoformat(a['emitida_em']).astimezone(TZ).strftime('%d/%m/%Y')} por {escape(a['emitida_por'])}")]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title=f"Autorização {i['codigo']}", leftMargin=40, rightMargin=40, topMargin=30, bottomMargin=30).build(el)
    return Response(content=buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="autorizacao-{i["codigo"]}.pdf"'})


async def exclusividade_tick(hoje=None, so_ids=None):
    """Avisos ao captador e ao Gerente com 30, 15 e 7 dias e no vencimento (uma vez cada)."""
    hoje = hoje or now().astimezone(TZ).date()
    q = {"autorizacao.exclusividade": True, "autorizacao.assinada": True, **({"id": {"$in": so_ids}} if so_ids is not None else {})}
    for i in await db.imoveis.find(q, {"_id": 0}).to_list(5000):
        x = excl_info(i, hoje)
        marco = next((m for m in (0, 7, 15, 30) if x["faltam"] <= m), None)
        feitos = (i["autorizacao"].get("avisos_excl") or [])
        if marco is None or marco in feitos or (marco > 0 and x["faltam"] < 0):
            continue
        g = await manager_of(i["captador_id"]) if i.get("captador_id") else None
        msg = (f"Exclusividade do imóvel {i.get('codigo')} VENCEU – renove a autorização" if marco == 0 else f"Exclusividade do imóvel {i.get('codigo')}: faltam {x['faltam']} dias (até {date.fromisoformat(x['fim']).strftime('%d/%m/%Y')})")
        await notify("imovel.exclusividade_prazo", "Exclusividade", msg, extra_users=[u for u in {i.get("captador_id"), (g or {}).get("id")} if u], admins=False, link=f"/imoveis/{i['id']}")
        await db.imoveis.update_one({"id": i["id"]}, {"$push": {"autorizacao.avisos_excl": marco}})
