"""Captação (Etapa 1): entrada comum dos canais Meta/WhatsApp, mapeamento de origem, Triagem SDR, status das integrações e webhook oficial da Meta."""
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

import tenant
from core import db, iso, now, new_id, notify, require, audit
from routes_leads import require_any

router = APIRouter()
CANAIS = {"link": "WhatsApp – Link de contato", "lead_ads": "Anúncio Meta – Formulário", "direct": "Instagram – Direct", "central": "WhatsApp – Número central", "site": "Site da imobiliária"}
TIPOS_MAP = {"formulario": "Formulário de anúncio", "campanha": "Campanha", "anuncio": "Anúncio", "link": "Link de contato", "codigo": "Código de campanha (número central)"}
GESTAO = ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"]


def hist(user, d):
    return {"data": iso(), "usuario": user["name"] if user else "Captação", "descricao": d}


async def cfg():
    d = await db.settings.find_one({"id": "captacao_cfg"}, {"_id": 0}) or {}
    if not d.get("verify_token"):
        d["verify_token"] = secrets.token_urlsafe(24)
        await db.settings.update_one({"id": "captacao_cfg"}, {"$set": {"verify_token": d["verify_token"]}}, upsert=True)
    return {"triagem_min": int(d.get("triagem_min") or 15), "numero_central": d.get("numero_central") or "", "verify_token": d["verify_token"]}


async def _log(canal, tipo, texto, extra=None):
    await db.captacao_log.insert_one({"id": new_id(), "em": iso(), "canal": canal, "tipo": tipo, "texto": texto[:500], **(extra or {})})


async def garantir_origens():
    from routes_origens import garantir_origem
    for o in CANAIS.values():
        await garantir_origem(o)


def _tel(v):
    t = re.sub(r"\D", "", str(v or ""))
    return t[2:] if t.startswith("55") and len(t) in (12, 13) else t


async def achar_existente(tel, ig_id):
    so_teste = {"teste": True} if tenant.modo_teste.get() else {}  # simulação nunca mexe em lead real
    if ig_id:
        ex = await db.leads.find_one({"instagram.id": ig_id, **so_teste}, {"_id": 0}, sort=[("created_at", -1)])
        if ex:
            return ex
    if len(tel) >= 10:  # mesmo critério do Conferir: últimos 11 dígitos
        return await db.leads.find_one({"telefone": {"$regex": re.escape(tel[-11:]) + "$"}, **so_teste}, {"_id": 0}, sort=[("created_at", -1)])
    return None


async def achar_mapeamento(canal, d):
    for tipo in ("formulario", "anuncio", "campanha", "link", "codigo"):
        v = d.get(tipo)
        chave = (v.get("id") or v.get("nome")) if isinstance(v, dict) else v
        if not chave:
            continue
        m = await db.origem_mapeamentos.find_one({"tipo": tipo, "chave": str(chave).strip().lower(), "ativo": True, "canal": {"$in": [canal, "qualquer"]}}, {"_id": 0})
        if m:
            return m
    return None


async def sdrs():
    return [u["id"] async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": "SDR"}, {"_id": 0, "id": 1})]


async def gerentes():
    return [u["id"] async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": GESTAO}}, {"_id": 0, "id": 1})]


def _quem(ld):
    ig = (ld.get("instagram") or {}).get("usuario")
    return ld["nome"] + (f" (@{ig})" if ig else "")


async def para_triagem(ld, canal_nome):
    s = await sdrs()
    tr = {"status": "aguardando", "desde": iso(), "por_id": None, "por_nome": None, "gerentes_avisados_em": None if s else iso(), "sem_sdr": not s}
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"status": "triagem", "triagem": tr}, "$push": {"historico": hist(None, "Enviado para a TRIAGEM SDR – AGUARDANDO DISTRIBUIÇÃO (sem produto/origem definida)")}})
    await notify("triagem.nova", "Triagem – novo lead sem produto/origem", f"Novo lead sem produto/origem definida: {_quem(ld)} – {canal_nome}. Fazer triagem.",
                 None, extra_users=s or await gerentes(), admins=False, link="/triagem", critico=True)


async def entrada(canal, d, user=None):
    """Entrada comum de todos os canais: não duplica, aplica o mapeamento e envia para a roleta ou para a Triagem SDR."""
    nome_canal = CANAIS[canal]
    tel, ig = _tel(d.get("telefone")), (d.get("instagram") or {})
    contato = {"em": iso(), "canal": nome_canal, "mensagem": (d.get("mensagem") or "")[:2000],
               **{k: d[k] for k in ("campanha", "anuncio", "formulario", "link", "codigo") if d.get(k)}}
    ex = await achar_existente(tel, ig.get("id"))
    if ex:
        await db.leads.update_one({"id": ex["id"]}, {"$push": {"contatos": contato, "historico": hist(user, f"Voltou a fazer contato pelo {nome_canal}" + (f": {contato['mensagem'][:200]}" if contato["mensagem"] else ""))}})
        alvo = [ex["corretor_id"]] if ex.get("corretor_id") else ([ex["triagem"]["por_id"]] if (ex.get("triagem") or {}).get("por_id") else await sdrs() or await gerentes())
        await notify("lead.voltou", "Cliente voltou a fazer contato", f"{_quem(ex)} voltou a fazer contato pelo {nome_canal}.", None, extra_users=alvo, admins=False, link=f"/leads?lead={ex['id']}")
        await _log(canal, "duplicado", f"Contato de {ex['nome']} registrado no lead existente")
        return {"lead_id": ex["id"], "duplicado": True}
    mp = None if d.get("produto_id") else await achar_mapeamento(canal, d)
    pid = d.get("produto_id") or (mp or {}).get("produto_id")
    from routes_leads import produtos
    prod = next((p for p in await produtos() if p["id"] == pid), None) if pid else None
    from interesses import interesse_do_produto, selo
    nome = (d.get("nome") or "").strip().upper() or (f"@{ig['usuario']}".upper() if ig.get("usuario") else "CONTATO SEM NOME")
    from routes_origens import garantir_origem
    ld = {"id": new_id(), "nome": nome, "email": (d.get("email") or "").strip().lower(), "telefone": tel if len(tel) >= 10 else "",
          "sem_telefone": len(tel) < 10, "interesse": selo(await interesse_do_produto(prod["id"])) if prod else None,
          "produto": {"id": prod["id"], "nome": prod["nome"], "imovel_id": None, "imovel_nome": None} if prod else {"id": None, "nome": "A definir (triagem)", "imovel_id": None, "imovel_nome": None},
          "origem": await garantir_origem(nome_canal), "status": "novo", "corretor_id": None, "corretor_nome": None, "crm_etapa": "novo", "encerrado": None,
          "captacao": {"canal": canal, **{k: d[k] for k in ("campanha", "anuncio", "formulario", "link", "codigo", "respostas") if d.get(k)},
                       "mensagem": contato["mensagem"], "mapeamento_id": (mp or {}).get("id")},
          "instagram": {"id": ig.get("id"), "usuario": ig.get("usuario"), "nome": ig.get("nome")} if ig.get("id") else None,
          "primeiro_contato": {"em": iso(), "canal": nome_canal}, "contatos": [contato],
          "created_by": (user or {}).get("id"), "created_at": iso(), "observacoes": [],
          "historico": [hist(user, f"Lead criado automaticamente – origem {nome_canal}" + (f" (mapeamento: {mp['nome']} → {prod['nome']})" if mp and prod else ""))]}
    await db.leads.insert_one(dict(ld))
    await _log(canal, "lead", f"Lead criado: {nome}" + (f" → {prod['nome']}" if prod else " → Triagem SDR"))
    if not prod:
        await para_triagem(ld, nome_canal)
        return {"lead_id": ld["id"], "triagem": True}
    return {"lead_id": ld["id"], **await _roleta(ld)}


async def _roleta(ld, user=None):
    from routes_sdr import roleta_do_produto, enviar_para_roleta
    r = await roleta_do_produto(ld["produto"]["id"])
    if r and tenant.modo_teste.get() and not r.get("teste"):  # lead de TESTE nunca mexe na vez da roleta real
        await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": hist(user, f"Simulação: iria para a roleta {r['nome']} (roleta real não alterada)")}})
        return {"roleta": f"{r['nome']} (simulação – não distribuído)", "ofertado_a": None}
    m = await enviar_para_roleta(ld, r, user) if r else None
    if not r:
        from roleta_plantao import avisar_aguardando
        await avisar_aguardando(ld)
    return {"roleta": (r or {}).get("nome"), "ofertado_a": (m or {}).get("nome")}


# ---------- Triagem SDR ----------
def _gestor(user):
    return user["role"] in GESTAO


@router.get("/triagem")
async def fila(user=Depends(require("triagem.atuar"))):
    out = []
    async for ld in db.leads.find({"status": "triagem", "triagem.status": {"$in": ["aguardando", "em_triagem"]}}, {"_id": 0, "historico": 0}).sort("triagem.desde", 1):
        out.append({"id": ld["id"], "nome": ld["nome"], "telefone": ld.get("telefone"), "instagram": ld.get("instagram"), "origem": ld.get("origem"),
                    "captacao": ld.get("captacao"), "contatos": ld.get("contatos") or [], "triagem": ld["triagem"], "teste": ld.get("teste"),
                    "espera_min": int((now() - datetime.fromisoformat(ld["triagem"]["desde"])).total_seconds() // 60),
                    "minha": ld["triagem"].get("por_id") == user["id"]})
    return {"leads": out, "quantidade": len(out), "mais_antigo_min": max((x["espera_min"] for x in out), default=0), "sem_sdr": not await sdrs()}


async def _lead_triagem(lid, user, abrir=False):
    ld = await db.leads.find_one({"id": lid, "status": "triagem"}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Lead não está na triagem")
    tr = ld["triagem"]
    if tr.get("por_id") and tr["por_id"] != user["id"] and not _gestor(user) and not await _trava_vencida(tr):
        raise HTTPException(409, f"Em triagem por {tr['por_nome']}")
    return ld


async def _trava_vencida(tr):
    """A triagem aberta sem ação volta para a fila depois do mesmo prazo do aviso aos gerentes."""
    return (tr.get("aberta_em") or "") <= iso(now() - timedelta(minutes=(await cfg())["triagem_min"]))


@router.post("/triagem/{lid}/abrir")
async def abrir(lid: str, user=Depends(require("triagem.atuar"))):
    ld = await _lead_triagem(lid, user)
    tr = ld["triagem"]
    if not tr.get("por_id") or (tr["por_id"] != user["id"] and await _trava_vencida(tr)):  # o primeiro que abrir fica com a triagem
        r = await db.leads.update_one({"id": lid, "triagem.por_id": tr.get("por_id")}, {"$set": {"triagem.status": "em_triagem", "triagem.por_id": user["id"], "triagem.por_nome": user["name"], "triagem.aberta_em": iso()},
                                                                           "$push": {"historico": hist(user, f"Triagem aberta por {user['name']}")}})
        if not r.modified_count:
            ld = await _lead_triagem(lid, user)
    return await db.leads.find_one({"id": lid}, {"_id": 0})


@router.post("/triagem/{lid}/liberar")
async def liberar(lid: str, user=Depends(require("triagem.atuar"))):
    r = await db.leads.update_one({"id": lid, "status": "triagem", "triagem.por_id": user["id"]}, {"$set": {"triagem.status": "aguardando", "triagem.por_id": None, "triagem.por_nome": None, "triagem.aberta_em": None},
                                                                                              "$push": {"historico": hist(user, f"Triagem liberada por {user['name']}")}})
    if not r.modified_count:
        raise HTTPException(404, "Triagem não está com você")
    return {"ok": True}


class AcaoIn(BaseModel):
    acao: str
    produto_id: str = ""
    corretor_id: str = ""
    motivo: str = ""
    criar_mapeamento: bool = False


async def _resolver(lid, user, destino, sets=None, texto=""):
    await db.leads.update_one({"id": lid}, {"$set": {"triagem.status": "descartada" if destino == "descartado" else "resolvida", "triagem.destino": destino, "triagem.acao_em": iso(),
                                                     "triagem.acao_por_id": user["id"], "triagem.acao_por_nome": user["name"], **(sets or {})},
                                            "$push": {"historico": hist(user, texto)}})


@router.post("/triagem/{lid}/acao")
async def acao(lid: str, body: AcaoIn, user=Depends(require("triagem.atuar"))):
    ld = await _lead_triagem(lid, user)
    if body.acao == "atender":
        await _resolver(lid, user, "atender", {"status": "atribuido", "corretor_id": user["id"], "corretor_nome": user["name"], "atribuido_em": iso(), "visto": True}, f"Triagem: {user['name']} assumiu o atendimento")
        from routes_crm import iniciar_timer
        await iniciar_timer(lid)
        return {"ok": True}
    if body.acao == "descartar":
        if not body.motivo.strip():
            raise HTTPException(400, "Informe o motivo do descarte")
        await _resolver(lid, user, "descartado", {"status": "perdido", "motivo_perda": body.motivo.strip(), "encerrado": {"em": iso(), "por_id": user["id"], "por_nome": user["name"], "motivo": body.motivo.strip()}},
                        f"Triagem: descartado – motivo: {body.motivo.strip()}")
        return {"ok": True}
    if body.acao == "roleta":
        from routes_leads import produtos
        prod = next((p for p in await produtos() if p["id"] == body.produto_id), None)
        if not prod:
            raise HTTPException(400, "Escolha o produto/interesse")
        mp = None
        if body.criar_mapeamento:
            mp = await _mapear_da_triagem(ld, prod, user)
        from interesses import interesse_do_produto, selo
        produto = {"id": prod["id"], "nome": prod["nome"], "imovel_id": None, "imovel_nome": None}
        await _resolver(lid, user, "roleta", {"status": "novo", "produto": produto, "interesse": selo(await interesse_do_produto(prod["id"]))},
                        f"Triagem: produto definido ({prod['nome']}) e enviado para a roleta" + (f" · mapeamento criado: {mp['nome']}" if mp else ""))
        return {"ok": True, "mapeamento": mp, **await _roleta(await db.leads.find_one({"id": lid}, {"_id": 0}), user)}
    if body.acao == "corretor":
        c = await db.users.find_one({"id": body.corretor_id, "active": True}, {"_id": 0, "name": 1})
        if not c:
            raise HTTPException(400, "Escolha o corretor")
        if not ld["produto"].get("id"):
            if not body.produto_id:
                raise HTTPException(400, "Escolha também o produto/interesse do lead")
            from routes_leads import produtos
            prod = next((p for p in await produtos() if p["id"] == body.produto_id), None)
            if not prod:
                raise HTTPException(400, "Produto inválido")
            from interesses import interesse_do_produto, selo
            await db.leads.update_one({"id": lid}, {"$set": {"produto": {"id": prod["id"], "nome": prod["nome"], "imovel_id": None, "imovel_nome": None}, "interesse": selo(await interesse_do_produto(prod["id"]))}})
        await db.leads.update_one({"id": lid}, {"$set": {"status": "novo"}})
        from routes_leads import atribuir, AtribuirIn
        try:
            await atribuir(AtribuirIn(lead_ids=[lid], corretor_id=body.corretor_id, confirmar_excecao=True), user)
        except HTTPException:
            await db.leads.update_one({"id": lid}, {"$set": {"status": "triagem"}})
            raise
        await _resolver(lid, user, "corretor", None, f"Triagem: encaminhado para {c['name']}")
        await notify("lead.atribuido", "Lead encaminhado para você", f"{ld['nome']} ({ld.get('origem')}) foi encaminhado pela triagem.", None, extra_users=[body.corretor_id], admins=False, link="/leads")
        return {"ok": True}
    raise HTTPException(400, "Ação inválida")


async def triagem_tick():
    """15 min (parâmetro) sem ação do SDR → avisa os gerentes uma vez (leads reais; depois os de TESTE, só para usuários TESTE)."""
    await _triagem_tick()
    t1, t2 = tenant.modo_teste.set(True), tenant.ver_teste.set(True)
    try:
        await _triagem_tick(teste=True)
    finally:
        tenant.modo_teste.reset(t1)
        tenant.ver_teste.reset(t2)


async def _triagem_tick(teste=False):
    lim = iso(now() - timedelta(minutes=(await cfg())["triagem_min"]))
    async for ld in db.leads.find({**({"teste": True} if teste else {}), "status": "triagem", "triagem.status": {"$in": ["aguardando", "em_triagem"]}, "triagem.gerentes_avisados_em": None, "triagem.desde": {"$lte": lim}}, {"_id": 0, "id": 1, "nome": 1, "origem": 1, "instagram": 1, "teste": 1}):
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"triagem.gerentes_avisados_em": iso()}})
        await notify("triagem.atrasada", "Triagem sem ação", f"Lead {_quem(ld)} ({ld.get('origem')}) aguarda triagem há mais de {(await cfg())['triagem_min']} min sem ação do SDR.",
                     None, extra_users=await gerentes(), admins=False, link="/triagem", critico=True)


# ---------- Mapeamento de origem ----------
class MapIn(BaseModel):
    canal: str = "qualquer"
    tipo: str
    chave: str
    nome: str = ""
    produto_id: str
    ativo: bool = True


async def _map_doc(b: MapIn):
    if b.tipo not in TIPOS_MAP or (b.canal not in CANAIS and b.canal != "qualquer"):
        raise HTTPException(400, "Tipo ou canal inválido")
    from routes_leads import produtos
    prod = next((p for p in await produtos() if p["id"] == b.produto_id), None)
    if not prod or not b.chave.strip():
        raise HTTPException(400, "Informe a identificação da origem e o produto/interesse")
    return {"canal": b.canal, "tipo": b.tipo, "chave": b.chave.strip().lower(), "nome": b.nome.strip() or b.chave.strip(), "produto_id": prod["id"], "produto_nome": prod["nome"], "ativo": b.ativo}


async def _repetido(doc, mid=None):
    if await db.origem_mapeamentos.find_one({"tipo": doc["tipo"], "chave": doc["chave"], "canal": doc["canal"], **({"id": {"$ne": mid}} if mid else {})}, {"_id": 1}):
        raise HTTPException(409, "Já existe mapeamento para esta origem")


async def _mapear_da_triagem(ld, prod, user):
    if "triagem.mapear" not in user["permissions"] and "captacao.mapeamento" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão para criar mapeamento")
    c = ld.get("captacao") or {}
    tipo = next((t for t in ("formulario", "anuncio", "campanha", "link", "codigo") if c.get(t)), None)
    if not tipo:
        raise HTTPException(400, "Esta entrada não tem formulário, anúncio, campanha, link ou código para mapear")
    v = c[tipo]
    chave, nome = ((v.get("id") or v.get("nome")), (v.get("nome") or v.get("id"))) if isinstance(v, dict) else (v, v)
    doc = await _map_doc(MapIn(canal=c.get("canal") or "qualquer", tipo=tipo, chave=str(chave), nome=str(nome), produto_id=prod["id"]))
    await _repetido(doc)
    doc.update(id=new_id(), created_at=iso(), created_by=user["id"], created_by_nome=user["name"], via="triagem")
    await db.origem_mapeamentos.insert_one(dict(doc))
    await audit(user, "captacao.mapeamento", "mapeamento", doc["id"], {"nome": doc["nome"], "produto": doc["produto_nome"], "via": "triagem"})
    return {k: v for k, v in doc.items() if k != "_id"}


@router.get("/captacao/mapeamentos")
async def listar_map(user=Depends(require_any("captacao.mapeamento", "triagem.mapear"))):
    return {"itens": await db.origem_mapeamentos.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000), "tipos": TIPOS_MAP, "canais": CANAIS}


@router.post("/captacao/mapeamentos")
async def criar_map(body: MapIn, user=Depends(require("captacao.mapeamento"))):
    doc = await _map_doc(body)
    await _repetido(doc)
    doc.update(id=new_id(), created_at=iso(), created_by=user["id"], created_by_nome=user["name"])
    await db.origem_mapeamentos.insert_one(dict(doc))
    await audit(user, "captacao.mapeamento", "mapeamento", doc["id"], {"nome": doc["nome"], "produto": doc["produto_nome"]})
    return {k: v for k, v in doc.items() if k != "_id"}


@router.put("/captacao/mapeamentos/{mid}")
async def editar_map(mid: str, body: MapIn, user=Depends(require("captacao.mapeamento"))):
    doc = await _map_doc(body)
    await _repetido(doc, mid)
    r = await db.origem_mapeamentos.update_one({"id": mid}, {"$set": {**doc, "updated_at": iso()}})
    if not r.matched_count:
        raise HTTPException(404, "Mapeamento não encontrado")
    return {"ok": True}


@router.delete("/captacao/mapeamentos/{mid}")
async def excluir_map(mid: str, user=Depends(require("captacao.mapeamento"))):
    m = await db.origem_mapeamentos.find_one({"id": mid}, {"_id": 0})
    if not m:
        raise HTTPException(404, "Mapeamento não encontrado")
    await db.origem_mapeamentos.delete_one({"id": mid})
    await audit(user, "captacao.mapeamento_excluido", "mapeamento", mid, {"nome": m["nome"], "produto": m["produto_nome"]})
    return {"ok": True}


# ---------- Status das integrações, configuração e teste ----------
def _meta_cred():
    return {"app_secret": bool(os.environ.get("META_APP_SECRET")), "page_token": bool(os.environ.get("META_PAGE_ACCESS_TOKEN")), "ig_token": bool(os.environ.get("META_IG_ACCESS_TOKEN"))}


def _conexao(canal):
    c = _meta_cred()
    if canal == "site":
        return None, "Formulário do site da imobiliária (não depende da Meta)"
    if canal == "link":
        return None, "Links de contato (não depende da Meta) – veja a tela Links de contato"
    if canal == "lead_ads":
        return (c["app_secret"] and c["page_token"]), ("Credenciais configuradas" if c["app_secret"] and c["page_token"] else "Falta configurar META_APP_SECRET e META_PAGE_ACCESS_TOKEN (Etapa 3)")
    if canal == "direct":
        return (c["app_secret"] and c["ig_token"]), ("Credenciais configuradas" if c["app_secret"] and c["ig_token"] else "Falta configurar META_APP_SECRET e META_IG_ACCESS_TOKEN (Etapa 4)")
    return False, "Etapa 5 – depende da verificação da coexistência"


@router.get("/captacao/status")
async def status(user=Depends(require("captacao.integracoes"))):
    c = await cfg()
    base = os.environ["APP_PUBLIC_URL"].rstrip("/")
    out = []
    for k, nome in CANAIS.items():
        ok, det = _conexao(k)
        if k == "link":
            n = await db.links_contato.count_documents({"ativo": True})
            ok = bool(n and c["numero_central"])
            det = f"{n} link(s) ativo(s)" + ("" if c["numero_central"] else " · falta cadastrar o número central (abaixo)")
        ult = await db.leads.find_one({"origem": nome, "teste": {"$ne": True}}, {"_id": 0, "created_at": 1}, sort=[("created_at", -1)])
        out.append({"canal": k, "nome": nome, "conectado": ok, "detalhe": det, "ultimo_lead_em": (ult or {}).get("created_at"),
                    "ultima_mensagem_em": ((await db.captacao_log.find_one({"canal": k, "tipo": {"$in": ["webhook", "lead", "duplicado"]}}, {"_id": 0, "em": 1}, sort=[("em", -1)])) or {}).get("em"),
                    "erros": await db.captacao_log.find({"canal": k, "tipo": "erro"}, {"_id": 0}).sort("em", -1).to_list(5),
                    "leads_30d": await db.leads.count_documents({"origem": nome, "teste": {"$ne": True}, "created_at": {"$gte": iso(now() - timedelta(days=30))}})})
    return {"canais": out, "webhook_url": f"{base}/api/meta/webhook", "exclusao_url": f"{base}/api/meta/exclusao-dados", "privacidade_url": f"{base}/privacidade",
            "verify_token": c["verify_token"] if user["role"] == "ADMIN" else None, "credenciais": _meta_cred(), "triagem_min": c["triagem_min"], "numero_central": c["numero_central"],
            "log": await db.captacao_log.find({}, {"_id": 0}).sort("em", -1).to_list(30)}


class CfgIn(BaseModel):
    triagem_min: int = 15
    numero_central: str = ""


@router.put("/captacao/config")
async def salvar_cfg(body: CfgIn, user=Depends(require("captacao.integracoes"))):
    await db.settings.update_one({"id": "captacao_cfg"}, {"$set": {"triagem_min": max(5, min(body.triagem_min, 240)), "numero_central": _tel(body.numero_central)}}, upsert=True)
    return {"ok": True}


class TesteIn(BaseModel):
    simular: bool = False
    nome: str = ""
    telefone: str = ""
    produto_id: str = ""
    formulario: str = ""


@router.post("/captacao/testar/{canal}")
async def testar(canal: str, body: TesteIn, user=Depends(require("captacao.integracoes"))):
    if canal not in CANAIS:
        raise HTTPException(404, "Canal inválido")
    ok, det = _conexao(canal)
    if canal in ("lead_ads", "direct") and ok:
        import httpx
        tok = os.environ.get("META_PAGE_ACCESS_TOKEN" if canal == "lead_ads" else "META_IG_ACCESS_TOKEN")
        host = "graph.facebook.com" if canal == "lead_ads" else "graph.instagram.com"
        try:
            async with httpx.AsyncClient(timeout=15) as cl:
                r = await cl.get(f"https://{host}/me", params={"access_token": tok, "fields": "id,name" if canal == "lead_ads" else "user_id,username"})
            ok, det = r.status_code == 200, ("Meta respondeu: " + json.dumps(r.json(), ensure_ascii=False)[:200])
        except Exception as e:  # noqa: BLE001
            ok, det = False, f"Falha ao falar com a Meta: {e}"
        if not ok:
            await _log(canal, "erro", det)
    res = None
    if body.simular:  # lead de TESTE pela entrada comum: só usuários TESTE são avisados
        tok_t, tok_v = tenant.modo_teste.set(True), tenant.ver_teste.set(True)
        try:
            d = {"nome": body.nome or f"TESTE {CANAIS[canal]}", "telefone": body.telefone, "mensagem": "Mensagem de teste da tela Integrações",
                 **({"formulario": {"id": body.formulario, "nome": body.formulario}} if body.formulario else {}), **({"produto_id": body.produto_id} if body.produto_id else {})}
            if canal == "direct" and not body.telefone:
                d["instagram"] = {"id": f"teste_{new_id()[:8]}", "usuario": "teste_instagram"}
            res = await entrada(canal, d, user)
        finally:
            tenant.modo_teste.reset(tok_t)
            tenant.ver_teste.reset(tok_v)
    await _log(canal, "teste", f"Teste por {user['name']}: {det}" + (" · lead de TESTE criado" if res else ""))
    return {"conectado": ok, "detalhe": det, "simulacao": res}


@router.get("/relatorios/triagem")
async def metricas(dias: int = 30, user=Depends(require_any("painel.diretor", "relatorios.ver", "triagem.atuar", "captacao.integracoes"))):
    ini = iso(now() - timedelta(days=max(1, min(dias, 366))))
    q = {"triagem": {"$type": "object"}, "teste": {"$ne": True}, "triagem.desde": {"$gte": ini}}
    tot, destinos, tempos, abertos = 0, {}, [], 0
    async for ld in db.leads.find(q, {"_id": 0, "triagem": 1}):
        tot += 1
        t = ld["triagem"]
        if t.get("destino"):
            destinos[t["destino"]] = destinos.get(t["destino"], 0) + 1
            tempos.append((datetime.fromisoformat(t["acao_em"]) - datetime.fromisoformat(t["desde"])).total_seconds() / 60)
        else:
            abertos += 1
    return {"quantidade": tot, "aguardando": abertos, "destinos": destinos, "tempo_medio_min": round(sum(tempos) / len(tempos)) if tempos else None}


# ---------- Webhook oficial da Meta (verificação + recebimento) e exclusão de dados ----------
@router.get("/meta/webhook")
async def meta_verificar(request: Request):
    p = request.query_params
    if p.get("hub.mode") == "subscribe" and p.get("hub.verify_token") == (await cfg())["verify_token"]:
        await _log("meta", "webhook", "Webhook verificado pela Meta")
        return Response(p.get("hub.challenge", ""), media_type="text/plain")
    raise HTTPException(403, "Token de verificação inválido")


@router.post("/meta/webhook")
async def meta_receber(request: Request):
    corpo = await request.body()
    seg = os.environ.get("META_APP_SECRET")
    assinatura = request.headers.get("X-Hub-Signature-256", "")
    if not seg or not hmac.compare_digest(assinatura, "sha256=" + hmac.new(seg.encode(), corpo, hashlib.sha256).hexdigest()):
        await _log("meta", "erro", "Webhook recusado: assinatura inválida ou META_APP_SECRET não configurado")
        raise HTTPException(401, "Assinatura inválida")
    try:
        dados = json.loads(corpo or b"{}")
    except ValueError:
        raise HTTPException(400, "Corpo inválido")
    canal = "direct" if dados.get("object") == "instagram" else "lead_ads" if dados.get("object") == "page" else "meta"
    await db.meta_eventos.insert_one({"id": new_id(), "em": iso(), "canal": canal, "payload": dados, "processado": False})  # processamento: Etapas 3 e 4
    await _log(canal, "webhook", f"Evento recebido ({dados.get('object')})")
    return {"ok": True}


def _signed_request(sr, seg):
    if "." not in sr:
        raise HTTPException(400, "signed_request inválido")
    s, p = sr.split(".", 1)
    pad = lambda x: x + "=" * (-len(x) % 4)  # noqa: E731
    if not hmac.compare_digest(base64.urlsafe_b64decode(pad(s)), hmac.new(seg.encode(), p.encode(), hashlib.sha256).digest()):
        raise HTTPException(400, "signed_request inválido")
    try:
        return json.loads(base64.urlsafe_b64decode(pad(p)))
    except ValueError:
        raise HTTPException(400, "signed_request inválido")


@router.post("/meta/exclusao-dados")
async def meta_exclusao(request: Request):
    """Pedido de exclusão de dados enviado pela Meta (LGPD): apaga as mensagens/identificador do Instagram e registra."""
    seg = os.environ.get("META_APP_SECRET")
    if not seg:
        raise HTTPException(503, "Integração Meta não configurada")
    f = await request.form()
    dados = _signed_request(f.get("signed_request", ""), seg)
    uid, cod = str(dados.get("user_id") or ""), new_id()[:12]
    n = 0
    async for ld in db.leads.find({"instagram.id": uid}, {"_id": 0, "id": 1}):
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"instagram": {"id": None, "usuario": None, "nome": None, "excluido_meta_em": iso()}, "contatos": [], "captacao.mensagem": "", "conversa_direct": []},
                                                     "$push": {"historico": hist(None, f"Dados do Instagram excluídos a pedido da Meta (código {cod})")}})
        n += 1
    await db.lgpd_exclusoes_meta.insert_one({"id": new_id(), "codigo": cod, "em": iso(), "meta_user_id": uid, "leads": n})
    base = os.environ["APP_PUBLIC_URL"].rstrip("/")
    return {"url": f"{base}/api/meta/exclusao-dados/{cod}", "confirmation_code": cod}


@router.get("/meta/exclusao-dados/{cod}")
async def meta_exclusao_status(cod: str):
    d = await db.lgpd_exclusoes_meta.find_one({"codigo": cod}, {"_id": 0, "codigo": 1, "em": 1})
    if not d:
        raise HTTPException(404, "Código não encontrado")
    return {"codigo": d["codigo"], "status": "Dados excluídos", "em": d["em"]}


@router.get("/triagem/corretores")
async def triagem_corretores(produto_id: str = "", user=Depends(require("triagem.atuar"))):
    from routes_sdr import _corretores_scope, _atende
    us = await db.users.find({**await _corretores_scope(user), **({"teste": True} if tenant.modo_teste.get() else {})}, {"_id": 0, "id": 1, "name": 1, "produto": 1}).sort("name", 1).to_list(2000)
    return [{"id": u["id"], "name": u["name"], "atende": _atende(u, produto_id) if produto_id else True} for u in us]
