from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, get_current_user, require, audit, notify, manager_of, logger
from routes_leads import get_lead, lead_scope, hist, require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
TIPOS_IMOVEL = ["Loteamento", "Apartamento", "Casa", "Usados", "Chácara", "Fazenda"]
MOTIVOS = ["Sem perfil", "Minha Casa Minha Vida", "Comprou com terceiros", "Sem renda/crédito", "Não atende/sem contato", "Desistiu da compra",
           "Comprou outro produto da imobiliária", "Duplicado", "Outro"]
MOTIVOS_DESCARTE = ["Telefone inválido/inexistente", "Duplicado", "Spam/teste", "Contato falso", "Pediu para não ser mais contatado", "Fora da área de atuação", "Outro"]
CFG_PADRAO = {
    "colunas": [{"id": "novo", "nome": "Novo"}, {"id": "em_contato", "nome": "Em contato"}, {"id": "visita_agendada", "nome": "Visita agendada"},
                {"id": "visitou", "nome": "Visitou"}, {"id": "em_negociacao", "nome": "Em negociação"}, {"id": "proposta", "nome": "Proposta"},
                {"id": "vendido", "nome": "Vendido"}],
    "prazos": {"novo": 1, "em_contato": 2, "visitou": 1, "em_negociacao": 3, "proposta": 2},
    "motivos": MOTIVOS, "motivos_descarte": MOTIVOS_DESCARTE, "resumo_ativo": True, "resumo_hora": "08:00", "visita_dia_anterior_hora": "18:00", "visita_horas_antes": 2, "antecipar_plantao_dias": 2, "atraso_gerente_dias": 3,
}
CANAIS = {"ligacao": "Ligação", "whatsapp": "WhatsApp", "email": "E-mail", "visita": "Visita"}


async def crm_cfg():
    d = await db.settings.find_one({"id": "crm_cfg"}, {"_id": 0}) or {}
    return {**CFG_PADRAO, **{k: v for k, v in d.items() if k != "id"}}


def _utc(d):
    from datetime import timezone
    return d.astimezone(timezone.utc).isoformat()


def perfil_ok(u, tipo):
    p = u.get("perfil_atendimento") or ["Todos"]
    return not tipo or "Todos" in p or tipo in p


@router.get("/crm/config")
async def get_cfg(user=Depends(get_current_user)):
    return {**await crm_cfg(), "tipos_imovel": TIPOS_IMOVEL}


class CfgIn(BaseModel):
    colunas: list
    prazos: dict = {}
    motivos: list
    motivos_descarte: list = []
    visita_dia_anterior_hora: str = "18:00"
    visita_horas_antes: int = 2
    antecipar_plantao_dias: int = 2
    atraso_gerente_dias: int = 3
    resumo_ativo: bool = True
    resumo_hora: str = "08:00"
    confirmar: bool = False


@router.put("/crm/config")
async def put_cfg(body: CfgIn, user=Depends(require("config.gerenciar"))):
    d = body.model_dump()
    d["colunas"] = [{"id": c.get("id") or new_id()[:8], "nome": c["nome"].strip(), **({"cor": c["cor"]} if c.get("cor") else {})} for c in d["colunas"] if (c.get("nome") or "").strip()]
    d["motivos"] = [m.strip() for m in d["motivos"] if m.strip()]
    if len(d["colunas"]) < 2 or not d["motivos"]:
        raise HTTPException(400, "Informe ao menos 2 colunas e 1 motivo")
    if "Outro" not in d["motivos"]:
        d["motivos"].append("Outro")
    d["motivos_descarte"] = [m.strip() for m in d["motivos_descarte"] if m.strip()] or MOTIVOS_DESCARTE
    if "Outro" not in d["motivos_descarte"]:
        d["motivos_descarte"].append("Outro")
    d["prazos"] = {k: int(v) for k, v in d["prazos"].items() if v not in ("", None) and int(v) > 0}
    import re
    if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", d["resumo_hora"] or ""):
        raise HTTPException(400, "Horário do resumo inválido (use HH:MM)")
    # colunas seguem a mesma regra de "Fileiras do Kanban" (sistema protegido, leads migrados)
    from rodada_crm import FileirasIn, get_fileiras, put_fileiras
    atuais = {f["id"]: f for f in await get_fileiras(user)}
    fs = [{**atuais.get(c["id"], {}), "id": c["id"] if c["id"] in atuais else "", "nome": c["nome"], "ordem": i + 1, "ativa": True,
           **({"cor": c["cor"]} if c.get("cor") else {})} for i, c in enumerate(d["colunas"])]
    vistos = {c["id"] for c in d["colunas"]}
    fs += [{**f, "ordem": len(fs) + 1 + j} for j, f in enumerate(f for f in atuais.values() if not f.get("ativa", True) and f["id"] not in vistos)]
    await put_fileiras(FileirasIn(fileiras=fs, confirmar=d.pop("confirmar")), user)
    d.pop("colunas")
    await db.settings.update_one({"id": "crm_cfg"}, {"$set": d}, upsert=True)
    await audit(user, "config.crm", "settings", "crm_cfg", d)
    return {"ok": True}


def _cor(fu):
    if not fu:
        return None
    hoje = datetime.now(TZ).date().isoformat()
    dia = datetime.fromisoformat(fu).astimezone(TZ).date().isoformat()
    return "vermelho" if dia < hoje else ("amarelo" if dia == hoje else "verde")


def _card(ld, ids=None):
    from routes_crm import enriquecer
    ld = enriquecer(ld)
    ld["crm_etapa"] = ld.get("crm_etapa") or "novo"
    if ids and ld["crm_etapa"] not in ids:
        ld["crm_etapa"] = ids[0]
    ld["followup_cor"] = _cor(ld.get("proximo_followup"))
    return ld


async def _auto_fu(etapa, base=None):
    dias = (await crm_cfg())["prazos"].get(etapa)
    return iso((base or now()) + timedelta(days=int(dias))) if dias else None


@router.get("/crm")
async def meu_crm(corretor_id: Optional[str] = None, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    f = {**(await lead_scope(user)), "corretor_id": {"$ne": None}, "encerrado": None, "status": {"$nin": ["perdido"]}}
    if user["role"] == "CORRETOR" or (user["role"] == "SDR"):
        f["corretor_id"] = user["id"]
    elif corretor_id:
        f = {"$and": [f, {"corretor_id": corretor_id}]}
    leads = await db.leads.find(f, {"_id": 0, "historico": 0}).sort("created_at", -1).to_list(3000)
    from lead_reentrada import ordem_kanban
    from rodada_crm import mascarar
    leads = ordem_kanban(leads)
    cfg = await crm_cfg()
    ids = [c["id"] for c in cfg["colunas"]]
    from routes_comercial import _orc_scope
    lids, cids = [x["id"] for x in leads], [x["cliente_id"] for x in leads if x.get("cliente_id")]
    orcs = {}
    async for o in db.orcamentos.find({"$and": [{"$or": [{"lead_id": {"$in": lids}}, {"cliente_id": {"$in": cids}}]}, await _orc_scope(user)]},
                                      {"_id": 0, "id": 1, "lead_id": 1, "cliente_id": 1, "created_at": 1}).sort("created_at", -1):
        for k in {o.get("lead_id"), o.get("cliente_id")} - {None}:
            orcs.setdefault(k, []).append(o["id"])
    for x in leads:
        lst = list(dict.fromkeys(orcs.get(x["id"], []) + orcs.get(x.get("cliente_id") or "-", [])))
        x["orc_n"], x["orc_id"] = len(lst), lst[0] if lst else None
    return {"config": cfg, "leads": [mascarar(_card(x, ids), user) for x in leads]}


async def _set(lid, user, sets, desc, extra_push=None):
    await db.leads.update_one({"id": lid}, {"$set": sets, "$push": {"historico": hist(user, desc), **(extra_push or {})}})
    if user and user.get("id"):
        from lead_reentrada import limpar_reentrada
        await limpar_reentrada(lid)


class EtapaIn(BaseModel):
    etapa: str


@router.post("/crm/leads/{lid}/etapa")
async def mudar_etapa(lid: str, body: EtapaIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    cfg = await crm_cfg()
    nomes = {c["id"]: c["nome"] for c in cfg["colunas"]}
    if body.etapa not in nomes:
        raise HTTPException(400, "Situação inválida")
    de = ld.get("crm_etapa") or "novo"
    if de == body.etapa:
        return {"ok": True, "proximo_followup": ld.get("proximo_followup")}
    fu = await _auto_fu(body.etapa)
    sets = {"crm_etapa": body.etapa, "crm_etapa_em": iso(), "fu_avisos": [], **({"proximo_followup": fu, "fu_origem": "auto"} if fu else {})}
    if body.etapa == "vendido":
        sets["proximo_followup"] = None
        sets["vendido_em"] = iso()
    await _set(lid, user, sets, f"CRM: {nomes.get(de, de)} → {nomes[body.etapa]}" + (f" (próximo follow-up {_fmt(fu)})" if fu else ""))
    from routes_crm import parar_timer
    await parar_timer(lid, user, "mudança de situação no CRM")
    return {"ok": True, "proximo_followup": sets.get("proximo_followup")}


def _fmt(s):
    return datetime.fromisoformat(s).astimezone(TZ).strftime("%d/%m/%Y %H:%M") if s else ""


class ContatoIn(BaseModel):
    canal: str = ""
    resultado: str = ""
    texto: str = ""
    proximo: Optional[str] = None


@router.post("/crm/leads/{lid}/contato")
async def registrar_contato(lid: str, body: ContatoIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    from fu_efetividade import validar, registrar, rotulo
    await validar(body.canal, body.resultado)
    from routes_leads import to_utc
    if body.proximo:
        fu = to_utc(body.proximo)
    elif body.resultado == "nao_atendeu":
        from rodada_crm import _quando, _util_seguinte, TZ as TZ_
        agora = datetime.now(TZ_)
        fu = _quando(_util_seguinte(agora.date()), agora.strftime("%H:%M"))
    else:
        fu = await _auto_fu(ld.get("crm_etapa") or "novo")
    c = await registrar(ld, user, body.canal, body.resultado, body.texto, "contato", ld.get("proximo_followup"))
    await _set(lid, user, {"ultimo_contato": iso(), "proximo_followup": fu, "fu_avisos": [], "alerta_contato": False, "fu_origem": "corretor" if body.proximo else "auto"},
               f"Follow-up: contato · {rotulo(c)}" + (f" — {body.texto.strip()}" if body.texto.strip() else "") + (f" · próximo {_fmt(fu)}" if fu else ""),
               {"contatos": {"id": c["id"], "canal": body.canal, "resultado": body.resultado, "texto": body.texto.strip(), "em": iso(), "por": user["name"]}})
    from routes_crm import parar_timer
    await parar_timer(lid, user, c["canal_nome"])
    await db.crm_followups.insert_one({"id": new_id(), "lead_id": lid, "lead_nome": ld["nome"], "corretor_id": ld.get("corretor_id"), "por_id": user["id"],
                                       "canal": body.canal, "previsto_para": ld.get("proximo_followup"), "em": iso()})
    return {"ok": True, "proximo_followup": fu}


class FuIn(BaseModel):
    data: Optional[str] = None


@router.post("/crm/leads/{lid}/followup")
async def ajustar_fu(lid: str, body: FuIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    await get_lead(lid, user)
    from routes_leads import to_utc
    fu = to_utc(body.data) if body.data else None
    await _set(lid, user, {"proximo_followup": fu, "fu_avisos": [], "fu_origem": "corretor" if fu else None}, f"Próximo follow-up ajustado para {_fmt(fu) or 'sem data'}")
    return {"ok": True}


class NotaIn(BaseModel):
    texto: str = ""
    perfil: Optional[dict] = None
    tipo_imovel: Optional[str] = None


@router.post("/crm/leads/{lid}/anotacao")
async def anotar(lid: str, body: NotaIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    sets, push = {}, {}
    if body.perfil is not None:
        sets["perfil_cliente"] = {k: body.perfil.get(k, "") for k in ("renda", "entrada", "tipo_imovel", "regiao", "finalidade", "observacoes")}
    if body.tipo_imovel is not None:
        if body.tipo_imovel and body.tipo_imovel not in TIPOS_IMOVEL:
            raise HTTPException(400, "Tipo de imóvel inválido")
        sets["tipo_imovel"] = body.tipo_imovel
    if body.texto.strip():
        push["observacoes"] = {"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": body.texto.strip()}
    if not sets and not push:
        raise HTTPException(400, "Nada para salvar")
    await db.leads.update_one({"id": ld["id"]}, {**({"$set": sets} if sets else {}), "$push": {"historico": hist(user, "Anotação/perfil atualizado"), **push}})
    return {"ok": True}


class VisitaIn(BaseModel):
    inicio: str
    local: str = ""


@router.post("/crm/leads/{lid}/visita")
async def agendar_visita(lid: str, body: VisitaIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    from routes_leads import _novo_ag
    a = await _novo_ag(ld, body.inicio, "visita", body.local or ld["produto"]["nome"], user)
    await db.leads.update_one({"id": lid}, {"$set": {"crm_etapa": "visita_agendada", "proximo_followup": a["inicio"], "fu_avisos": []}})
    return a


def lembretes_visita(inicio, cfg):
    ini = datetime.fromisoformat(inicio).astimezone(TZ)
    h, m = (cfg.get("visita_dia_anterior_hora") or "18:00").split(":")
    vespera = (ini - timedelta(days=1)).replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    from datetime import timezone
    u = lambda d: iso(d.astimezone(timezone.utc))  # noqa: E731
    return [{"id": "vespera", "em": u(vespera)}, {"id": "horas", "em": u(ini - timedelta(hours=int(cfg.get("visita_horas_antes") or 2)))}]


async def imobiliaria_ids(corretor_id):
    g = await manager_of(corretor_id)
    ids = {g["id"]} if g else set()
    u = await db.users.find_one({"id": corretor_id}, {"_id": 0, "superior_id": 1})
    sup = await db.users.find_one({"id": u["superior_id"], "role": "SUPERVISOR"}, {"_id": 0, "id": 1}) if u and u.get("superior_id") else None
    if sup:
        ids.add(sup["id"])
    return list(ids)


async def aviso_visita(a, evento, user=None):
    """Notifica a imobiliária (gerente/supervisor + ADMIN) sobre visita agendada/remarcada/cancelada."""
    try:
        d = datetime.fromisoformat(a["inicio"]).astimezone(TZ)
    except (ValueError, TypeError):
        return
    base = f"{a['corretor_nome']} {{v}} visita de {a['lead_nome']} no {a['produto_nome']} em {d.strftime('%d/%m/%Y')} às {d.strftime('%H:%M')}"
    txt = base.format(v={"agendada": "agendou", "remarcada": "remarcou a", "cancelada": "cancelou a"}[evento])
    await notify(f"visita.{evento}", f"Visita {evento}", txt, user["id"] if user else None, extra_users=await imobiliaria_ids(a["corretor_id"]), link="/agenda", admins=True)


async def visita_tick():
    cfg = await crm_cfg()
    t = iso()
    async for a in db.agenda.find({"tipo": "visita", "status": {"$in": ["agendado", "confirmado"]}, "lembretes": {"$elemMatch": {"enviado": {"$ne": True}, "em": {"$lte": t}}}}, {"_id": 0}):
        for lb in a["lembretes"]:
            if lb.get("enviado") or lb["em"] > t:
                continue
            r = await db.agenda.update_one({"id": a["id"], "lembretes": {"$elemMatch": {"id": lb["id"], "enviado": {"$ne": True}}}}, {"$set": {"lembretes.$.enviado": True}})
            if not r.modified_count or a["inicio"] < t:
                continue
            try:
                d = datetime.fromisoformat(a["inicio"]).astimezone(TZ)
            except (ValueError, TypeError):
                continue
            quando = "amanhã" if lb["id"] == "vespera" else f"em {cfg.get('visita_horas_antes', 2)}h"
            await notify("visita.lembrete", f"Lembrete: visita {quando}", f"{a['corretor_nome']} · visita de {a['lead_nome']} no {a['produto_nome']} em {d.strftime('%d/%m/%Y')} às {d.strftime('%H:%M')}",
                         None, extra_users=[a["corretor_id"]] + await imobiliaria_ids(a["corretor_id"]), link="/agenda", admins=True)


async def followup_tick():
    cfg = await crm_cfg()
    agora = datetime.now(TZ)
    hoje = agora.date().isoformat()
    if agora.strftime("%H:%M") < "08:00":
        return
    fim_hoje = _utc(datetime.combine(agora.date() + timedelta(days=1), datetime.min.time(), TZ))
    async for ld in db.leads.find({"encerrado": None, "corretor_id": {"$ne": None}, "proximo_followup": {"$ne": None, "$lt": fim_hoje},
                                   "fu_avisos": {"$ne": hoje}, "status": {"$nin": ["perdido"]}}, {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "corretor_nome": 1, "proximo_followup": 1, "fu_origem": 1, "fu_padrao": 1}):
        if ld.get("fu_origem") == "padrao" and ld["proximo_followup"] > iso():
            continue  # follow-up padrão: avisa no dia/horário da etapa
        await db.leads.update_one({"id": ld["id"]}, {"$addToSet": {"fu_avisos": hoje}})
        dia = datetime.fromisoformat(ld["proximo_followup"]).astimezone(TZ).date()
        atraso = (agora.date() - dia).days
        msg = f"{ld['nome']}: follow-up " + ("de hoje" if atraso <= 0 else f"atrasado há {atraso} dia(s)")
        if ld.get("fu_origem") == "padrao":
            n = (ld.get("fu_padrao") or {}).get("etapa_n")
            await notify("crm.followup", f"Follow-up: {ld['nome']} – etapa {n}" if atraso <= 0 else "Follow-up atrasado", f"Follow-up: {ld['nome']} – etapa {n}" + ("" if atraso <= 0 else f" (atrasado há {atraso} dia(s))"),
                         None, extra_users=[ld["corretor_id"]], link=f"/meu-crm?lead={ld['id']}", admins=False)
        else:
            await notify("crm.followup", "Follow-up para fazer" if atraso <= 0 else "Follow-up atrasado", msg, None, extra_users=[ld["corretor_id"]], link="/meu-crm", admins=False)
        if atraso > int(cfg["atraso_gerente_dias"]):
            g = await manager_of(ld["corretor_id"])
            if g:
                await notify("crm.followup_gerente", "Follow-up atrasado na equipe", f"{ld['corretor_nome']} · {msg}", None, extra_users=[g["id"]], link="/meu-crm", admins=False)


async def followups_plantao(corretor_id, cfg=None, dia=None):
    cfg = cfg or await crm_cfg()
    hoje = dia or datetime.now(TZ).date()
    lim = _utc(datetime.combine(hoje + timedelta(days=1), datetime.min.time(), TZ))
    lim_ant = _utc(datetime.combine(hoje + timedelta(days=1 + int(cfg["antecipar_plantao_dias"])), datetime.min.time(), TZ))
    base = {"encerrado": None, "corretor_id": corretor_id, "status": {"$nin": ["perdido"]}}
    hoje_l = await db.leads.find({**base, "proximo_followup": {"$ne": None, "$lt": lim}}, {"_id": 0, "id": 1, "nome": 1, "proximo_followup": 1}).to_list(200)
    prox = await db.leads.find({**base, "proximo_followup": {"$gte": lim, "$lt": lim_ant}}, {"_id": 0, "id": 1, "nome": 1, "proximo_followup": 1}).to_list(200)
    return hoje_l, prox


async def plantao_tick():
    from routes_escala import _publicados, avisar
    agora = datetime.now(TZ)
    cfg = await crm_cfg()
    for p in await _publicados({"data": agora.date().isoformat(), "aviso_inicio": {"$ne": True}, "corretor_id": {"$ne": None}}):
        if (p.get("inicio") or "00:00") > agora.strftime("%H:%M"):
            continue
        r = await db.plantoes.update_one({"id": p["id"], "aviso_inicio": {"$ne": True}}, {"$set": {"aviso_inicio": True}})
        if not r.modified_count:
            continue
        hoje_l, prox = await followups_plantao(p["corretor_id"], cfg)
        msg = f"Seu plantão no {p['local_nome']} começou ({p['inicio']}–{p['fim']})." + msg_followups(hoje_l, prox, cfg)
        try:
            await avisar([p["corretor_id"]], "Início do plantão", msg, link="/meu-crm")
        except Exception as e:
            logger.warning(f"aviso início plantão: {e}")


async def meucrm_tick():
    for f in (visita_tick, followup_tick, plantao_tick, resumo8h_tick, resumo_gestor_tick):
        try:
            await f()
        except Exception as e:
            logger.error(f"meucrm {f.__name__}: {e}")


def msg_followups(hoje_l, prox, cfg, quando="hoje"):
    msg = ""
    if hoje_l:
        msg += f" Follow-ups para fazer {quando} no plantão: " + ", ".join(x["nome"] for x in hoje_l[:15]) + "."
    if prox:
        msg += f" Sugestão: antecipe também {len(prox)} follow-up(s) dos próximos {cfg['antecipar_plantao_dias']} dia(s): " + ", ".join(x["nome"] for x in prox[:10]) + "."
    return msg


@router.get("/crm/plantao-followups")
async def plantao_fus(dia: Optional[str] = None, user=Depends(get_current_user)):
    from datetime import date
    hoje_l, prox = await followups_plantao(user["id"], dia=date.fromisoformat(dia) if dia else None)
    return {"hoje": hoje_l, "proximos": prox}


class EncerrarIn(BaseModel):
    motivo: str
    texto: str = ""
    recontatar_em: Optional[str] = None


@router.post("/crm/leads/{lid}/encerrar")
async def encerrar(lid: str, body: EncerrarIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    cfg = await crm_cfg()
    if body.motivo not in cfg["motivos"]:
        raise HTTPException(400, "Selecione o motivo do encerramento")
    if body.motivo == "Outro" and not body.texto.strip():
        raise HTTPException(400, "Descreva o motivo em 'Outro'")
    enc = {"motivo": body.motivo, "texto": body.texto.strip(), "em": iso(), "por_id": user["id"], "por_nome": user["name"],
           "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"), "etapa": ld.get("crm_etapa") or "novo",
           "recontatar_em": (body.recontatar_em or "")[:10] or None, "recontato_avisado": False}
    # Regra A: o lead sai do perfil do corretor e vai para "Encerrados – pode contatar"
    await _set(lid, user, {"encerrado": enc, "status": "perdido", "motivo_perda": body.motivo + (f": {enc['texto']}" if enc["texto"] else ""), "proximo_followup": None,
                           "corretor_id": None, "corretor_nome": None, "oferta": None},
               f"Encerrado — motivo: {body.motivo}" + (f" ({enc['texto']})" if enc["texto"] else "") + f" · corretor: {ld.get('corretor_nome') or '-'}"
               + (f" · recontatar em {enc['recontatar_em']}" if enc["recontatar_em"] else ""),
               extra_push={"saidas": {"tipo": "encerrados", "motivo": body.motivo, "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"), "em": enc["em"]}})
    from routes_crm import parar_timer
    await parar_timer(lid, user, "encerramento")
    await db.agenda.update_many({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}, {"$set": {"status": "cancelado"}, "$push": {"historico": hist(user, "Cancelado: lead encerrado")}})
    await audit(user, "lead.encerrado", "lead", lid, {"motivo": body.motivo})
    return {"ok": True}


ENC_PERMS = ("leads.gerenciar",)


@router.get("/crm/encerrados")
async def encerrados(motivo: Optional[str] = None, corretor_id: Optional[str] = None, de: Optional[str] = None, ate: Optional[str] = None,
                     user=Depends(require("leads.gerenciar"))):
    f = {"$and": [await lead_scope(user), {"encerrado": {"$ne": None}}, {"descarte_pendente": {"$ne": True}}]}
    if motivo:
        f["encerrado.motivo"] = motivo
    if corretor_id:
        f["encerrado.corretor_id"] = corretor_id
    if de or ate:
        f["encerrado.em"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T23:59:59.999999+00:00"} if ate else {})}
    leads = await db.leads.find(f, {"_id": 0, "historico": 0, "observacoes": 0}).sort("encerrado.em", -1).to_list(3000)
    painel = {}
    for x in leads:
        e = x["encerrado"] if isinstance(x.get("encerrado"), dict) else {"motivo": "-"}
        x["encerrado"] = {"motivo": "-", **e}
        row = painel.setdefault(e.get("corretor_id") or "-", {"corretor_nome": e.get("corretor_nome") or "—", "total": 0, "motivos": {}})
        row["total"] += 1
        m = e.get("motivo") or "-"
        row["motivos"][m] = row["motivos"].get(m, 0) + 1
    return {"leads": leads, "painel": sorted(painel.values(), key=lambda r: r["corretor_nome"])}


class ReativarIn(BaseModel):
    corretor_id: Optional[str] = None
    roleta: bool = False
    confirmar_excecao: bool = False


@router.post("/crm/leads/{lid}/reativar")
async def reativar(lid: str, body: ReativarIn, user=Depends(require("leads.gerenciar"))):
    ld = await get_lead(lid, user)
    if not ld.get("encerrado"):
        raise HTTPException(400, "Lead não está encerrado")
    if body.roleta:
        from routes_sdr import roleta_do_produto
        if not await roleta_do_produto(ld["produto"]["id"]):
            raise HTTPException(400, "Nenhuma roleta ativa para o produto; atribua a um corretor")
    elif body.corretor_id:
        c = await db.users.find_one({"id": body.corretor_id, "active": True}, {"_id": 0})
        if not c:
            raise HTTPException(400, "Corretor não encontrado")
        prod = c.get("produto") or {"modo": "todos"}
        fora_prod = prod.get("modo") == "focado" and ld["produto"]["id"] not in prod.get("itens", [])
        fora_perfil = not perfil_ok(c, ld.get("tipo_imovel"))
        if (fora_prod or fora_perfil) and not body.confirmar_excecao:
            msg = "; ".join(([f"Este corretor não atende o produto {ld['produto']['nome']}"] if fora_prod else []) + ([f"Tipo de imóvel {ld['tipo_imovel']} fora do perfil de atendimento do corretor"] if fora_perfil else []))
            raise HTTPException(409, {"code": "produto_nao_atendido", "message": msg, "leads": [lid]})
    motivo_ant = ld["encerrado"].get("motivo", "-") if isinstance(ld["encerrado"], dict) else "-"
    reab = {"encerrado": None, "crm_etapa": "novo", "motivo_perda": None, "oferta": None}
    if body.corretor_id:
        # atribui ANTES de limpar o encerramento: o lead ainda está no escopo de quem reativa (nada fica órfão se falhar)
        from routes_leads import atribuir, AtribuirIn
        out = await atribuir(AtribuirIn(lead_ids=[lid], corretor_id=body.corretor_id, confirmar_excecao=body.confirmar_excecao), user)
        await db.leads.update_one({"id": lid}, {"$set": {**reab, "status": "atribuido"}, "$push": {"historico": hist(user, f"Reativado (encerrado por {motivo_ant})")}})
        return out
    await db.leads.update_one({"id": lid}, {"$set": {**reab, "status": "novo", "corretor_id": None, "corretor_nome": None}, "$push": {"historico": hist(user, f"Reativado (encerrado por {motivo_ant})")}})
    if body.roleta:
        from routes_sdr import roleta_do_produto, enviar_para_roleta
        r = await roleta_do_produto(ld["produto"]["id"])
        m = await enviar_para_roleta({**ld, "corretor_id": None}, r, user)
        return {"ok": True, "roleta": r["nome"], "ofertado_a": m["nome"] if m else None}
    return {"ok": True}


class PerfilAtIn(BaseModel):
    perfil: list


@router.put("/equipe/{uid}/perfil-atendimento")
async def perfil_atendimento(uid: str, body: PerfilAtIn, user=Depends(require("equipe.editar"))):
    p = [x for x in body.perfil if x in TIPOS_IMOVEL or x == "Todos"] or ["Todos"]
    if "Todos" in p:
        p = ["Todos"]
    r = await db.users.update_one({"id": uid}, {"$set": {"perfil_atendimento": p}})
    if not r.matched_count:
        raise HTTPException(404, "Usuário não encontrado")
    await audit(user, "usuario.perfil_atendimento", "user", uid, {"perfil": p})
    return {"ok": True, "perfil_atendimento": p}


class ContatoUIn(BaseModel):
    email: str = ""
    phone: str = ""


@router.post("/equipe/{uid}/gerar-acesso")
async def gerar_acesso(uid: str, body: ContatoUIn, user=Depends(require("equipe.editar"))):
    import re
    from routes_users import _issue_access
    u = await db.users.find_one({"id": uid, "excluido": {"$ne": True}}, {"_id": 0})
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    email = (body.email or u.get("email") or "").strip().lower()
    phone = re.sub(r"\D", "", body.phone or u.get("phone") or "")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or len(phone) < 10:
        raise HTTPException(400, "Informe e-mail e WhatsApp válidos para gerar o acesso")
    if await db.users.find_one({"email": email, "id": {"$ne": uid}}, {"_id": 0, "id": 1}):
        raise HTTPException(400, "E-mail já usado por outro usuário")
    await db.users.update_one({"id": uid}, {"$set": {"email": email, "phone": phone, "active": True, "acesso_pendente": False}})
    temp, sent = await _issue_access(uid, email, u["name"])
    await audit(user, "usuario.acesso_gerado", "user", uid)
    return {"temp_password": temp, "email_sent": sent, "name": u["name"], "email": email, "phone": phone, "id": uid}


@router.get("/crm/resumo-dia")
async def resumo_dia(corretor_id: Optional[str] = None, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    """Resumo do dia do Meu CRM: follow-ups de hoje, atrasados e visitas de hoje (horário de Brasília)."""
    hoje = datetime.now(TZ).date()
    ini = _utc(datetime.combine(hoje, datetime.min.time(), TZ))
    fim = _utc(datetime.combine(hoje + timedelta(days=1), datetime.min.time(), TZ))
    f = {**(await lead_scope(user)), "corretor_id": {"$ne": None}, "encerrado": None, "status": {"$nin": ["perdido"]}}
    if user["role"] in ("CORRETOR", "SDR"):
        f["corretor_id"] = user["id"]
    elif corretor_id:
        f = {"$and": [f, {"corretor_id": corretor_id}]}
    proj = {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "produto": 1, "proximo_followup": 1, "crm_etapa": 1, "corretor_nome": 1, "corretor_id": 1, "cliente_id": 1}
    fus = await db.leads.find({"$and": [f, {"proximo_followup": {"$ne": None, "$lt": fim}}]}, proj).sort("proximo_followup", 1).to_list(500)
    hoje_l = [x for x in fus if x["proximo_followup"] >= ini]
    atras = [{**x, "dias_atraso": (hoje - datetime.fromisoformat(x["proximo_followup"]).astimezone(TZ).date()).days} for x in fus if x["proximo_followup"] < ini]
    lids = await db.leads.distinct("id", f)
    vis = await db.agenda.find({"tipo": "visita", "lead_id": {"$in": lids}, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": ini, "$lt": fim}},
                               {"_id": 0, "id": 1, "lead_id": 1, "lead_nome": 1, "produto_nome": 1, "inicio": 1, "local": 1, "status": 1, "corretor_nome": 1}).sort("inicio", 1).to_list(200)
    return {"data": hoje.isoformat(), "followups_hoje": hoje_l, "atrasados": atras, "visitas_hoje": vis}


def _dia_utc():
    hoje = datetime.now(TZ).date()
    return hoje, _utc(datetime.combine(hoje, datetime.min.time(), TZ)), _utc(datetime.combine(hoje + timedelta(days=1), datetime.min.time(), TZ))


async def meta_dia(corretor_ids):
    """Meta do dia por corretor: concluídos = contatos registrados hoje em follow-ups que venciam até hoje;
    pendentes = leads com follow-up até hoje ainda sem contato; previstos = concluídos + pendentes."""
    hoje, ini, fim = _dia_utc()
    out = {c: {"concluidos": 0, "pendentes_hoje": 0, "atrasados": 0, "atrasados_lista": []} for c in corretor_ids}
    vistos = set()
    async for f in db.crm_followups.find({"corretor_id": {"$in": corretor_ids}, "em": {"$gte": ini, "$lt": fim}, "previsto_para": {"$ne": None, "$lt": fim}}, {"_id": 0}).sort("em", 1):
        if f["lead_id"] in vistos:
            continue
        vistos.add(f["lead_id"])
        out[f["corretor_id"]]["concluidos"] += 1
    async for ld in db.leads.find({"corretor_id": {"$in": corretor_ids}, "encerrado": None, "status": {"$nin": ["perdido"]}, "proximo_followup": {"$ne": None, "$lt": fim}},
                                  {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "corretor_id": 1, "proximo_followup": 1, "produto.nome": 1, "crm_etapa": 1}).sort("proximo_followup", 1):
        o = out[ld["corretor_id"]]
        if ld["proximo_followup"] >= ini:
            o["pendentes_hoje"] += 1
        else:
            o["atrasados"] += 1
            o["atrasados_lista"].append({**ld, "dias_atraso": (hoje - datetime.fromisoformat(ld["proximo_followup"]).astimezone(TZ).date()).days})
    for o in out.values():
        o["previstos"] = o["concluidos"] + o["pendentes_hoje"] + o["atrasados"]
        o["pct"] = round(o["concluidos"] / o["previstos"] * 100) if o["previstos"] else 100
    return out


@router.get("/crm/meta-dia")
async def get_meta(corretor_id: Optional[str] = None, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    cid = corretor_id if corretor_id and "leads.gerenciar" in user["permissions"] else user["id"]
    m = (await meta_dia([cid]))[cid]
    m.pop("atrasados_lista")
    return {"data": _dia_utc()[0].isoformat(), **m}


@router.get("/crm/painel-gestor")
async def painel_gestor(user=Depends(require("leads.gerenciar"))):
    if user["role"] not in ("ADMIN", "GERENTE", "SUPERVISOR"):
        raise HTTPException(403, "Painel do gestor é para gerente, supervisor ou ADMINISTRADOR")
    from core import visible_owner_ids
    ids = await visible_owner_ids(user)
    f = {"role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}, "active": True, "pending": {"$ne": True}}
    if ids is not None:
        f["id"] = {"$in": [i for i in ids if i != user["id"]]}
    us = await db.users.find(f, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(500)
    metas = await meta_dia([u["id"] for u in us])
    linhas = [{"corretor_id": u["id"], "corretor_nome": u["name"], "role": u["role"], **metas[u["id"]]} for u in us]
    linhas.sort(key=lambda r: (-r["atrasados"], r["corretor_nome"]))
    tot = {k: sum(r[k] for r in linhas) for k in ("concluidos", "pendentes_hoje", "atrasados", "previstos")}
    return {"data": _dia_utc()[0].isoformat(), "equipe": linhas, "totais": tot}


async def _resumo_txt(uid):
    hoje, ini, fim = _dia_utc()
    base = {"corretor_id": uid, "encerrado": None, "status": {"$nin": ["perdido"]}}
    fus = await db.leads.find({**base, "proximo_followup": {"$ne": None, "$lt": fim}}, {"_id": 0, "nome": 1, "proximo_followup": 1}).sort("proximo_followup", 1).to_list(500)
    hoje_l = [x for x in fus if x["proximo_followup"] >= ini]
    atras = [x for x in fus if x["proximo_followup"] < ini]
    lids = await db.leads.distinct("id", base)
    vis = await db.agenda.find({"tipo": "visita", "lead_id": {"$in": lids}, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": ini, "$lt": fim}},
                               {"_id": 0, "lead_nome": 1, "inicio": 1}).sort("inicio", 1).to_list(50)
    partes = [f"{len(hoje_l)} follow-up(s) para hoje", f"{len(atras)} atrasado(s)", f"{len(vis)} visita(s)"]
    corpo = "Bom dia! Hoje você tem " + ", ".join(partes) + "."
    if vis:
        corpo += " Visitas: " + ", ".join(f"{datetime.fromisoformat(v['inicio']).astimezone(TZ).strftime('%H:%M')} {v['lead_nome']}" for v in vis[:5]) + "."
    if atras:
        corpo += " Comece pelos atrasados: " + ", ".join(x["nome"] for x in atras[:5]) + "."
    return corpo, len(hoje_l) + len(atras) + len(vis)


async def enviar_resumo(uid):
    corpo, _ = await _resumo_txt(uid)
    from cadencia import resumo_linha
    lin = await resumo_linha(uid)
    if lin:
        corpo = f"{corpo} {lin}" if corpo else lin
    await notify("crm.resumo_dia", "Resumo do dia", corpo, None, extra_users=[uid], link="/cadencia" if lin else "/meu-crm", admins=False)
    return corpo


async def resumo8h_tick():
    cfg = await crm_cfg()
    if not cfg.get("resumo_ativo", True):
        return
    agora = datetime.now(TZ)
    if agora.strftime("%H:%M") < (cfg.get("resumo_hora") or "08:00") or agora.hour >= 12:
        return
    dia = agora.date().isoformat()
    async for u in db.users.find({"role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}, "active": True, "pending": {"$ne": True}, "acesso_pendente": {"$ne": True},
                                  "resumo_8h": {"$ne": False}, "resumo_enviado": {"$ne": dia}}, {"_id": 0, "id": 1}):
        r = await db.users.update_one({"id": u["id"], "resumo_enviado": {"$ne": dia}}, {"$set": {"resumo_enviado": dia}})
        if r.modified_count:
            try:
                await enviar_resumo(u["id"])
            except Exception as e:
                logger.warning(f"resumo 8h: {e}")


@router.get("/crm/resumo-8h")
async def get_resumo8h(user=Depends(get_current_user)):
    cfg = await crm_cfg()
    web = await db.push_subs.count_documents({"user_id": user["id"]})
    app = await db.expo_push_tokens.count_documents({"user_id": user["id"]})
    return {"ativo_geral": cfg.get("resumo_ativo", True), "hora": cfg.get("resumo_hora") or "08:00", "receber": user.get("resumo_8h", True) is not False,
            "gestor": user["role"] in ("ADMIN", "GERENTE", "SUPERVISOR"), "receber_gestor": user.get("resumo_gestor", True) is not False,
            "dispositivos_web": web, "dispositivos_app": app, "ultimo_envio": user.get("resumo_enviado")}


class Resumo8hIn(BaseModel):
    receber: bool


@router.put("/crm/resumo-8h")
async def put_resumo8h(body: Resumo8hIn, user=Depends(get_current_user)):
    await db.users.update_one({"id": user["id"]}, {"$set": {"resumo_8h": body.receber}})
    return {"ok": True}


@router.post("/crm/resumo-8h/teste")
async def teste_resumo8h(user=Depends(get_current_user)):
    corpo = await enviar_resumo(user["id"])
    web = await db.push_subs.count_documents({"user_id": user["id"]})
    app = await db.expo_push_tokens.count_documents({"user_id": user["id"]})
    return {"mensagem": corpo, "dispositivos_web": web, "dispositivos_app": app}


async def _equipe_ids(user):
    from core import visible_owner_ids
    ids = await visible_owner_ids(user)
    f = {"role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}, "active": True, "pending": {"$ne": True}}
    if ids is not None:
        f["id"] = {"$in": [i for i in ids if i != user["id"]]}
    return await db.users.find(f, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(500)


async def resumo_gestor_txt(user):
    us = await _equipe_ids(user)
    nomes = {u["id"]: u["name"] for u in us}
    if not us:
        return None
    metas = await meta_dia(list(nomes))
    _, ini, fim = _dia_utc()
    lids = await db.leads.distinct("id", {"corretor_id": {"$in": list(nomes)}, "encerrado": None})
    vis = await db.agenda.find({"tipo": "visita", "lead_id": {"$in": lids}, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": ini, "$lt": fim}},
                               {"_id": 0, "lead_nome": 1, "inicio": 1, "corretor_nome": 1}).sort("inicio", 1).to_list(100)
    atr = sum(m["atrasados"] for m in metas.values())
    corpo = f"Bom dia! Equipe hoje: {atr} follow-up(s) atrasado(s) e {len(vis)} visita(s)."
    top = sorted([(m["atrasados"], nomes[c]) for c, m in metas.items() if m["atrasados"]], reverse=True)[:6]
    if top:
        corpo += " Atrasados por corretor: " + ", ".join(f"{n} {q}" for q, n in top) + "."
    if vis:
        corpo += " Visitas: " + ", ".join(f"{datetime.fromisoformat(v['inicio']).astimezone(TZ).strftime('%H:%M')} {v['corretor_nome']} com {v['lead_nome']}" for v in vis[:6]) + "."
    return corpo


async def enviar_resumo_gestor(uid):
    u = await db.users.find_one({"id": uid}, {"_id": 0, "password_hash": 0})
    corpo = await resumo_gestor_txt(u)
    if corpo:
        await notify("crm.resumo_gestor", "Resumo da equipe", corpo, None, extra_users=[uid], link="/meu-crm?aba=gestor", admins=False)
    return corpo


async def resumo_gestor_tick():
    cfg = await crm_cfg()
    agora = datetime.now(TZ)
    if not cfg.get("resumo_ativo", True) or agora.strftime("%H:%M") < (cfg.get("resumo_hora") or "08:00") or agora.hour >= 12:
        return
    dia = agora.date().isoformat()
    async for u in db.users.find({"role": {"$in": ["GERENTE", "SUPERVISOR", "ADMIN"]}, "active": True, "pending": {"$ne": True}, "acesso_pendente": {"$ne": True},
                                  "resumo_gestor": {"$ne": False}, "resumo_gestor_enviado": {"$ne": dia}}, {"_id": 0, "id": 1}):
        r = await db.users.update_one({"id": u["id"], "resumo_gestor_enviado": {"$ne": dia}}, {"$set": {"resumo_gestor_enviado": dia}})
        if r.modified_count:
            try:
                await enviar_resumo_gestor(u["id"])
            except Exception as e:
                logger.warning(f"resumo gestor: {e}")


async def ranking_semana(user, semana=0):
    hoje = datetime.now(TZ).date()
    seg = hoje - timedelta(days=hoje.weekday()) - timedelta(weeks=semana)
    ini, fim = _utc(datetime.combine(seg, datetime.min.time(), TZ)), _utc(datetime.combine(seg + timedelta(days=7), datetime.min.time(), TZ))
    us = await _equipe_ids(user)
    cont = {u["id"]: set() for u in us}
    async for f in db.crm_followups.find({"corretor_id": {"$in": list(cont)}, "em": {"$gte": ini, "$lt": fim}, "previsto_para": {"$ne": None}}, {"_id": 0, "corretor_id": 1, "lead_id": 1, "em": 1}):
        cont[f["corretor_id"]].add((f["lead_id"], datetime.fromisoformat(f["em"]).astimezone(TZ).date()))
    linhas = sorted([{"corretor_id": u["id"], "corretor_nome": u["name"], "concluidos": len(cont[u["id"]])} for u in us], key=lambda r: (-r["concluidos"], r["corretor_nome"]))
    pos, ult = 0, None
    for i, r in enumerate(linhas):
        if r["concluidos"] != ult:
            pos, ult = i + 1, r["concluidos"]
        r["posicao"] = pos
    return {"inicio": seg.isoformat(), "fim": (seg + timedelta(days=6)).isoformat(), "ranking": linhas}


@router.get("/crm/ranking-semanal")
async def get_ranking(semana: int = 0, user=Depends(require("leads.gerenciar"))):
    if user["role"] not in ("ADMIN", "GERENTE", "SUPERVISOR"):
        raise HTTPException(403, "Ranking é para gerente, supervisor ou ADMINISTRADOR")
    return await ranking_semana(user, max(0, min(semana, 12)))


@router.post("/crm/resumo-gestor/teste")
async def teste_resumo_gestor(user=Depends(require("leads.gerenciar"))):
    if user["role"] not in ("ADMIN", "GERENTE", "SUPERVISOR"):
        raise HTTPException(403, "Somente gestores")
    return {"mensagem": await enviar_resumo_gestor(user["id"]) or "Nenhum corretor na sua equipe."}


class GestorIn(BaseModel):
    receber: bool


@router.put("/crm/resumo-gestor")
async def put_resumo_gestor(body: GestorIn, user=Depends(get_current_user)):
    await db.users.update_one({"id": user["id"]}, {"$set": {"resumo_gestor": body.receber}})
    return {"ok": True}
