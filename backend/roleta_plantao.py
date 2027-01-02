"""Roleta do Plantão: participantes vêm da escala publicada do dia/horário + ajustes manuais do turno."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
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
    locais = r.get("locais") or ([l["id"] async for l in db.plantao_locais.find({"empreendimento_id": r["produto_id"]}, {"_id": 0, "id": 1})]
                                 if r.get("produto_id") not in (None, "", "todos") else None)
    if locais is not None:
        from escala_vinculo import filtro_plantoes  # + plantões das escalas vinculadas (participam juntas da roleta)
        q.update(await filtro_plantoes(locais))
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
        if p.get("saida"):  # tocou em "Sair do plantão": não conta como presente (sai da roleta) até voltar
            vistos[p["corretor_id"]]["saiu"] = p["saida"].get("hora")
        elif p.get("presenca") and not vistos[p["corretor_id"]]["presenca"]:
            vistos[p["corretor_id"]]["presenca"] = p["presenca"].get("hora")
    for e in esc:  # saiu de um plantão mas está presente em outro do mesmo turno: continua presente
        if e.get("saiu") and e.get("presenca"):
            e.pop("saiu")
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
        # Mudou o conjunto de horários do plantão no MESMO dia, sem intervalo vazio (ex.: escalas vinculadas Stand + Tenda com
        # horários diferentes, ou troca de turno com alguém que continua): a rodada CONTINUA. Quem já recebeu nesta rodada só
        # recebe de novo depois de todos os que estão de plantão; quem entrou vai para o fim da ordem e quem saiu sai da roleta.
        segue = bool(tur.get("key")) and tur.get("data") == t["data"]
        ja = {e["user_id"] for e in tur.get("escalados") or []} if segue else set()
        tur = {"key": t["key"], "data": t["data"], "inicio": t["inicio"], "fim": t["fim"], "iniciado_em": tur.get("iniciado_em") if segue else iso(), "confirmacao": None,
               "pedido_em": None, "reenviado": False, "retirados": tur.get("retirados") or {} if segue else {}, "incluidos": tur.get("incluidos") or {} if segue else {},
               "ajustes": tur.get("ajustes") or [] if segue else []}
        if not segue:
            r["pos"], r["na_vez"], r["volta"], r["rodada"], r["atual"] = 0, 0, {}, 1, None
            r["ordem_base"] = None
            r["membros"] = []
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": (f"Plantão mudou de horário ({t['inicio']}–{t['fim']}), a rodada continua: " if segue else
                                                                                                 f"Novo turno do plantão {t['inicio']}–{t['fim']}: ") + ', '.join(e['nome'] for e in t['escalados'])})
    else:
        tur = {**tur, "inicio": t["inicio"], "fim": t["fim"]}
    alvo = {}
    if t:
        for e in t["escalados"]:
            # só entra na roleta quem confirmou "Estou no plantão" (ou foi incluído pelo gerente)
            if e["user_id"] not in tur["retirados"] and e.get("presenca"):
                alvo[e["user_id"]] = {"user_id": e["user_id"], "nome": e["nome"], "origem": "escala", "local": e.get("local"), "presenca": e["presenca"]}
        saiu = {e["user_id"] for e in t["escalados"] if e.get("saiu")}
        for uid, i in tur["incluidos"].items():
            if uid not in tur["retirados"] and uid not in saiu:
                alvo.setdefault(uid, {"user_id": uid, "nome": i["nome"], "origem": "manual"})
        from roleta_pedidos import ativos
        for uid, x in ativos(r).items():  # pediu para participar e o gerente autorizou: fica até o fim do turno
            if uid not in tur["retirados"] and uid not in saiu:
                alvo.setdefault(uid, {"user_id": uid, "nome": x["nome"], "origem": "pedido", "temporario": {"ate": x["ate"]}})
        tur["escalados"] = t["escalados"]
    antigos = r.get("membros") or []
    pos = r.get("pos", 0)
    novos = []
    for i, m in enumerate(antigos):
        if m["user_id"] in alvo:
            novos.append({**{k: v for k, v in m.items() if k != "temporario"}, **alvo.pop(m["user_id"])})
        elif i < pos:
            pos -= 1
        elif i == pos:
            r["na_vez"] = 0
    novos += [{**a, "qtd": None, "ausente": False, "photo_id": None} for a in alvo.values()]
    r["membros"], r["pos"], r["turno"] = novos, max(0, min(pos, len(novos))), tur
    if novo:
        # o turno só "começa" uma vez: grava a chave antes de avisar (evita aviso em dobro em chamadas paralelas)
        campos = ("membros", "pos", "na_vez", "turno", "historico") + (() if segue else ("volta", "rodada", "atual", "ordem_base"))
        res = await db.roletas.update_one({"id": r["id"], "turno.key": {"$ne": tur["key"]}}, {"$set": {k: r.get(k) for k in campos}})
        if res.modified_count:
            await pedir_confirmacao(r)
            await avisar_corretores(r, ja)  # rodada que continua: só avisa quem acabou de entrar no plantão
        return novo
    # sem turno novo a rodada (volta/rodada/atual/ordem) não muda aqui: não regrava esses campos, para uma leitura antiga
    # (tela do corretor, tick) não desfazer uma distribuição feita no meio tempo
    await db.roletas.update_one({"id": r["id"]}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "turno", "historico")}})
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


async def avisar_corretores(r, ja=frozenset()):
    ms = r["membros"]
    for m in ms:
        if m["user_id"] not in ja:
            await aviso_corretor(r, m["user_id"], "unico" if len(ms) == 1 else "participa")
    for e in (r["turno"].get("escalados") or []):
        if e["user_id"] not in {m["user_id"] for m in ms} and e["user_id"] not in ja:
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
        await notify("roleta.plantao_lembrete", f"Plantão às {p['inicio']}", f"Seu plantão em {p.get('local_nome') or 'plantão'} começa às {p['inicio']} (até {p['fim']}). Ao chegar, toque em \"Estou no plantão\" na tela inicial (precisa estar no local).",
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
    await sem_presenca_tick()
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
    from roleta_pedidos import origem_pedido
    await marcar_notif(r)
    ms = r["membros"]
    n = len(ms)
    rod = status_rodada(r)
    v = r.get("volta") or {}
    ordem = sorted(ms, key=lambda m: (v.get(m["user_id"], 0) >= _qtd(r, m), ms.index(m)))
    est = await estado_plantao([m["user_id"] for m in ms])
    parts = [{"user_id": m["user_id"], "nome": m["nome"], "origem": f"Escala · presença {m.get('presenca') or ''}".strip() if m.get("origem") == "escala" else origem_pedido(m) or "Incluído manualmente", "local": m.get("local"),
              "posicao": ordem.index(m) + 1, "recebidos": rec.get(m["user_id"], 0), "recebeu_rodada": v.get(m["user_id"], 0) >= _qtd(r, m),
              "fora_notificacoes": bool(m.get("sem_notificacao")), "plantao": est.get(m["user_id"])} for m in ms]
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
    from roleta_pedidos import ativos
    u = await _corretor(body.user_id)
    s, push = {}, {}
    if body.acao == "retirar":
        s[f"turno.retirados.{u['id']}"] = _quem(user, body.motivo)
        desc = f"{u['name']} retirado(a) da roleta neste turno"
    elif body.acao == "incluir" and u["id"] in ativos(r):  # já autorizado até o fim do plantão: só desfaz a retirada
        desc = f"{u['name']} volta a participar da roleta"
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
    if p.get("presenca") and p.get("saida"):
        return "saiu"
    if p.get("presenca"):
        return "chegou"
    if hm >= p["fim"]:
        return "nao_marcou"
    return "atrasado" if hm >= p["inicio"] else "aguardando"


@router.get("/plantao/meu-hoje")
async def meu_hoje(user=Depends(get_current_user)):
    t, pls = await _plantoes_hoje({"corretor_id": user["id"]})
    hm = t.strftime("%H:%M")
    marcaveis = _marcaveis(pls, hm, await _abre(t))
    return [{"id": p["id"], "local_nome": p.get("local_nome"), "inicio": p["inicio"], "fim": p["fim"], "presenca": p.get("presenca"), "presenca_pendente": p.get("presenca_pendente"), "presenca_tentativa": p.get("presenca_tentativa"), "saida": p.get("saida"), "situacao": _situacao(p, hm),
             "pode_marcar": p["id"] in marcaveis} for p in pls if hm < p["fim"] or p.get("presenca")]


async def _abre(t):
    return (t + timedelta(minutes=(await alertas_cfg())["lembrete_min"])).strftime("%H:%M")


def _marcaveis(pls, hm, abre):
    """Pode confirmar presença: plantão em andamento agora ou o próximo de hoje, se começar dentro do tempo do lembrete."""
    atuais = [p["id"] for p in pls if p["inicio"] <= hm < p["fim"] and not p.get("presenca")]
    prox = next((p["id"] for p in sorted(pls, key=lambda x: x["inicio"]) if p["inicio"] > hm), None)
    prox = prox if prox and prox not in {p["id"] for p in pls if p.get("presenca")} and next(p for p in pls if p["id"] == prox)["inicio"] <= abre else None
    return set(atuais + ([prox] if prox else []))


FOLGA_PRECISAO_MAX = 100  # metros de tolerância máxima pela precisão informada pelo GPS

# ROTINA TEMPORÁRIA (pedido do Marcone, 05/12/2026): a localização coletada pelo gerente está certa, mas o GPS do
# corretor diverge. Enquanto True, "Estou no plantão" NÃO critica a distância nem a internet: confirma a presença e
# manda as coordenadas do corretor ao Gerente Administrativo (e Administrador) para acharmos onde está dando a
# diferença. Para voltar à crítica de localização exata, troque para False.
# 10/12/2026: teste encerrado a pedido do Marcone (todas as coletas com até 30 m). A localização volta a ser pega em
# segundo plano no toque em "Estou no plantão"; fora do raio segue sem barrar (PRESENCA_NAO_BARRA) e avisa os gerentes.
PRESENCA_SO_COLETA = False

# Pedido do Marcone (07/12/2026): a crítica de localização NÃO barra o corretor. Se der qualquer erro (GPS fora do raio,
# localização bloqueada/sem sinal, aparelho sem GPS), a presença é confirmada do mesmo jeito e os gerentes recebem o erro
# e a localização do corretor com o link do Google Maps (quando houver). Para voltar a barrar, troque para False.
PRESENCA_NAO_BARRA = True


def _num(v):
    try:
        return float(str(v).replace(",", ".")) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def usa_produto(loc):
    """Plantão no produto usa a localização do produto; local avulso ou "fora do produto" (ação de rua) usa ponto próprio."""
    return bool(loc.get("empreendimento_id")) and not loc.get("ponto_proprio")


async def pontos_local(loc):
    """Ponto de referência do plantão. Plantão no produto: SEMPRE a localização do produto (coletada na tela do
    produto). Local avulso ou marcado "fora do produto" (ação de rua etc.): o ponto coletado no próprio local."""
    if usa_produto(loc):
        e = await db.loteamentos.find_one({"id": loc["empreendimento_id"]}, {"_id": 0, "lat": 1, "lng": 1, "localizacao_em": 1, "localizacao_por": 1}) or {}
        lat, lng = _num(e.get("lat")), _num(e.get("lng"))
        return [{"lat": lat, "lng": lng, "origem": "empreendimento", "em": e.get("localizacao_em"), "por": e.get("localizacao_por")}] if lat is not None and lng is not None else []
    lat, lng = _num(loc.get("lat")), _num(loc.get("lng"))
    return [{"lat": lat, "lng": lng, "origem": "local", "em": loc.get("localizacao_em"), "por": loc.get("localizacao_por")}] if lat is not None and lng is not None else []


async def coords_local(loc):
    """Compatibilidade: o primeiro ponto de referência (lat, lng, origem) ou None."""
    pts = await pontos_local(loc)
    return (pts[0]["lat"], pts[0]["lng"], pts[0]["origem"]) if pts else None


def _hm_sp(v):
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(TZ)
    except (TypeError, ValueError):
        return None


def _desc_ponto(pt):
    """Texto simples de qual ponto foi usado na conferência."""
    onde = "ponto do local (Escala → Locais)" if pt["origem"] == "local" else "localização do produto"
    d = _hm_sp(pt.get("em")) if pt.get("em") else None
    quando = f" em {d.strftime('%d/%m %H:%M')}" if d else ""
    quem = f" por {pt['por']}" if pt.get("por") else ""
    return f"{onde} ({pt['lat']}, {pt['lng']}{', coletado' + quando + quem if quando or quem else ', digitado no cadastro'})"


class RedeIn(BaseModel):
    tipo: str | None = None  # wifi | celular | ethernet | desconhecido
    ssid: str | None = None  # nome da rede Wi-Fi (só no app Android)
    bssid: str | None = None  # MAC do roteador/modem Wi-Fi (só no app Android)
    ip_local: str | None = None
    app: str | None = None  # "android" | "ios" | "web"
    aparelho: str | None = None  # "computador" (notebook/PC) | "celular" – informado pela tela web


class PresencaIn(BaseModel):
    lat: float | None = None
    lng: float | None = None
    precisao: float | None = None
    falhou: bool = False  # "ESTOU NO LOCAL, MAS A LOCALIZAÇÃO FALHOU"
    motivo: str = ""
    rede: RedeIn | None = None
    mapa_conferido: bool = False  # corretor abriu o Google Maps e conferiu a posição após um aviso de divergência


# ---------- Rede de internet usada na presença (modem do plantão) ----------
MAX_REDES = 20
_BSSID_VAZIO = {"", "02:00:00:00:00:00", "00:00:00:00:00:00"}  # Android devolve isso quando não tem permissão


def _ip_req(request):
    if not request:
        return ""
    return ((request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or request.headers.get("x-real-ip") or (request.client.host if request.client else ""))[:60]


def _ip_rede(ip):
    """Identifica a INTERNET (não o aparelho). IPv4: só os 3 primeiros números (pedido do Marcone, 31/12/2026: o último
    muda com o momento), ou seja, 200.1.1.7 e 200.1.1.200 são a mesma internet. IPv6: cada aparelho tem o seu endereço,
    mas a rede do local é a mesma nos 4 primeiros blocos (/64)."""
    ip = (ip or "").strip().lower()
    if ":" not in ip:
        partes = ip.split(".")
        return ".".join(partes[:3]) if len(partes) == 4 else ip
    try:
        import ipaddress
        return str(ipaddress.ip_network(f"{ip}/64", strict=False).network_address)
    except ValueError:
        return ip


def _eh_computador(body, request):
    """Notebook/PC (pedido do Marcone, 15/12/2026): sem GPS de verdade, a presença é conferida pela internet do local."""
    r = body.rede.model_dump() if body.rede else {}
    if r.get("aparelho") in ("computador", "celular"):
        return r["aparelho"] == "computador"
    if r.get("app") in ("android", "ios") or not request:
        return False
    from core import tipo_aparelho
    return tipo_aparelho(request.headers.get("user-agent") or "") == "computador"


def _rede(body, request):
    """Dados da conexão no momento da presença: IP público (visto pelo servidor) + o que o aparelho informou."""
    r = body.rede.model_dump() if body.rede else {}
    bssid = (r.get("bssid") or "").strip().lower()
    ssid = (r.get("ssid") or "").strip().strip('"')
    return {"ip_publico": _ip_req(request), "tipo": (r.get("tipo") or "desconhecido")[:20], "ssid": ssid[:64] or None,
            "bssid": None if bssid in _BSSID_VAZIO else bssid[:17], "ip_local": (r.get("ip_local") or "")[:45] or None, "app": (r.get("app") or "web")[:10],
            "ua": (request.headers.get("user-agent") or "")[:160] if request else ""}


def _confere_rede(loc, rede):
    """Compara com as redes já vistas em presenças confirmadas neste local.
    ok: mesmo modem (BSSID) ou mesmo IP público; divergente: Wi-Fi/IP diferente do usual; sem_referencia: local ainda sem rede conhecida;
    dados_moveis: conexão 4G/5G (o IP da operadora muda sempre, não dá para conferir)."""
    redes = loc.get("redes") or []
    if rede.get("tipo") == "celular" and not rede.get("bssid"):
        return {"status": "dados_moveis"}
    if not redes:
        return {"status": "sem_referencia"}
    if rede.get("bssid") and any(x.get("bssid") == rede["bssid"] for x in redes):
        return {"status": "ok", "por": "bssid"}
    if rede.get("ip_publico") and any(_ip_rede(x.get("ip_publico")) == _ip_rede(rede["ip_publico"]) for x in redes):
        return {"status": "ok", "por": "ip"}
    conhecidas = ", ".join(sorted({x.get("ssid") or x.get("ip_publico") or "?" for x in redes})[:4])
    return {"status": "divergente", "conhecidas": conhecidas}


async def _aprender_rede(loc, rede, quem):
    """Presença confirmada com GPS no raio: guarda a rede como conhecida do local (Wi-Fi do plantão)."""
    if not loc.get("id") or rede.get("tipo") == "celular" and not rede.get("bssid") or not (rede.get("bssid") or rede.get("ip_publico")):
        return
    redes = [x for x in loc.get("redes") or [] if not ((rede.get("bssid") and x.get("bssid") == rede["bssid"]) or (not rede.get("bssid") and not x.get("bssid") and _ip_rede(x.get("ip_publico")) == _ip_rede(rede.get("ip_publico"))))]
    ant = next((x for x in loc.get("redes") or [] if x not in redes), {})
    novo = {"bssid": rede.get("bssid"), "ssid": rede.get("ssid") or ant.get("ssid"), "ip_publico": rede.get("ip_publico"), "vezes": int(ant.get("vezes") or 0) + 1,
            "primeira": ant.get("primeira") or iso(), "ultima": iso(), "ultimo_corretor": quem}
    redes = sorted(redes + [novo], key=lambda x: x.get("ultima") or "")[-MAX_REDES:]
    await db.plantao_locais.update_one({"id": loc["id"]}, {"$set": {"redes": redes}})


def _mapa(lat, lng):
    return f"https://www.google.com/maps/search/?api=1&query={lat},{lng}"


async def _confirmar(p, pres, user_nome):
    """Grava a presença CONFIRMADA (GPS dentro do raio ou aprovada pelo gerente) e libera a roleta do plantão."""
    r = await db.plantoes.update_one({"id": p["id"], "presenca": {"$in": [None]}}, {"$set": {"presenca": pres}, "$unset": {"presenca_pendente": ""}})
    if not r.modified_count:
        return False
    await _entrar_roleta(p["corretor_id"])
    from core import manager_of
    from represados import tick
    g = await manager_of(p["corretor_id"])
    alvo = list({*(await gestores_ids()), *([g["id"]] if g else [])} - {p["corretor_id"]})
    atraso = f" ({pres['atraso_min']} min após o início)" if pres["atraso_min"] else ""
    await notify("roleta.plantao_presenca", f"{user_nome} chegou ao plantão", f"{user_nome} está no plantão em {p.get('local_nome') or 'plantão'} desde {pres['hora']}{atraso} · turno {p['inicio']}–{p['fim']}.",
                 None, extra_users=alvo, link="/?presenca=equipe", admins=False, chave=f"presenca|{p['id']}")
    await tick()  # distribui na hora os leads represados deste plantão
    return True


def _atraso(hm, ini):
    return max(0, (int(hm[:2]) * 60 + int(hm[3:])) - (int(ini[:2]) * 60 + int(ini[3:])))


def _txt_rede(rede):
    c = (rede or {}).get("confere") or {}
    nome = rede.get("ssid") or rede.get("ip_publico") or "desconhecida"
    return {"ok": f"Internet: a mesma de sempre do plantão ({nome}).", "divergente": f"Internet: {nome} (diferente da habitual; só registro).",
            "dados_moveis": "Internet: dados móveis (4G/5G).", "sem_referencia": f"Internet: {nome} (local ainda sem rede conhecida)."}.get(c.get("status"), "")


async def _avisar_erro(user, p, loc, hm, erro, lat, lng, prec, ref, dist, raio, rede):
    """Presença confirmada apesar de erro na localização: avisa os gerentes (e o gerente do corretor) com o erro e o link do Google Maps."""
    from represados import gerentes
    nome_local = loc.get("nome") or p.get("local_nome") or "plantão"
    onde = f"Localização do corretor: {lat}, {lng}{f' (GPS ±{round(float(prec))} m)' if prec is not None else ''} – {_mapa(lat, lng)}" if lat is not None and lng is not None \
        else "Localização do corretor: não informada pelo aparelho."
    ponto = f" · Ponto do plantão: {ref['lat']}, {ref['lng']} – {_mapa(ref['lat'], ref['lng'])} ({ref['descricao']})." if ref else ""
    await notify("roleta.presenca_erro", f"{user['name']} no plantão com erro de localização",
                 f"{user['name']} tocou em \"Estou no plantão\" em {nome_local} às {hm}. Erro: {erro}. {onde}{ponto} {_txt_rede(rede)} "
                 "A presença foi confirmada sem barrar o corretor; confira se ele estava no local.",
                 user["id"], extra_users=await gerentes(), link="/?presenca=equipe", admins=True, chave=f"presenca_erro|{p['id']}")


@router.post("/plantoes/{pid}/presenca")
async def marcar_presenca(pid: str, request: Request, body: PresencaIn | None = None, user=Depends(get_current_user)):
    body = body or PresencaIn()
    t, pls = await _plantoes_hoje({"id": pid})
    p = pls[0] if pls else None
    if not p or p["corretor_id"] != user["id"]:
        raise HTTPException(404, "Plantão de hoje não encontrado para você")
    hm = t.strftime("%H:%M")
    if p.get("presenca") and p.get("saida"):
        if hm >= p["fim"]:
            raise HTTPException(400, "Este plantão já terminou")
        return await _voltar(p, hm, user)
    if p.get("presenca"):
        return {"ok": True, "presenca": p["presenca"]}
    if hm >= p["fim"]:
        raise HTTPException(400, "Este plantão já terminou")
    _, meus = await _plantoes_hoje({"corretor_id": user["id"]})
    if pid not in _marcaveis(meus, hm, await _abre(t)):
        raise HTTPException(400, "Só dá para confirmar o plantão em andamento ou o próximo, perto do horário de início")
    loc = await db.plantao_locais.find_one({"id": p.get("local_id")}, {"_id": 0}) or {}
    rede = _rede(body, request)
    rede["confere"] = _confere_rede(loc, rede)
    from lgpd_backup import registrar_acesso  # IP/rede (e GPS) são dados pessoais: registro no log de LGPD
    await registrar_acesso(user, "coletou", "presenca_plantao", pid, f"IP público e rede de internet{' e localização GPS' if body.lat is not None else ''} na presença do plantão {p.get('local_nome') or ''}".strip(), request)
    pres = {"em": iso(), "hora": hm, "atraso_min": _atraso(hm, p["inicio"]), "rede": rede}
    from represados import distancia_m, gerentes
    if _eh_computador(body, request):
        return await _presenca_computador(user, p, loc, hm, pres, rede, body)
    pontos = await pontos_local(loc)
    if PRESENCA_NAO_BARRA and (body.falhou or (pontos and (body.lat is None or body.lng is None))):
        # localização falhou: confirma mesmo assim e avisa os gerentes com o erro (e a última posição conhecida)
        tent = p.get("presenca_tentativa") or {}
        lat = body.lat if body.lat is not None else tent.get("lat")
        lng = body.lng if body.lng is not None else tent.get("lng")
        motivo = (body.motivo or "").strip()[:300] or "localização indisponível no aparelho"
        pres.update({"via": "sem_gps", "erro": motivo, "lat": lat, "lng": lng, "precisao_m": body.precisao if body.lat is not None else tent.get("precisao_m")})
        ref = None
        if pontos:
            pt = pontos[0]
            ref = {"lat": pt["lat"], "lng": pt["lng"], "origem": pt["origem"], "descricao": _desc_ponto(pt)}
            pres["ponto"] = ref
        await _avisar_erro(user, p, loc, hm, f"localização falhou ({motivo})", lat, lng, pres.get("precisao_m"), ref, None, int(loc.get("raio_m") or 300), rede)
        await _confirmar(p, pres, user["name"])
        return {"ok": True, "presenca": pres, "erro": motivo}
    if body.falhou:  # GPS falhou: fica PENDENTE até um gerente aprovar (não conta para a roleta)
        tent = p.get("presenca_tentativa") or {}
        pend = {**pres, "motivo": (body.motivo or "").strip()[:300] or "localização indisponível", "lat": body.lat if body.lat is not None else tent.get("lat"),
                "lng": body.lng if body.lng is not None else tent.get("lng"), "distancia_m": tent.get("distancia_m"), "precisao_m": tent.get("precisao_m"), "ponto": tent.get("ponto")}
        await db.plantoes.update_one({"id": pid}, {"$set": {"presenca_pendente": pend}})
        await notify("roleta.presenca_pendente", f"Aprovar presença de {user['name']}", f"{user['name']} diz estar no plantão em {p.get('local_nome') or 'plantão'} ({hm}), mas a localização falhou: {pend['motivo']}. {_txt_rede(rede)} Aprove ou recuse.",
                     None, extra_users=await gerentes(), link="/?presenca=equipe", admins=False, critico=True, chave=f"presenca_pendente|{pid}", extra={"acao": "aprovar_presenca", "plantao_id": pid})
        return {"ok": True, "pendente": True, "presenca_pendente": pend}
    if pontos:
        if body.lat is None or body.lng is None:
            raise HTTPException(400, "Ative a localização do aparelho para marcar a presença (ou use \"Estou no local, mas a localização falhou\").")
        for pt in pontos:
            pt["distancia_m"] = distancia_m(body.lat, body.lng, pt["lat"], pt["lng"])
        alvo = min(pontos, key=lambda x: x["distancia_m"])  # vale o ponto mais perto
        dist, raio = alvo["distancia_m"], int(loc.get("raio_m") or 300)
        prec = round(max(0.0, float(body.precisao or 0)))
        folga = min(prec, FOLGA_PRECISAO_MAX)  # o GPS do celular erra: aceita se o círculo de precisão encosta no raio
        ref = {"lat": alvo["lat"], "lng": alvo["lng"], "origem": alvo["origem"], "descricao": _desc_ponto(alvo)}
        tent = {"em": iso(), "hora": hm, "lat": body.lat, "lng": body.lng, "precisao_m": prec, "distancia_m": dist, "raio_m": raio, "origem_coord": alvo["origem"], "ponto": ref, "rede": rede}
        dentro = dist - folga <= raio
        if PRESENCA_NAO_BARRA and not dentro:  # fora do raio: NÃO barra; confirma e avisa os gerentes com o erro e o link
            pres.update({"via": "gps_coleta", "distancia_m": dist, "lat": body.lat, "lng": body.lng, "precisao_m": body.precisao, "raio_m": raio,
                         "origem_coord": alvo["origem"], "ponto": ref, "fora_raio": True, "erro": f"GPS a {dist} m do ponto (raio {raio} m)"})
            await _avisar_erro(user, p, loc, hm, f"GPS a {dist} m do ponto do plantão, FORA do raio de {raio} m", body.lat, body.lng, prec, ref, dist, raio, rede)
            await _confirmar(p, pres, user["name"])
            return {"ok": True, "presenca": pres, "erro": pres["erro"]}
        if PRESENCA_SO_COLETA:  # temporário: confirma e manda as coordenadas ao Gerente Administrativo
            pres.update({"via": "gps" if dentro else "gps_coleta", "distancia_m": dist, "lat": body.lat, "lng": body.lng, "precisao_m": body.precisao, "raio_m": raio,
                         "origem_coord": alvo["origem"], "ponto": ref, "fora_raio": not dentro})
            await notify("roleta.presenca_coordenadas", f"Coordenadas de {user['name']} no plantão: {dist} m do ponto",
                         f"{user['name']} tocou em \"Estou no plantão\" em {loc.get('nome') or p.get('local_nome') or 'plantão'} às {hm}. "
                         f"Coordenadas do corretor: {body.lat}, {body.lng} (GPS ±{prec} m) – {_mapa(body.lat, body.lng)} · "
                         f"Ponto do plantão: {alvo['lat']}, {alvo['lng']} – {_mapa(alvo['lat'], alvo['lng'])} ({ref['descricao']}). "
                         f"Distância: {dist} m (raio {raio} m) – {'dentro' if dentro else 'FORA'} do raio. {_txt_rede(rede)} "
                         "Presença confirmada sem crítica (rotina temporária de conferência).",
                         None, admins=True, link="/?presenca=equipe", chave=f"presenca_coord|{pid}")
            if dentro:  # rede só registrada (ajuste local); aprende quando o GPS confere
                await _aprender_rede(loc, rede, user["name"])
            await _confirmar(p, pres, user["name"])
            return {"ok": True, "presenca": pres}
        if dist - folga > raio:
            await db.plantoes.update_one({"id": pid}, {"$set": {"presenca_tentativa": tent}})
            await notify("roleta.presenca_longe", f"{user['name']} não conseguiu marcar presença: {dist} m do ponto", f"{user['name']} tocou em \"Estou no plantão\" em {loc.get('nome') or 'plantão'} e o GPS ficou a {dist} m do {ref['descricao']}. {_txt_rede(rede)} "
                         "Se o corretor está no local, o ponto está errado: em Presença no plantão hoje, toque em \"Corrigir ponto: usar onde o corretor está\".",
                         None, extra_users=await gerentes(), link="/?presenca=equipe", admins=False, chave=f"presenca_longe|{loc.get('id')}|{t.date().isoformat()}")
            raise HTTPException(400, {"code": "conferir_mapa", "motivo": "gps_longe", "mapa_ponto": _mapa(alvo["lat"], alvo["lng"]), "mapa_voce": _mapa(body.lat, body.lng),
                                      "message": f"Você está a {dist} m do ponto do plantão (raio {raio} m, GPS ±{prec} m). Abra o Google Maps para o GPS acertar a posição e confira se o ponto azul está no plantão; depois toque de novo. Se continuar, peça a aprovação do gerente."})
        pres.update({"via": "gps", "distancia_m": dist, "lat": body.lat, "lng": body.lng, "precisao_m": body.precisao, "raio_m": raio, "origem_coord": alvo["origem"], "ponto": ref})
        await _aprender_rede(loc, rede, user["name"])  # a presença é decidida SÓ pelo GPS; a rede é apenas registrada
    else:  # local sem coordenadas cadastradas: marca sem conferir e avisa a administração
        pres["via"] = "sem_localizacao_cadastrada"
        await notify("roleta.local_sem_gps", f"Cadastre a localização do local {loc.get('nome') or ''}", f"A presença no plantão {loc.get('nome') or ''} foi marcada SEM conferência de localização: " + ("cadastre a localização na tela do produto (Localizações, marcada como Ponto do plantão), no próprio local." if usa_produto(loc) else "colete a localização do local em Escala → Locais."),
                     None, extra_users=await gerentes(), link=f"/loteamentos/{loc['empreendimento_id']}" if usa_produto(loc) else "/escala", admins=False, chave=f"local_sem_gps|{loc.get('id')}|{t.date().isoformat()}")
    await _confirmar(p, pres, user["name"])
    return {"ok": True, "presenca": pres}


async def _presenca_computador(user, p, loc, hm, pres, rede, body):
    """"Estou no plantão" pelo notebook/PC: confere a INTERNET do local (IP público) com as redes já conhecidas do plantão.
    Mesma internet → presença confirmada. Outra internet, dados móveis ou local sem internet conhecida → não barra
    (PRESENCA_NAO_BARRA) e avisa os gerentes; o gerente pode marcar a internet como a do plantão."""
    from represados import gerentes
    conf = rede["confere"]
    pres["aparelho"] = "computador"
    if body.lat is not None and body.lng is not None:  # posição aproximada do notebook (só informação)
        pres.update({"lat": body.lat, "lng": body.lng, "precisao_m": body.precisao})
    if conf["status"] == "ok":
        pres["via"] = "rede"
        await _aprender_rede(loc, rede, user["name"])
        await _confirmar(p, pres, user["name"])
        return {"ok": True, "presenca": pres, "rede_ok": True}
    erro = {"divergente": "internet diferente da do plantão", "sem_referencia": "o plantão ainda não tem internet conhecida para conferir",
            "dados_moveis": "notebook em dados móveis (4G/5G), não dá para conferir"}.get(conf["status"], "internet não conferida")
    nome_local = loc.get("nome") or p.get("local_nome") or "plantão"
    ip = rede.get("ip_publico") or "?"
    msg = (f"{user['name']} tocou em \"Estou no plantão\" pelo notebook em {nome_local} às {hm}: {erro}. IP público do notebook: {ip}"
           + (f" (internet do plantão: {conf['conhecidas']})" if conf.get("conhecidas") else "") + "."
           + (f" Posição aproximada do notebook: {_mapa(body.lat, body.lng)}." if body.lat is not None and body.lng is not None else "") + " ")
    if not PRESENCA_NAO_BARRA:
        pend = {**pres, "motivo": f"Notebook: {erro}"}
        await db.plantoes.update_one({"id": p["id"]}, {"$set": {"presenca_pendente": pend}})
        await notify("roleta.presenca_pendente", f"Aprovar presença de {user['name']}", msg + "Aprove ou recuse.", None, extra_users=await gerentes(), link="/?presenca=equipe",
                     admins=False, critico=True, chave=f"presenca_pendente|{p['id']}", extra={"acao": "aprovar_presenca", "plantao_id": p["id"]})
        return {"ok": True, "pendente": True, "presenca_pendente": pend}
    pres.update({"via": "rede_nao_confere", "erro": f"Notebook: {erro}"})
    await notify("roleta.presenca_erro", f"{user['name']} no plantão pelo notebook: {erro}",
                 msg + "A presença foi confirmada sem barrar o corretor. Se ele estava no plantão, em Presença no plantão hoje toque em \"Esta é a internet do plantão\".",
                 user["id"], extra_users=await gerentes(), link="/?presenca=equipe", admins=True, chave=f"presenca_erro|{p['id']}")
    await _confirmar(p, pres, user["name"])
    return {"ok": True, "presenca": pres, "erro": pres["erro"]}


@router.post("/plantoes/{pid}/presenca/usar-rede")
async def usar_rede(pid: str, user=Depends(require("escala.gerenciar"))):
    """Gerente confirma que o corretor estava no plantão: a internet usada na presença passa a ser a do local."""
    p = await db.plantoes.find_one({"id": pid}, {"_id": 0})
    rede = ((p or {}).get("presenca") or (p or {}).get("presenca_pendente") or (p or {}).get("presenca_tentativa") or {}).get("rede")
    if not p or not rede or not (rede.get("ip_publico") or rede.get("bssid")):
        raise HTTPException(404, "Não há internet registrada nesta presença")
    loc = await db.plantao_locais.find_one({"id": p.get("local_id")}, {"_id": 0})
    if not loc:
        raise HTTPException(404, "Local do plantão não encontrado")
    quem = p.get("corretor_nome") or "corretor"
    await _aprender_rede(loc, {**rede, "tipo": "wifi" if rede.get("tipo") == "celular" else rede.get("tipo")}, f"{user['name']} (presença de {quem})")
    await db.plantoes.update_one({"id": pid, "presenca.rede": {"$exists": True}}, {"$set": {"presenca.rede.confere": {"status": "ok", "por": "gerente"}, "presenca.rede_confirmada_por": user["name"]}})
    await db.plantao_locais.update_one({"id": loc["id"]}, {"$push": {"historico": {"data": iso(), "usuario": user["name"],
                                       "descricao": f"Marcou a internet {rede.get('ssid') or rede.get('ip_publico')} como a do plantão (presença de {quem})"}}})
    return {"ok": True}


class DecPresIn(BaseModel):
    aprovar: bool


@router.post("/plantoes/{pid}/presenca/decidir")
async def decidir_presenca(pid: str, body: DecPresIn, user=Depends(require_any("escala.equipe", "leads.distribuir", "roleta.plantao"))):
    p = await db.plantoes.find_one({"id": pid}, {"_id": 0})
    if not p or not p.get("presenca_pendente"):
        raise HTTPException(404, "Não há presença pendente neste plantão")
    pend = p["presenca_pendente"]
    if not body.aprovar:
        await db.plantoes.update_one({"id": pid}, {"$unset": {"presenca_pendente": ""}, "$push": {"presenca_recusas": {**pend, "recusada_por": user["name"], "recusada_em": iso()}}})
        await notify("roleta.presenca_recusada", "Presença no plantão recusada", f"{user['name']} recusou sua presença em {p.get('local_nome') or 'plantão'}. Marque de novo no local.",
                     None, extra_users=[p["corretor_id"]], link="/", admins=False)
        return {"ok": True, "aprovada": False}
    await _confirmar(p, {**pend, "via": "aprovada_gerente", "aprovada_por": user["name"], "aprovada_em": iso()}, p.get("corretor_nome") or "Corretor")
    if pend.get("rede"):  # gerente confirmou que o corretor estava no local: a internet dele passa a ser conhecida
        await _aprender_rede(await db.plantao_locais.find_one({"id": p.get("local_id")}, {"_id": 0}) or {}, pend["rede"], p.get("corretor_nome") or "")
    return {"ok": True, "aprovada": True}


async def sem_presenca_tick():
    """10 min após o início do turno sem presença: avisa os gerentes e o corretor (uma vez por plantão)."""
    from represados import gerentes
    t = now().astimezone(TZ)
    hm, lim = t.strftime("%H:%M"), (t - timedelta(minutes=10)).strftime("%H:%M")
    _, pls = await _plantoes_hoje({"inicio": {"$lte": lim}, "fim": {"$gt": hm}, "presenca": {"$in": [None]}, "aviso_sem_presenca_em": {"$exists": False}})
    for p in pls:
        if p.get("ausente") or t.strftime("%H:%M") < p["inicio"]:
            continue
        r = await db.plantoes.update_one({"id": p["id"], "aviso_sem_presenca_em": {"$exists": False}}, {"$set": {"aviso_sem_presenca_em": iso()}})
        if not r.modified_count:
            continue
        nome = p.get("corretor_nome") or "Corretor"
        await notify("roleta.sem_presenca", f"{nome} não marcou presença", f"{nome} não marcou presença no plantão {p.get('local_nome') or ''} ({p['inicio']}–{p['fim']}).",
                     None, extra_users=await gerentes(), link="/?presenca=equipe", admins=False, critico=True, chave=f"sem_presenca|{p['id']}")
        await notify("roleta.sem_presenca", "Você ainda não marcou presença", f"Seu plantão em {p.get('local_nome') or 'plantão'} começou às {p['inicio']}. Ao chegar, toque em \"Estou no plantão\" – sem presença você não recebe leads do plantão.",
                     None, extra_users=[p["corretor_id"]], link=f"/?presenca={p['id']}", admins=False, critico=True, chave=f"sem_presenca_cor|{p['id']}", extra={"acao": "presenca", "plantao_id": p["id"]})


@router.post("/plantoes/{pid}/presenca/corrigir-ponto")
async def corrigir_ponto(pid: str, user=Depends(require("escala.gerenciar"))):
    """O corretor está no local mas o ponto cadastrado está errado: grava como ponto do plantão (Escala → Locais)
    a posição do GPS da última tentativa do corretor e já confirma a presença dele."""
    p = await db.plantoes.find_one({"id": pid}, {"_id": 0})
    tent = (p or {}).get("presenca_tentativa") or (p or {}).get("presenca_pendente") or {}
    if not p or tent.get("lat") is None or tent.get("lng") is None:
        raise HTTPException(404, "Não há tentativa com GPS deste corretor para usar como ponto")
    loc = await db.plantao_locais.find_one({"id": p.get("local_id")}, {"_id": 0, "id": 1, "nome": 1, "lat": 1, "lng": 1, "empreendimento_id": 1, "ponto_proprio": 1})
    if not loc:
        raise HTTPException(404, "Local do plantão não encontrado")
    lat, lng = round(float(tent["lat"]), 6), round(float(tent["lng"]), 6)
    quem = p.get("corretor_nome") or "corretor"
    from core import audit
    st = {"lat": lat, "lng": lng, "localizacao_em": iso(), "localizacao_por": f"{user['name']} (GPS de {quem})", "localizacao_precisao_m": tent.get("precisao_m")}
    if usa_produto(loc):  # o ponto do plantão é a localização do produto
        e = await db.loteamentos.find_one({"id": loc["empreendimento_id"]}, {"_id": 0, "id": 1, "nome": 1, "lat": 1, "lng": 1})
        if not e:
            raise HTTPException(404, "Produto do plantão não encontrado")
        hist = {"data": st["localizacao_em"], "usuario": user["name"], "de": [e.get("lat"), e.get("lng")], "para": [lat, lng], "precisao_m": tent.get("precisao_m"), "origem": f"GPS de {quem} no plantão"}
        await db.loteamentos.update_one({"id": e["id"]}, {"$set": st, "$push": {"historico_localizacao": {"$each": [hist], "$slice": -50}}})
        await audit(user, "loteamento.localizacao", "loteamento", e["id"], {"nome": e.get("nome"), "de": hist["de"], **st})
        from routes_loteamentos import sincronizar_ponto_plantao
        await sincronizar_ponto_plantao(e["id"])  # a localização "do plantão" do produto acompanha (é a mesma que vai ao cliente)
    else:
        await db.plantao_locais.update_one({"id": loc["id"]}, {"$set": st, "$push": {"historico": {"data": iso(), "usuario": user["name"],
                                           "descricao": f"Corrigiu o ponto do plantão de {loc.get('lat')}, {loc.get('lng')} para {lat}, {lng} (posição do GPS de {quem})"}}})
        await audit(user, "escala.local_localizacao", "plantao_local", loc["id"], {"nome": loc.get("nome"), "de": [loc.get("lat"), loc.get("lng")], **st})
    if tent.get("rede"):  # o corretor estava no local: a internet dele passa a ser conhecida do plantão
        await _aprender_rede(await db.plantao_locais.find_one({"id": loc["id"]}, {"_id": 0}) or {}, tent["rede"], quem)
    if not p.get("presenca"):
        hm = tent.get("hora") or now().astimezone(TZ).strftime("%H:%M")
        await _confirmar(p, {"em": tent.get("em") or iso(), "hora": hm, "atraso_min": _atraso(hm, p["inicio"]), "via": "aprovada_gerente", "lat": lat, "lng": lng,
                             "precisao_m": tent.get("precisao_m"), "aprovada_por": user["name"], "aprovada_em": iso(), "motivo": "ponto do plantão corrigido pelo gerente"}, quem)
    return {"ok": True, "lat": lat, "lng": lng}


@router.get("/plantao/presenca-hoje")
async def presenca_hoje(user=Depends(require_any("escala.equipe", "leads.distribuir", "roleta.plantao"))):
    t, pls = await _plantoes_hoje()
    hm = t.strftime("%H:%M")
    rows = [{"id": p["id"], "corretor_id": p["corretor_id"], "corretor_nome": p.get("corretor_nome"), "local_nome": p.get("local_nome"), "inicio": p["inicio"], "fim": p["fim"],
             "presenca": p.get("presenca"), "presenca_pendente": p.get("presenca_pendente"), "presenca_tentativa": p.get("presenca_tentativa"), "local_id": p.get("local_id"), "saida": p.get("saida"),
             "situacao": _situacao(p, hm)} for p in pls]
    cont = {k: sum(1 for r in rows if r["situacao"] == k) for k in ("chegou", "saiu", "atrasado", "aguardando", "nao_marcou")}
    return {"data": t.date().isoformat(), "contagem": cont, "plantoes": rows}


async def _entrar_roleta(uid):
    """Presença marcada: entra (no fim da fila) nas Roletas do Plantão em funcionamento e libera leads aguardando."""
    from routes_sdr import processar_fila
    async for r in db.roletas.find({"tipo": "plantao", "status": "ativa"}, {"_id": 0}):
        antes = {m["user_id"] for m in r.get("membros") or []}
        await sync(r)
        if uid in {m["user_id"] for m in r["membros"]} and uid not in antes:
            await db.roletas.update_one({"id": r["id"]}, {"$push": {"historico": {"data": iso(), "usuario": "Sistema", "descricao": "Corretor confirmou presença e entrou na roleta"}}})
            await aviso_corretor(r, uid, "unico" if len(r["membros"]) == 1 else "participa")
            await processar_fila(r["id"])


# ---------- "Sair do plantão" (pedido do Marcone, 10/12/2026) ----------
class SairIn(BaseModel):
    motivo: str = ""


async def _sair_roleta(uid, nome, motivo):
    """Saiu do plantão: deixa as Roletas do Plantão (e as roletas ligadas à escala) e quem estava na vez passa a vez."""
    async for r in db.roletas.find({"tipo": "plantao", "status": "ativa"}, {"_id": 0}):
        antes = {m["user_id"] for m in r.get("membros") or []}
        await sync(r)
        if uid in antes and uid not in {m["user_id"] for m in r["membros"]}:
            await db.roletas.update_one({"id": r["id"]}, {"$push": {"historico": {"data": iso(), "usuario": nome, "descricao": f"{nome} saiu do plantão e saiu da roleta{f' — motivo: {motivo}' if motivo else ''}"}}})
    try:
        from roleta_escala import ligada, sync_escala
        async for r in db.roletas.find({"tipo": {"$ne": "plantao"}, "status": "ativa"}, {"_id": 0}):
            if ligada(r):
                await sync_escala(r)
    except Exception:  # noqa: BLE001 — a roleta ligada à escala também se ajusta sozinha na próxima leitura
        pass


async def sair_corretor(uid, nome, p, hm, motivo, por=None):
    """Grava a saída do plantão (em todos os plantões de hoje em andamento com presença) e tira o corretor da roleta.
    por: quem tirou (SDR/gerente); None = o próprio corretor."""
    saida = {"em": iso(), "hora": hm, "motivo": motivo, **({"por_id": por["id"], "por": por["name"]} if por else {})}
    # escalas vinculadas podem ter mais de um plantão no mesmo turno
    _, meus = await _plantoes_hoje({"corretor_id": uid, "presenca": {"$nin": [None]}, "saida": {"$in": [None]}, "fim": {"$gt": hm}, "inicio": {"$lte": hm}})
    ids = list({p["id"], *[x["id"] for x in meus]})
    await db.plantoes.update_many({"id": {"$in": ids}}, {"$set": {"saida": saida}})
    await _sair_roleta(uid, por["name"] if por else nome, f"{motivo}{' · ' if motivo and por else ''}{('tirado(a) por ' + por['name']) if por else ''}")
    from core import manager_of
    g = await manager_of(uid)
    alvo = list({*(await gestores_ids()), *([g["id"]] if g else [])} - {uid, *([por["id"]] if por else [])})
    quem = f" por {por['name']}" if por else ""
    await notify("roleta.plantao_presenca", f"{nome} saiu do plantão", f"{nome} saiu do plantão em {p.get('local_nome') or 'plantão'} às {hm} (turno {p['inicio']}–{p['fim']}) e foi retirado(a) da roleta{quem}.{f' Motivo: {motivo}.' if motivo else ''}",
                 None, extra_users=alvo, link="/?presenca=equipe", admins=False, chave=f"saida|{p['id']}|{saida['em']}")
    if por:
        await notify("roleta.plantao_presenca", "Você saiu do plantão", f"{por['name']} marcou sua saída do plantão em {p.get('local_nome') or 'plantão'} às {hm}: você não recebe leads do plantão. "
                     "Se ainda estiver no plantão, toque em \"Voltar ao plantão\".", None, extra_users=[uid], link="/", admins=False, chave=f"saida_cor|{p['id']}|{saida['em']}")
    return saida


async def _plantao_em_andamento(uid, hm):
    _, pls = await _plantoes_hoje({"corretor_id": uid, "inicio": {"$lte": hm}, "fim": {"$gt": hm}})
    return pls


@router.post("/plantao/corretor/{uid}/sair")
async def sdr_sair(uid: str, body: SairIn | None = None, user=Depends(require_any("roleta.ordem", "roleta.plantao", "leads.distribuir"))):
    """SDR/gerente tira do plantão o corretor que saiu (pela tela da roleta): mesma coisa que o "Sair do plantão" do corretor."""
    body = body or SairIn()
    t = now().astimezone(TZ)
    hm = t.strftime("%H:%M")
    pls = await _plantao_em_andamento(uid, hm)
    pres = [p for p in pls if p.get("presenca") and not p.get("saida")]
    if not pres:
        raise HTTPException(400, "Este corretor não está no plantão agora (sem presença marcada ou já saiu)")
    p = pres[0]
    saida = await sair_corretor(uid, p.get("corretor_nome") or "Corretor", p, hm, (body.motivo or "").strip()[:300], user)
    return {"ok": True, "saida": saida}


@router.post("/plantao/corretor/{uid}/voltar")
async def sdr_voltar(uid: str, user=Depends(require_any("roleta.ordem", "roleta.plantao", "leads.distribuir"))):
    """Desfaz a saída do plantão (corretor voltou): volta a ficar presente e entra no fim da roleta."""
    t = now().astimezone(TZ)
    hm = t.strftime("%H:%M")
    p = next((x for x in await _plantao_em_andamento(uid, hm) if x.get("presenca") and x.get("saida")), None)
    if not p:
        raise HTTPException(400, "Este corretor não saiu de nenhum plantão em andamento")
    return await _voltar(p, hm, {"id": uid, "name": p.get("corretor_nome") or "Corretor"}, por=user)


async def estado_plantao(uids):
    """Para a tela da roleta: {uid: {"estado": "presente"|"saiu", "hora", "por"}} dos plantões de hoje em andamento."""
    t = now().astimezone(TZ)
    hm = t.strftime("%H:%M")
    _, pls = await _plantoes_hoje({"corretor_id": {"$in": list(uids)}, "inicio": {"$lte": hm}, "fim": {"$gt": hm}, "presenca": {"$nin": [None]}})
    out = {}
    for p in pls:
        u = p["corretor_id"]
        if not p.get("saida"):
            out[u] = {"estado": "presente", "hora": p["presenca"].get("hora")}
        elif u not in out:
            out[u] = {"estado": "saiu", "hora": p["saida"].get("hora"), "por": p["saida"].get("por")}
    return out


@router.post("/plantoes/{pid}/sair")
async def sair_plantao(pid: str, body: SairIn | None = None, user=Depends(get_current_user)):
    """Corretor no plantão toca em "Sair do plantão": deixa de estar presente e sai da roleta. Pode voltar pelo "Estou no plantão"."""
    body = body or SairIn()
    t, pls = await _plantoes_hoje({"id": pid})
    p = pls[0] if pls else None
    if not p or p["corretor_id"] != user["id"]:
        raise HTTPException(404, "Plantão de hoje não encontrado para você")
    hm = t.strftime("%H:%M")
    if not p.get("presenca"):
        raise HTTPException(400, "Você ainda não marcou presença neste plantão")
    if p.get("saida"):
        return {"ok": True, "saida": p["saida"]}
    saida = await sair_corretor(user["id"], user["name"], p, hm, (body.motivo or "").strip()[:300])
    return {"ok": True, "saida": saida}


async def _voltar(p, hm, user, por=None):
    """Saiu do plantão e tocou de novo em "Estou no plantão": volta a ficar presente e entra no fim da roleta."""
    _, meus = await _plantoes_hoje({"corretor_id": user["id"], "saida": {"$nin": [None]}, "fim": {"$gt": hm}})
    ids = list({p["id"], *[x["id"] for x in meus]})
    for x in [p, *meus]:
        if x["id"] in ids and x.get("saida"):
            await db.plantoes.update_one({"id": x["id"]}, {"$unset": {"saida": ""}, "$push": {"saidas": {**x["saida"], "voltou_em": iso(), "voltou_hora": hm}}})
    await _entrar_roleta(user["id"])
    from core import manager_of
    g = await manager_of(user["id"])
    alvo = list({*(await gestores_ids()), *([g["id"]] if g else [])} - {user["id"], *([por["id"]] if por else [])})
    quem = f" ({por['name']} desfez a saída)" if por else ""
    await notify("roleta.plantao_presenca", f"{user['name']} voltou ao plantão", f"{user['name']} voltou ao plantão em {p.get('local_nome') or 'plantão'} às {hm} e entrou de novo na roleta{quem}.",
                 None, extra_users=alvo + ([user["id"]] if por else []), link="/?presenca=equipe", admins=False, chave=f"volta|{p['id']}|{hm}")
    return {"ok": True, "presenca": p["presenca"], "voltou": True}
