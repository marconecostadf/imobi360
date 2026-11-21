"""Regras extras da escala: restrições de dia da semana, prioridade entre escalas (locais), conflitos e regras de "evitar"."""
import asyncio
from datetime import date, datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, notify, require, logger

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}
DIAS = ["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"]


def wd(d):
    return (date.fromisoformat(d).weekday() + 1) % 7


def _br(d):
    return date.fromisoformat(d).strftime("%d/%m/%Y")


async def restricoes_de(uids=None):
    q = {"status": "aprovada", **({"corretor_id": {"$in": list(uids)}} if uids is not None else {})}
    out = {}
    async for r in db.escala_restricoes.find(q, P):
        out.setdefault(r["corretor_id"], []).append(r)
    return out


TIPOS = {"semana": "Dias da semana", "periodo": "Período", "datas": "Datas específicas"}
TURNOS = {"dia": "Dia todo", "manha": "Somente manhã", "tarde": "Somente tarde"}


def bate_data(r, data):
    t = r.get("tipo") or "semana"
    if t == "datas":
        return data in (r.get("datas") or [])
    if (r.get("inicio") and data < r["inicio"]) or (r.get("fim") and data > r["fim"]):
        return False
    return t == "periodo" or wd(data) in (r.get("dias") or [])


def restrito(rs, data, local_id, turno=None):
    """Indisponibilidade (regra obrigatória, não preferência): dias da semana / período / datas, turno e escalas escolhidas.
    turno desconhecido (None) conta como indisponível (lado seguro)."""
    for r in rs or []:
        if bate_data(r, data) and (not r.get("locais") or local_id in r["locais"]) \
                and ((r.get("turno") or "dia") == "dia" or not turno or r["turno"] == turno):
            return r
    return None


def desc(r):
    t = r.get("tipo") or "semana"
    if t == "datas":
        quando = ", ".join(_br(d)[:5] for d in sorted(r.get("datas") or []))
    elif t == "periodo":
        quando = f"de {_br(r['inicio'])} a {_br(r['fim'])}"
    else:
        quando = ", ".join(DIAS[d] for d in r.get("dias") or []) + (f" ({'de ' + _br(r['inicio']) if r.get('inicio') else ''}{' até ' + _br(r['fim']) if r.get('fim') else ''})" if r.get("inicio") or r.get("fim") else "")
    return quando + ("" if (r.get("turno") or "dia") == "dia" else f" · {TURNOS[r['turno']].lower()}")


def msg_indisp(nome, r, data, turno=None):
    return f"{nome} está indisponível em {_br(data)}{(' (' + TURNOS[r['turno']].lower() + ')') if (r.get('turno') or 'dia') != 'dia' else ''}{' – motivo: ' + r['motivo'] if r.get('motivo') else ''}"


async def prioridades():
    from escala_gen import prio_de
    return {x["id"]: prio_de(x) async for x in db.plantao_locais.find({}, {"_id": 0, "id": 1, "prioridade": 1})}


async def dois_plantoes(uid, p, ign, nome):
    """Local com "um plantão por dia" ligado: mensagem se o corretor já está no outro plantão do mesmo dia neste local."""
    lc = await db.plantao_locais.find_one({"id": p["local_id"]}, {"_id": 0, "um_plantao_por_dia": 1, "periodos": 1}) or {}
    if not lc.get("um_plantao_por_dia") or len(lc.get("periodos") or []) < 2:
        return None
    o = await db.plantoes.find_one({"escala_id": p.get("escala_id"), "corretor_id": uid, "data": p["data"], "local_id": p["local_id"], "periodo_id": {"$ne": p.get("periodo_id")}, "id": {"$nin": [x for x in ign if x]}}, P)
    if not o:
        return None
    import escala_gen
    per = next((x for x in lc["periodos"] if x["id"] == o["periodo_id"]), None)
    t = escala_gen.turno_de(per) if per else None
    return f"{nome} já está no plantão da {'manhã' if t == 'manha' else 'tarde' if t == 'tarde' else (o.get('periodo_nome') or '').lower()} deste dia neste local"


async def avaliar(uid, p, ignorar=None):
    """Para alteração manual: bloqueios (restrição, escala de maior prioridade) e avisos (menor/mesma prioridade, dupla repetida, dias consecutivos)."""
    from routes_escala import cfg
    c = await cfg()
    ign = ignorar if isinstance(ignorar, list) else [ignorar]
    pr = await prioridades()
    bloq, avisos, remover = [], [], []
    rs = (await restricoes_de([uid])).get(uid)
    import escala_gen
    turno = p.get("turno")
    if not turno:
        lc = await db.plantao_locais.find_one({"id": p["local_id"]}, P) or {}
        per = next((x for x in lc.get("periodos") or [] if x["id"] == p.get("periodo_id")), None)
        turno = escala_gen.turno_de(per) if per else None
    r = restrito(rs, p["data"], p["local_id"], turno)
    u = await db.users.find_one({"id": uid}, {"_id": 0, "name": 1}) or {"name": "Corretor"}
    if r:
        bloq.append(("restricao", msg_indisp(u["name"], r, p["data"])))
    d2 = await dois_plantoes(uid, p, ign, u["name"])
    if d2:
        bloq.append(("dois_plantoes", d2))
    async for o in db.plantoes.find({"corretor_id": uid, "data": p["data"], "local_id": {"$ne": p["local_id"]}, "id": {"$nin": ign}}, P):
        po, pa = pr.get(o["local_id"], 99), pr.get(p["local_id"], 99)
        if po < pa:
            bloq.append(("prioridade", f"{u['name']} já está escalado em {o['local_nome']} (prioridade {po}) neste dia"))
        elif po > pa:
            avisos.append(f"Ao confirmar, {u['name']} será retirado da escala {o['local_nome']} (prioridade {po}) neste dia")
            remover.append(o)
        else:
            avisos.append(f"{u['name']} também está em {o['local_nome']} (mesma prioridade {po}) neste dia — ao confirmar, ele sai de {o['local_nome']}")
            remover.append(o)
    from escala_turnos import prefs_map, aviso_pref
    pf = escala_gen.pref_de(await prefs_map([uid], p["data"]), uid, p["local_id"])
    b_, a_ = aviso_pref(pf, turno)
    if b_:
        bloq.append(("preferencia", b_))
    if a_:
        avisos.append(a_)
    if c.get("regra_consecutivo", True):
        d = date.fromisoformat(p["data"])
        viz = [(d - timedelta(days=1)).isoformat(), (d + timedelta(days=1)).isoformat()]
        if await db.plantoes.find_one({"corretor_id": uid, "data": {"$in": viz}, "id": {"$nin": ign}}):
            avisos.append("Esta alteração gera dias consecutivos")
    if c.get("regra_dupla", True):
        parc = {x["corretor_id"] async for x in db.plantoes.find({"local_id": p["local_id"], "data": p["data"], "periodo_id": p["periodo_id"], "corretor_id": {"$nin": [None, uid]}, "id": {"$nin": ign}}, {"_id": 0, "corretor_id": 1})}
        ant = await db.plantoes.find_one({"local_id": p["local_id"], "data": {"$lt": p["data"]}, "corretor_id": uid}, {"_id": 0, "data": 1}, sort=[("data", -1)])
        if parc and ant:
            ult = await db.plantoes.find_one({"local_id": p["local_id"], "data": {"$lt": p["data"]}, "corretor_id": {"$ne": None}}, {"_id": 0, "data": 1}, sort=[("data", -1)])
            if ult and ult["data"] == ant["data"] and await db.plantoes.find_one({"local_id": p["local_id"], "data": ult["data"], "corretor_id": {"$in": list(parc)}}):
                avisos.append("Esta alteração gera dupla repetida")
    return bloq, avisos, remover


# ---------- indisponibilidades (antes "restrições": mesma coleção, migradas como tipo "semana") ----------
class RestricaoIn(BaseModel):
    corretor_id: Optional[str] = None
    tipo: str = "semana"
    dias: list[int] = []
    datas: list[str] = []
    turno: str = "dia"
    locais: list[str] = []
    inicio: Optional[str] = None
    fim: Optional[str] = None
    obs: str = ""
    motivo: str = ""
    escala_id: Optional[str] = None  # cadastrada pela tela da escala (Restrições individuais do corretor)


def _gest_base(user):
    return user["role"] in ("GERENTE", "ADMIN") or bool({"escala.gerenciar", "escala.indisponibilidades"} & set(user["permissions"]))


async def _gest(user, escala_id=None, corretor_id=None):
    """Gestor da indisponibilidade; pela tela da escala (escala.indisp_escala) só com escala existente em montagem e corretor ativo."""
    if _gest_base(user):
        return True
    if not escala_id or "escala.indisp_escala" not in user["permissions"]:
        return False
    if not await db.escalas.find_one({"id": escala_id, "status": {"$in": ["rascunho", "alteracao"]}}, {"_id": 0, "id": 1}):
        raise HTTPException(400, "Escala não encontrada ou não está em montagem")
    if corretor_id and not await db.users.find_one({"id": corretor_id, "role": "CORRETOR", "active": True}, {"_id": 0, "id": 1}):
        raise HTTPException(400, "Corretor inválido")
    return True


async def _hist_txt(txt, escala_id):
    e = await db.escalas.find_one({"id": escala_id}, {"_id": 0, "nome": 1}) if escala_id else None
    return f"{txt} pela escala {e['nome']}" if e else txt


async def impacto_escala(r, escala_id):
    """Plantões desta escala (rascunho/cópia em montagem) em que o corretor já está escalado nos dias/turnos da indisponibilidade."""
    if not escala_id or r.get("status") != "aprovada":
        return []
    return [{"plantao_id": p["id"], "data": p["data"], "local_nome": p.get("local_nome"), "periodo_nome": p.get("periodo_nome")}
            async for p in db.plantoes.find({"escala_id": escala_id, "corretor_id": r["corretor_id"]}, P).sort("data", 1)
            if restrito([r], p["data"], p["local_id"], p.get("turno"))]


def _validar(body):
    if body.tipo not in TIPOS or body.turno not in TURNOS:
        raise HTTPException(400, "Tipo ou turno inválido")
    try:
        datas = sorted({date.fromisoformat(d).isoformat() for d in body.datas})
        ini = date.fromisoformat(body.inicio).isoformat() if body.inicio else None
        fim = date.fromisoformat(body.fim).isoformat() if body.fim else None
    except ValueError:
        raise HTTPException(400, "Data inválida")
    if ini and fim and fim < ini:
        raise HTTPException(400, "A data final deve ser depois da inicial")
    if body.tipo == "semana" and (not body.dias or any(d < 0 or d > 6 for d in body.dias)):
        raise HTTPException(400, "Selecione os dias da semana em que não pode ser escalado")
    if body.tipo == "periodo" and not (ini and fim):
        raise HTTPException(400, "Informe a data inicial e a final do período")
    if body.tipo == "datas" and not datas:
        raise HTTPException(400, "Escolha ao menos uma data")
    return {"tipo": body.tipo, "dias": sorted(set(body.dias)) if body.tipo == "semana" else [], "datas": datas if body.tipo == "datas" else [],
            "inicio": ini if body.tipo != "datas" else None, "fim": fim if body.tipo != "datas" else None, "turno": body.turno, "locais": body.locais,
            "obs": body.obs.strip(), "motivo": body.motivo.strip()}


def _hist(user, txt):
    return {"em": iso(), "por": user["name"], "evento": txt}


async def impacto(r, user):
    """Indisponibilidade nova/aprovada em datas já publicadas com o corretor escalado: avisa o gerente (com substituto sugerido); não retira sozinho."""
    if r.get("status") != "aprovada":
        return []
    from escala_ciclo import hoje
    pub = [e["id"] async for e in db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1})]
    afet = [p async for p in db.plantoes.find({"escala_id": {"$in": pub}, "corretor_id": r["corretor_id"], "data": {"$gte": hoje()}}, P)
            if restrito([r], p["data"], p["local_id"], p.get("turno"))]
    if not afet:
        return []
    from core import manager_of
    sug = []
    for p in afet[:10]:
        s = await substituto(p)
        sug.append(f"{_br(p['data'])[:5]} {p.get('local_nome') or ''} {p.get('periodo_nome') or ''}{' → sugestão: ' + s['name'] if s else ''}")
    ger = await manager_of(r["corretor_id"])
    await notify("escala.indisponivel_escalado", f"{r['corretor_nome']} ficou indisponível e está escalado",
                 f"{r['corretor_nome']} ficou indisponível em {', '.join(sorted({_br(p['data'])[:5] for p in afet}))} e está escalado – substituir? " + "; ".join(sug),
                 user["id"], extra_users=[ger["id"]] if ger else [], link="/escala?aba=montar", chave=f"indisp|{r['id']}|{r.get('versao', 0)}", admins=False)
    return [{"plantao_id": p["id"], "data": p["data"], "local_nome": p.get("local_nome")} for p in afet]


@router.get("/escala/restricoes")
async def listar(corretor_id: Optional[str] = None, user=Depends(require("escala.ver"))):
    q = ({"corretor_id": corretor_id} if corretor_id else {}) if _gest_base(user) or "escala.indisp_escala" in user["permissions"] else {"corretor_id": user["id"]}
    return await db.escala_restricoes.find(q, P).sort("created_at", -1).to_list(1000)


@router.post("/escala/restricoes")
async def criar(body: RestricaoIn, user=Depends(require("escala.ver"))):
    g = await _gest(user, body.escala_id, body.corretor_id)
    uid = body.corretor_id if g and body.corretor_id else user["id"]
    d = _validar(body)
    if not g and not d["motivo"]:
        raise HTTPException(400, "Informe o motivo da solicitação")
    u = await db.users.find_one({"id": uid}, {"_id": 0, "name": 1})
    if not u:
        raise HTTPException(404, "Corretor não encontrado")
    r = {"id": new_id(), "corretor_id": uid, "corretor_nome": u["name"], **d, "status": "aprovada" if g else "pendente", "criado_por": user["name"], "created_at": iso(),
         "historico": [_hist(user, await _hist_txt("Cadastrada", body.escala_id) if g else "Solicitada pelo corretor")], **({"escala_id": body.escala_id} if body.escala_id else {})}
    await db.escala_restricoes.insert_one(dict(r))
    if not g:
        from core import manager_of
        ger = await manager_of(uid)
        await notify("escala.restricao", "Solicitação de indisponibilidade", f"{u['name']} pediu indisponibilidade: {desc(r)}. Motivo: {r['motivo']}",
                     user["id"], extra_users=[ger["id"]] if ger else [], link="/escala?aba=restricoes")
    r["impacto"] = await impacto(r, user)
    r["impacto_escala"] = await impacto_escala(r, body.escala_id)
    return r


@router.put("/escala/restricoes/{rid}")
async def editar(rid: str, body: RestricaoIn, user=Depends(require("escala.ver"))):
    r = await db.escala_restricoes.find_one({"id": rid}, P)
    g = await _gest(user, body.escala_id, r["corretor_id"] if r else None)
    if not r or not (g or (r["corretor_id"] == user["id"] and r["status"] == "pendente")):
        raise HTTPException(403, "Sem permissão")
    d = _validar(body)
    v = int(r.get("versao") or 0) + 1
    await db.escala_restricoes.update_one({"id": rid}, {"$set": {**d, "versao": v, "updated_at": iso()}, "$push": {"historico": _hist(user, await _hist_txt("Alterada", body.escala_id))}})
    r = await db.escala_restricoes.find_one({"id": rid}, P)
    r["impacto"] = await impacto(r, user)
    r["impacto_escala"] = await impacto_escala(r, body.escala_id)
    return r


class DecidirIn(BaseModel):
    aprovar: bool


@router.post("/escala/restricoes/{rid}/decidir")
async def decidir(rid: str, body: DecidirIn, user=Depends(require("escala.ver"))):
    if not _gest_base(user):
        raise HTTPException(403, "Somente o gerente ou administrador aprova")
    r = await db.escala_restricoes.find_one({"id": rid}, P)
    if not r or r["status"] != "pendente":
        raise HTTPException(400, "Solicitação não está pendente")
    st = "aprovada" if body.aprovar else "recusada"
    await db.escala_restricoes.update_one({"id": rid}, {"$set": {"status": st, "decidido_por": user["name"], "decidido_em": iso()}, "$push": {"historico": _hist(user, st.capitalize())}})
    await notify("escala.restricao_decidida", f"Indisponibilidade {st}", f"{desc(r)}{' · motivo: ' + r['motivo'] if r.get('motivo') else ''} · decidido por {user['name']}", user["id"], extra_users=[r["corretor_id"]], admins=False, chave=f"indisp_dec|{rid}")
    r["status"] = st
    return {"ok": True, "impacto": await impacto(r, user)}


@router.delete("/escala/restricoes/{rid}")
async def remover(rid: str, escala_id: Optional[str] = None, user=Depends(require("escala.ver"))):
    r = await db.escala_restricoes.find_one({"id": rid}, P)
    if not r or not (await _gest(user, escala_id, r["corretor_id"]) or (r["corretor_id"] == user["id"] and r["status"] == "pendente")):
        raise HTTPException(403, "Sem permissão")
    await db.escala_restricoes.delete_one({"id": rid})
    from core import audit
    await audit(user, "escala.indisponibilidade_excluida", "escala_restricao", rid, {"corretor": r["corretor_nome"], "quando": desc(r), **({"escala_id": escala_id} if escala_id else {})})
    return {"ok": True}


class RetirarIndispIn(BaseModel):
    restricao_id: str


@router.post("/escalas/{eid}/retirar-indisponivel")
async def retirar_indisponivel(eid: str, body: RetirarIndispIn, user=Depends(require("escala.ver"))):
    """Após o Gerente confirmar: retira o corretor dos plantões desta escala que caem na indisponibilidade e sugere substitutos (não coloca sozinho)."""
    r = await db.escala_restricoes.find_one({"id": body.restricao_id}, P)
    if not r:
        raise HTTPException(404, "Indisponibilidade não encontrada")
    if not await _gest(user, eid, r["corretor_id"]):
        raise HTTPException(403, "Sem permissão")
    from escala_manual import retirar
    sug = []
    for x in await impacto_escala(r, eid):
        p = await db.plantoes.find_one({"id": x["plantao_id"]}, P)
        await retirar(x["plantao_id"], user, f"Retirado por indisponibilidade ({desc(r)}{' – ' + r['motivo'] if r.get('motivo') else ''})")
        s = await substituto({**p, "corretor_id": r["corretor_id"]})
        sug.append({**x, "sugestao": s["name"] if s else None})
    return {"retirados": len(sug), "sugestoes": sug}


# ---------- conflitos ----------
async def substituto(p):
    from routes_escala import corretores_ativos, elegivel
    e = await db.escalas.find_one({"id": p.get("escala_id")}, {"_id": 0, "participantes": 1}) or {}
    part = set(e.get("participantes") or [])
    for c in await corretores_ativos():
        if part and c["id"] not in part:
            continue
        if c["id"] == p.get("corretor_id"):
            continue
        ok, _ = await elegivel(c["id"], p, ignorar=p["id"])
        if ok and not (await avaliar(c["id"], p, ignorar=p["id"]))[1]:
            return c
    return None


async def verificar(user=None, dias=60, confirmar=False):
    """Mesmo corretor em duas escalas no mesmo dia (resolve pela prioridade) e violações de restrição. Publicadas e rascunho."""
    from routes_escala import desc_pl, log
    hoje = datetime.now(TZ).date()
    ini, fim = hoje.isoformat(), (hoje + timedelta(days=dias)).isoformat()
    pr = await prioridades()
    pls = await db.plantoes.find({"data": {"$gte": ini, "$lte": fim}, "corretor_id": {"$ne": None}}, P).to_list(20000)
    grupos = {}
    for p in pls:
        grupos.setdefault((p["corretor_id"], p["data"]), []).append(p)
    rs = await restricoes_de()
    pub = {e["id"] async for e in db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1})}
    vistos, previa = [], []
    for (uid, data), lst in grupos.items():
        locs = {p["local_id"] for p in lst}
        if len(locs) > 1:
            lst.sort(key=lambda p: pr.get(p["local_id"], 99))
            top = pr.get(lst[0]["local_id"], 99)
            mesmos = [p for p in lst if pr.get(p["local_id"], 99) == top and p["local_id"] != lst[0]["local_id"]]
            chave = f"dup|{uid}|{data}"
            base = {"chave": chave, "data": data, "corretor_id": uid, "corretor_nome": lst[0].get("corretor_nome"), "tipo": "duas_escalas",
                    "escalas": [{"local_id": p["local_id"], "local_nome": p["local_nome"], "prioridade": pr.get(p["local_id"], 99), "plantao_id": p["id"], "escala_id": p["escala_id"]} for p in lst]}
            if mesmos:
                base["situacao"] = "Pendente – mesma prioridade"
            else:
                for p in [x for x in lst if pr.get(x["local_id"], 99) > top]:
                    if p["escala_id"] in pub and not confirmar:  # publicada: só com confirmação do gerente
                        previa.append({"plantao_id": p["id"], "corretor_nome": p.get("corretor_nome"), "data": data, "sai_de": p["local_nome"], "fica_em": lst[0]["local_nome"]})
                        base["situacao"] = "Aguardando confirmação do gerente (escala publicada)"
                        continue
                    sub = await substituto(p)
                    await db.plantoes.update_one({"id": p["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago", "sugestao": ({"id": sub["id"], "nome": sub["name"]} if sub else None)},
                                                                   "$push": {"historico": {"data": iso(), "usuario": "Sistema", "descricao": f"Retirado: escalado em {lst[0]['local_nome']} (prioridade {top})"}}})
                    await log(p["escala_id"], p["id"], user, f"Conflito resolvido pela prioridade — {desc_pl(p)}")
                    await notify("escala.conflito", "Alteração na sua escala", f"Você foi retirado do plantão {p['local_nome']} em {_br(data)} porque está escalado em {lst[0]['local_nome']}",
                                 None, extra_users=[uid], link="/escala", admins=False)
                    await _avisar_gerentes(f"Conflito de escala: {lst[0].get('corretor_nome')} saiu de {p['local_nome']} em {_br(data)} (está em {lst[0]['local_nome']}). "
                                           + (f"Substituto sugerido: {sub['name']} — confirme." if sub else "Sem substituto disponível."))
                    base["situacao"] = "Resolvido automaticamente pela prioridade" if sub else "Pendente – aguardando substituto"
                    base["sugestao"] = {"id": sub["id"], "nome": sub["name"]} if sub else None
            vistos.append(base)
        for p in lst:
            r = None if p.get("excecao_confirmada") else restrito(rs.get(uid), data, p["local_id"], p.get("turno"))
            if r:
                vistos.append({"chave": f"res|{p['id']}", "data": data, "corretor_id": uid, "corretor_nome": p.get("corretor_nome"), "tipo": "restricao",
                               "escalas": [{"local_id": p["local_id"], "local_nome": p["local_nome"], "prioridade": pr.get(p["local_id"], 99), "plantao_id": p["id"], "escala_id": p["escala_id"]}],
                               "situacao": f"Corretor indisponível{' – motivo: ' + r['motivo'] if r.get('motivo') else ''}"})
    for v in vistos:
        await db.escala_conflitos.update_one({"chave": v["chave"]}, {"$set": {**v, "verificado_em": iso()}, "$setOnInsert": {"id": new_id(), "created_at": iso()}}, upsert=True)
    return vistos, previa


async def _avisar_gerentes(msg):
    ids = [u["id"] async for u in db.users.find({"role": {"$in": ["GERENTE", "ADMIN"]}, "active": {"$ne": False}}, {"_id": 0, "id": 1})]
    await notify("escala.conflito_gerente", "Conflito de escala", msg, None, extra_users=ids, link="/escala?aba=conflitos", admins=False)


@router.get("/escala/conflitos")
async def conflitos(user=Depends(require("escala.gerenciar"))):
    return await db.escala_conflitos.find({"data": {"$gte": datetime.now(TZ).date().isoformat()}}, P).sort("data", 1).to_list(1000)


class VerificarIn(BaseModel):
    confirmar: bool = False


@router.post("/escala/conflitos/verificar")
async def verificar_btn(body: Optional[VerificarIn] = None, user=Depends(require("escala.gerenciar"))):
    conf = bool(body and body.confirmar)
    v, previa = await verificar(user, confirmar=conf)
    return {"encontrados": len(v), "previa": previa, "precisa_confirmar": bool(previa)}


async def verificar_e_avisar(user=None):
    _, previa = await verificar(user)
    if previa:
        await _avisar_gerentes(f"{len(previa)} alteração(ões) em escala publicada aguardando sua confirmação (Escala › Conflitos › Verificar conflitos).")


class ResolverIn(BaseModel):
    manter_plantao_id: str


@router.post("/escala/conflitos/{cid}/resolver")
async def resolver(cid: str, body: ResolverIn, user=Depends(require("escala.gerenciar"))):
    c = await db.escala_conflitos.find_one({"id": cid}, P)
    if not c:
        raise HTTPException(404, "Conflito não encontrado")
    for e in c["escalas"]:
        if e["plantao_id"] != body.manter_plantao_id:
            await db.plantoes.update_one({"id": e["plantao_id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago"},
                                                                   "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Conflito resolvido pelo gerente"}}})
            await notify("escala.conflito", "Alteração na sua escala", f"Você foi retirado do plantão {e['local_nome']} em {_br(c['data'])} (conflito de escalas resolvido pelo gerente)",
                         None, extra_users=[c["corretor_id"]], link="/escala", admins=False)
    await db.escala_conflitos.update_one({"id": cid}, {"$set": {"situacao": "Resolvido pelo gerente", "resolvido_por": user["name"]}})
    return {"ok": True}


async def conflitos_job():
    while True:
        try:
            agora = datetime.now(TZ)
            ds = agora.date().isoformat()
            if agora.hour >= 3 and not await db.settings.find_one({"id": "escala_conflitos_dia", "data": ds}):
                await db.settings.update_one({"id": "escala_conflitos_dia"}, {"$set": {"data": ds}}, upsert=True)
                await verificar_e_avisar()
        except Exception as e:
            logger.exception(f"conflitos_job: {e}")
        await asyncio.sleep(300)
