"""Roleta do Plantão: participantes vêm da escala publicada do dia/horário + ajustes manuais do turno."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, require, get_current_user, notify
from routes_leads import require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")


def eh_plantao(r):
    return (r or {}).get("tipo") == "plantao"


async def turno_atual(r, t=None):
    t = (t or now()).astimezone(TZ)
    hm, dia = t.strftime("%H:%M"), t.date().isoformat()
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    q = {"data": dia, "escala_id": {"$in": pub}, "corretor_id": {"$nin": [None, ""]}, "status": {"$nin": ["cancelado", "cancelada", "vago"]},
         "inicio": {"$lte": hm}, "fim": {"$gt": hm}}
    if r.get("locais"):
        q["local_id"] = {"$in": r["locais"]}
    elif r.get("produto_id") not in (None, "", "todos"):
        q["local_id"] = {"$in": [l["id"] async for l in db.plantao_locais.find({"empreendimento_id": r["produto_id"]}, {"_id": 0, "id": 1})]}
    pls = await db.plantoes.find(q, {"_id": 0}).sort([("inicio", 1), ("local_nome", 1), ("vaga", 1)]).to_list(500)
    pls = [p for p in pls if not p.get("ausente") and not (p.get("ausencia") or {}).get("status") in ("aprovada", "confirmada")]
    if not pls:
        return None
    janelas = sorted({f"{p['inicio']}-{p['fim']}" for p in pls})
    esc, vistos = [], {}
    for p in pls:
        if p["corretor_id"] not in vistos:
            vistos[p["corretor_id"]] = {"user_id": p["corretor_id"], "nome": p.get("corretor_nome") or "", "local": p.get("local_nome"), "presenca": None, "plantao_id": p["id"]}
            esc.append(vistos[p["corretor_id"]])
        if p.get("presenca") and not vistos[p["corretor_id"]]["presenca"]:
            vistos[p["corretor_id"]]["presenca"] = p["presenca"].get("hora")
    return {"key": f"{dia}|{','.join(janelas)}", "data": dia, "inicio": min(p["inicio"] for p in pls), "fim": max(p["fim"] for p in pls), "escalados": esc}


async def sync(r):
    """Atualiza r['membros'] (in-place) com a escala do momento; devolve True se começou um turno novo."""
    t = await turno_atual(r)
    tur = r.get("turno") or {}
    novo = bool(t) and tur.get("key") != t["key"]
    if not t:
        if tur.get("key"):
            r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": "Fim do turno do plantão: roleta sem participantes"})
        tur = {"key": None}
    elif novo:
        tur = {"key": t["key"], "data": t["data"], "inicio": t["inicio"], "fim": t["fim"], "iniciado_em": iso(), "confirmacao": None,
               "pedido_em": None, "reenviado": False, "retirados": {}, "incluidos": {}, "ajustes": []}
        r["pos"], r["na_vez"], r["volta"], r["rodada"], r["atual"] = 0, 0, {}, 1, None
        r["ordem_base"] = None
        r["membros"] = []
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": f"Novo turno do plantão {t['inicio']}–{t['fim']}: {', '.join(e['nome'] for e in t['escalados'])}"})
    else:
        tur = {**tur, "inicio": t["inicio"], "fim": t["fim"]}
    alvo = {}
    if t:
        for e in t["escalados"]:
            # só entra na roleta quem confirmou "Estou no plantão" (ou foi incluído pelo gerente)
            if e["user_id"] not in tur["retirados"] and e.get("presenca"):
                alvo[e["user_id"]] = {"user_id": e["user_id"], "nome": e["nome"], "origem": "escala", "local": e.get("local"), "presenca": e["presenca"]}
        for uid, i in tur["incluidos"].items():
            if uid not in tur["retirados"]:
                alvo.setdefault(uid, {"user_id": uid, "nome": i["nome"], "origem": "manual"})
        tur["escalados"] = t["escalados"]
    antigos = r.get("membros") or []
    pos = r.get("pos", 0)
    novos = []
    for i, m in enumerate(antigos):
        if m["user_id"] in alvo:
            novos.append({**m, **alvo.pop(m["user_id"])})
        elif i < pos:
            pos -= 1
        elif i == pos:
            r["na_vez"] = 0
    novos += [{**a, "qtd": None, "ausente": False, "photo_id": None} for a in alvo.values()]
    r["membros"], r["pos"], r["turno"] = novos, max(0, min(pos, len(novos))), tur
    if novo:
        # o turno só "começa" uma vez: grava a chave antes de avisar (evita aviso em dobro em chamadas paralelas)
        res = await db.roletas.update_one({"id": r["id"], "turno.key": {"$ne": tur["key"]}}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "volta", "turno", "historico", "rodada", "atual", "ordem_base")}})
        if res.modified_count:
            await pedir_confirmacao(r)
            await avisar_corretores(r)
        return novo
    await db.roletas.update_one({"id": r["id"]}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "volta", "turno", "historico", "rodada", "atual", "ordem_base")}})
    return novo


async def aviso_corretor(r, uid, situacao):
    tur = r["turno"]
    pid = next((e.get("plantao_id") for e in tur.get("escalados") or [] if e["user_id"] == uid), None)
    emp = r.get("produto_nome") or r["nome"]
    txt = {"participa": f"Seu turno de plantão em {emp} começou ({tur['inicio']}–{tur['fim']}): você ESTÁ na Roleta do Plantão.",
           "unico": f"Seu turno de plantão em {emp} começou ({tur['inicio']}–{tur['fim']}): você é o único corretor no plantão — os leads vão direto para você.",
           "fora": f"Você NÃO está na Roleta do Plantão de {emp} neste turno ({tur['inicio']}–{tur['fim']}).",
           "incluido": f"Você foi incluído(a) na Roleta do Plantão de {emp} neste turno ({tur['inicio']}–{tur['fim']}).",
           "confirmar": f"Seu turno de plantão em {emp} começou ({tur['inicio']}–{tur['fim']}). Enquanto você não confirmar \"Estou no plantão\", NÃO vai receber os leads de forma automática pela Roleta do Plantão. Confirme por aqui."}[situacao]
    tit = "Plantão começou — confirme sua presença" if situacao == "confirmar" else "Plantão: você não está na roleta" if situacao == "fora" else "Plantão começou — você está na roleta" if situacao in ("participa", "incluido") else "Plantão começou"
    await notify("roleta.plantao_turno", tit, txt, None, extra_users=[uid], link=f"/?presenca={pid}" if situacao == "confirmar" else "/", admins=False, extra={"acao": "presenca", "plantao_id": pid} if situacao == "confirmar" and pid else None, chave=f"plantao_turno|{r['id']}|{tur['key']}|{uid}|{situacao}", critico=True)


async def avisar_corretores(r):
    ms = r["membros"]
    for m in ms:
        await aviso_corretor(r, m["user_id"], "unico" if len(ms) == 1 else "participa")
    for e in (r["turno"].get("escalados") or []):
        if e["user_id"] not in {m["user_id"] for m in ms}:
            await aviso_corretor(r, e["user_id"], "fora" if e["user_id"] in (r["turno"].get("retirados") or {}) else "confirmar")


async def gestores_ids():
    # SDR ainda não contratado: gerente e administrador também cuidam dos leads aguardando
    return [u["id"] async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["SDR", "GERENTE", "ADMIN"]}}, {"_id": 0, "id": 1})]


PADRAO_ALERTAS = {"lembrete_min": 30, "espera_min": 15}


async def alertas_cfg():
    d = await db.settings.find_one({"id": "alertas_plantao"}, {"_id": 0}) or {}
    return {k: int(d.get(k) or v) for k, v in PADRAO_ALERTAS.items()}


class AlertasIn(BaseModel):
    lembrete_min: int
    espera_min: int


@router.get("/config/alertas-plantao")
async def get_alertas(user=Depends(get_current_user)):
    return await alertas_cfg()


@router.put("/config/alertas-plantao")
async def put_alertas(body: AlertasIn, user=Depends(require("config.gerenciar"))):
    if not 5 <= body.lembrete_min <= 240 or not 5 <= body.espera_min <= 240:
        raise HTTPException(400, "Os tempos devem ficar entre 5 e 240 minutos")
    d = body.model_dump()
    await db.settings.update_one({"id": "alertas_plantao"}, {"$set": {**d, "atualizado_em": iso(), "atualizado_por": user["name"]}}, upsert=True)
    from core import audit
    await audit(user, "config.alertas_plantao", "settings", "alertas_plantao", d)
    return d

Q_AGUARDANDO = {"corretor_id": {"$in": [None, ""]}, "oferta": {"$in": [None, {}]}, "status": {"$nin": ["convertido", "perdido"]}, "encerrado": {"$in": [None, {}]}, "descarte_pendente": {"$ne": True}}


async def lembrete_tick():
    """Lembra cada corretor no celular X min (Configurações) antes do turno de plantão começar (uma vez por plantão)."""
    t = now().astimezone(TZ)
    hm, ate = t.strftime("%H:%M"), (t + timedelta(minutes=(await alertas_cfg())["lembrete_min"])).strftime("%H:%M")
    if ate < hm:
        ate = "23:59"
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    q = {"data": t.date().isoformat(), "escala_id": {"$in": pub}, "corretor_id": {"$nin": [None, ""]}, "status": {"$nin": ["cancelado", "cancelada", "vago"]},
         "inicio": {"$gt": hm, "$lte": ate}, "lembrete_em": {"$exists": False}}
    async for p in db.plantoes.find(q, {"_id": 0}):
        r = await db.plantoes.update_one({"id": p["id"], "lembrete_em": {"$exists": False}}, {"$set": {"lembrete_em": iso()}})
        if not r.modified_count or p.get("ausente"):
            continue
        await notify("roleta.plantao_lembrete", f"Plantão às {p['inicio']}", f"Lembrete: seu plantão em {p.get('local_nome') or 'plantão'} começa às {p['inicio']} (até {p['fim']}). Ao chegar, toque em \"Estou no plantão\".",
                     None, extra_users=[p["corretor_id"]], link=f"/?presenca={p['id']}", admins=False, chave=f"plantao_lembrete|{p['id']}", critico=True, extra={"acao": "presenca", "plantao_id": p["id"]})


async def espera_tick():
    """Lead aguardando distribuição: avisa gerente/ADM a cada X min (Configurações) enquanto ninguém distribuir."""
    await db.leads.update_many({"aguardando_desde": {"$exists": True}, "$or": [{"corretor_id": {"$nin": [None, ""]}}, {"oferta": {"$nin": [None, {}]}}]},
                               {"$unset": {"aguardando_desde": "", "alarme_espera_em": "", "alarmes_espera": ""}})
    await db.leads.update_many({**Q_AGUARDANDO, "aguardando_desde": {"$exists": False}}, {"$set": {"aguardando_desde": iso()}})
    mins = (await alertas_cfg())["espera_min"]
    lim = iso(now() - timedelta(minutes=mins))
    vencidos = await db.leads.find({**Q_AGUARDANDO, "aguardando_desde": {"$lte": lim}, "$or": [{"alarme_espera_em": {"$exists": False}}, {"alarme_espera_em": {"$lte": lim}}]},
                                   {"_id": 0, "id": 1, "nome": 1, "produto": 1, "aguardando_desde": 1, "alarmes_espera": 1}).to_list(500)
    if not vencidos:
        return
    await db.leads.update_many({"id": {"$in": [x["id"] for x in vencidos]}}, {"$set": {"alarme_espera_em": iso()}, "$inc": {"alarmes_espera": 1}})
    alvo = await gestores_ids()
    espera = lambda ld: int((now() - datetime.fromisoformat(ld["aguardando_desde"])).total_seconds() // 60)
    if len(vencidos) <= 3:
        for ld in vencidos:
            n = (ld.get("alarmes_espera") or 0) + 1
            await notify("lead.espera", f"{'Lembrete: lead' if n > 1 else 'Lead'} esperando distribuição há {espera(ld)} min",
                         f"{ld['nome']} ({(ld.get('produto') or {}).get('nome') or 'sem empreendimento'}) ainda está sem corretor.",
                         None, extra_users=alvo, link="/leads?tab=aguardando", admins=False, chave=f"espera|{ld['id']}|{n}", critico=True)
    else:
        await notify("lead.espera", f"{len(vencidos)} leads esperando distribuição há mais de {mins} min", ", ".join(x["nome"] for x in vencidos[:5]) + ("…" if len(vencidos) > 5 else ""),
                     None, extra_users=alvo, link="/leads?tab=aguardando", admins=False, critico=True)


async def pedir_confirmacao(r, reenvio=False):
    nomes = ", ".join(m["nome"] for m in r["membros"]) or "nenhum corretor"
    await notify("roleta.plantao_confirmar", ("Lembrete: " if reenvio else "") + "Confirme os corretores da Roleta do Plantão",
                 f"{r['nome']} · turno {r['turno']['inicio']}–{r['turno']['fim']}: {nomes}.", None, extra_users=await gestores_ids(), link=f"/roleta?plantao={r['id']}", admins=False)
    await db.roletas.update_one({"id": r["id"]}, {"$set": {"turno.pedido_em": iso(), **({"turno.reenviado": True} if reenvio else {})}})


async def avisar_sem_plantao(r, lead):
    await notify("roleta.fora_horario", "Lead aguardando distribuição", f"{lead['nome']} chegou fora do horário de plantão ({r['nome']}). Aguardando distribuição.",
                 None, extra_users=list({*(await gestores_ids()), *([r["created_by"]] if r.get("created_by") else [])}), link="/leads", admins=False)


async def avisar_aguardando(lead):
    """Lead sem empreendimento informado / sem roleta para o produto: fica Aguardando distribuição e o SDR decide."""
    prod = (lead.get("produto") or {}).get("nome")
    await notify("roleta.fora_horario", "Lead aguardando distribuição", f"{lead['nome']} ({prod or 'sem empreendimento informado'}) não tem plantão/roleta para receber. Aguardando distribuição pelo SDR.",
                 None, extra_users=await gestores_ids(), link="/leads", admins=False)


async def plantao_tick():
    await lembrete_tick()
    try:
        await presenca_tick()
    except Exception:
        import logging
        logging.getLogger("central").exception("presenca_tick")
    await espera_tick()
    async for r in db.roletas.find({"tipo": "plantao", "status": "ativa"}, {"_id": 0}):
        if await sync(r):
            continue
        tur = r.get("turno") or {}
        lim = int(r.get("confirmacao_reenvio_min") or 30)
        if tur.get("key") and not tur.get("confirmacao") and not tur.get("reenviado") and tur.get("pedido_em") \
                and now() - datetime.fromisoformat(tur["pedido_em"]) >= timedelta(minutes=lim):
            await pedir_confirmacao(r, reenvio=True)


async def _roleta(rid):
    r = await db.roletas.find_one({"id": rid, "tipo": "plantao"}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Roleta do Plantão não encontrada")
    await sync(r)
    return r


def _quem(user, motivo=""):
    return {"por_id": user["id"], "por": user["name"], "em": iso(), "motivo": motivo}


@router.get("/roletas/{rid}/plantao")
async def painel(rid: str, user=Depends(require("roleta.plantao"))):
    r = await _roleta(rid)
    tur = r.get("turno") or {}
    rec = {}
    if tur.get("key"):
        async for ld in db.leads.find({"passagens.roleta_id": rid}, {"_id": 0, "passagens": 1}):
            for p in ld.get("passagens", []):
                if p.get("roleta_id") == rid and p["ofertado_em"] >= tur["iniciado_em"] and p["resultado"] in ("aceito", "pendente"):
                    rec[p["corretor_id"]] = rec.get(p["corretor_id"], 0) + 1
    from routes_sdr import status_rodada, _qtd, marcar_notif
    await marcar_notif(r)
    ms = r["membros"]
    n = len(ms)
    rod = status_rodada(r)
    v = r.get("volta") or {}
    ordem = sorted(ms, key=lambda m: (v.get(m["user_id"], 0) >= _qtd(r, m), ms.index(m)))
    parts = [{"user_id": m["user_id"], "nome": m["nome"], "origem": f"Escala · presença {m.get('presenca') or ''}".strip() if m.get("origem") == "escala" else "Incluído manualmente", "local": m.get("local"),
              "posicao": ordem.index(m) + 1, "recebidos": rec.get(m["user_id"], 0), "recebeu_rodada": v.get(m["user_id"], 0) >= _qtd(r, m),
              "fora_notificacoes": bool(m.get("sem_notificacao"))} for m in ms]
    nomes = {e["user_id"]: e["nome"] for e in tur.get("escalados") or []}
    modo = "vazia" if not ms else ("direta" if n == 1 else "roleta")
    return {"id": rid, "nome": r["nome"], "status": r["status"], "produto_nome": r.get("produto_nome"), "modo": modo, "turno": {k: tur.get(k) for k in ("data", "inicio", "fim", "iniciado_em")} if tur.get("key") else None,
            "participantes": sorted(parts, key=lambda x: x["posicao"]), **rod, "proximo": rod["proximo"] if rod["forma"] == "sequencial" else None,
            "retirados": [{"user_id": u, "nome": nomes.get(u) or (tur.get("incluidos", {}).get(u) or {}).get("nome") or u, **i} for u, i in (tur.get("retirados") or {}).items()],
            "escalados": tur.get("escalados") or [], "confirmacao": tur.get("confirmacao"), "ajustes": tur.get("ajustes") or [],
            "fila": await db.leads.count_documents({"roleta.id": rid, "roleta_fila": True, "corretor_id": None}), "reenvio_min": int(r.get("confirmacao_reenvio_min") or 30)}


class AjusteIn(BaseModel):
    user_id: str
    acao: str
    motivo: str = ""


async def _corretor(uid):
    u = await db.users.find_one({"id": uid, "active": True, "pending": {"$ne": True}, "incompleto_aprovado": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1})
    if not u:
        raise HTTPException(400, "Corretor inválido ou inativo")
    return u


@router.post("/roletas/{rid}/plantao/ajuste")
async def ajuste(rid: str, body: AjusteIn, user=Depends(require("roleta.plantao"))):
    r = await _roleta(rid)
    tur = r.get("turno") or {}
    if not tur.get("key"):
        raise HTTPException(400, "Fora do horário de plantão: não há turno para ajustar")
    u = await _corretor(body.user_id)
    s, push = {}, {}
    if body.acao == "retirar":
        s[f"turno.retirados.{u['id']}"] = _quem(user, body.motivo)
        desc = f"{u['name']} retirado(a) da roleta neste turno"
    elif body.acao == "incluir":
        s[f"turno.incluidos.{u['id']}"] = {"nome": u["name"], **_quem(user, body.motivo)}
        desc = f"{u['name']} incluído(a) na roleta neste turno"
    elif body.acao == "restaurar":
        push = {"$unset": {f"turno.retirados.{u['id']}": "", f"turno.incluidos.{u['id']}": ""}}
        desc = f"{u['name']} volta a seguir a escala neste turno"
    else:
        raise HTTPException(400, "Ação inválida")
    if body.acao == "incluir":
        push = {"$unset": {f"turno.retirados.{u['id']}": ""}}
    desc += f" — motivo: {body.motivo}" if body.motivo.strip() else ""
    await db.roletas.update_one({"id": rid}, {**({"$set": s} if s else {}), **push,
                                              "$push": {"turno.ajustes": {**_quem(user, body.motivo), "descricao": desc}, "historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    r = await _roleta(rid)
    if body.acao in ("retirar", "incluir") and r.get("turno", {}).get("key"):
        await aviso_corretor(r, u["id"], "fora" if body.acao == "retirar" else "incluido")
    return {"ok": True}


class ConfirmarIn(BaseModel):
    participando: list[str] = []
    incluir: list[str] = []


@router.post("/roletas/{rid}/plantao/confirmar")
async def confirmar(rid: str, body: ConfirmarIn, user=Depends(require("roleta.plantao"))):
    r = await _roleta(rid)
    tur = r.get("turno") or {}
    if not tur.get("key"):
        raise HTTPException(400, "Fora do horário de plantão: não há turno para confirmar")
    ret = {e["user_id"]: _quem(user, "Não participando (confirmação)") for e in tur.get("escalados") or [] if e["user_id"] not in body.participando}
    inc = {**tur.get("incluidos", {})}
    # gerente confirma participando quem está escalado mas não marcou presença: entra como inclusão manual
    for e in tur.get("escalados") or []:
        if e["user_id"] in body.participando and not e.get("presenca") and e["user_id"] not in inc:
            inc[e["user_id"]] = {"nome": e["nome"], **_quem(user, "Confirmado pelo gerente sem presença marcada")}
    for uid in body.incluir:
        u = await _corretor(uid)
        inc[uid] = {"nome": u["name"], **_quem(user, "Incluído na confirmação")}
    for uid in body.participando:
        if uid in inc or uid in {e["user_id"] for e in tur.get("escalados") or []}:
            ret.pop(uid, None)
    conf = {"por_id": user["id"], "por": user["name"], "em": iso()}
    await db.roletas.update_one({"id": rid}, {"$set": {"turno.retirados": ret, "turno.incluidos": inc, "turno.confirmacao": conf},
                                              "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Roleta do Plantão confirmada"}}})
    await _roleta(rid)
    from routes_sdr import processar_fila
    await processar_fila(rid)
    return {"ok": True, "confirmacao": conf}


@router.get("/roleta-plantao/minha")
async def minha(user=Depends(get_current_user)):
    out = []
    async for r in db.roletas.find({"tipo": "plantao", "status": "ativa"}, {"_id": 0}):
        await sync(r)
        tur = r.get("turno") or {}
        out.append({"roleta": r["nome"], "participando": any(m["user_id"] == user["id"] for m in r["membros"]),
                    "retirado": user["id"] in (tur.get("retirados") or {}), "turno": {"inicio": tur.get("inicio"), "fim": tur.get("fim")} if tur.get("key") else None})
    return {"roletas": out, "participando": any(x["participando"] for x in out)}



async def atribuir_unico(lead, r, m):
    """Plantão com um só corretor: não há roleta, o lead vai direto para ele."""
    from routes_crm import iniciar_timer
    await db.leads.update_one({"id": lead["id"]}, {"$set": {"corretor_id": m["user_id"], "corretor_nome": m["nome"], "status": "atribuido", "atribuido_em": iso(), "visto": False,
                                                            "oferta": None, "roleta_fila": False},
                                                   "$push": {"historico": {"data": iso(), "usuario": "Sistema", "descricao": f"Atribuído a {m['nome']} — Atribuição direta (único corretor no plantão de {r.get('produto_nome') or r['nome']})"}}})
    await iniciar_timer(lead["id"])
    await notify("lead.atribuido", "Novo lead para você", f"{lead['nome']} ({lead['produto']['nome']}) — você é o único corretor no plantão.", None, extra_users=[m["user_id"]], link="/leads", admins=False)
    return m


# ---------- Presença no plantão ("Estou no plantão") ----------
async def _plantoes_hoje(q=None):
    t = now().astimezone(TZ)
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    return t, await db.plantoes.find({"data": t.date().isoformat(), "escala_id": {"$in": pub}, "corretor_id": {"$nin": [None, ""]},
                                      "status": {"$nin": ["cancelado", "cancelada", "vago"]}, **(q or {})}, {"_id": 0}).sort([("inicio", 1), ("local_nome", 1)]).to_list(500)


def _situacao(p, hm):
    if p.get("presenca"):
        return "chegou"
    if hm >= p["fim"]:
        return "nao_marcou"
    return "atrasado" if hm >= p["inicio"] else "aguardando"


@router.get("/plantao/meu-hoje")
async def meu_hoje(user=Depends(get_current_user)):
    t, pls = await _plantoes_hoje({"corretor_id": user["id"]})
    hm = t.strftime("%H:%M")
    marcaveis = _marcaveis(pls, hm, await _abre(t), await _antes(t, pls))
    return [{"id": p["id"], "local_nome": p.get("local_nome"), "inicio": p["inicio"], "fim": p["fim"], "presenca": p.get("presenca"), "situacao": _situacao(p, hm),
             "pode_marcar": p["id"] in marcaveis} for p in pls if hm < p["fim"] or p.get("presenca")]


async def _abre(t):
    return (t + timedelta(minutes=(await alertas_cfg())["lembrete_min"])).strftime("%H:%M")


async def _antes(t, pls):
    """Abertura por plantão: a da escala dele ("Corretores devem confirmar presença") se for maior que o lembrete."""
    from escala_manual import presenca_cfg
    ids = list({p["escala_id"] for p in pls})
    cfg = {e["id"]: presenca_cfg(e) async for e in db.escalas.find({"id": {"$in": ids}, "presenca.exigir": True}, {"_id": 0, "id": 1, "presenca": 1})}
    return {i: (t + timedelta(minutes=int(c["antes_min"]))).strftime("%H:%M") for i, c in cfg.items()}


def _marcaveis(pls, hm, abre, por_escala=None):
    """Pode confirmar presença: plantão em andamento agora ou o próximo de hoje, se começar dentro do tempo do lembrete."""
    atuais = [p["id"] for p in pls if p["inicio"] <= hm < p["fim"] and not p.get("presenca")]
    prox = next((p["id"] for p in sorted(pls, key=lambda x: x["inicio"]) if p["inicio"] > hm), None)
    prox = prox if prox and prox not in {p["id"] for p in pls if p.get("presenca")} and next(p for p in pls if p["id"] == prox)["inicio"] <= max(abre, (por_escala or {}).get(next(p for p in pls if p["id"] == prox)["escala_id"], "")) else None
    return set(atuais + ([prox] if prox else []))


@router.post("/plantoes/{pid}/presenca")
async def marcar_presenca(pid: str, user=Depends(get_current_user)):
    t, pls = await _plantoes_hoje({"id": pid})
    p = pls[0] if pls else None
    if not p or p["corretor_id"] != user["id"]:
        raise HTTPException(404, "Plantão de hoje não encontrado para você")
    hm = t.strftime("%H:%M")
    if p.get("presenca"):
        return {"ok": True, "presenca": p["presenca"]}
    if hm >= p["fim"]:
        raise HTTPException(400, "Este plantão já terminou")
    _, meus = await _plantoes_hoje({"corretor_id": user["id"]})
    if pid not in _marcaveis(meus, hm, await _abre(t), await _antes(t, meus)):
        raise HTTPException(400, "Só dá para confirmar o plantão em andamento ou o próximo, perto do horário de início")
    pres = {"em": iso(), "hora": hm, "atraso_min": max(0, (int(hm[:2]) * 60 + int(hm[3:])) - (int(p["inicio"][:2]) * 60 + int(p["inicio"][3:])))}
    r = await db.plantoes.update_one({"id": pid, "presenca": {"$in": [None]}}, {"$set": {"presenca": pres}})
    if r.modified_count:
        await _entrar_roleta(user["id"])
        from core import manager_of
        g = await manager_of(user["id"])
        alvo = list({*(await gestores_ids()), *([g["id"]] if g else [])} - {user["id"]})
        atraso = f" ({pres['atraso_min']} min após o início)" if pres["atraso_min"] else ""
        await notify("roleta.plantao_presenca", f"{user['name']} chegou ao plantão", f"{user['name']} está no plantão em {p.get('local_nome') or 'plantão'} desde {hm}{atraso} · turno {p['inicio']}–{p['fim']}.",
                     None, extra_users=alvo, link="/?presenca=equipe", admins=False, chave=f"presenca|{pid}")
    return {"ok": True, "presenca": pres}


@router.get("/plantao/presenca-hoje")
async def presenca_hoje(user=Depends(require_any("escala.equipe", "leads.distribuir", "roleta.plantao"))):
    t, pls = await _plantoes_hoje()
    hm = t.strftime("%H:%M")
    rows = [{"id": p["id"], "corretor_id": p["corretor_id"], "corretor_nome": p.get("corretor_nome"), "local_nome": p.get("local_nome"), "inicio": p["inicio"], "fim": p["fim"],
             "presenca": p.get("presenca"), "situacao": _situacao(p, hm)} for p in pls]
    cont = {k: sum(1 for r in rows if r["situacao"] == k) for k in ("chegou", "atrasado", "aguardando", "nao_marcou")}
    return {"data": t.date().isoformat(), "contagem": cont, "plantoes": rows}


async def presentes_agora():
    t, pls = await _plantoes_hoje({"presenca": {"$nin": [None, {}]}})
    hm = t.strftime("%H:%M")
    return {p["corretor_id"] for p in pls if p["inicio"] <= hm < p["fim"]}


def _min(hm):
    return int(hm[:2]) * 60 + int(hm[3:5])


async def presenca_tick():
    """Escala com "Corretores devem confirmar presença" (ou roleta que exige presença): pede a confirmação X min antes,
    reenvia a cada Y min até confirmar e avisa o gerente depois de Z min do início."""
    from escala_manual import presenca_cfg, PRESENCA0
    from core import manager_of
    t = now().astimezone(TZ)
    hm = t.strftime("%H:%M")
    cfgs = {e["id"]: presenca_cfg(e) async for e in db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1, "presenca": 1})}
    exig = set()
    async for r in db.roletas.find({"status": "ativa", "exige_presenca": True, "tipo": {"$ne": "plantao"}}, {"_id": 0, "membros": 1}):
        exig |= {m["user_id"] for m in r.get("membros") or []}
    _, pls = await _plantoes_hoje({"presenca": {"$in": [None, {}]}, "fim": {"$gt": hm}})
    for p in pls:
        c = cfgs.get(p["escala_id"]) or PRESENCA0
        roleta = p["corretor_id"] in exig
        if not (c["exigir"] or roleta) or p.get("ausente"):
            continue
        agora, ini = _min(hm), _min(p["inicio"])
        if agora < ini - int(c["antes_min"]):
            continue
        ult = p.get("presenca_pedido_hm")
        if not ult or agora - _min(ult) >= int(c["reenvio_min"]):
            n = int(p.get("presenca_pedidos") or 0) + 1
            r = await db.plantoes.update_one({"id": p["id"], "presenca_pedidos": p.get("presenca_pedidos")}, {"$set": {"presenca_pedido_hm": hm, "presenca_pedidos": n}})
            if r.modified_count:
                txt = f"Confirme sua presença no plantão {p.get('local_nome') or ''} – {date.fromisoformat(p['data']).strftime('%d/%m')} – {p['inicio']}–{p['fim']}."
                if roleta:
                    txt += " Você não está recebendo leads porque ainda não confirmou presença no plantão."
                await notify("roleta.plantao_presenca_pedido", "Confirme sua presença no plantão", txt, None, extra_users=[p["corretor_id"]], link=f"/?presenca={p['id']}",
                             admins=False, chave=f"presenca_pedido|{p['id']}|{n}", critico=True, extra={"acao": "presenca", "plantao_id": p["id"]})
        if agora >= ini + int(c["aviso_gerente_min"]) and not p.get("presenca_alerta_gerente"):
            r = await db.plantoes.update_one({"id": p["id"], "presenca_alerta_gerente": {"$exists": False}}, {"$set": {"presenca_alerta_gerente": iso()}})
            if r.modified_count:
                g = await manager_of(p["corretor_id"])
                alvo = list({*(await gestores_ids()), *([g["id"]] if g else [])} - {p["corretor_id"]})
                await notify("roleta.plantao_presenca_falta", f"{p.get('corretor_nome')} não confirmou presença",
                             f"{p.get('corretor_nome')} ainda não confirmou presença no plantão {p.get('local_nome') or ''} ({p['inicio']}–{p['fim']}), {c['aviso_gerente_min']} min após o início.",
                             None, extra_users=alvo, link="/?presenca=equipe", admins=False, chave=f"presenca_falta|{p['id']}")


class PresencaGestorIn(BaseModel):
    motivo: str


@router.post("/plantoes/{pid}/presenca-gestor")
async def presenca_gestor(pid: str, body: PresencaGestorIn, user=Depends(require("escala.presenca_confirmar"))):
    """Gerente/ADM confirma a presença no lugar do corretor (com motivo e registro de quem confirmou)."""
    from core import audit
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo")
    t, pls = await _plantoes_hoje({"id": pid})
    p = pls[0] if pls else None
    if not p:
        raise HTTPException(404, "Plantão de hoje não encontrado")
    if p.get("presenca"):
        return {"ok": True, "presenca": p["presenca"]}
    hm = t.strftime("%H:%M")
    pres = {"em": iso(), "hora": hm, "atraso_min": max(0, _min(hm) - _min(p["inicio"])), "por_id": user["id"], "por": user["name"], "motivo": body.motivo.strip()}
    r = await db.plantoes.update_one({"id": pid, "presenca": {"$in": [None, {}]}}, {"$set": {"presenca": pres},
                                     "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Presença confirmada pelo gestor: {body.motivo.strip()}"}}})
    if r.modified_count:
        await audit(user, "plantao.presenca_gestor", "plantao", pid, {"corretor": p.get("corretor_nome"), "motivo": body.motivo.strip()})
        await _entrar_roleta(p["corretor_id"])
        await notify("roleta.plantao_presenca", "Presença confirmada pelo gestor", f"{user['name']} confirmou sua presença no plantão {p.get('local_nome') or ''} ({p['inicio']}–{p['fim']}). Motivo: {body.motivo.strip()}",
                     None, extra_users=[p["corretor_id"]], link="/", admins=False, chave=f"presenca_gestor|{pid}")
    return {"ok": True, "presenca": pres}


async def _entrar_roleta(uid):
    """Presença marcada: entra (no fim da fila) nas Roletas do Plantão em funcionamento e libera leads aguardando."""
    from routes_sdr import processar_fila
    async for r in db.roletas.find({"status": "ativa", "exige_presenca": True, "tipo": {"$ne": "plantao"}, "membros.user_id": uid}, {"_id": 0, "id": 1}):
        await processar_fila(r["id"])
    async for r in db.roletas.find({"tipo": "plantao", "status": "ativa"}, {"_id": 0}):
        antes = {m["user_id"] for m in r.get("membros") or []}
        await sync(r)
        if uid in {m["user_id"] for m in r["membros"]} and uid not in antes:
            await db.roletas.update_one({"id": r["id"]}, {"$push": {"historico": {"data": iso(), "usuario": "Sistema", "descricao": "Corretor confirmou presença e entrou na roleta"}}})
            await aviso_corretor(r, uid, "unico" if len(r["membros"]) == 1 else "participa")
            await processar_fila(r["id"])
