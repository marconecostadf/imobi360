import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import (db, iso, now, new_id, get_current_user, require, audit, notify, visible_owner_ids, manager_of,
                  only_digits, valid_cpf, subordinate_ids, logger)
from dados_distribuicao import DadosLead, gravar, preparar

router = APIRouter()
from zoneinfo import ZoneInfo  # noqa: E402
TZ_SP = ZoneInfo("America/Sao_Paulo")

LEAD_STATUS = ["novo", "atribuido", "em_atendimento", "agendado", "convertido", "perdido", "vencido"]
AG_STATUS = ["agendado", "confirmado", "visitou", "no_show", "remarcado", "cancelado"]
AG_TIPOS = ["ligacao", "visita", "reuniao", "retorno"]
AG_LABEL = {"agendado": "Agendado", "confirmado": "Confirmado", "visitou": "Visitou", "no_show": "Não compareceu", "remarcado": "Remarcou", "cancelado": "Cancelado"}
TIPO_LABEL = {"ligacao": "Ligação", "visita": "Visita ao loteamento", "reuniao": "Reunião", "retorno": "Retorno"}
IMOVEIS = {"id": "imoveis", "nome": "Imóveis de terceiros"}


from core import require_any  # noqa: E402,F401 (mantido aqui: outros módulos importam de routes_leads)


def to_utc(s):
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(400, "Informe uma data válida (dd/mm/aaaa) e a hora no formato hh:mm")
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()


def hist(user, descricao):
    return {"data": iso(), "usuario": user["name"] if user else "Sistema", "descricao": descricao}


# ---------- produtos & cadastro do corretor ----------
async def produtos():
    ls = await db.loteamentos.find({"$or": [{"parent_id": None}, {"parent_id": {"$exists": False}}, {"parent_id": ""}], "desativado": {"$in": [None, False]}}, {"_id": 0, "id": 1, "nome": 1}).collation({"locale": "pt", "strength": 1}).sort("nome", 1).to_list(200)
    return ls + [IMOVEIS]


@router.get("/produtos")
async def list_produtos(user=Depends(get_current_user)):
    return await produtos()


class Endereco(BaseModel):
    cep: str = ""
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    cidade: str = ""
    uf: str = ""


class Produto(BaseModel):
    modo: str = "todos"
    itens: list = []


class CadastroIn(BaseModel):
    name: str
    cpf: str
    birth_date: str
    phone: Optional[str] = None
    creci: str = ""
    endereco: Endereco
    produto: Produto
    email: Optional[str] = None
    perfil_atendimento: Optional[list] = None
    pix: Optional[dict] = None
    aceite_termos: bool = False
    notif_horario: Optional[dict] = None


async def _cadastro(uid, body: CadastroIn, exigir_creci=True):
    if not body.name.strip():
        raise HTTPException(400, "Informe o nome")
    if not valid_cpf(body.cpf):
        raise HTTPException(400, "CPF inválido")
    cpf = only_digits(body.cpf)
    from contas_vinculadas import checar
    atual = await db.users.find_one({"id": uid}, {"_id": 0, "role": 1, "email": 1, "phone": 1}) if uid else None
    await checar(cpf, body.phone if body.phone is not None else (atual or {}).get("phone"), (atual or {}).get("email") or getattr(body, "email", "") or "",
                 (atual or {}).get("role") or getattr(body, "role", None), uid)
    creci = body.creci.strip().upper()
    if not creci and exigir_creci:
        raise HTTPException(400, "Informe o CRECI")
    if creci and await db.users.find_one({"creci": creci, "id": {"$ne": uid}, "excluido": {"$ne": True}}):
        raise HTTPException(400, "CRECI já cadastrado para outro usuário")
    if not body.birth_date:
        raise HTTPException(400, "Informe a data de nascimento")
    e = body.endereco
    if len(only_digits(e.cep)) != 8 or not all([e.logradouro, e.numero, e.bairro, e.cidade, e.uf]):
        raise HTTPException(400, "Endereço incompleto: CEP, logradouro, número, bairro, cidade e UF são obrigatórios")
    if body.produto.modo not in ("todos", "focado"):
        raise HTTPException(400, "Produto inválido")
    validos = {p["id"] for p in await produtos()}
    itens = [i for i in body.produto.itens if i in validos] if body.produto.modo == "focado" else []
    if body.produto.modo == "focado" and not itens:
        raise HTTPException(400, "Selecione ao menos um produto atendido")
    d = {"name": body.name.strip(), "cpf": cpf, "birth_date": body.birth_date, "creci": creci,
         "endereco": {**e.model_dump(), "cep": only_digits(e.cep)}, "produto": {"modo": body.produto.modo, "itens": itens}}
    if body.phone is not None:
        if len(only_digits(body.phone)) < 10:
            raise HTTPException(400, "Informe um WhatsApp válido com DDD")
        d["phone"] = only_digits(body.phone)
    return d


@router.put("/equipe/{uid}/cadastro")
async def editar_corretor(uid: str, body: CadastroIn, user=Depends(require("equipe.editar"))):
    if user["role"] != "ADMIN" and uid not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "Você só pode editar corretores da sua equipe")
    from routes_users import PixIn, pix_set
    alvo = await db.users.find_one({"id": uid}, {"_id": 0})
    if not alvo:
        raise HTTPException(404, "Usuário não encontrado")
    d = await _cadastro(uid, body, exigir_creci=alvo["role"] != "SDR")
    d["cadastro_completo"] = True
    from core import cadastro_faltando
    from routes_meucrm import TIPOS_IMOVEL
    if body.perfil_atendimento is not None:
        d["perfil_atendimento"] = [p for p in body.perfil_atendimento if p in ["Todos"] + TIPOS_IMOVEL] or ["Todos"]
    elif not alvo.get("perfil_atendimento"):
        d["perfil_atendimento"] = ["Todos"]  # mesmo padrão exibido em Minha Equipe
    concluiu = bool(alvo.get("incompleto_aprovado")) and not cadastro_faltando({**alvo, **d, **({"pix": body.pix} if body.pix and (body.pix.get("chave") or "").strip() else {})})
    if concluiu:  # aprovado com cadastro incompleto e completado pelo gestor: libera escala/roleta
        d.update(incompleto_aprovado=False, cadastro_concluido_em=iso())
    if body.notif_horario:
        from notif_horario import valida
        d["notif_horario"] = valida(body.notif_horario)
    upd, h = {"$set": d}, None
    if body.pix and (body.pix.get("chave") or "").strip():
        try:
            pix, h = pix_set(alvo, PixIn(**{k: str(body.pix.get(k) or "") for k in ("tipo", "chave", "titular", "titular_doc")}), user, {"cpf": d["cpf"], "name": d["name"]})
        except HTTPException as e:
            raise HTTPException(400, e.detail if "Pix" in str(e.detail) else f"Chave Pix: {e.detail}")
        if pix:
            d["pix"] = pix
            upd["$push"] = {"pix_historico": h}
    if concluiu:
        upd.setdefault("$push", {})["historico_cadastro"] = {"em": iso(), "evento": "Cadastro concluído (pelo gestor)", "por": user["name"]}
    r = await db.users.update_one({"id": uid}, upd)
    if not r.matched_count:
        raise HTTPException(500, "Não foi possível gravar o cadastro")
    await audit(user, "corretor.cadastro_atualizado", "user", uid, {"produto": d["produto"], **({"pix": h} if h else {})})
    if concluiu:
        await audit(user, "usuario.cadastro_concluido", "user", uid, {"nome": d["name"], "pelo_gestor": True})
    if h:
        await notify("usuario.pix", "Chave Pix alterada", f"Chave Pix de {d['name']} alterada por {user['name']} ({h['para']}).", actor_id=uid, link="/equipe")
    return {"ok": True}


@router.put("/me/cadastro-rascunho")
async def cadastro_rascunho(body: dict, user=Depends(get_current_user)):
    """Progresso do "Complete seu cadastro" salvo automaticamente (volta igual na próxima entrada)."""
    await db.users.update_one({"id": user["id"]}, {"$set": {"cadastro_rascunho": {k: v for k, v in body.items() if k != "password"}}})
    return {"ok": True}


async def cadastro_incompleto_job():
    """Aprovado com cadastro incompleto e não concluído em N dias (padrão 3) → avisa o gerente que aprovou (uma vez)."""
    from datetime import timedelta
    import asyncio
    from core import now
    while True:
        try:
            dias = int((await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}).get("dias_cadastro_incompleto") or 3)
            lim = (now() - timedelta(days=dias)).isoformat()
            async for u in db.users.find({"incompleto_aprovado": True, "cadastro_completo": {"$ne": True}, "lembrete_incompleto": {"$ne": True}, "approved_at": {"$lte": lim}, "active": True}, {"_id": 0}):
                await notify("usuario.cadastro_nao_concluido", "Cadastro não concluído", f"{u['name']} ainda não concluiu o cadastro", None,
                             extra_users=[x for x in [u.get("approved_by")] if x], link="/equipe")
                await db.users.update_one({"id": u["id"]}, {"$set": {"lembrete_incompleto": True}})
        except Exception:
            import logging
            logging.getLogger("central").exception("cadastro_incompleto_job")
        await asyncio.sleep(3600)


@router.post("/me/completar-cadastro")
async def completar_cadastro(body: CadastroIn, user=Depends(get_current_user)):
    import re
    from core import cadastro_faltando
    from routes_users import aviso_novo_pedido, PixIn, _pix_valida
    from routes_meucrm import TIPOS_IMOVEL
    if user.get("must_change_password"):
        raise HTTPException(400, "Altere a senha antes de completar o cadastro")
    d = await _cadastro(user["id"], body, exigir_creci=user["role"] != "SDR")
    if not d.get("phone"):
        raise HTTPException(400, "Informe o WhatsApp")
    email = (body.email or user.get("email") or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "Informe um e-mail válido")
    if await db.users.find_one({"email": email, "id": {"$ne": user["id"]}}):
        raise HTTPException(400, "E-mail já usado por outro usuário")
    perfil = [p for p in (body.perfil_atendimento or []) if p in ["Todos"] + TIPOS_IMOVEL]
    if not perfil:
        raise HTTPException(400, "Escolha o perfil de atendimento (tipos de imóvel)")
    if not body.pix:
        raise HTTPException(400, "Informe a chave Pix")
    pix = _pix_valida(PixIn(**body.pix), {**user, "cpf": d["cpf"], "name": d.get("name") or user["name"]})
    if not body.aceite_termos:
        raise HTTPException(400, "Aceite os Termos de Uso e a Política de Privacidade")
    from termos_padrao import versao_atual
    d.update(email=email, perfil_atendimento=perfil, pix={**pix, "atualizado_em": iso(), "atualizado_por": user["name"]}, termos_aceitos_em=iso(), termos_versao_aceita=await versao_atual())
    if cadastro_faltando({**user, **d}):
        raise HTTPException(400, "Faltam: " + ", ".join(cadastro_faltando({**user, **d})))
    cfg = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
    inc = bool(user.get("incompleto_aprovado"))
    reaprovar = not inc and not user.get("pending") and user.get("cadastro_status") != "devolvido" and cfg.get("exigir_reaprovacao_incompletos", False)
    d.update(cadastro_completo=True, cadastro_status=None, devolvido_motivo=None, cadastro_enviado_em=iso(), cadastro_rascunho=None)
    if inc:
        d.update(incompleto_aprovado=False, cadastro_concluido_em=iso())
        await db.users.update_one({"id": user["id"]}, {"$set": d, "$push": {"historico_cadastro": {"em": iso(), "evento": "Cadastro concluído", "por": d.get("name") or user["name"]}}})
        await notify("usuario.cadastro_concluido", "Cadastro concluído", f"{d.get('name') or user['name']} concluiu o cadastro", None,
                     extra_users=[x for x in [user.get("approved_by")] if x], link="/equipe")
        await audit(user, "usuario.cadastro_concluido", "user", user["id"], {"nome": d.get("name") or user["name"]})
        return {"ok": True, "message": "Cadastro concluído com sucesso"}
    if reaprovar:
        d["pending"] = True
    await db.users.update_one({"id": user["id"]}, {"$set": d})
    if user.get("pending") or reaprovar or user.get("cadastro_status") == "devolvido":
        await db.users.update_one({"id": user["id"]}, {"$set": {"pending": True}})
        await aviso_novo_pedido({**user, **d})
    else:
        await notify("usuario.cadastro_atualizado", "Cadastro atualizado", f"{d['name']} completou/atualizou os dados do cadastro.", user["id"], link="/equipe")
    return {"ok": True}


# ---------- leads ----------
class LeadIn(BaseModel):
    nome: str
    email: str = ""
    telefone: str
    produto_id: str = ""
    imovel_id: Optional[str] = None
    origem: str = ""
    interesse_detalhe: str = ""
    info_comercial: dict = {}
    observacao: str = ""
    anexos: list = []
    origem_ia: bool = False
    tipo_imovel: str = ""
    plantao: Optional[dict] = None
    roleta_id: Optional[str] = None
    corretor_id: Optional[str] = None
    interesse_id: Optional[str] = None


ORIGEM_PROPRIA = "Captação própria do corretor"


async def plantao_de_hoje(uid):
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("America/Sao_Paulo")
    agora = datetime.now(tz)
    pls = await db.plantoes.find({"corretor_id": uid, "data": agora.date().isoformat(), "status": {"$ne": "cancelado"}}, {"_id": 0}).sort("inicio", 1).to_list(10)
    hm = agora.strftime("%H:%M")
    p = next((x for x in pls if x.get("inicio", "") <= hm <= x.get("fim", "")), pls[0] if pls else None)
    if not p:
        return None
    loc = await db.plantao_locais.find_one({"id": p.get("local_id")}, {"_id": 0}) or {}
    return {"plantao_id": p["id"], "local_id": p.get("local_id"), "local_nome": p.get("local_nome") or loc.get("nome"), "periodo": p.get("periodo_nome"),
            "inicio": p.get("inicio"), "fim": p.get("fim"), "produto_id": loc.get("empreendimento_id")}


@router.get("/leads/plantao-hoje")
async def meu_plantao_hoje(user=Depends(get_current_user)):
    locais = await db.plantao_locais.find({"ativo": {"$ne": False}}, {"_id": 0, "id": 1, "nome": 1, "empreendimento_id": 1}).sort("nome", 1).to_list(200)
    return {"plantao": await plantao_de_hoje(user["id"]), "locais": locais}


async def lead_scope(user):
    if "leads.gerenciar" in user["permissions"]:
        from routes_sdr import equipe_ids
        ids = await equipe_ids(user)
        if ids is None:
            return {} if user["role"] in ("GERENTE", "ADMIN") else {"descarte_pendente": {"$ne": True}}
        sc = {"$or": [{"corretor_id": {"$in": ids}}, {"corretor_id": None, "created_by": {"$in": ids + [user["id"]]}}, {"created_by": user["id"]}, {"roleta.sdr_id": user["id"]},
                      {"encerrado.corretor_id": {"$in": ids}}, {"descarte.corretor_id": {"$in": ids}}]}
        return sc if user["role"] in ("GERENTE", "ADMIN") else {"$and": [sc, {"descarte_pendente": {"$ne": True}}]}
    return {"corretor_id": user["id"], "descarte_pendente": {"$ne": True}}


async def get_lead(lid, user):
    ld = await db.leads.find_one({"id": lid, **(await lead_scope(user))}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Lead não encontrado")
    return ld


async def _produto(body: LeadIn):
    p = next((x for x in await produtos() if x["id"] == body.produto_id), None)
    if not p:
        raise HTTPException(400, "Produto de interesse inválido")
    out = {"id": p["id"], "nome": p["nome"], "imovel_id": None, "imovel_nome": None}
    if p["id"] == "imoveis" and body.imovel_id:
        im = await db.imoveis.find_one({"id": body.imovel_id}, {"_id": 0, "id": 1, "titulo": 1, "codigo": 1})
        if not im:
            raise HTTPException(400, "Imóvel não encontrado")
        out.update(imovel_id=im["id"], imovel_nome=im.get("titulo") or im.get("codigo"))
    return out


@router.get("/leads")
async def list_leads(status: Optional[str] = None, produto: Optional[str] = None, origem: Optional[str] = None, origem_original: Optional[str] = None, de: Optional[str] = None,
                     ate: Optional[str] = None, corretor_id: Optional[str] = None, busca: Optional[str] = None, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    f = await lead_scope(user)
    from busca_lead import filtro_busca
    cond = filtro_busca(busca)  # um campo só: parte do nome ou qualquer trecho do telefone
    if cond:
        f["$and"] = f.get("$and", []) + [cond]
    if produto:
        f["produto.id"] = produto
    if origem:
        f["origem"] = origem
    if origem_original:  # origem com que o lead entrou (antes de alterações do gerente)
        f["$and"] = f.get("$and", []) + [{"$or": [{"origem_original": origem_original}, {"origem_original": {"$in": [None, ""]}, "origem": origem_original}]}]
    if corretor_id:
        f["corretor_id"] = None if corretor_id == "sem" else corretor_id
    if status == "timer":
        f["timer.atendido_em"], f["timer.vencido_em"], f["timer.inicio"] = None, None, {"$exists": True}
    elif status == "para_exclusao":
        f["descarte_pendente"] = True
    elif status:
        f["status"] = status
    if de or ate:
        f["created_at"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T23:59:59.999999+00:00"} if ate else {})}
    from routes_crm import enriquecer
    from rodada_crm import mascarar
    leads = await db.leads.find(f, {"_id": 0, "historico": 0, "observacoes": 0}).sort("created_at", -1).to_list(None if cond else 5000)  # na busca vêm todos os que combinam
    return [mascarar(enriquecer(x), user) for x in leads]


@router.get("/leads/{lid}")
async def lead_detail(lid: str, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    ld = await get_lead(lid, user)
    ld["agendamentos"] = await db.agenda.find({"lead_id": lid}, {"_id": 0}).sort("inicio", -1).to_list(200)
    from routes_comercial import _orc_scope
    cond = [{"lead_id": lid}] + ([{"cliente_id": ld["cliente_id"]}] if ld.get("cliente_id") else [])
    ld["orcamentos"] = await db.orcamentos.find({"$and": [{"$or": cond}, await _orc_scope(user)]}, {"_id": 0, "id": 1, "numero": 1, "loteamento_nome": 1, "organizacao": 1, "quadra": 1, "lote": 1, "simulacao": 1, "valor_simulacao": 1,
                                                "status": 1, "validade": 1, "created_at": 1, "corretor_id": 1, "corretor_name": 1, "cliente_nome": 1, "cenarios.nome": 1, "cenarios.resultado.valor_final": 1}).sort("created_at", -1).to_list(100)
    agora = iso()
    from routes_crm import status_envio
    st = await status_envio([o["id"] for o in ld["orcamentos"]])
    for o in ld["orcamentos"]:
        o["vencido"] = (o.get("validade") or "") < agora
        o["envio"] = st.get(o["id"])
        o["valores"] = [c.get("resultado", {}).get("valor_final") for c in o.get("cenarios", [])]
        o["n_cenarios"] = len(o.pop("cenarios", []))
    from routes_leads_edit import pode_nome
    ld["pode_editar_nome"] = pode_nome(ld, user)
    from andamento import marcar
    marcar(ld.get("observacoes"), user, "autor_id", "data")
    from rodada_crm import mascarar
    return mascarar(ld, user)


@router.post("/leads")
async def create_lead(body: LeadIn, user=Depends(require_any("leads.gerenciar", "leads.whatsapp", "leads.cadastrar"))):
    if not body.nome.strip() or len(only_digits(body.telefone)) < 10:
        raise HTTPException(400, "Informe nome e telefone/WhatsApp com DDD")
    if body.origem_ia and "leads.whatsapp" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão para criar lead pelo WhatsApp")
    if not body.origem_ia and not {"leads.gerenciar", "leads.cadastrar"} & set(user["permissions"]):
        raise HTTPException(403, "Sem permissão para cadastrar leads")
    tel = only_digits(body.telefone)
    tel = tel[2:] if tel.startswith("55") and len(tel) in (12, 13) else tel
    if not body.produto_id and body.interesse_id:  # tela Novo lead: só o Interesse; o produto vem dele
        it0 = await db.interesses.find_one({"id": body.interesse_id}, {"_id": 0, "produto_id": 1})
        body.produto_id = (it0 or {}).get("produto_id") or ""
    proprio = "leads.gerenciar" not in user["permissions"]
    plantao = None
    if proprio and body.plantao:
        pl = await plantao_de_hoje(user["id"])
        lid_local = body.plantao.get("local_id") or (pl or {}).get("local_id")
        loc = await db.plantao_locais.find_one({"id": lid_local}, {"_id": 0}) if lid_local else None
        if not loc:
            raise HTTPException(400, "Você não está escalado hoje: escolha o local do plantão")
        plantao = {"local_id": loc["id"], "local_nome": loc["nome"], "data": datetime.now(TZ_SP).date().isoformat(),
                   "periodo": (pl or {}).get("periodo") if pl and pl["local_id"] == loc["id"] else None, "plantao_id": (pl or {}).get("plantao_id") if pl and pl["local_id"] == loc["id"] else None}
        v = body.plantao.get("visita") or {}
        if v.get("modo") == "agendar":
            if not v.get("inicio"):
                raise HTTPException(400, "Informe a data e o horário da visita")
            if to_utc(v["inicio"]) < (now() - timedelta(minutes=5)).isoformat():
                raise HTTPException(400, "A data da visita já passou")
        if not body.produto_id and loc.get("empreendimento_id"):
            body.produto_id = loc["empreendimento_id"]
    if not body.produto_id and body.interesse_id:  # interesse sem produto (MCMV, OUTROS): imóvel genérico
        body.produto_id = IMOVEIS["id"]
    if not body.produto_id:
        raise HTTPException(400, "Informe o produto de interesse")
    if proprio:
        from routes_crm import _duplicado
        dup = await _duplicado(tel, body.email.strip().lower(), user)
        ex0 = await db.leads.find_one({"$or": [{"telefone": tel}, *([{"email": body.email.strip().lower()}] if body.email.strip() else [])]}, {"_id": 0, "corretor_id": 1, "encerrado": 1, "status": 1}) if dup else None
        if dup and ex0 and (ex0.get("corretor_id") in (None, user["id"]) or ex0.get("encerrado") or ex0.get("status") == "perdido"):
            dup = None
        if dup:
            ex = await db.leads.find_one({"$or": [{"telefone": tel}, *([{"email": body.email.strip().lower()}] if body.email.strip() else [])]}, {"_id": 0, "id": 1, "nome": 1, "corretor_nome": 1}) or dup
            g = await manager_of(user["id"])
            await notify("lead.duplicado", "Lead duplicado — verificar", f"{user['name']} tentou cadastrar {body.nome.strip()} ({tel}), que já existe como {ex['nome']}" + (f" com {ex['corretor_nome']}" if ex.get("corretor_nome") else "") + ".",
                         None, extra_users=[g["id"]] if g else None, link="/leads", admins=not g)
            raise HTTPException(409, "Este lead já está cadastrado com outro corretor. O gerente foi avisado para verificar a situação.")
    from lead_reentrada import achar, reentrada
    ex = await achar(tel, body.email.strip().lower())
    if ex and not (proprio and ex.get("corretor_id") not in (None, user["id"]) and not ex.get("encerrado") and ex.get("status") != "perdido"):
        orig = (f"Plantão – {plantao['local_nome']}" if plantao else ORIGEM_PROPRIA) if proprio else body.origem
        if body.observacao.strip():
            await db.leads.update_one({"id": ex["id"]}, {"$push": {"observacoes": {"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": body.observacao.strip()}}})
        res = await reentrada(ex, await _produto(body), orig, user)
        if proprio and res["regra"] in ("transferido", "reativado"):  # corretor não fica sabendo para quem o lead foi
            return {"id": ex["id"], "reentrada": True, "regra": "registrado", "ofertado_a": None, "roleta": None, "corretor_id": None, "lead_nome": ex["nome"],
                    "mensagem": f"Este telefone/e-mail já é do lead {ex['nome']}: nova entrada registrada."}
        return {"id": ex["id"], "reentrada": True, "regra": res["regra"], "ofertado_a": res.get("ofertado_a"), "roleta": None, "corretor_id": None,
                "lead_nome": ex["nome"], "mensagem": await _msg_reentrada(ex, res, body, user)}
    obs = [{"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": ("[IA · WhatsApp] " if body.origem_ia else "") + body.observacao.strip()}] if body.observacao.strip() else []
    origem = (f"Plantão – {plantao['local_nome']}" if plantao else ORIGEM_PROPRIA) if proprio else body.origem
    from routes_origens import garantir_origem, validar_origem
    origem = await garantir_origem(origem) if (proprio or body.origem_ia) else await validar_origem(origem)
    from interesses import interesse_do_produto, selo, sincronizar
    await sincronizar()
    it = await db.interesses.find_one({"id": body.interesse_id, "ativo": True}, {"_id": 0}) if body.interesse_id else await interesse_do_produto(body.produto_id)
    if not it:
        raise HTTPException(400, "Interesse inválido")
    d = {"id": new_id(), "nome": body.nome.strip().upper(), "email": body.email.strip().lower(), "telefone": tel, "interesse": selo(it),
         "produto": await _produto(body), "origem": origem, "status": "atribuido" if proprio else "novo",
         "corretor_id": user["id"] if proprio else None, "corretor_nome": user["name"] if proprio else None, "proprio": proprio, "plantao": plantao,
         "tipo_imovel": body.tipo_imovel, "crm_etapa": "novo", "encerrado": None,
         "interesse_detalhe": body.interesse_detalhe, "info_comercial": {k: v for k, v in body.info_comercial.items() if v}, "origem_ia": body.origem_ia,
         "created_by": user["id"], "created_at": iso(), "observacoes": obs,
         "historico": [hist(user, "Lead criado por IA a partir do WhatsApp" if body.origem_ia else ("Lead do plantão cadastrado" if plantao else "Lead cadastrado"))]}
    await db.leads.insert_one(dict(d))
    await audit(user, "lead.criado", "lead", d["id"], {"nome": d["nome"], "ia": body.origem_ia, "plantao": (plantao or {}).get("local_nome")})
    from routes_crm import anexar, iniciar_timer, lead_cfg
    await anexar(d["id"], body.anexos, user)
    if proprio:
        # lead criado pela rotina de IA (conversa do WhatsApp) sempre tem cronômetro; o digitado pelo corretor segue a configuração
        timer = body.origem_ia or bool((await lead_cfg()).get("timer_lead_proprio"))
        if timer:
            await iniciar_timer(d["id"])
        visita = await _visita_plantao(d, (body.plantao or {}).get("visita") or {}, user) if plantao else None
        return {"id": d["id"], "roleta": None, "ofertado_a": None, "corretor_id": user["id"], "timer": timer, "origem": origem, "visita": visita}
    from routes_sdr import roleta_do_produto, enviar_para_roleta, _get_roleta
    if (body.corretor_id or body.roleta_id) and "leads.distribuir" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão para distribuir leads")
    if body.corretor_id:
        await atribuir(AtribuirIn(lead_ids=[d["id"]], corretor_id=body.corretor_id, confirmar_excecao=True), user)
        c = await db.users.find_one({"id": body.corretor_id}, {"_id": 0, "name": 1})
        return {"id": d["id"], "roleta": None, "ofertado_a": None, "corretor_id": body.corretor_id, "atribuido_a": (c or {}).get("name")}
    r = await _get_roleta(body.roleta_id, user) if body.roleta_id else await roleta_do_produto(d["produto"]["id"])
    m = await enviar_para_roleta(d, r, user) if r else None
    if not r:
        from roleta_plantao import avisar_aguardando
        await avisar_aguardando(d)
    return {"id": d["id"], "roleta": r["nome"] if r else None, "ofertado_a": m["nome"] if m else None, "corretor_id": None}


async def _msg_reentrada(ex, res, body, user):
    """Telefone/e-mail já cadastrado: não cria lead novo. Diz em qual lead a entrada caiu e com quem ele está.
    Se o lead existente está sem corretor e quem cadastrou escolheu corretor/roleta, aplica a escolha nele."""
    base = f"Este telefone/e-mail já é do lead {ex['nome']}"
    if res.get("ofertado_a"):
        return f"{base}: nova entrada registrada e lead ofertado a {res['ofertado_a']}."
    regra = res["regra"]
    if regra in ("mesmo_produto", "vende_os_dois"):
        return f"{base}, que está com {ex.get('corretor_nome') or 'um corretor'}. Nova entrada registrada no histórico e o corretor foi avisado."
    if regra == "transferencia_pendente":
        return f"{base}, com {ex.get('corretor_nome') or 'um corretor'} e visita marcada: a transferência para o novo produto ficou pendente."
    ld = await db.leads.find_one({"id": ex["id"]}, {"_id": 0})
    if ld and not ld.get("corretor_id") and not ld.get("oferta") and "leads.distribuir" in user["permissions"] and (body.corretor_id or body.roleta_id):
        from routes_sdr import enviar_para_roleta, _get_roleta
        if body.corretor_id:
            await atribuir(AtribuirIn(lead_ids=[ld["id"]], corretor_id=body.corretor_id, confirmar_excecao=True), user)
            c = await db.users.find_one({"id": body.corretor_id}, {"_id": 0, "name": 1})
            return f"{base}: nova entrada registrada e lead atribuído a {(c or {}).get('name') or 'o corretor escolhido'}."
        r = await _get_roleta(body.roleta_id, user)
        m = await enviar_para_roleta(ld, r, user) if r else None
        if r:
            return f"{base}: nova entrada registrada e lead " + (f"ofertado a {m['nome']} (roleta {r['nome']})." if m else f"aguardando distribuição na roleta {r['nome']}.")
    return f"{base} (sem corretor). Nova entrada registrada; ele está em Leads → Aguardando distribuição."


async def _visita_plantao(ld, v, user):
    modo = v.get("modo")
    if modo not in ("agora", "agendar"):
        return None
    from routes_meucrm import _auto_fu
    obs = (v.get("observacao") or "").strip()
    local = (v.get("local") or "").strip() or ld["plantao"]["local_nome"]
    if modo == "agendar":
        if not v.get("inicio"):
            raise HTTPException(400, "Informe a data e o horário da visita")
        a = await _novo_ag(ld, v["inicio"], "visita", f"{local}" + (f" — {obs}" if obs else ""), user)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"crm_etapa": "visita_agendada", "proximo_followup": a["inicio"], "fu_avisos": []}})
        return {"id": a["id"], "status": "agendado", "inicio": a["inicio"]}
    a = {"id": new_id(), "lead_id": ld["id"], "lead_nome": ld["nome"], "lead_telefone": ld["telefone"], "produto_nome": ld["produto"]["nome"],
         "corretor_id": ld["corretor_id"], "corretor_nome": ld["corretor_nome"], "inicio": iso(), "tipo": "visita", "descricao": local + (f" — {obs}" if obs else ""),
         "status": "visitou", "realizado_em": iso(), "observacao": obs or "Visita realizada no plantão", "alertas": [], "lembretes": [], "plantao": True,
         "created_by": user["id"], "created_at": iso(), "historico": [hist(user, f"Visita realizada no plantão ({local})")]}
    await db.agenda.insert_one(dict(a))
    fu = await _auto_fu("visitou")
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"crm_etapa": "visitou", "status": "em_atendimento", "fu_avisos": [], **({"proximo_followup": fu} if fu else {})},
                                                 "$push": {"historico": hist(user, f"Visitou o plantão {local}" + (f" — {obs}" if obs else ""))}})
    return {"id": a["id"], "status": "visitou", "inicio": a["inicio"]}


@router.get("/leads-plantao-painel")
async def painel_plantao(de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require_any("leads.gerenciar", "agenda.equipe"))):
    f = {**(await lead_scope(user)), "plantao": {"$ne": None}}
    if de or ate:
        f["plantao.data"] = {**({"$gte": de} if de else {}), **({"$lte": ate} if ate else {})}
    rows = {}
    async for ld in db.leads.find(f, {"_id": 0, "id": 1, "plantao": 1, "corretor_id": 1, "corretor_nome": 1}):
        p = ld["plantao"]
        r = rows.setdefault((p["local_nome"], p["data"], ld["corretor_id"]), {"local": p["local_nome"], "data": p["data"], "corretor": ld["corretor_nome"], "leads": 0, "visitou": 0, "agendadas": 0, "_ids": []})
        r["leads"] += 1
        r["_ids"].append(ld["id"])
    for r in rows.values():
        async for a in db.agenda.find({"lead_id": {"$in": r.pop("_ids")}, "tipo": "visita"}, {"_id": 0, "status": 1}):
            if a["status"] == "visitou":
                r["visitou"] += 1
            elif a["status"] in ("agendado", "confirmado"):
                r["agendadas"] += 1
    return sorted(rows.values(), key=lambda r: (r["data"], r["local"], r["corretor"] or ""), reverse=True)


@router.put("/leads/{lid}")
async def update_lead(lid: str, body: LeadIn, user=Depends(require("leads.gerenciar"))):
    ld = await get_lead(lid, user)
    from routes_origens import validar_origem, alterar_origem, GESTORES
    if (body.origem or "") != (ld.get("origem") or ""):
        if user["role"] not in GESTORES:
            raise HTTPException(403, "Alterar a origem do lead: somente Gerente, Diretor e Administrador")
        await alterar_origem(ld, await validar_origem(body.origem, novo=False), user)
    from lead_auditoria import diff_dados
    novo = {"nome": body.nome.strip().upper(), "email": body.email.strip().lower(), "telefone": only_digits(body.telefone),
            "produto": await _produto(body), "tipo_imovel": body.tipo_imovel}
    mud = diff_dados(ld, novo)
    await db.leads.update_one({"id": lid}, {"$set": novo,
                                            "$push": {"historico": hist(user, "Dados do lead atualizados" + (f" — {mud}" if mud else " (sem mudança)"))}})
    return {"ok": True}


@router.get("/leads-corretores")
async def corretores(user=Depends(require_any("leads.gerenciar", "leads.distribuir", "roleta.plantao"))):
    from routes_sdr import equipe_ids
    ids = await equipe_ids(user)
    f = {"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}}
    if ids is not None:
        f["id"] = {"$in": ids}
    return await db.users.find(f, {"_id": 0, "id": 1, "name": 1, "role": 1, "produto": 1}).sort("name", 1).to_list(2000)


class AtribuirIn(BaseModel):
    lead_ids: list
    corretor_id: str
    confirmar_excecao: bool = False
    motivo: str = ""
    dados: Optional[DadosLead] = None  # nome, interesse e origem corrigidos na tela (1 lead)


@router.post("/leads/atribuir")
async def atribuir(body: AtribuirIn, user=Depends(require("leads.distribuir"))):
    c = await db.users.find_one({"id": body.corretor_id, "active": True, "pending": {"$ne": True}}, {"_id": 0})
    if not c:
        raise HTTPException(400, "Corretor inválido ou inativo")
    from routes_sdr import equipe_ids
    ids = await equipe_ids(user)
    if ids is not None and c["id"] not in ids:
        raise HTTPException(403, "Corretor fora da sua equipe")
    sc = await lead_scope(user)
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **sc}, {"_id": 0}).to_list(1000)
    if len(leads) != len(set(body.lead_ids)):
        raise HTTPException(404, "Lead não encontrado")
    from routes_crm import checar_transferencia_proprios
    checar_transferencia_proprios(leads, user)
    pend = await preparar(leads, body.dados, user)
    prod = c.get("produto") or {"modo": "todos"}
    from routes_meucrm import perfil_ok
    conflitos = [ld for ld in leads if (prod.get("modo") == "focado" and ld["produto"]["id"] not in prod.get("itens", [])) or not perfil_ok(c, ld.get("tipo_imovel"))]
    if c.get("notif_bloqueio") and not body.confirmar_excecao:
        raise HTTPException(409, {"code": "produto_nao_atendido", "message": "Corretor com notificações desligadas – não está recebendo leads", "leads": body.lead_ids})
    if conflitos and not body.confirmar_excecao:
        nomes = sorted({ld["produto"]["nome"] for ld in conflitos if prod.get("modo") == "focado" and ld["produto"]["id"] not in prod.get("itens", [])})
        tipos = sorted({ld["tipo_imovel"] for ld in conflitos if not perfil_ok(c, ld.get("tipo_imovel"))})
        msg = "; ".join(([f"Este corretor não atende o produto {', '.join(nomes)}"] if nomes else []) + ([f"Tipo de imóvel {', '.join(tipos)} fora do perfil de atendimento do corretor"] if tipos else []))
        raise HTTPException(409, {"code": "produto_nao_atendido", "message": msg, "produtos": nomes, "tipos": tipos, "leads": [ld["id"] for ld in conflitos]})
    cids = {ld["id"] for ld in conflitos}
    await gravar(pend, user)
    for ld in leads:
        from routes_crm import transferir_saida, iniciar_timer
        if ld.get("corretor_id") and ld["corretor_id"] != c["id"]:
            await transferir_saida(ld, user, c["name"], body.motivo)
        desc = (f"Reatribuído de {ld['corretor_nome']} para {c['name']}" if ld.get("corretor_id") else f"Atribuído a {c['name']}") + f" por {user['name']} — Atribuição direta"
        if ld["id"] in cids:
            desc += f" (exceção confirmada por {user['name']}: fora do produto/perfil do corretor)"
        st = ld["status"] if ld["status"] in ("convertido", "perdido") else "atribuido"
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": c["id"], "corretor_nome": c["name"], "status": st, "atribuido_em": iso(), "visto": False, "oferta": None,
                                                              **({"proprio": False} if ld.get("proprio") and ld.get("corretor_id") != c["id"] else {}),
                                                              **({"excecao_produto": {"por_id": user["id"], "por_nome": user["name"], "em": iso()}} if ld["id"] in cids else {})},
                                                     **({} if ld["id"] in cids else {"$unset": {"excecao_produto": ""}}),
                                                     "$push": {"historico": hist(user, desc)}})
        if st == "atribuido":
            await iniciar_timer(ld["id"])
    await audit(user, "lead.atribuido", "lead", ",".join(body.lead_ids), {"corretor": c["id"], "excecoes": list(cids), "confirmado_por": user["id"] if cids else None})
    n = len(leads)
    await notify("lead.atribuido", "Novo lead para você" if n == 1 else f"{n} novos leads para você",
                 f"{user['name']} atribuiu {leads[0]['nome'] if n == 1 else f'{n} leads'} a você.", None, extra_users=[c["id"]], link="/leads", admins=False)
    return {"atribuidos": n, "excecoes": len(cids)}


class LeadStatusIn(BaseModel):
    status: str
    motivo: str = ""


@router.post("/leads/{lid}/status")
async def lead_status(lid: str, body: LeadStatusIn, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    ld = await get_lead(lid, user)
    if body.status not in LEAD_STATUS or body.status == "convertido":
        raise HTTPException(400, "Status inválido")
    if body.status == "perdido" and not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da perda")
    from routes_crm import parar_timer
    await parar_timer(lid, user, "mudança de status")
    await db.leads.update_one({"id": lid}, {"$set": {"status": body.status, "motivo_perda": body.motivo if body.status == "perdido" else None, "alerta_contato": False},
                                            "$push": {"historico": hist(user, f"Status: {ld['status']} → {body.status}" + (f" (motivo: {body.motivo})" if body.motivo else ""))}})
    return {"ok": True}


class ObsIn(BaseModel):
    texto: str


@router.post("/leads/{lid}/observacoes")
async def lead_obs(lid: str, body: ObsIn, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    await get_lead(lid, user)
    if not body.texto.strip():
        raise HTTPException(400, "Escreva a observação")
    o = {"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": body.texto.strip()}
    upd = {"$push": {"observacoes": o}}
    await db.leads.update_one({"id": lid}, upd)
    from routes_crm import parar_timer
    await parar_timer(lid, user, "observação")
    return o


@router.post("/leads/{lid}/visto")
async def lead_visto(lid: str, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    ld = await get_lead(lid, user)
    if ld.get("corretor_id") == user["id"] and not ld.get("visto"):
        from lead_auditoria import registrar_recepcao
        await registrar_recepcao(ld, user)
    return {"ok": True}


async def converter_lead(lid, cliente_id, user):
    ld = await db.leads.find_one({"id": lid, **(await lead_scope(user))}, {"_id": 0, "id": 1})
    if ld:
        await db.leads.update_one({"id": lid}, {"$set": {"status": "convertido", "cliente_id": cliente_id, "alerta_contato": False},
                                                "$push": {"historico": hist(user, "Convertido em cliente")}})
        p = await db.people.find_one({"id": cliente_id}, {"_id": 0, "nome": 1})
        await db.orcamentos.update_many({"lead_id": lid, "cliente_id": None}, {"$set": {"cliente_id": cliente_id, "cliente_nome": (p or {}).get("nome")}})


# ---------- agenda ----------
class AgIn(BaseModel):
    lead_id: str
    inicio: str
    tipo: str
    descricao: str = ""
    remarcar_de: list = []
    remarcar_obs: dict = {}


class AgEditIn(BaseModel):
    tipo: str
    descricao: str = ""


class AgStatusIn(BaseModel):
    status: str
    observacao: str = ""
    realizado_em: Optional[str] = None
    nova_data: Optional[str] = None


async def ag_scope(user):
    if "agenda.equipe" in user["permissions"]:
        ids = await visible_owner_ids(user)
        return {} if ids is None else {"corretor_id": {"$in": ids}}
    if user["role"] == "SDR":
        lids = [x["id"] async for x in db.leads.find({"$or": [{"created_by": user["id"]}, {"roleta.sdr_id": user["id"]}]}, {"_id": 0, "id": 1})]
        return {"$or": [{"corretor_id": user["id"]}, {"lead_id": {"$in": lids}}]}
    return {"corretor_id": user["id"]}


async def get_ag(aid, user):
    a = await db.agenda.find_one({"id": aid, **(await ag_scope(user))}, {"_id": 0})
    if not a:
        raise HTTPException(404, "Agendamento não encontrado")
    return a


def _fmt(s):
    from zoneinfo import ZoneInfo
    d = datetime.fromisoformat(s).astimezone(ZoneInfo("America/Sao_Paulo"))
    return d.strftime("%d/%m/%Y %H:%M")


async def _novo_ag(ld, inicio, tipo, descricao, user, origem_id=None):
    if tipo not in AG_TIPOS:
        raise HTTPException(400, "Tipo de agendamento inválido")
    if not ld.get("corretor_id"):
        raise HTTPException(400, "Atribua o lead a um corretor antes de agendar")
    if to_utc(inicio) < (now() - timedelta(minutes=5)).isoformat():
        raise HTTPException(400, "A data do agendamento já passou")
    a = {"id": new_id(), "lead_id": ld["id"], "lead_nome": ld["nome"], "lead_telefone": ld["telefone"], "produto_nome": ld["produto"]["nome"],
         "corretor_id": ld["corretor_id"], "corretor_nome": ld["corretor_nome"], "inicio": to_utc(inicio), "tipo": tipo, "descricao": descricao,
         "status": "agendado", "alertas": [], "remarcado_de": origem_id, "created_by": user["id"], "created_at": iso(),
         "historico": [hist(user, "Agendado" + (" (remarcação)" if origem_id else ""))]}
    if tipo == "visita":
        from routes_meucrm import lembretes_visita, crm_cfg
        a["lembretes"] = lembretes_visita(a["inicio"], await crm_cfg())
    await db.agenda.insert_one(dict(a))
    if tipo == "visita":
        from routes_meucrm import aviso_visita
        await aviso_visita(a, "remarcada" if origem_id else "agendada", user)
    st = {} if ld["status"] in ("convertido", "perdido") else {"status": "agendado"}
    await db.leads.update_one({"id": ld["id"]}, {"$set": {**st, "alerta_contato": False},
                                                 "$push": {"historico": hist(user, f"Agendamento {TIPO_LABEL[tipo]} em {_fmt(a['inicio'])}" + (" (remarcado)" if origem_id else ""))}})
    a.pop("_id", None)
    return a


@router.get("/agenda")
async def list_agenda(de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, status: Optional[str] = None,
                      user=Depends(require("agenda.ver"))):
    f = await ag_scope(user)
    if corretor_id and "agenda.equipe" in user["permissions"]:
        f = {"$and": [f, {"corretor_id": corretor_id}]} if f else {"corretor_id": corretor_id}
    if status:
        f["status"] = status
    if de or ate:
        f["inicio"] = {**({"$gte": to_utc(de)} if de else {}), **({"$lt": to_utc(ate)} if ate else {})}
    return await db.agenda.find(f, {"_id": 0}).sort("inicio", 1).to_list(5000)


async def vencidos_agendados(lead_id):
    """Agendamentos do lead com data/hora no passado que continuam como "Agendado"."""
    return await db.agenda.find({"lead_id": lead_id, "status": "agendado", "inicio": {"$lt": iso()}}, {"_id": 0}).sort("inicio", 1).to_list(50)


def _desc_venc(a):
    d = _fmt(a["inicio"])
    return f"{d[:10]} às {d[11:]} ({a.get('descricao') or a.get('produto_nome') or TIPO_LABEL.get(a['tipo'], a['tipo'])}, com {a.get('corretor_nome') or '—'})"


@router.get("/leads/{lid}/agendamentos-vencidos")
async def get_vencidos(lid: str, user=Depends(require("agenda.ver"))):
    await get_lead(lid, user)
    from origem_lead import mascarar_agenda
    return [{**a, "resumo": _desc_venc(a)} for a in mascarar_agenda(await vencidos_agendados(lid), user)]


@router.post("/agenda")
async def create_ag(body: AgIn, user=Depends(require("agenda.ver"))):
    ld = await get_lead(body.lead_id, user)
    venc = await vencidos_agendados(ld["id"])
    remarcar = [a for a in venc if a["id"] in body.remarcar_de]
    pend = [a for a in venc if a["id"] not in body.remarcar_de]
    if pend:
        from origem_lead import mascarar_agenda
        pend = mascarar_agenda(pend, user)
        msg = (f"Este cliente tem um agendamento em {_desc_venc(pend[0])} que ainda está como AGENDADO." if len(pend) == 1 else
               f"Este cliente tem {len(pend)} agendamentos no passado que ainda estão como AGENDADO.") + " Informe o que realmente aconteceu antes de fazer um novo agendamento."
        raise HTTPException(409, {"code": "agendamento_vencido", "message": msg, "vencidos": [{**a, "resumo": _desc_venc(a)} for a in pend]})
    a = await _novo_ag(ld, body.inicio, body.tipo, body.descricao, user, origem_id=remarcar[0]["id"] if remarcar else None)
    for r in remarcar:
        await db.agenda.update_one({"id": r["id"]}, {"$set": {"status": "remarcado", "remarcado_para": a["id"], "status_por": user["name"], "status_em": iso(), "observacao": (body.remarcar_obs.get(r["id"]) or "").strip()},
                                                    "$push": {"historico": hist(user, f"Status: Agendado → Remarcou — remarcado para {_fmt(a['inicio'])}" + (f" — {body.remarcar_obs[r['id']]}" if body.remarcar_obs.get(r["id"]) else ""))}})
        await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": hist(user, f"Agendamento Remarcou: {ld['nome']} ({TIPO_LABEL[r['tipo']]} de {_fmt(r['inicio'])}) → remarcado para {_fmt(a['inicio'])}")}})
    from lead_reentrada import limpar_reentrada
    await limpar_reentrada(ld["id"])
    from routes_crm import parar_timer
    await parar_timer(ld["id"], user, "agendamento")
    return a


@router.put("/agenda/{aid}")
async def edit_ag(aid: str, body: AgEditIn, user=Depends(require("agenda.ver"))):
    await get_ag(aid, user)
    if body.tipo not in AG_TIPOS:
        raise HTTPException(400, "Tipo inválido")
    await db.agenda.update_one({"id": aid}, {"$set": {"tipo": body.tipo, "descricao": body.descricao}, "$push": {"historico": hist(user, "Tipo/descrição editados")}})
    return {"ok": True}


@router.post("/agenda/{aid}/status")
async def ag_status(aid: str, body: AgStatusIn, user=Depends(require("agenda.ver"))):
    a = await get_ag(aid, user)
    if body.status not in AG_STATUS or body.status == "agendado":
        raise HTTPException(400, "Status inválido")
    if a["status"] in ("visitou", "no_show", "remarcado", "cancelado"):
        raise HTTPException(400, f"Agendamento já finalizado como {AG_LABEL[a['status']]}")
    if body.status in ("visitou", "no_show") and not body.observacao.strip():
        raise HTTPException(400, "Registre a observação do atendimento")
    ld = await db.leads.find_one({"id": a["lead_id"]}, {"_id": 0})
    novo = None
    upd = {"status": body.status, "observacao": body.observacao, "status_por": user["name"], "status_em": iso()}
    if body.status == "visitou":
        upd["realizado_em"] = to_utc(body.realizado_em) if body.realizado_em else iso()
    if a.get("origem") == "fu_padrao" and body.status in ("visitou", "no_show", "cancelado", "remarcado") and (ld.get("fu_padrao") or {}).get("ativo"):
        # item automático do follow-up padrão: Remarcar = Reagendar; Visitou = Concluído; Cancelado/Não compareceu = Não consegui contato
        from rodada_crm import fu_acao, FuAcaoIn
        acao = {"remarcado": "reagendar", "visitou": "concluido"}.get(body.status, "sem_contato")
        if acao == "reagendar" and not body.nova_data:
            raise HTTPException(400, "Informe a nova data e horário")
        if acao == "reagendar" and to_utc(body.nova_data) < iso():
            raise HTTPException(400, "A nova data já passou")
        await db.agenda.update_one({"id": aid}, {"$set": upd, "$push": {"historico": hist(user, f"Status: {AG_LABEL[a['status']]} → {AG_LABEL[body.status]} (follow-up padrão)" + (f" — {body.observacao}" if body.observacao else ""))}})
        try:
            r = await fu_acao(ld, user, FuAcaoIn(acao=acao, data=body.nova_data, texto=body.observacao or ""))
        except Exception:
            await db.agenda.update_one({"id": aid}, {"$set": {"status": a["status"]}, "$unset": {"status_em": "", "status_por": "", "realizado_em": ""}})
            raise
        novo = await db.agenda.find_one({"lead_id": ld["id"], "origem": "fu_padrao", "status": "agendado"}, {"_id": 0})
        if novo and acao == "reagendar":
            await db.agenda.update_one({"id": aid}, {"$set": {"remarcado_para": novo["id"]}})
        return {"ok": True, "novo": novo, "fu_padrao": acao, "proximo": r.get("proximo")}
    if body.status == "remarcado":
        if not body.nova_data:
            raise HTTPException(400, "Informe a nova data e horário")
        novo = await _novo_ag(ld, body.nova_data, a["tipo"], a["descricao"], user, origem_id=aid)
        upd["remarcado_para"] = novo["id"]
    await db.agenda.update_one({"id": aid}, {"$set": upd, "$push": {"historico": hist(user, f"Status: {AG_LABEL[a['status']]} → {AG_LABEL[body.status]}" + (f" — {body.observacao}" if body.observacao else ""))}})
    lead_set = {}
    if ld["status"] not in ("convertido", "perdido"):
        if body.status == "visitou":
            lead_set = {"status": "em_atendimento", "alerta_contato": False}
        elif body.status == "no_show":
            lead_set = {"status": "em_atendimento", "alerta_contato": True}
    txt = f"{AG_LABEL[body.status]}: {a['lead_nome']} ({TIPO_LABEL[a['tipo']]} de {_fmt(a['inicio'])})" + (f" → nova data {_fmt(novo['inicio'])}" if novo else "")
    await db.leads.update_one({"id": a["lead_id"]}, {**({"$set": lead_set} if lead_set else {}), "$push": {"historico": hist(user, f"Agendamento {txt}" + (f" — {body.observacao}" if body.observacao else ""))}})
    g = await manager_of(a["corretor_id"])
    alvo = [x for x in [g["id"] if g else None] if x and x != user["id"]]
    if body.status == "cancelado" and a["tipo"] == "visita":
        from routes_meucrm import aviso_visita
        await aviso_visita(a, "cancelada", user)
    elif alvo:
        await notify("agenda.status", f"Agendamento {AG_LABEL[body.status].lower()}", f"{a['corretor_nome']} · {txt}", None, extra_users=alvo, link="/agenda", admins=False)
    if body.status == "no_show":
        await notify("lead.novo_contato", "Não compareceu: faça novo contato", f"{a['lead_nome']} não compareceu. Retome o contato.", None, extra_users=[a["corretor_id"]], link="/leads", admins=False)
    return {"ok": True, "novo": novo}


@router.get("/agenda-indicadores")
async def indicadores(de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require("agenda.equipe"))):
    f = await ag_scope(user)
    if de or ate:
        f["inicio"] = {**({"$gte": to_utc(de)} if de else {}), **({"$lt": to_utc(ate)} if ate else {})}
    agora = iso()
    out = {}
    async for a in db.agenda.find(f, {"_id": 0, "corretor_id": 1, "corretor_nome": 1, "status": 1, "inicio": 1, "remarcado_de": 1}):
        r = out.setdefault(a["corretor_id"], {"corretor_id": a["corretor_id"], "corretor_nome": a["corretor_nome"], "agendados": 0, "confirmados": 0,
                                              "visitou": 0, "no_show": 0, "remarcados": 0, "vencidos": 0})
        r["agendados"] += 1
        r["confirmados"] += a["status"] == "confirmado"
        r["visitou"] += a["status"] == "visitou"
        r["no_show"] += a["status"] == "no_show"
        r["remarcados"] += a["status"] == "remarcado"
        r["vencidos"] += a["status"] in ("visitou", "no_show") or (a["inicio"] < agora and a["status"] != "remarcado")
    rows = sorted(out.values(), key=lambda r: r["corretor_nome"])
    tot = {k: sum(r[k] for r in rows) for k in ("agendados", "confirmados", "visitou", "no_show", "remarcados", "vencidos")}
    for r in rows + [tot]:
        r["taxa_comparecimento"] = round(r["visitou"] / r["vencidos"] * 100, 1) if r["vencidos"] else None
    return {"linhas": rows, "total": tot}


class AgConfigIn(BaseModel):
    antecedencias_min: list
    atraso_min: int = 60


async def ag_config():
    s = await db.settings.find_one({"id": "agenda"}, {"_id": 0}) or {}
    return {"antecedencias_min": s.get("antecedencias_min") or [1440, 30], "atraso_min": int(s.get("atraso_min") or 60)}


@router.get("/agenda-config")
async def get_ag_config(user=Depends(get_current_user)):
    return await ag_config()


@router.put("/agenda-config")
async def put_ag_config(body: AgConfigIn, user=Depends(require("config.gerenciar"))):
    ant = sorted({int(x) for x in body.antecedencias_min if int(x) > 0}, reverse=True)
    await db.settings.update_one({"id": "agenda"}, {"$set": {"antecedencias_min": ant, "atraso_min": max(int(body.atraso_min), 5)}}, upsert=True)
    return {"ok": True}


def _antes(m):
    return "agora" if m == 0 else (f"em {m // 1440} dia(s)" if m % 1440 == 0 else (f"em {m // 60}h" if m % 60 == 0 else f"em {m} min"))


async def agenda_tick():
    cfg = await ag_config()
    t = now()
    janela = max(cfg["antecedencias_min"] + [0])
    q = {"status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$lte": (t + timedelta(minutes=janela)).isoformat(), "$gte": (t - timedelta(days=2)).isoformat()}}
    async for a in db.agenda.find(q, {"_id": 0}):
        try:
            ini = datetime.fromisoformat(a["inicio"])
        except (ValueError, TypeError):
            continue
        enviados = set(a.get("alertas") or [])
        due = [] if a.get("lembretes") else [m for m in cfg["antecedencias_min"] + [0] if f"pre_{m}" not in enviados and ini - timedelta(minutes=m) <= t < ini + timedelta(minutes=15)]
        if due:
            m = min(due)
            await db.agenda.update_one({"id": a["id"]}, {"$addToSet": {"alertas": {"$each": [f"pre_{x}" for x in due]}}})
            await notify("agenda.lembrete", f"Agendamento {_antes(m)}", f"{TIPO_LABEL[a['tipo']]} com {a['lead_nome']} às {_fmt(a['inicio'])[-5:]} ({_fmt(a['inicio'])[:10]})",
                         None, extra_users=[a["corretor_id"]], link="/agenda", admins=False, critico=m <= 120)
        if "atraso" not in enviados and t >= ini + timedelta(minutes=cfg["atraso_min"]):
            await db.agenda.update_one({"id": a["id"]}, {"$addToSet": {"alertas": "atraso"}})
            g = await manager_of(a["corretor_id"])
            await notify("agenda.atrasado", "Agendamento sem status", f"{a['corretor_nome']}: {TIPO_LABEL[a['tipo']]} com {a['lead_nome']} em {_fmt(a['inicio'])} passou do horário sem atualização.",
                         None, extra_users=[a["corretor_id"]] + ([g["id"]] if g else []), link="/agenda", admins=False)


async def agenda_job():
    while True:
        try:
            from notif_horario import tick as notif_tick
            try:
                await notif_tick()
            except Exception as e:
                logger.warning(f"notif_tick: {e}")
            from routes_sdr import roleta_tick
            from routes_crm import crm_tick
            await roleta_tick()
            await crm_tick()
            await agenda_tick()
            from routes_meucrm import meucrm_tick
            await meucrm_tick()
            from rodada_crm import fu_padrao_tick
            try:
                from cadencia import cadencia_tick
                try:
                    await cadencia_tick()
                except Exception as e:
                    logger.error(f"cadencia_tick: {e}")
                await fu_padrao_tick()
                from avaliacoes import avaliacoes_tick
                await avaliacoes_tick()
                from aval_tickets import aval_tickets_tick
                await aval_tickets_tick()
                from rodada_import import termometro_tick
                await termometro_tick()
                from chaves import chaves_tick
                await chaves_tick()
            except Exception as e:
                logger.error(f"fu_padrao_tick: {e}")
            from routes_escala import escala_tick
            await escala_tick()
        except Exception as e:
            logger.error(f"agenda job: {e}")
        try:
            from imoveis_terceiros import exclusividade_tick
            await exclusividade_tick()
        except Exception as e:
            logger.error(f"exclusividade_tick: {e}")
        try:
            from lgpd_backup import backup_tick
            await backup_tick()
        except Exception as e:
            logger.error(f"backup_tick: {e}")
        try:
            from notif_central import resumo_tick
            await resumo_tick()
        except Exception as e:
            logger.error(f"resumo_tick: {e}")
        await asyncio.sleep(60)
