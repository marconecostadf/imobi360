"""Etapa 7 – Central de notificações: PRIORIDADE (urgente/normal/informativa) por tipo, preferências de push e RESUMO DIÁRIO dos gerentes.
Não altera quando nem para quem as notificações são geradas: só classifica, organiza e filtra o PUSH."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, get_current_user, require, notify, visible_owner_ids, NOTIF_CRITICOS, NOTIF_TIPOS, tipo_notif

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
GESTORES = ("GERENTE", "GERENTE_ADM", "DIRETOR")
PRIO_LABEL = {"urgente": "Urgente", "normal": "Normal", "informativa": "Informativa"}

# (chave, rótulo, prioridade, prefixos de evento) – a 1ª que casar vale
CATALOGO = [
    ("roleta_lead", "Lead novo recebido da roleta", "urgente", ("lead.atribuido", "roleta.oferta", "roleta.plantao_confirmar")),
    ("plantao_aviso", "Aviso de plantão (véspera e 2 horas antes)", "urgente", ("escala.aviso_plantao", "roleta.plantao_lembrete", "roleta.plantao_turno", "roleta.plantao_presenca")),
    ("escala_propria", "Alteração na própria escala", "urgente", ("escala.alterada", "escala.excluida", "escala.indisponivel_escalado")),
    ("ticket_atrasado", "Ticket de preço a estudar ATRASADO", "urgente", ()),
    ("sessao", "Nova sessão/acesso", "urgente", ("sessao.",)),
    ("backup", "Falha de backup", "urgente", ("backup.",)),
    ("criticos_sistema", "Aprovações e pendências críticas", "urgente", ()),
    ("triagem", "Triagem SDR – lead sem produto/origem", "urgente", ("triagem.",)),
    ("lead_voltou", "Cliente voltou a fazer contato", "normal", ("lead.voltou",)),
    ("resumo_diario", "Resumo diário da equipe", "normal", ("resumo.gerente",)),
    ("oferta_plantao", "Nova oferta de plantão (gerentes)", "normal", ("escala.oferta",)),
    ("followup", "Follow-up do dia/vencido", "normal", ("crm.followup", "crm.resumo", "agenda.atrasado")),
    ("agenda", "Agendamentos", "normal", ("agenda.", "visita.")),
    ("tenho_cliente", "\"Tenho cliente\"", "normal", ("imovel.tenho_cliente",)),
    ("transferencia", "Transferência de lead", "normal", ("lead.transferido", "lead.transferencia_pendente")),
    ("ticket_preco", "Ticket de preço a estudar (até 5 dias)", "normal", ("avaliacao.preco_estudar",)),
    ("avaliacao", "Avaliação aprovada/descartada", "normal", ("avaliacao.",)),
    ("exclusividade_prazo", "Exclusividade a vencer", "normal", ("imovel.exclusividade_prazo",)),
    ("chaves_materiais", "Chaves e materiais", "normal", ("chaves.", "materiais.")),
    ("imovel_novo", "Novo imóvel de terceiros", "informativa", ("imovel.novo", "imovel.reativado")),
    ("exclusividade_nova", "Exclusividade nova", "informativa", ("imovel.exclusividade",)),
    ("versao", "Novidades da versão", "informativa", ("versao.", "app.", "tabela.publicada")),
    ("gerais", "Demais avisos gerais", "informativa", ("equipe.aniversario", "equipe.parabens", "mensagem.", "sistema.", "config.", "teste.")),
]
CAT = {c[0]: {"chave": c[0], "label": c[1], "prioridade": c[2]} for c in CATALOGO}
# demais eventos de negócio: prioridade normal, agrupados pela categoria que já existia (leads, propostas, financeiro…)
for _t, _l in NOTIF_TIPOS.items():
    CAT.setdefault(_t, {"chave": _t, "label": f"Outros – {_l}", "prioridade": "informativa" if _t in ("sistema", "mensagens") else "normal"})


def classificar(event, critico=False, extra=None):
    ev = event or ""
    if ev == "avaliacao.preco_estudar" and ((extra or {}).get("urgente") or critico):
        return CAT["ticket_atrasado"]
    k = next((k for k, _, _, pref in CATALOGO if pref and any(ev.startswith(p) for p in pref)), None)
    if ev in NOTIF_CRITICOS or critico:  # o que já era crítico continua chegando sempre
        return CAT[k] if k and CAT[k]["prioridade"] == "urgente" else CAT["criticos_sistema"]
    return CAT[k] if k else CAT[tipo_notif(ev)]


def marcar(doc):
    c = classificar(doc.get("event"), doc.get("critico"), doc)
    doc["categoria"], doc["prioridade"] = c["chave"], c["prioridade"]
    return doc


async def _prefs(uid):
    u = await db.users.find_one({"id": uid}, {"_id": 0, "notif_prefs": 1, "role": 1}) or {}
    return u, (u.get("notif_prefs") or {})


# pedem ação do próprio gestor: o "só no resumo" não corta
ACAO_GESTOR = ("escala.aviso_falhou", "escala.conflito", "escala.erro", "escala.restricao", "escala.vagas_pendentes", "lead.transferencia_pendente", "lead.pedido_telefone",
               "lead.descarte", "lead.vencido", "lead.duplic", "solicitacao.", "roleta.", "plantao.notif_off", "usuario.", "boleto.solicitado", "materiais.", "chaves.escalonamento")


def so_resumo(u, prefs):
    return (u or {}).get("role") in GESTORES and prefs.get("so_resumo", True)


def bloqueio_push(it, u, prefs):
    """Motivo para NÃO enviar o push (o item continua na central) ou None. Urgente sempre passa."""
    pr, cat = it.get("prioridade"), it.get("categoria")
    if not pr:
        c = classificar(it.get("event"), it.get("critico")); pr, cat = c["prioridade"], c["chave"]
    if pr == "urgente":
        return None
    off = prefs.get("push_off") or []
    if cat in off or it.get("tipo") in off:
        return "desativado_pelo_usuario"
    if cat != "resumo_diario" and not (it.get("event") or "").startswith(ACAO_GESTOR) and so_resumo(u, prefs):
        return "so_no_resumo"
    return None


@router.get("/notif-central/catalogo")
async def catalogo(user=Depends(get_current_user)):
    return {"itens": list(CAT.values()), "prioridades": PRIO_LABEL}


class PrefsCentralIn(BaseModel):
    push_off: list = []
    so_resumo: bool = True


@router.put("/me/notif-prefs-central")
async def salvar_prefs(body: PrefsCentralIn, user=Depends(get_current_user)):
    urg = [k for k in body.push_off if CAT.get(k, {}).get("prioridade") == "urgente"]
    if urg:
        raise HTTPException(400, f"Notificações URGENTES não podem ser desligadas: {', '.join(CAT[k]['label'] for k in urg)}")
    off = [k for k in body.push_off if k in CAT]
    await db.users.update_one({"id": user["id"]}, {"$set": {"notif_prefs.push_off": off, "notif_prefs.so_resumo": bool(body.so_resumo)}})
    return {"ok": True, "push_off": off}


@router.get("/me/notif-prefs-central")
async def ver_prefs(user=Depends(get_current_user)):
    u, p = await _prefs(user["id"])
    return {"push_off": p.get("push_off") or [], "so_resumo": p.get("so_resumo", True), "gestor": u.get("role") in GESTORES, "itens": list(CAT.values())}


# ---------- RESUMO DIÁRIO ----------
async def cfg():
    return {"hora": "08:00", **(await db.settings.find_one({"id": "resumo_gerentes"}, {"_id": 0}) or {})}


class CfgIn(BaseModel):
    hora: str


@router.put("/settings/resumo-gerentes")
async def salvar_cfg(body: CfgIn, user=Depends(require("config.gerenciar"))):
    import re
    if not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", body.hora):
        raise HTTPException(400, "Horário inválido (HH:MM)")
    await db.settings.update_one({"id": "resumo_gerentes"}, {"$set": {"hora": body.hora}}, upsert=True)
    return {"ok": True}


@router.get("/settings/resumo-gerentes")
async def ver_cfg(user=Depends(get_current_user)):
    return await cfg()


def _dia(d):
    ini = datetime(d.year, d.month, d.day, tzinfo=TZ)
    return iso(ini), iso(ini + timedelta(days=1))


async def montar_resumo(user, hoje):
    ids = None if user["role"] in ("GERENTE_ADM", "DIRETOR", "ADMIN") else await visible_owner_ids(user)  # perfis correlatos: visão da empresa
    eq = {} if ids is None else {"$in": ids}
    fe = lambda campo: ({} if ids is None else {campo: eq})  # noqa: E731
    nomes = {u["id"]: u["name"] for u in await db.users.find({"active": True, **({} if ids is None else {"id": eq})}, {"_id": 0, "id": 1, "name": 1}).to_list(2000)}
    ontem = hoje - timedelta(days=1)
    o_ini, o_fim = _dia(ontem)
    h_ini, h_fim = _dia(hoje)
    itens = []
    leads = await db.leads.find({**fe("corretor_id"), "created_at": {"$gte": o_ini, "$lt": o_fim}}, {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1}).to_list(2000)
    feitos = set(await db.crm_followups.distinct("lead_id", {"lead_id": {"$in": [x["id"] for x in leads]}}))
    sem = [x for x in leads if x["id"] not in feitos]
    itens.append({"chave": "leads_sem_contato", "titulo": f"Leads recebidos ontem: {len(leads)} – sem contato: {len(sem)}", "n": len(sem), "link": "/leads",
                  "linhas": [{"texto": f"{x['nome']} ({nomes.get(x.get('corretor_id'), 'sem corretor')})", "link": f"/leads?lead={x['id']}"} for x in sem[:20]]})
    venc = {}
    async for ld in db.leads.find({**fe("corretor_id"), "encerrado": None, "status": {"$nin": ["perdido"]}, "proximo_followup": {"$ne": None, "$lt": h_ini}}, {"_id": 0, "corretor_id": 1}):
        venc[ld.get("corretor_id")] = venc.get(ld.get("corretor_id"), 0) + 1
    itens.append({"chave": "followups_vencidos", "titulo": f"Follow-ups vencidos: {sum(venc.values())}", "n": sum(venc.values()), "link": "/meu-crm?aba=gestor",
                  "linhas": [{"texto": f"{nomes.get(c, '—')}: {n}", "link": "/meu-crm?aba=gestor"} for c, n in sorted(venc.items(), key=lambda x: -x[1])]})
    ag = await db.agenda.find({**fe("corretor_id"), "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": h_ini, "$lt": h_fim}}, {"_id": 0, "id": 1, "inicio": 1, "lead_nome": 1, "corretor_id": 1, "tipo": 1}).sort("inicio", 1).to_list(200)
    itens.append({"chave": "agendamentos", "titulo": f"Agendamentos de hoje: {len(ag)}", "n": len(ag), "link": "/agenda",
                  "linhas": [{"texto": f"{datetime.fromisoformat(a['inicio']).astimezone(TZ).strftime('%H:%M')} {nomes.get(a.get('corretor_id'), '')} – {a.get('lead_nome') or a.get('tipo')}", "link": "/agenda"} for a in ag[:20]]})
    pub = await db.escalas.distinct("id", {"status": "publicada"})
    pls = await db.plantoes.find({**fe("corretor_id"), "escala_id": {"$in": pub}, "data": hoje.isoformat(), "status": {"$ne": "cancelado"}}, {"_id": 0, "id": 1, "inicio": 1, "fim": 1, "corretor_id": 1, "presenca": 1, "confirmado": 1}).sort("inicio", 1).to_list(200)
    conf = [p for p in pls if p.get("confirmado") or p.get("presenca")]
    itens.append({"chave": "plantoes", "titulo": f"Plantões de hoje: {len(pls)} – confirmados: {len(conf)}", "n": len(pls), "link": "/escala",
                  "linhas": [{"texto": f"{p.get('inicio')}–{p.get('fim')} {nomes.get(p.get('corretor_id'), 'vago')}{' ✓' if p in conf else ' (sem confirmação)'}", "link": "/escala"} for p in pls[:20]]})
    from aval_tickets import cfg as tcfg, dias_de
    tc = await tcfg()
    tks = await db.aval_tickets.find({**fe("corretor_id"), "status": {"$ne": "RESOLVIDO"}}, {"_id": 0, "id": 1, "numero": 1, "cliente": 1, "aberto_em": 1, "created_at": 1}).to_list(500)
    atr = [t for t in tks if dias_de(t.get("aberto_em") or t.get("created_at")) > int(tc["dias_urgente"])]
    itens.append({"chave": "tickets", "titulo": f"Tickets de preço a estudar abertos: {len(tks)} – atrasados: {len(atr)}", "n": len(tks), "link": "/avaliacoes?aba=pendencias",
                  "linhas": [{"texto": f"Ticket {t.get('numero')} – {t.get('cliente')}{' (ATRASADO)' if t in atr else ''}", "link": f"/avaliacoes?aba=pendencias&ticket={t['id']}"} for t in tks[:20]]})
    lim = (hoje + timedelta(days=30)).isoformat()
    exc = await db.imoveis.find({**fe("captador_id"), "autorizacao.exclusividade": True, "autorizacao.assinada": True, "autorizacao.excl_fim": {"$gte": hoje.isoformat(), "$lte": lim}},
                                {"_id": 0, "id": 1, "codigo": 1, "autorizacao.excl_fim": 1}).to_list(200)
    itens.append({"chave": "exclusividades", "titulo": f"Exclusividades a vencer em 30 dias: {len(exc)}", "n": len(exc), "link": "/imoveis",
                  "linhas": [{"texto": f"{i.get('codigo')} – até {i['autorizacao']['excl_fim']}", "link": f"/imoveis/{i['id']}"} for i in exc]})
    dlim = int(tc["dias_exclusao"]) - int(tc["aviso_exclusao_dias"])
    desc = [a for a in await db.avaliacoes.find({**fe("corretor_id"), "descarte": {"$exists": True}}, {"_id": 0, "id": 1, "proprietario.nome": 1, "descarte.em": 1}).to_list(500) if dias_de(a["descarte"]["em"]) >= dlim]
    itens.append({"chave": "descartadas", "titulo": f"Avaliações descartadas a apagar em 7 dias: {len(desc)}", "n": len(desc), "link": "/avaliacoes?aba=descartadas",
                  "linhas": [{"texto": (a.get("proprietario") or {}).get("nome") or "—", "link": "/avaliacoes?aba=descartadas"} for a in desc]})
    tc_ = []
    async for i in db.imoveis.find({**fe("captador_id"), "interessados.em": {"$gte": o_ini, "$lt": o_fim}}, {"_id": 0, "id": 1, "codigo": 1, "interessados": 1}):
        tc_ += [{"texto": f"{x['corretor_nome']} – {i.get('codigo')}{' – ' + x['lead_nome'] if x.get('lead_nome') else ''}", "link": f"/imoveis/{i['id']}"} for x in i["interessados"] if o_ini <= x["em"] < o_fim]
    itens.append({"chave": "tenho_cliente", "titulo": f"\"Tenho cliente\" de ontem: {len(tc_)}", "n": len(tc_), "link": "/imoveis", "linhas": tc_})
    return itens


async def enviar_resumo(user, hoje):
    itens = await montar_resumo(user, hoje)
    rid = new_id()
    await db.resumos_diarios.update_one({"user_id": user["id"], "data": hoje.isoformat()}, {"$setOnInsert": {"id": rid, "user_id": user["id"], "data": hoje.isoformat(), "itens": itens, "created_at": iso(), **({"teste": True} if user.get("teste") else {})}}, upsert=True)
    r = await db.resumos_diarios.find_one({"user_id": user["id"], "data": hoje.isoformat()}, {"_id": 0})
    txt = " · ".join(x["titulo"] for x in itens if x["n"]) or "Nada pendente na sua equipe hoje."
    await notify("resumo.gerente", "Resumo diário da equipe", txt, extra_users=[user["id"]], admins=False, link=f"/resumo-diario/{r['id']}", chave=f"resumo|{user['id']}|{hoje.isoformat()}")
    return r


async def resumo_tick(agora=None, so_ids=None):
    agora = (agora or now()).astimezone(TZ)
    c = await cfg()
    if agora.strftime("%H:%M") < c["hora"]:
        return 0
    n = 0
    q = {"role": {"$in": list(GESTORES)}, "active": True, **({"id": {"$in": so_ids}} if so_ids is not None else {})}
    for u in await db.users.find(q, {"_id": 0, "password_hash": 0}).to_list(500):
        if await db.resumos_diarios.find_one({"user_id": u["id"], "data": agora.date().isoformat()}, {"_id": 0, "id": 1}):
            continue
        u["permissions"] = []
        await enviar_resumo(u, agora.date())
        n += 1
    return n


@router.get("/resumo-diario/{rid}")
async def ver_resumo(rid: str, user=Depends(get_current_user)):
    r = await db.resumos_diarios.find_one({"id": rid, "user_id": user["id"]}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Resumo não encontrado")
    return r


@router.get("/resumo-diario")
async def ultimo_resumo(user=Depends(get_current_user)):
    if user["role"] not in GESTORES:
        raise HTTPException(403, "Resumo diário é para Gerente, Gerente Administrativo e Diretor")
    return await db.resumos_diarios.find_one({"user_id": user["id"]}, {"_id": 0}, sort=[("data", -1)]) or {}
