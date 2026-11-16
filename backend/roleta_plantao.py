"""Roleta do Plantão: participantes vêm da escala publicada do dia/horário + ajustes manuais do turno."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, require, get_current_user, notify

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
    esc, vistos = [], set()
    for p in pls:
        if p["corretor_id"] not in vistos:
            vistos.add(p["corretor_id"])
            esc.append({"user_id": p["corretor_id"], "nome": p.get("corretor_nome") or "", "local": p.get("local_nome")})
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
        r["pos"], r["na_vez"], r["volta"] = 0, 0, {}
        r["membros"] = []
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": f"Novo turno do plantão {t['inicio']}–{t['fim']}: {', '.join(e['nome'] for e in t['escalados'])}"})
    else:
        tur = {**tur, "inicio": t["inicio"], "fim": t["fim"]}
    alvo = {}
    if t:
        for e in t["escalados"]:
            if e["user_id"] not in tur["retirados"]:
                alvo[e["user_id"]] = {"user_id": e["user_id"], "nome": e["nome"], "origem": "escala", "local": e.get("local")}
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
        res = await db.roletas.update_one({"id": r["id"], "turno.key": {"$ne": tur["key"]}}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "volta", "turno", "historico")}})
        if res.modified_count:
            await pedir_confirmacao(r)
            await avisar_corretores(r)
        return novo
    await db.roletas.update_one({"id": r["id"]}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "volta", "turno", "historico")}})
    return novo


async def aviso_corretor(r, uid, situacao):
    tur = r["turno"]
    emp = r.get("produto_nome") or r["nome"]
    txt = {"participa": f"Seu turno de plantão em {emp} começou ({tur['inicio']}–{tur['fim']}): você ESTÁ na Roleta do Plantão.",
           "unico": f"Seu turno de plantão em {emp} começou ({tur['inicio']}–{tur['fim']}): você é o único corretor no plantão — os leads vão direto para você.",
           "fora": f"Você NÃO está na Roleta do Plantão de {emp} neste turno ({tur['inicio']}–{tur['fim']}).",
           "incluido": f"Você foi incluído(a) na Roleta do Plantão de {emp} neste turno ({tur['inicio']}–{tur['fim']})."}[situacao]
    tit = "Plantão: você não está na roleta" if situacao == "fora" else "Plantão começou — você está na roleta" if situacao in ("participa", "incluido") else "Plantão começou"
    await notify("roleta.plantao_turno", tit, txt, None, extra_users=[uid], link="/", admins=False, chave=f"plantao_turno|{r['id']}|{tur['key']}|{uid}|{situacao}", critico=True)


async def avisar_corretores(r):
    ms = r["membros"]
    for m in ms:
        await aviso_corretor(r, m["user_id"], "unico" if len(ms) == 1 else "participa")
    for e in (r["turno"].get("escalados") or []):
        if e["user_id"] not in {m["user_id"] for m in ms}:
            await aviso_corretor(r, e["user_id"], "fora")


async def gestores_ids():
    return [u["id"] async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["SDR", "GERENTE"]}}, {"_id": 0, "id": 1})]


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
    ms = r["membros"]
    n = len(ms)
    ordem = [ms[(r["pos"] + i) % n] for i in range(n)] if n else []
    parts = [{"user_id": m["user_id"], "nome": m["nome"], "origem": "Escala" if m.get("origem") == "escala" else "Incluído manualmente", "local": m.get("local"),
              "posicao": ordem.index(m) + 1, "recebidos": rec.get(m["user_id"], 0)} for m in ms]
    nomes = {e["user_id"]: e["nome"] for e in tur.get("escalados") or []}
    modo = "vazia" if not ms else ("direta" if n == 1 else "roleta")
    return {"id": rid, "nome": r["nome"], "status": r["status"], "produto_nome": r.get("produto_nome"), "modo": modo, "turno": {k: tur.get(k) for k in ("data", "inicio", "fim", "iniciado_em")} if tur.get("key") else None,
            "participantes": sorted(parts, key=lambda x: x["posicao"]), "proximo": ordem[0]["nome"] if ordem else None,
            "retirados": [{"user_id": u, "nome": nomes.get(u) or (tur.get("incluidos", {}).get(u) or {}).get("nome") or u, **i} for u, i in (tur.get("retirados") or {}).items()],
            "escalados": tur.get("escalados") or [], "confirmacao": tur.get("confirmacao"), "ajustes": tur.get("ajustes") or [],
            "fila": await db.leads.count_documents({"roleta.id": rid, "roleta_fila": True, "corretor_id": None}), "reenvio_min": int(r.get("confirmacao_reenvio_min") or 30)}


class AjusteIn(BaseModel):
    user_id: str
    acao: str
    motivo: str = ""


async def _corretor(uid):
    u = await db.users.find_one({"id": uid, "active": True, "pending": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1})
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
