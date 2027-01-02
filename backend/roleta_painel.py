"""Painel da roleta em FILA ou CAIXINHAS (Kanban): ordem arrastável, incluir/retirar do turno, devolver a vez — todas as roletas."""
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, require

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}


async def _carregar(rid):
    from roleta_plantao import sync, eh_plantao
    from routes_sdr import marcar_notif
    r = await db.roletas.find_one({"id": rid}, P)
    if not r:
        raise HTTPException(404, "Roleta não encontrada")
    if eh_plantao(r):
        await sync(r)
    from roleta_escala import ligada, sync_escala
    if ligada(r):
        await sync_escala(r)
    if not eh_plantao(r):
        from roleta_pedidos import garantir
        await garantir(r)
    await marcar_notif(r)
    return r


def _fila(r):
    """Participantes que ainda não receberam na rodada, na ordem de atendimento (o 'atual' em vez múltipla vem primeiro)."""
    from routes_sdr import _participantes, _qtd
    v = r.get("volta") or {}
    falta = [m for m in _participantes(r) if v.get(m["user_id"], 0) < _qtd(r, m)]
    at = (r.get("atual") or {}).get("user_id")
    return sorted(falta, key=lambda m: (m["user_id"] != at, falta.index(m)))


def _turno_nome(ini):
    return "Manhã" if ini and ini < "12:00" else "Tarde" if ini and ini < "18:00" else "Noite" if ini else None


@router.get("/roletas/{rid}/kanban")
async def kanban(rid: str, user=Depends(require("roleta.ordem"))):
    from routes_sdr import _qtd
    r = await _carregar(rid)
    plantao = r.get("tipo") == "plantao"
    tur = r.get("turno") or {}
    aleat = (r.get("forma") or "sequencial") == "aleatoria"
    hoje = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(ZoneInfo("UTC")).isoformat()
    ini_turno = tur.get("iniciado_em") if plantao and tur.get("key") else hoje
    uids = {m["user_id"] for m in r["membros"]} | {e["user_id"] for e in tur.get("escalados") or []} | set((tur.get("retirados") or {}).keys())
    rec = {u: {"turno": 0, "dia": 0, "ultimo": None} for u in uids}
    async for ld in db.leads.find({"passagens.roleta_id": rid, "passagens.ofertado_em": {"$gte": hoje}}, {"_id": 0, "passagens": 1}):
        for p in ld.get("passagens", []):
            x = rec.get(p["corretor_id"])
            if p.get("roleta_id") != rid or not x or p["ofertado_em"] < hoje or p["resultado"] not in ("aceito", "pendente"):
                continue
            x["dia"] += 1
            x["turno"] += p["ofertado_em"] >= ini_turno
            x["ultimo"] = max(x["ultimo"] or "", p["ofertado_em"])
    us = {u["id"]: u async for u in db.users.find({"id": {"$in": list(uids)}}, {"_id": 0, "id": 1, "name": 1, "photo_id": 1, "produto": 1})}
    prods = {x["id"]: x["nome"] async for x in db.loteamentos.find({}, {"_id": 0, "id": 1, "nome": 1})}
    abertos = {}
    async for ld in db.leads.find({"corretor_id": {"$in": list(uids)}, "status": "atribuido"}, {"_id": 0, "corretor_id": 1}):
        abertos[ld["corretor_id"]] = abertos.get(ld["corretor_id"], 0) + 1
    esc = {e["user_id"]: e for e in tur.get("escalados") or []}
    from roleta_plantao import estado_plantao  # botão "Sair do plantão" / "Voltar ao plantão" para o SDR
    pl_est = await estado_plantao(uids)
    from roleta_pedidos import origem_pedido
    fila = _fila(r)
    pos = {m["user_id"]: i + 1 for i, m in enumerate(fila)}
    v = r.get("volta") or {}

    def card(uid, nome, m=None, motivo=None):
        u = us.get(uid) or {}
        pr = u.get("produto") or {"modo": "todos"}
        e = esc.get(uid) or {}
        origem = ("Escala" if (m or {}).get("origem") == "escala" or (not m and e) else "Incluído manualmente") if plantao else "Membro da roleta"
        origem = origem_pedido(m or {}) or origem
        return {"user_id": uid, "nome": nome or u.get("name") or uid, "photo_id": u.get("photo_id"), "posicao": None if aleat else pos.get(uid), "rodada": int(r.get("rodada") or 1),
                "recebeu_rodada": bool(m) and v.get(uid, 0) >= _qtd(r, m), "ultimo_lead_em": rec.get(uid, {}).get("ultimo"),
                "recebidos_turno": rec.get(uid, {}).get("turno", 0), "recebidos_dia": rec.get(uid, {}).get("dia", 0), "origem": origem,
                "turno": _turno_nome(tur.get("inicio")) if plantao and tur.get("key") else None, "escala": e.get("local") or (m or {}).get("local"),
                "produtos": "Todos os produtos" if pr.get("modo") != "focado" else ", ".join(prods.get(i, "?") for i in pr.get("itens", [])),
                "notificacoes": not (m or {}).get("sem_notificacao"), "participando": bool(m) and (not plantao or bool(tur.get("confirmacao"))),
                "leads_abertos": abertos.get(uid, 0), "motivo": motivo, "plantao": pl_est.get(uid)}
    col = {"proximo": [], "fila": [], "recebeu": [], "fora": []}
    for m in fila:
        col["fila"].append(card(m["user_id"], m["nome"], m))
    if col["fila"] and not aleat:
        col["proximo"].append(col["fila"].pop(0))
    for m in r["membros"]:
        if m["user_id"] in pos:
            continue
        if m.get("fora_plantao"):
            col["fora"].append(card(m["user_id"], m["nome"], m, "Fora – " + (m.get("motivo_fora") or "não está de plantão")))
        elif m.get("ausente"):
            col["fora"].append(card(m["user_id"], m["nome"], m, "Retirado do turno" + (f" — {m.get('ausente_motivo')}" if m.get("ausente_motivo") else "")))
        elif m.get("sem_notificacao"):
            col["fora"].append(card(m["user_id"], m["nome"], m, "Notificações desligadas"))
        else:
            col["recebeu"].append(card(m["user_id"], m["nome"], m))
    na = {m["user_id"] for m in r["membros"]}
    for uid, i in (tur.get("retirados") or {}).items():
        if uid not in na:
            col["fora"].append(card(uid, (esc.get(uid) or {}).get("nome"), None, "Retirado do turno" + (f" — {i.get('motivo')}" if i.get("motivo") else "")))
    for uid, e in esc.items():
        if uid not in na and uid not in (tur.get("retirados") or {}):
            sa = (pl_est.get(uid) or {}) if (pl_est.get(uid) or {}).get("estado") == "saiu" else None
            col["fora"].append(card(uid, e["nome"], None, f"Saiu do plantão às {sa['hora']}" + (f" (marcado por {sa['por']})" if sa.get("por") else "") if sa else "Fora do plantão — não confirmou \"Estou no plantão\""))
    return {"id": rid, "nome": r["nome"], "tipo": r.get("tipo") or "normal", "forma": r.get("forma") or "sequencial", "rodada": int(r.get("rodada") or 1),
            "manter_ordem": bool(r.get("manter_ordem")), "turno": {k: tur.get(k) for k in ("inicio", "fim")} if plantao and tur.get("key") else None,
            "em_turno": (not plantao) or bool(tur.get("key")), "colunas": col, "versao": r.get("ordem_ver") or {"n": 0}}


class OrdemIn(BaseModel):
    ordem: list[str]
    versao: int = 0


def _nomes(r, ids):
    nm = {m["user_id"]: m["nome"] for m in r["membros"]}
    return ", ".join(f"{i + 1}º {nm.get(u, u)}" for i, u in enumerate(ids))


async def _marca(rid, r, user, desc, extra=None):
    ver = {"n": int((r.get("ordem_ver") or {}).get("n", 0)) + 1, "por": user["name"], "por_id": user["id"], "em": iso(), "descricao": desc}
    await db.roletas.update_one({"id": rid}, {"$set": {"ordem_ver": ver, **(extra or {})}, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    return ver


@router.post("/roletas/{rid}/ordem")
async def mudar_ordem(rid: str, body: OrdemIn, user=Depends(require("roleta.ordem"))):
    from routes_sdr import trava
    async with trava(rid):  # aguarda uma distribuição em andamento
        r = await _carregar(rid)
        if (r.get("forma") or "sequencial") == "aleatoria":
            raise HTTPException(400, "Roleta aleatória – sorteio entre os que ainda não receberam: a ordem não se aplica")
        antes = [m["user_id"] for m in _fila(r)]
        nova = [u for u in body.ordem if u in antes] + [u for u in antes if u not in body.ordem]
        if nova == antes:
            return {"ok": True, "versao": r.get("ordem_ver") or {"n": 0}}
        base = r.get("ordem_base") or [m["user_id"] for m in r["membros"]]
        idx = {u: i for i, u in enumerate(nova)}
        fila_ms = sorted([m for m in r["membros"] if m["user_id"] in idx], key=lambda m: idx[m["user_id"]])
        it = iter(fila_ms)
        membros = [next(it) if m["user_id"] in idx else m for m in r["membros"]]  # os da fila trocam de lugar entre si
        desc = f"Ordem de atendimento alterada. Antes: {_nomes(r, antes)} → Nova: {_nomes(r, nova)}"
        ver = await _marca(rid, r, user, desc, {"membros": membros, "ordem_base": base, "atual": None})
    return {"ok": True, "versao": ver}


class AcaoIn(BaseModel):
    user_id: str
    acao: str
    motivo: str = ""


@router.post("/roletas/{rid}/fila/acao")
async def acao(rid: str, body: AcaoIn, user=Depends(require("roleta.ordem"))):
    from routes_sdr import trava, _qtd
    from roleta_plantao import ajuste, AjusteIn
    async with trava(rid):
        r = await _carregar(rid)
        m = next((x for x in r["membros"] if x["user_id"] == body.user_id), None)
        nome = (m or {}).get("nome") or next((e["nome"] for e in (r.get("turno") or {}).get("escalados") or [] if e["user_id"] == body.user_id), body.user_id)
        mot = f" — motivo: {body.motivo.strip()}" if body.motivo.strip() else ""
        if body.acao == "devolver":
            v = r.get("volta") or {}
            if not m or m.get("ausente") or v.get(body.user_id, 0) < _qtd(r, m):
                raise HTTPException(400, "Este corretor ainda não recebeu nesta rodada")
            v[body.user_id] = max(0, v[body.user_id] - 1)
            ver = await _marca(rid, r, user, f"Vez devolvida a {nome} nesta rodada{mot}", {"volta": v})
        elif body.acao in ("incluir", "retirar"):
            if r.get("tipo") == "plantao":
                ver = None
                acao_p = "retirar" if body.acao == "retirar" else ("restaurar" if body.user_id in ((r.get("turno") or {}).get("retirados") or {}) and any(e["user_id"] == body.user_id and e.get("presenca") for e in (r["turno"].get("escalados") or [])) else "incluir")
            else:
                if not m:
                    raise HTTPException(400, "Corretor não faz parte desta roleta")
                if body.acao == "incluir" and m.get("sem_notificacao"):
                    raise HTTPException(400, f"{nome} está com as notificações desligadas: não pode receber leads agora")
                if body.acao == "incluir":
                    from routes_sdr import checar_reinclusao
                    await checar_reinclusao(r, m)
                await db.roletas.update_one({"id": rid, "membros.user_id": body.user_id}, {"$set": {"membros.$.ausente": body.acao == "retirar", "membros.$.ausente_motivo": body.motivo.strip()}})
                ver = await _marca(rid, r, user, f"{nome} {'retirado(a) do turno' if body.acao == 'retirar' else 'incluído(a) no turno'}{mot}")
        else:
            raise HTTPException(400, "Ação inválida")
    if body.acao in ("incluir", "retirar") and r.get("tipo") == "plantao":
        await ajuste(rid, AjusteIn(user_id=body.user_id, acao=acao_p, motivo=body.motivo), user)
        r = await db.roletas.find_one({"id": rid}, P)
        ver = await _marca(rid, r, user, f"{nome} {'retirado(a) do turno' if body.acao == 'retirar' else 'incluído(a) no turno'} pelo painel{mot}")
    if body.acao in ("incluir", "devolver"):
        from routes_sdr import processar_fila
        await processar_fila(rid)
    return {"ok": True, "versao": ver}


@router.get("/roletas/{rid}/kanban/versao")
async def versao(rid: str, user=Depends(require("roleta.ordem"))):
    r = await db.roletas.find_one({"id": rid}, {"_id": 0, "ordem_ver": 1, "volta": 1, "membros.user_id": 1, "membros.ausente": 1, "turno.retirados": 1, "turno.incluidos": 1, "rodada": 1, "atual": 1})
    if not r:
        raise HTTPException(404, "Roleta não encontrada")
    from notif_horario import bloqueados
    r["_bloq"] = sorted(await bloqueados(m["user_id"] for m in r.get("membros") or []))
    import hashlib
    import json
    return {"versao": r.get("ordem_ver") or {"n": 0}, "hash": hashlib.md5(json.dumps(r, sort_keys=True, default=str).encode()).hexdigest()}


@router.get("/roletas-minha-posicao")
async def minha_posicao(user=Depends(require("leads.ver"))):
    """Corretor: em quais roletas está participando agora e a sua posição na fila."""
    from roleta_plantao import sync, eh_plantao
    from routes_sdr import marcar_notif, dentro_horario
    from roleta_pedidos import garantir
    out = []
    async for r in db.roletas.find({"status": "ativa", "membros.user_id": user["id"]}, P):
        if eh_plantao(r):
            await sync(r)
        elif not dentro_horario(r):
            continue
        else:
            await garantir(r)
        if not any(m["user_id"] == user["id"] for m in r["membros"]):
            continue
        await marcar_notif(r)
        fila = _fila(r)
        aleat = (r.get("forma") or "sequencial") == "aleatoria"
        from routes_sdr import _qtd
        eu = next(m for m in r["membros"] if m["user_id"] == user["id"])
        pos = next((i + 1 for i, m in enumerate(fila) if m["user_id"] == user["id"]), None)
        fora = "retirado do turno" if eu.get("ausente") else "notificações desligadas" if eu.get("sem_notificacao") else None
        out.append({"roleta": r["nome"], "posicao": None if aleat or fora else pos, "aleatoria": aleat, "fora": fora,
                    "recebeu_rodada": not fora and (r.get("volta") or {}).get(user["id"], 0) >= _qtd(r, eu), "rodada": int(r.get("rodada") or 1)})
    return out
