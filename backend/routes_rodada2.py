# PARTE 2: lead→cliente, autocadastro pelo WhatsApp, vários documentos, logo/og e envio de acesso aos corretores
import re
import asyncio
import io
import os
import secrets
from datetime import timedelta
from html import escape
from typing import Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

from core import (nome_marca, marca_txt, db, iso, now, new_id, get_current_user, require, audit, notify, only_digits, valid_cpf, store_file, read_file,
                  send_email, email_template, admin_principal_id, manager_of, subordinate_ids, hash_password, revoke_sessions, logger, remetente, wa_num)
from routes_people import ai_read, AI_PROMPTS, _get_visible, rotulo_cliente

router = APIRouter()
BASE = lambda: os.environ["APP_PUBLIC_URL"].rstrip("/")  # noqa: E731

# ---------- 11. identidade: logo, ícone, og ----------
async def _empresa():
    return await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}


async def _servir(fid):
    if not fid:
        return RedirectResponse("/icon.svg")
    try:
        _, data, ct = await read_file(fid)
    except Exception:
        return RedirectResponse("/icon.svg")
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-cache"})


@router.get("/public/logo")
async def public_logo(escuro: bool = False):
    c = await _empresa()
    if escuro and c.get("logo_escuro_id"):
        return await _servir(c["logo_escuro_id"])
    import marca_cliente  # sem logo: nome da imobiliária em texto (nunca o ícone do Imobi360)
    data, ct = await marca_cliente.imagem("logo")
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-cache"})


@router.get("/public/icone")
async def public_icone():
    import marca_cliente
    data, ct = await marca_cliente.imagem("icone", 512)
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-cache"})


@router.get("/public/contato")
async def public_contato():
    c = await _empresa()
    return {**{k: c.get(k) for k in ("razao_social", "telefone", "whatsapp", "endereco", "email", "creci", "site")}, "nome": c.get("nome") or c.get("nome_fantasia") or c.get("razao_social")}


@router.get("/public/link", response_class=HTMLResponse)
async def og_link(request: Request, to: str, t: str = "", d: str = "", imob: str = ""):
    from marca_cliente import publica
    q0 = request.query_params  # link colado com "&amp;" (escape HTML): aceita amp;t / amp;d / amp;imob
    t, d, imob = t or q0.get("amp;t", ""), d or q0.get("amp;d", ""), imob or q0.get("amp;imob", "")
    if not publica(to, ("/login",)):
        raise HTTPException(400, "Destino inválido")
    t, d = t[:90], d[:160]
    nome = await nome_marca()
    t = t if t.lower().startswith(nome.lower()) else (f"{nome} – {t}" if t else nome)
    q = f"imob={quote(imob)}" if imob else ""
    target = escape(BASE() + to + (("&" if "?" in to else "?") + q if q else ""))
    return previa_html(t, d, nome, target, q)


def previa_html(t, d, nome, target, q="", img=None):
    """HTML para o robô do WhatsApp/e-mail/redes: imagem, título e nome do site da imobiliária; o navegador segue para a página."""
    img = img or f"{BASE()}/api/public/og.png" + (f"?{q}" if q else "")
    ic = f"{BASE()}/api/public/icone/192.png" + (f"?{q}" if q else "")
    return (f'<!doctype html><html><head><meta charset="utf-8"><title>{escape(t)}</title><link rel="icon" href="{ic}">'
            f'<meta property="og:title" content="{escape(t)}"><meta property="og:site_name" content="{escape(nome)}">'
            f'<meta property="og:description" content="{escape(d)}"><meta property="og:image" content="{img}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{escape(t)}"><meta name="twitter:image" content="{img}">'
            f'<meta property="og:type" content="website"><meta http-equiv="refresh" content="0;url={target}"></head><body><a href="{target}">Abrir</a></body></html>')


def link_com_previa(path, titulo, desc=""):
    import tenant
    t = tenant.atual()
    return f"{BASE()}/api/public/link?to={quote(path, safe='')}&t={quote(titulo)}&d={quote(desc)}" + (f"&imob={t}" if t and t != tenant.LUH else "")


# ---------- 1. lead → cliente ----------
@router.get("/leads-conversao")
async def busca_leads(q: str = "", user=Depends(require("pessoas.editar"))):
    from routes_leads import lead_scope
    import re
    f = await lead_scope(user)
    if q.strip():
        dig = only_digits(q)
        f = {"$and": [f, {"$or": [{"nome": {"$regex": re.escape(q.strip()), "$options": "i"}}, {"email": {"$regex": re.escape(q.strip().lower())}}] + ([{"telefone": {"$regex": dig}}] if len(dig) >= 4 else [])}]}
    out = await db.leads.find(f, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "email": 1, "status": 1, "cliente_id": 1, "corretor_nome": 1, "produto.nome": 1}).sort("created_at", -1).to_list(30)
    for x in out:
        x["ja_cliente"] = bool(x.get("cliente_id")) or x["status"] == "convertido"
    return out


@router.get("/people-duplicados")
async def duplicados(cpf: str = "", telefone: str = "", email: str = "", user=Depends(require("pessoas.editar"))):
    conds = []
    if len(only_digits(cpf)) in (11, 14):
        conds.append({"doc_numero": only_digits(cpf)})
    tel = only_digits(telefone)
    if len(tel) >= 10:
        conds += [{"whatsapp": tel}, {"telefone": tel}]
    if email.strip():
        conds.append({"email": email.strip().lower()})
    if not conds:
        return []
    from routes_people import _scope
    sc = await _scope(user)
    out = []
    async for p in db.people.find({"$or": conds}, {"_id": 0, "id": 1, "nome": 1, "doc_numero": 1, "whatsapp": 1, "owner_id": 1}).limit(5):
        vis = bool(await db.people.find_one({"id": p["id"], **sc}, {"_id": 0, "id": 1}))
        out.append({"id": p["id"], "nome": p["nome"], "rotulo": rotulo_cliente(p) if vis else p["nome"], "visivel": vis})
    return out


class VincularIn(BaseModel):
    cliente_id: str


@router.post("/leads/{lid}/vincular-cliente")
async def vincular_cliente(lid: str, body: VincularIn, user=Depends(require("pessoas.editar"))):
    from routes_leads import get_lead, converter_lead
    ld = await get_lead(lid, user)
    p = await _get_visible(body.cliente_id, user)
    await converter_lead(ld["id"], p["id"], user)
    await db.people.update_one({"id": p["id"]}, {"$set": {"lead_id": ld["id"]}, "$addToSet": {"tipos": "cliente"},
                                                 "$push": {"historico": {"data": iso(), "tipo": "lead", "descricao": f"Lead {ld['nome']} vinculado ao cadastro", "usuario": user["name"]}}})
    return {"ok": True}


@router.get("/people/{pid}/lead-historico")
async def lead_historico(pid: str, user=Depends(require("pessoas.ver"))):
    await _get_visible(pid, user)
    out = []
    from rodada_crm import mascarar
    async for ld in db.leads.find({"cliente_id": pid}, {"_id": 0}):
        if user["role"] == "CORRETOR":
            if ld.get("corretor_id") != user["id"] and not ld.get("encerrado"):  # o lead já está com outro (ou na roleta)
                continue
            ld = mascarar(ld, user)
        ag = await db.agenda.find({"lead_id": ld["id"]}, {"_id": 0, "tipo": 1, "inicio": 1, "status": 1, "descricao": 1}).sort("inicio", -1).to_list(100)
        orc = await db.orcamentos.find({"lead_id": ld["id"], "excluido": {"$ne": True}}, {"_id": 0, "id": 1, "numero": 1, "loteamento_nome": 1, "status": 1}).to_list(50)
        out.append({"id": ld["id"], "nome": ld["nome"], "origem": ld.get("origem"), "crm_etapa": ld.get("crm_etapa"), "corretor_nome": ld.get("corretor_nome"), "created_at": ld["created_at"],
                    "historico": ld.get("historico", []), "observacoes": ld.get("observacoes", []), "agendamentos": ag, "orcamentos": orc, "followups": ld.get("followups", [])})
    return out


# ---------- 7. vários documentos ----------
TIPOS_DOC = {"Habilitação (CNH)": "RG/CNH", "Identidade (RG)": "RG/CNH", "CPF": "CPF", "Comprovante de endereço": "Comprovante de residência",
             "Certidão de nascimento": "Certidão de nascimento", "Certidão de casamento": "Certidão de casamento",
             "Certidão de casamento com averbação de divórcio": "Certidão de casamento com averbação", "Certidão de óbito do cônjuge": "Certidão de óbito do cônjuge",
             "Declaração/escritura de união estável": "Declaração de união estável", "Comprovante de renda": "Comprovante de renda", "Outro": "Outro"}
NAO_INFORMADO = "Tipo não informado"
CLASSIFICAR = ('Classifique o documento brasileiro da imagem/PDF. Responda em JSON {"tipo":"", "titular_nome":""}, com tipo exatamente um de: '
               + "; ".join(TIPOS_DOC) + '. Se não reconhecer, use "Outro".')


def tipo_checklist(rotulo, titular):
    t = TIPOS_DOC.get(rotulo)
    if not t or t == "Outro":
        return t or NAO_INFORMADO
    if titular == "conjuge" and t in ("RG/CNH", "CPF", "Comprovante de residência", "Comprovante de renda"):
        return t + " (cônjuge)"
    return t


async def sugerir(data, ct, pessoa):
    try:
        r = await ai_read(data, ct, CLASSIFICAR) or {}
    except Exception as e:
        logger.warning(f"classificação IA: {e}")
        return None
    rot = r.get("tipo") if r.get("tipo") in TIPOS_DOC else None
    nome = (r.get("titular_nome") or "").strip().lower().split()
    cj = ((pessoa.get("conjuge") or {}).get("nome") or "").strip().lower().split()
    tit = (pessoa.get("nome") or "").strip().lower().split()
    titular = "conjuge" if nome and cj and nome[0] == cj[0] and (not tit or nome[0] != tit[0]) else "titular"
    return {"rotulo": rot, "titular": titular}


def _item(rec, f, data_len, user_id, sug=None):
    return {"id": rec["id"], "tipo": NAO_INFORMADO, "rotulo": None, "titular": "titular", "descricao": "", "filename": f.filename, "content_type": f.content_type,
            "uploaded_at": iso(), "paginas": [], "sugestao": sug, "tamanho": data_len, "enviado_por": user_id}


async def _ler_arquivos(files, limite=15):
    out = []
    for f in files[:20]:
        data = await f.read()
        if len(data) > limite * 1024 * 1024:
            raise HTTPException(400, f"{f.filename}: arquivo deve ter até {limite}MB")
        if not ((f.content_type or "").startswith("image/") or f.content_type == "application/pdf"):
            raise HTTPException(400, f"{f.filename}: envie PDF, JPG ou PNG")
        out.append((f, data))
    return out


@router.post("/people/{pid}/documentos/lote")
async def docs_lote(pid: str, files: list[UploadFile] = File(...), sugerir_ia: bool = Form(True), user=Depends(require("pessoas.editar"))):
    p = await _get_visible(pid, user)
    itens = []
    for f, data in await _ler_arquivos(files):
        rec = await store_file(data, f.filename, f.content_type, f"pessoas/{pid}", user["id"], {"tipo": NAO_INFORMADO})
        itens.append(_item(rec, f, len(data), user["id"], await sugerir(data, f.content_type, p) if sugerir_ia else None))
    await db.people.update_one({"id": pid}, {"$push": {"documentos": {"$each": itens}}})
    return itens


class DocTipoIn(BaseModel):
    rotulo: str
    titular: str = "titular"
    descricao: str = ""


@router.put("/people/{pid}/documentos/{fid}")
async def doc_tipo(pid: str, fid: str, body: DocTipoIn, user=Depends(require("pessoas.editar"))):
    await _get_visible(pid, user)
    if body.rotulo not in TIPOS_DOC or body.titular not in ("titular", "conjuge"):
        raise HTTPException(400, "Tipo de documento inválido")
    if body.rotulo == "Outro" and not body.descricao.strip():
        raise HTTPException(400, "Descreva o documento (Outro)")
    t = tipo_checklist(body.rotulo, body.titular)
    r = await db.people.update_one({"id": pid, "documentos.id": fid}, {"$set": {"documentos.$.tipo": t if t != "Outro" else f"Outro: {body.descricao.strip()}", "documentos.$.rotulo": body.rotulo,
                                                                              "documentos.$.titular": body.titular, "documentos.$.descricao": body.descricao.strip()}})
    if not r.matched_count:
        raise HTTPException(404, "Documento não encontrado")
    return {"ok": True, "tipo": t}


@router.post("/people/{pid}/documentos/{fid}/paginas")
async def doc_pagina(pid: str, fid: str, file: UploadFile = File(...), user=Depends(require("pessoas.editar"))):
    await _get_visible(pid, user)
    (f, data), = await _ler_arquivos([file])
    rec = await store_file(data, f.filename, f.content_type, f"pessoas/{pid}", user["id"], {"pagina_de": fid})
    r = await db.people.update_one({"id": pid, "documentos.id": fid}, {"$push": {"documentos.$.paginas": {"id": rec["id"], "filename": f.filename, "content_type": f.content_type}}})
    if not r.matched_count:
        raise HTTPException(404, "Documento não encontrado")
    return {"id": rec["id"]}


@router.post("/people/{pid}/documentos/{fid}/substituir")
async def doc_substituir(pid: str, fid: str, file: UploadFile = File(...), user=Depends(require("pessoas.editar"))):
    p = await _get_visible(pid, user)
    (f, data), = await _ler_arquivos([file])
    d = next((x for x in p.get("documentos") or [] if x["id"] == fid), None)
    if not d:
        raise HTTPException(404, "Documento não encontrado")
    rec = await store_file(data, f.filename, f.content_type, f"pessoas/{pid}", user["id"], {"tipo": d["tipo"]})
    await db.people.update_one({"id": pid, "documentos.id": fid}, {"$set": {"documentos.$.id": rec["id"], "documentos.$.filename": f.filename, "documentos.$.content_type": f.content_type,
                                                                             "documentos.$.uploaded_at": iso(), "documentos.$.paginas": []}})
    await db.files.update_one({"id": fid}, {"$set": {"is_deleted": True}})
    return {"id": rec["id"]}


@router.post("/people/{pid}/documentos/{fid}/ler")
async def doc_ler(pid: str, fid: str, user=Depends(require("pessoas.ia"))):
    p = await _get_visible(pid, user)
    d = next((x for x in p.get("documentos") or [] if x["id"] == fid), None)
    if not d:
        raise HTTPException(404, "Documento não encontrado")
    base = d["tipo"].replace(" (cônjuge)", "")
    prompt = AI_PROMPTS.get(base) or (AI_PROMPTS["Certidão de casamento"] if base.startswith("Certidão de casamento") else None)
    if not prompt:
        raise HTTPException(400, "A leitura por IA não está disponível para este tipo")
    _, data, ct = await read_file(fid)
    return {"tipo": "Certidão de casamento" if base.startswith("Certidão de casamento") else base, "conjuge": d.get("titular") == "conjuge", "dados": await ai_read(data, ct, prompt)}


# ---------- 2. autocadastro ----------
AUTO_ANTIGO = "Olá, {PRIMEIRO_NOME}! Sou {NOME_CORRETOR}, da LUH Imóveis. Para agilizar o seu atendimento, preencha o seu cadastro neste link: {LINK}. É rápido e seguro."
AUTO_PADRAO = {"mensagem": "Olá, {PRIMEIRO_NOME}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Para agilizar o seu atendimento, preencha o seu cadastro neste link: {LINK}. É rápido e seguro.",
               "validade_dias": 7, "lembrete_horas": 24, "validade_horas": 48, "prazo_base_dias": 30}


async def auto_cfg():
    d = await db.settings.find_one({"id": "autocadastro"}, {"_id": 0}) or {}
    out = {**AUTO_PADRAO, **{k: v for k, v in d.items() if k != "id"}}
    if out["mensagem"] == AUTO_ANTIGO:
        out["mensagem"] = AUTO_PADRAO["mensagem"]
    return out


class AutoCfgIn(BaseModel):
    mensagem: str
    validade_dias: int = 7
    lembrete_horas: int = 24
    validade_horas: int = 48
    prazo_base_dias: int = 30


@router.get("/config/autocadastro")
async def get_auto_cfg(user=Depends(get_current_user)):
    return await auto_cfg()


@router.put("/config/autocadastro")
async def put_auto_cfg(body: AutoCfgIn, user=Depends(require("config.gerenciar"))):
    if "{LINK}" not in body.mensagem or not 1 <= body.validade_dias <= 60:
        raise HTTPException(400, "A mensagem precisa conter {LINK} e a validade deve ser de 1 a 60 dias")
    atual = await auto_cfg()
    if user["role"] not in ("GERENTE_ADM", "DIRETOR", "ADMIN") and (atual.get("validade_horas"), atual.get("prazo_base_dias")) != (body.validade_horas, body.prazo_base_dias):
        raise HTTPException(403, "Validade do link e prazo da base temporária: somente Gerente Administrativo/Diretor e Administrador")
    if not 1 <= body.validade_horas <= 720 or not 8 <= body.prazo_base_dias <= 365:
        raise HTTPException(400, "Validade do link de 1 a 720 horas e prazo da base temporária de 8 a 365 dias")
    if not 1 <= body.lembrete_horas <= 240:
        raise HTTPException(400, "O prazo do lembrete deve ser de 1 a 240 horas")
    await db.settings.update_one({"id": "autocadastro"}, {"$set": body.model_dump()}, upsert=True)
    await audit(user, "config.autocadastro", "settings", "autocadastro", body.model_dump())
    return {"ok": True}


class AutoLinkIn(BaseModel):
    lead_id: Optional[str] = None
    pessoa_id: Optional[str] = None
    nome: str = ""
    telefone: str = ""
    tipo: str = "cliente"
    canal: str = "whatsapp"
    origem: str = ""
    campos: dict = {}
    modelo_id: Optional[str] = None


MSG_TELA_AUTO = "Olá! Segue o link para você fazer o seu cadastro: {LINK}"  # botão da tela Autocadastros (texto pedido na Etapa 3)
MSG_PROPRIETARIO = "Olá, {PRIMEIRO_NOME}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Para concluirmos a captação do seu imóvel, preencha o seu cadastro neste link: {LINK}"


def _msg(tpl, nome, user, link):
    t = tpl.replace("{PRIMEIRO_NOME}", (nome or "").split(" ")[0].capitalize() or "tudo bem").replace("{NOME_CORRETOR}", user["name"]).replace("{LINK}", link)
    for k, v in remetente(user).items():
        t = t.replace("{" + k + "}", v)
    return t


@router.post("/autocadastros")
async def gerar_link(body: AutoLinkIn, user=Depends(require("pessoas.editar"))):
    pre = {"nome": body.nome.strip(), "whatsapp": only_digits(body.telefone)}
    if body.lead_id:
        from routes_leads import get_lead
        ld = await get_lead(body.lead_id, user)
        pre = {"nome": ld["nome"], "whatsapp": ld["telefone"], "email": ld.get("email") or ""}
    if body.pessoa_id:
        p = await _get_visible(body.pessoa_id, user)
        pre = {k: p.get(k) for k in ("nome", "whatsapp", "email", "doc_numero", "data_nascimento", "estado_civil") if p.get(k)}
    if body.canal not in ("whatsapp", "copiar"):
        raise HTTPException(400, "Canal inválido")
    if not pre.get("nome"):
        raise HTTPException(400, "Informe o nome do cliente")
    if (body.canal == "whatsapp" or pre.get("whatsapp")) and len(only_digits(pre.get("whatsapp") or "")) < 10:
        raise HTTPException(400, "Informe o nome e o WhatsApp do cliente")
    cfg = await auto_cfg()
    from cadastro_link import campos_do_envio
    prod = (ld.get("produto") or {}).get("id") if body.lead_id else None
    campos, modelo_id = await campos_do_envio(body.campos, body.modelo_id, body.tipo, prod)
    ors = [{k: v} for k, v in (("lead_id", body.lead_id), ("pessoa_id", body.pessoa_id)) if v]
    if ors:
        await db.autocadastros.update_many({"$or": ors, "status": {"$in": ["enviado", "devolvido"]}}, {"$set": {"status": "substituido"}})
    tok = secrets.token_urlsafe(24)
    d = {"id": new_id(), "token": tok, "corretor_id": user["id"], "corretor_nome": user["name"], "lead_id": body.lead_id, "pessoa_id": body.pessoa_id, "prefill": pre, "tipo": body.tipo,
         "status": "enviado", "expires_at": iso(now() + timedelta(hours=int(cfg.get("validade_horas") or 48))), "created_at": iso(), "dados": None, "documentos": [],
         "campos": campos, "modelo_id": modelo_id,
         "canal": body.canal, "enviado_para": only_digits(pre.get("whatsapp") or ""),
         "historico": [{"data": iso(), "descricao": "Link enviado pelo WhatsApp" if body.canal == "whatsapp" else "Link copiado para envio", "usuario": user["name"]}]}
    await db.autocadastros.insert_one(dict(d))
    rem = remetente(user)
    marca = await nome_marca()
    link = link_com_previa(f"/cadastro/{tok}", f"Cadastro – {marca}", f"{rem['PRIMEIRO_NOME_USUARIO']}, {rem['CARGO_USUARIO']} da {marca}, enviou o seu link de cadastro")
    if body.lead_id:
        from routes_leads import hist
        await db.leads.update_one({"id": body.lead_id}, {"$push": {"historico": hist(user, "Link de autocadastro enviado pelo WhatsApp")}})
    tel = only_digits(pre["whatsapp"])
    tpl = MSG_PROPRIETARIO if body.tipo == "proprietario" else MSG_TELA_AUTO if body.origem == "tela_autocadastro" else cfg["mensagem"]
    msg = await marca_txt(_msg(tpl, pre["nome"], user, link))
    return {"id": d["id"], "link": link, "mensagem": msg, "whatsapp_url": f"https://wa.me/{wa_num(tel)}?text={quote(msg)}" if tel else None, "expires_at": d["expires_at"]}


async def _auto_scope(user):
    if user["role"] == "ADMIN":
        return {}
    ids = list(await subordinate_ids(user["id"]) | {user["id"]})
    return {"corretor_id": {"$in": ids}}


@router.get("/autocadastros")
async def listar_auto(status: Optional[str] = None, user=Depends(require("pessoas.editar"))):
    st = {"$in": ["descartado", "apagado_prazo"]} if status == "descartado" else status
    f = {**(await _auto_scope(user)), **({"status": st} if status else {"status": {"$ne": "substituido"}})}
    items = await db.autocadastros.find(f, {"_id": 0, "token": 0}).sort("created_at", -1).to_list(500)
    for a in items:
        if a["status"] in ("enviado", "devolvido") and a["expires_at"] < iso():
            a["status"] = "expirado"
    return items


async def _auto(aid, user):
    a = await db.autocadastros.find_one({"id": aid, **(await _auto_scope(user))}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Cadastro não encontrado")
    return a


@router.get("/autocadastros/{aid}")
async def ver_auto(aid: str, user=Depends(require("pessoas.editar"))):
    a = await _auto(aid, user)
    cpf = only_digits((a.get("dados") or {}).get("doc_numero"))
    ex, por = await _achar_existente(cpf, (a.get("dados") or {}).get("whatsapp"))
    a["existente"] = {"id": ex["id"], "nome": ex["nome"], "owner_id": ex.get("owner_id"), "por": por} if ex else None
    a["conflito_cpf"] = {"atual": ex["doc_numero"], "recebido": cpf} if ex and por == "telefone" and ex.get("doc_numero") and cpf and ex["doc_numero"] != cpf else None
    if ex:
        so = lambda x: re.sub(r"\D", "", str(x or ""))[-11:]  # noqa: E731
        a["diferencas"] = [{"campo": k, "atual": ex.get(k), "recebido": v} for k, v in (a.get("dados") or {}).items() if isinstance(v, (str, int, float)) and v and str(ex.get(k) or "") != str(v)
                           and not (k == "whatsapp" and so(v) == so(ex.get(k))) and not (k == "doc_numero" and a["conflito_cpf"])]
    a.pop("token", None)
    return a


async def _publico(tok):
    a = await db.autocadastros.find_one({"token": tok}, {"_id": 0})
    if not a or a["status"] not in ("enviado", "devolvido") or a["expires_at"] < iso():
        from cadastro_link import MSG_EXPIRADO
        raise HTTPException(410, MSG_EXPIRADO)
    if a.get("teste"):
        import tenant as _tn
        _tn.modo_teste.set(True)  # cadastro de TESTE: avisos só para TESTE
    return a


@router.get("/public/autocadastro/{tok}")
async def pub_auto(tok: str):
    a = await _publico(tok)
    await db.autocadastros.update_one({"token": tok}, {"$set": {"aberto_em": iso()}})
    from lgpd_backup import texto_aceite
    return {"lgpd_texto": (await texto_aceite())[0], "prefill": {**a["prefill"], **(a.get("dados") or {})}, "corretor": a["corretor_nome"], "motivo_devolucao": a.get("motivo_devolucao"),
            "documentos": [{"id": d["id"], "filename": d["filename"]} for d in a.get("documentos", [])], "aberto_em": iso(),
            "campos": a.get("campos") or __import__("cadastro_link").PADRAO, "expires_at": a["expires_at"]}


class PubAutoIn(BaseModel):
    dados: dict
    aceite_lgpd: bool
    aceite_mensagens: bool = False
    site: str = ""
    aberto_em: str = ""
    docs_pendentes: list[str] = []


def _doc_ok(x, quem=""):
    """RG/CNH com número exige órgão emissor e UF; exibição "RG 1234567 SSP/DF"."""
    if (x.get("rg") or "").strip() and not ((x.get("orgao_expedidor") or "").strip() and (x.get("rg_uf") or "").strip()):
        raise HTTPException(400, f"Informe o órgão emissor e a UF{quem}")
    if (x.get("rg") or "").strip():
        org = x["orgao_expedidor"].strip().upper()
        if "/" not in org:
            x["orgao_expedidor"] = f"{org}/{x['rg_uf'].strip().upper()}"


from lgpd_backup import texto_aceite, aceite as aceite_lgpd  # noqa: E402


@router.post("/public/autocadastro/{tok}")
async def enviar_auto(tok: str, body: PubAutoIn, request: Request):
    a = await _publico(tok)
    if body.site or not a.get("aberto_em") or a["aberto_em"] > iso(now() - timedelta(seconds=5)):
        raise HTTPException(400, "Não foi possível enviar. Tente novamente.")
    if not body.aceite_lgpd:
        raise HTTPException(400, "É preciso aceitar a Política de Privacidade")
    from cadastro_link import faltando, PADRAO, permitido
    campos = a.get("campos") or PADRAO
    d = {k: (v.strip() if isinstance(v, str) else v) for k, v in body.dados.items() if k in CAMPOS_AUTO and permitido(k, campos)}
    falt = faltando(d, campos)
    if falt:
        raise HTTPException(400, "Preencha: " + ", ".join(falt))
    if d.get("doc_numero") and not valid_cpf(d["doc_numero"]):
        raise HTTPException(400, "CPF inválido")
    _doc_ok(d)
    if d.get("conjuge"):
        _doc_ok(d["conjuge"], " do cônjuge/2º proponente")
    if d.get("estado_civil") in ("Casado(a)", "União estável") and campos.get("conjuge") == "obrigatorio":
        cj = d.get("conjuge") or {}
        if not (cj.get("nome") and valid_cpf(cj.get("cpf") or "")):
            raise HTTPException(400, "Informe nome e CPF válido do cônjuge/2º proponente")
        if not (cj.get("regime_casamento") or d.get("regime_casamento")):
            raise HTTPException(400, "Informe o regime de casamento")
        d["conjuge"] = _conjuge(d)
    d.update(nome=d["nome"].upper(), doc_numero=only_digits(d.get("doc_numero")), whatsapp=e164(d["whatsapp"]), aceita_promocional=body.aceite_mensagens)
    for k in ("telefone_fixo", "recado1_numero", "recado2_numero"):
        if d.get(k):
            d[k] = e164(d[k])
    if (d.get("conjuge") or {}).get("whatsapp"):
        d["conjuge"]["whatsapp"] = e164(d["conjuge"]["whatsapp"])
    if (d.get("conjuge") or {}).get("nome"):
        d["conjuge"]["nome"] = d["conjuge"]["nome"].upper()
    reenvio = a["status"] == "devolvido"
    acao = "reenviou o cadastro" if reenvio else "finalizou o cadastro"
    agora = iso()
    pend = [str(x)[:80] for x in body.docs_pendentes][:20]
    await db.autocadastros.update_one({"token": tok}, {"$set": {"dados": d, "status": "recebido", "docs_pendentes": pend, "recebido_em": agora, "aceite_lgpd_em": agora, "lgpd_aceite": aceite_lgpd(request, (await texto_aceite())[0]), "corretor_avisado_em": agora, "reenvio": reenvio},
                                                       "$unset": {"lembrete_em": ""},
                                                       "$push": {"historico": {"$each": [{"data": agora, "descricao": f"Cliente {acao} pelo link", "usuario": "Cliente"},
                                                                                         {"data": agora, "descricao": f"{a['corretor_nome']} avisado (dashboard e push)", "usuario": "Sistema"}]}}})
    await notify("autocadastro.recebido", f"{d['nome']} {acao} – confira e valide", "Toque para conferir os dados e documentos e validar ou devolver ao cliente.",
                 None, extra_users=[a["corretor_id"]], link=f"/autocadastro/{a['id']}", admins=False, chave=f"autocadastro|{a['id']}|{agora}")
    if pend:
        await notify("autocadastro.docs_pendentes", f"Documentação pendente – {d['nome']}", "Faltam: " + ", ".join(pend), None,
                     extra_users=[a["corretor_id"]], link=f"/autocadastro/{a['id']}", admins=False)
    h = {"data": agora, "descricao": f"Cliente {acao} pelo link de autocadastro; {a['corretor_nome']} avisado em {agora[:16].replace('T', ' ')} UTC", "usuario": "Sistema"}
    if a.get("lead_id"):
        await db.leads.update_one({"id": a["lead_id"]}, {"$push": {"historico": h}})
    if a.get("pessoa_id"):
        await db.people.update_one({"id": a["pessoa_id"]}, {"$push": {"historico": h}})
    return {"ok": True}


async def lembrete_auto_job():
    """Cadastro recebido e não validado no prazo (padrão 24h): lembra o remetente do link e avisa o gerente dele (uma vez)."""
    while True:
        await asyncio.sleep(600)
        try:
            cfg = await auto_cfg()
            lim = iso(now() - timedelta(hours=int(cfg.get("lembrete_horas") or 24)))
            async for a in db.autocadastros.find({"status": "recebido", "recebido_em": {"$lte": lim}, "lembrete_em": {"$exists": False}}, {"_id": 0}):
                nome = (a.get("dados") or {}).get("nome") or a["prefill"].get("nome")
                link = f"/autocadastro/{a['id']}"
                await notify("autocadastro.lembrete", f"Lembrete: {nome} aguarda validação do cadastro", f"Enviado há mais de {cfg.get('lembrete_horas') or 24}h. Confira e valide ou devolva.",
                             None, extra_users=[a["corretor_id"]], link=link, admins=False, chave=f"auto_lembrete|{a['id']}|{a['recebido_em']}")
                ger = await manager_of(a["corretor_id"])
                if ger:
                    await notify("autocadastro.nao_validado", f"Cadastro de {nome} não validado", f"{a['corretor_nome']} ainda não validou o cadastro enviado pelo cliente há mais de {cfg.get('lembrete_horas') or 24}h.",
                                 None, extra_users=[ger["id"]], link=link, admins=False, chave=f"auto_gerente|{a['id']}|{a['recebido_em']}")
                await db.autocadastros.update_one({"id": a["id"]}, {"$set": {"lembrete_em": iso()}, "$push": {"historico": {"data": iso(), "descricao": "Lembrete enviado ao corretor" + (" e gerente avisado" if ger else ""), "usuario": "Sistema"}}})
        except Exception as e:
            logger.exception(f"lembrete_auto_job: {e}")


def _conjuge(d):
    cj = dict(d.get("conjuge") or {})
    if d.get("regime_casamento") and not cj.get("regime_casamento"):
        cj["regime_casamento"] = d["regime_casamento"]
    return cj


CAMPOS_AUTO = {"nome", "doc_numero", "rg", "orgao_expedidor", "doc_tipo", "rg_uf", "rg_emissao", "data_nascimento", "sexo", "nacionalidade", "naturalidade_cidade", "naturalidade_uf", "estado_civil",
               "regime_casamento", "profissao", "renda", "email", "whatsapp", "recado1_nome", "recado1_numero", "conjuge", "endereco"}


@router.post("/public/autocadastro/{tok}/documentos")
async def docs_auto(tok: str, files: list[UploadFile] = File(...)):
    a = await _publico(tok)
    if len(a.get("documentos", [])) + len(files) > 15:
        raise HTTPException(400, "Limite de 15 arquivos")
    itens = []
    for f, data in await _ler_arquivos(files, limite=10):
        rec = await store_file(data, f.filename, f.content_type, f"autocadastro/{a['id']}", a["corretor_id"], {"tipo": NAO_INFORMADO})
        itens.append(_item(rec, f, len(data), "cliente", await sugerir(data, f.content_type, a.get("dados") or a["prefill"])))
    await db.autocadastros.update_one({"token": tok}, {"$push": {"documentos": {"$each": itens}}})
    return [{"id": i["id"], "filename": i["filename"]} for i in itens]


class ValidarIn(BaseModel):
    dados: dict
    vincular_existente: bool = True
    acao: Optional[str] = None  # telefone igual e CPF diferente: "atualizar" (este cliente) ou "novo"


async def _achar_existente(cpf, tel):
    """Mesmo critério na conferência e na conversão: CPF ou os últimos 11 dígitos do telefone."""
    ex = await db.people.find_one({"doc_numero": cpf}, {"_id": 0}) if cpf else None
    if ex:
        return ex, "cpf"
    t = re.sub(r"\D", "", tel or "")[-11:]
    ex = await db.people.find_one({"whatsapp": {"$regex": f"{t}$"}}, {"_id": 0}) if len(t) >= 10 else None
    return ex, ("telefone" if ex else None)


def e164(v):
    d = only_digits(v)
    if not d or d.startswith("+"):
        return d
    if len(d) not in (10, 11):
        raise HTTPException(400, "Telefone inválido")
    return "+55" + d


@router.post("/autocadastros/{aid}/validar")
async def validar_auto(aid: str, body: ValidarIn, user=Depends(require("pessoas.editar"))):
    a = await _auto(aid, user)
    if a["status"] != "recebido":
        raise HTTPException(400, "Este cadastro não está aguardando validação")
    d = {k: v for k, v in body.dados.items() if k in CAMPOS_AUTO | {"aceita_promocional"}}
    for k in ("whatsapp", "telefone_fixo", "recado1_numero", "recado2_numero"):  # cadastro de pessoas usa o formato interno
        if d.get(k):
            d[k] = only_digits(d[k])
    if isinstance(d.get("conjuge"), dict) and d["conjuge"].get("whatsapp"):
        d["conjuge"]["whatsapp"] = only_digits(d["conjuge"]["whatsapp"])
    cpf = only_digits(d.get("doc_numero"))
    if not valid_cpf(cpf):
        raise HTTPException(400, "CPF inválido")
    if d.get("estado_civil") in ("Casado(a)", "União estável"):
        d["conjuge"] = _conjuge(d)
    ex, por = await _achar_existente(cpf, body.dados.get("whatsapp"))
    troca_cpf = bool(ex and por == "telefone" and ex.get("doc_numero") and ex["doc_numero"] != cpf)
    if troca_cpf and body.acao not in ("atualizar", "novo"):
        raise HTTPException(409, f"Telefone já cadastrado para {ex['nome']} com outro CPF. Escolha: atualizar este cliente ou criar um novo.")
    if troca_cpf and body.acao == "novo":
        ex = None
    if ex:
        from routes_people import _scope
        if not body.vincular_existente or not await db.people.find_one({"id": ex["id"], **(await _scope(user))}, {"_id": 0, "id": 1}):
            raise HTTPException(400, f"Este {'CPF' if por == 'cpf' else 'telefone'} já está cadastrado na carteira de outro corretor. Fale com o gerente/ADMINISTRADOR.")
    hist = {"data": iso(), "tipo": "autocadastro", "descricao": f"Link enviado em {a['created_at'][:10]} (campos: {len(a.get('campos') or {})}{', modelo ' + a['modelo_id'][:8] if a.get('modelo_id') else ''}), recebido em {(a.get('recebido_em') or '')[:16].replace('T', ' ')}, convertido em cliente por {user['name']} em {iso()[:10]}", "usuario": user["name"]}
    docs = [{**x, "tipo": tipo_checklist(x["sugestao"]["rotulo"], x["sugestao"]["titular"]) if x.get("sugestao") and x["sugestao"].get("rotulo") else NAO_INFORMADO,
             "rotulo": (x.get("sugestao") or {}).get("rotulo"), "titular": (x.get("sugestao") or {}).get("titular") or "titular"} for x in a.get("documentos", [])]
    papel = "proprietario" if a.get("tipo") == "proprietario" else "cliente"
    if not ex and a.get("pessoa_id") and body.acao != "novo":
        ex = await db.people.find_one({"id": a["pessoa_id"]}, {"_id": 0, "id": 1})
    if troca_cpf and ex:
        hist["descricao"] += f" · CPF alterado de {ex['doc_numero']} para {cpf} por escolha do usuário"
    if ex:
        await db.people.update_one({"id": ex["id"]}, {"$set": {**{k: v for k, v in d.items() if v not in (None, "", {})}, "doc_numero": cpf, "cadastro_incompleto": False}, "$addToSet": {"tipos": papel},
                                                      "$push": {"documentos": {"$each": docs}, "historico": hist}})
        pid = ex["id"]
    else:
        pid = new_id()
        await db.people.insert_one({**d, "lgpd_aceite": a.get("lgpd_aceite") or {"em": a.get("aceite_lgpd_em"), "origem": "autocadastro"}, "id": pid, "doc_numero": cpf, "tipos": ["cliente"], "owner_id": a["corretor_id"], "created_by": user["id"], "created_at": iso(),
                                    "documentos": docs, "historico": [hist], "funil": "Em atendimento", "lead_id": a.get("lead_id"), "origem_cadastro": "autocadastro"} | ({"tipos": [papel]}))
    if a.get("lead_id"):
        from routes_leads import converter_lead
        await converter_lead(a["lead_id"], pid, user)
    if a.get("docs_pendentes"):
        await db.people.update_one({"id": pid}, {"$set": {"documentacao_pendente": a["docs_pendentes"]}})
    await db.autocadastros.update_one({"id": aid}, {"$set": {"status": "validado", "pessoa_id": pid, "validado_por": user["name"], "validado_em": iso(), "dados": None, "documentos": [], "prefill": {"nome": d.get("nome")}},
                                                    "$push": {"historico": {"data": iso(), "descricao": "Validado e cadastrado" + (" (vinculado ao cadastro existente)" if ex else ""), "usuario": user["name"]}}})
    await audit(user, "autocadastro.validado", "person", pid, {"autocadastro": aid})
    return {"ok": True, "pessoa_id": pid, "existente": bool(ex)}


class DevolverIn(BaseModel):
    motivo: str


@router.post("/autocadastros/{aid}/devolver")
async def devolver_auto(aid: str, body: DevolverIn, user=Depends(require("pessoas.editar"))):
    a = await _auto(aid, user)
    if a["status"] != "recebido" or not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo (só cadastros recebidos podem ser devolvidos)")
    cfg = await auto_cfg()
    await db.autocadastros.update_one({"id": aid}, {"$set": {"status": "devolvido", "motivo_devolucao": body.motivo.strip(), "expires_at": iso(now() + timedelta(hours=int(cfg.get("validade_horas") or 48)))},
                                                    "$push": {"historico": {"data": iso(), "descricao": f"Devolvido ao cliente: {body.motivo.strip()}", "usuario": user["name"]}}})
    pre = {**a["prefill"], **(a.get("dados") or {})}
    marca = await nome_marca()
    link = link_com_previa(f"/cadastro/{a['token']}", f"Cadastro – {marca}")
    rem = remetente(user)
    msg = f"Olá, {pre['nome'].split(' ')[0]}! Sou {rem['PRIMEIRO_NOME_USUARIO']}, {rem['CARGO_USUARIO']} da {marca}. Precisamos de um ajuste no seu cadastro: {body.motivo.strip()}. Corrija neste link: {link}"
    return {"ok": True, "whatsapp_url": f"https://wa.me/{wa_num(pre['whatsapp'])}?text={quote(msg)}"}


# ---------- 12. acesso + passo a passo ----------
ACESSO_PADRAO = ("Olá, {PRIMEIRO_NOME}! Seu acesso à Imobi360 da LUH Imóveis está pronto.\nLink: {LINK_DO_SISTEMA}\nLogin: {EMAIL}\n"
                 "Senha provisória: {SENHA_PROVISORIA} (válida por 48h)\nPasso a passo do primeiro acesso: {LINK_DO_PASSO_A_PASSO}\nQualquer dúvida, fale com {NOME_GERENTE}.")
PASSOS = [("Abra o link", "Abra o link da Imobi360 no celular."),
          ("Instale o app", "Android: baixe o app pelo link da versão atual (ou adicione à tela inicial). iPhone: no Safari, toque em Compartilhar → \"Adicionar à Tela de Início\"."),
          ("Entre", "Entre com o seu e-mail e a senha provisória."), ("Nova senha", "Crie a sua nova senha."),
          ("Complete o cadastro", "Complete o seu cadastro (dados pessoais, endereço, CRECI, chave Pix) e aceite os termos."),
          ("Aguarde a aprovação", "Aguarde a aprovação do seu gerente (você será avisado por notificação)."),
          ("Notificações", "Permita as notificações quando o app pedir, para receber leads, plantões e avisos."),
          ("Opcional", "Ative \"Manter conectado\" e o login por biometria em Configurações.")]


async def acesso_msg():
    return ((await db.settings.find_one({"id": "acesso_msg"}, {"_id": 0})) or {}).get("mensagem") or ACESSO_PADRAO


class MsgIn(BaseModel):
    mensagem: str


@router.get("/config/acesso-mensagem")
async def get_acesso_msg(user=Depends(get_current_user)):
    return {"mensagem": await acesso_msg(), "padrao": ACESSO_PADRAO}


@router.put("/config/acesso-mensagem")
async def put_acesso_msg(body: MsgIn, user=Depends(require("config.gerenciar"))):
    if "{SENHA_PROVISORIA}" not in body.mensagem or "{LINK_DO_SISTEMA}" not in body.mensagem:
        raise HTTPException(400, "A mensagem precisa conter {LINK_DO_SISTEMA} e {SENHA_PROVISORIA}")
    await db.settings.update_one({"id": "acesso_msg"}, {"$set": {"mensagem": body.mensagem}}, upsert=True)
    return {"ok": True}


@router.get("/public/passo-a-passo")
async def passo_a_passo():
    return {"passos": [{"titulo": t, "texto": x} for t, x in PASSOS], "link_sistema": BASE()}


@router.get("/public/passo-a-passo.pdf")
async def passo_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Passo a passo do primeiro acesso")
    st = getSampleStyleSheet()
    el = []
    c = await _empresa()
    if c.get("logo_id"):
        try:
            _, data, ct = await read_file(c["logo_id"])
            if "svg" not in (ct or ""):
                im = Image(io.BytesIO(data)); im._restrictSize(160, 60); el += [im, Spacer(1, 10)]
        except Exception:
            pass
    el += [Paragraph("Passo a passo do primeiro acesso – Imobi360 LUH Imóveis", st["Title"]), Paragraph(f"Link: {BASE()}", st["Normal"]), Spacer(1, 10)]
    for i, (t, x) in enumerate(PASSOS, 1):
        el += [Paragraph(f"<b>{i}. {escape(t)}</b>", st["Heading3"]), Paragraph(escape(x), st["Normal"]), Spacer(1, 6)]
    el.append(Paragraph(" · ".join(x for x in [c.get("nome") or "LUH Imóveis", c.get("telefone"), c.get("endereco") if isinstance(c.get("endereco"), str) else ""] if x), st["Normal"]))
    doc.build(el)
    return Response(content=buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'inline; filename="passo-a-passo-primeiro-acesso.pdf"'})


def status_acesso(u):
    env = u.get("acesso_envios") or []
    if u.get("must_change_password") or u.get("acesso_pendente"):
        if not env:
            return "Não enviado"
        return "Enviado – senha vencida" if u.get("temp_access_expires") and u["temp_access_expires"] < iso() else "Enviado"
    if not u.get("cadastro_completo"):
        return "Primeiro acesso feito"
    if u.get("pending") or u.get("cadastro_status") == "analise":
        return "Cadastro completo"
    return "Aprovado"


@router.get("/equipe/acessos")
async def acessos(user=Depends(require("usuarios.gerenciar"))):
    us = await db.users.find({"role": {"$ne": "ADMIN"}, "excluido": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "email": 1, "phone": 1, "role": 1, "must_change_password": 1, "acesso_pendente": 1, "temp_access_expires": 1,
                                                          "cadastro_completo": 1, "pending": 1, "cadastro_status": 1, "acesso_envios": 1}).sort("name", 1).to_list(2000)
    for u in us:
        u["status_acesso"] = status_acesso(u)
        u["ultimo_envio"] = (u.get("acesso_envios") or [None])[-1]
    return us


class EnvioAcessoIn(BaseModel):
    user_ids: list = []
    todos_pendentes: bool = False
    so_passo: bool = False


def _email_valido(e):
    return bool(e) and "@" in e and not e.endswith("@sem-email.local")


@router.post("/equipe/enviar-acesso")
async def enviar_acesso(body: EnvioAcessoIn, user=Depends(require("usuarios.gerenciar"))):
    q = {"role": {"$ne": "ADMIN"}, "active": True}
    us = await db.users.find({**q, **({} if body.todos_pendentes else {"id": {"$in": body.user_ids}})}, {"_id": 0}).to_list(2000)
    if body.todos_pendentes:
        us = [u for u in us if status_acesso(u) in ("Não enviado", "Enviado", "Enviado – senha vencida")]
    if not us:
        raise HTTPException(400, "Nenhum corretor para enviar")
    tpl, out = await acesso_msg(), []
    passo = link_com_previa("/passo-a-passo", "Primeiro acesso – LUH Imóveis", "Passo a passo do primeiro acesso")
    sistema = link_com_previa("/login", "Imobi360 – LUH Imóveis")
    for u in us:
        ativo = status_acesso(u) not in ("Não enviado", "Enviado", "Enviado – senha vencida")
        g = await manager_of(u["id"])
        senha = None
        if not ativo and not body.so_passo:
            if not _email_valido(u.get("email")):
                out.append({"id": u["id"], "nome": u["name"], "erro": "sem e-mail cadastrado", "status": status_acesso(u)})
                continue
            senha = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789") for _ in range(6)) + "@" + str(secrets.randbelow(90) + 10)
            await db.users.update_one({"id": u["id"]}, {"$set": {"password_hash": hash_password(senha), "must_change_password": True, "acesso_pendente": False,
                                                                 "temp_access_expires": iso(now() + timedelta(hours=48))}})
            await revoke_sessions(u["id"], "senha_redefinida")
        rep = {"{PRIMEIRO_NOME}": u["name"].split(" ")[0].title(), "{LINK_DO_SISTEMA}": sistema, "{EMAIL}": u.get("email") or "", "{SENHA_PROVISORIA}": senha or "(use a sua senha atual)",
               "{LINK_DO_PASSO_A_PASSO}": passo, "{NOME_GERENTE}": (g or {}).get("name") or user["name"]}
        msg = tpl
        for k, v in rep.items():
            msg = msg.replace(k, v)
        if ativo or body.so_passo:
            msg = f"Olá, {rep['{PRIMEIRO_NOME}']}! Segue o passo a passo da Imobi360 da LUH Imóveis: {passo}"
        email_ok = False
        if _email_valido(u.get("email")):
            pars = [escape(x) for x in msg.split("\n")] + ["<b>Passo a passo do primeiro acesso</b>"] + [f"{i}. {escape(x)}" for i, (_, x) in enumerate(PASSOS, 1)]
            email_ok, _ = await send_email(to=u["email"], subject="Seu acesso à Imobi360 – LUH Imóveis", html=email_template("Seu acesso à Imobi360", pars, "Abrir a Imobi360", f"{BASE()}/login"))
        tel = only_digits(u.get("phone"))
        canais = (["e-mail"] if email_ok else []) + (["WhatsApp"] if len(tel) >= 10 else [])
        await db.users.update_one({"id": u["id"]}, {"$push": {"acesso_envios": {"data": iso(), "por": user["name"], "canais": canais, "com_senha": bool(senha)},
                                                              "historico": {"data": iso(), "usuario": user["name"], "descricao": f"Acesso/passo a passo enviado ({', '.join(canais) or 'sem canal'})"}}})
        out.append({"id": u["id"], "nome": u["name"], "email_ok": email_ok, "telefone": tel, "mensagem": msg, "com_senha": bool(senha), "acesso_ativo": ativo,
                    "whatsapp_url": f"https://wa.me/{wa_num(tel)}?text={quote(msg)}" if len(tel) >= 10 else None, "status": status_acesso(await db.users.find_one({"id": u["id"]}, {"_id": 0}))})
    await audit(user, "equipe.envio_acesso", "user", ",".join(x["id"] for x in out), {"qtd": len(out)})
    if body.todos_pendentes or len(out) > 1:
        sem = [x["nome"] for x in out if x.get("erro") or not x.get("telefone")]
        txt = f"{sum(1 for x in out if not x.get('erro'))} corretor(es) receberam o acesso: {sum(1 for x in out if x.get('email_ok'))} por e-mail, {sum(1 for x in out if x.get('whatsapp_url'))} com WhatsApp pronto." + (f" Sem e-mail/telefone: {', '.join(sem)}." if sem else "")
        await notify("equipe.envio_acesso", "Resumo do envio de acessos", txt, None, extra_users=[await admin_principal_id()], link="/equipe", admins=False)
    return out
