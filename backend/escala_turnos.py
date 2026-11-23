"""Escala: preferência de turno (Manhã/Tarde em %) e exceções de quantidade por período ("Todos" ou número)."""
from datetime import date, datetime
from typing import Optional, Union
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import escala_gen
from core import db, iso, new_id, notify, require

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}


def _ger(user):
    return "escala.gerenciar" in user["permissions"]


def _hoje():
    return datetime.now(TZ).date().isoformat()


# ---------- preferência de turno ----------
async def prefs_map(uids=None, data=None):
    """{corretor: {local_id|None: pref}} — só aprovadas e dentro da validade."""
    d = data or _hoje()
    q = {"status": "aprovada", **({"corretor_id": {"$in": list(uids)}} if uids is not None else {})}
    out = {}
    async for x in db.escala_prefs.find(q, P):
        if x.get("validade_ate") and x["validade_ate"] < d:
            continue
        out.setdefault(x["corretor_id"], {})[x.get("local_id")] = x
    return out


class PrefIn(BaseModel):
    corretor_id: Optional[str] = None
    local_id: Optional[str] = None
    manha: int = 50
    obrigatoria: bool = False
    validade_ate: Optional[str] = None
    obs: str = ""
    motivo: str = ""


@router.get("/escala/preferencias")
async def listar_prefs(user=Depends(require("escala.ver"))):
    q = {} if _ger(user) else {"corretor_id": user["id"]}
    return await db.escala_prefs.find(q, P).sort("corretor_nome", 1).to_list(2000)


@router.post("/escala/preferencias")
async def criar_pref(body: PrefIn, user=Depends(require("escala.ver"))):
    ger = _ger(user)
    uid = body.corretor_id if ger else user["id"]
    u = await db.users.find_one({"id": uid, "role": "CORRETOR"}, {"_id": 0, "id": 1, "name": 1})
    if not u:
        raise HTTPException(400, "Selecione o corretor")
    if not 0 <= body.manha <= 100:
        raise HTTPException(400, "Os percentuais devem somar 100%")
    if body.obrigatoria and not ger:
        raise HTTPException(403, "Só o gerente marca a preferência como obrigatória")
    if body.obrigatoria and body.manha not in (0, 100):
        raise HTTPException(400, "Preferência obrigatória vale para \"Só manhã\" ou \"Só tarde\"")
    if not ger and not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da solicitação")
    loc = await db.plantao_locais.find_one({"id": body.local_id}, {"_id": 0, "nome": 1}) if body.local_id else None
    if body.local_id and not loc:
        raise HTTPException(400, "Escala inválida")
    d = {"id": new_id(), "corretor_id": uid, "corretor_nome": u["name"], "local_id": body.local_id or None, "local_nome": (loc or {}).get("nome"),
         "manha": body.manha, "tarde": 100 - body.manha, "obrigatoria": body.obrigatoria, "validade_ate": body.validade_ate or None,
         "obs": body.obs.strip(), "motivo": body.motivo.strip(), "status": "aprovada" if ger else "pendente", "created_by": user["name"], "created_at": iso()}
    if ger:
        await db.escala_prefs.delete_many({"corretor_id": uid, "local_id": d["local_id"], "status": "aprovada"})
    else:
        await db.escala_prefs.delete_many({"corretor_id": uid, "local_id": d["local_id"], "status": "pendente"})
        ids = [x["id"] async for x in db.users.find({"role": {"$in": ["GERENTE", "ADMIN"]}, "active": {"$ne": False}}, {"_id": 0, "id": 1})]
        await notify("escala.preferencia", "Preferência de turno – solicitação", f"{u['name']} pediu {body.manha}% manhã / {100 - body.manha}% tarde. Motivo: {d['motivo']}",
                     None, extra_users=ids, link="/escala?aba=preferencias", admins=False)
    await db.escala_prefs.insert_one(dict(d))
    return d


class DecIn(BaseModel):
    aprovar: bool


@router.post("/escala/preferencias/{pid}/decidir")
async def decidir_pref(pid: str, body: DecIn, user=Depends(require("escala.gerenciar"))):
    x = await db.escala_prefs.find_one({"id": pid, "status": "pendente"}, P)
    if not x:
        raise HTTPException(404, "Solicitação não encontrada")
    if body.aprovar:
        await db.escala_prefs.delete_many({"corretor_id": x["corretor_id"], "local_id": x.get("local_id"), "status": "aprovada"})
    await db.escala_prefs.update_one({"id": pid}, {"$set": {"status": "aprovada" if body.aprovar else "recusada", "decidido_por": user["name"], "decidido_em": iso()}})
    await notify("escala.preferencia", "Preferência de turno", f"Sua solicitação de preferência de turno foi {'aprovada' if body.aprovar else 'recusada'}",
                 None, extra_users=[x["corretor_id"]], link="/escala?aba=preferencias", admins=False)
    return {"ok": True}


@router.delete("/escala/preferencias/{pid}")
async def remover_pref(pid: str, user=Depends(require("escala.ver"))):
    q = {"id": pid} if _ger(user) else {"id": pid, "corretor_id": user["id"], "status": "pendente"}
    if not (await db.escala_prefs.delete_one(q)).deleted_count:
        raise HTTPException(404, "Preferência não encontrada")
    return {"ok": True}


def aviso_pref(pf, turno):
    """Manual/trocas: (bloqueio, aviso)."""
    if not pf or turno not in ("manha", "tarde"):
        return None, None
    m = int(pf.get("manha", 50))
    fora = (turno == "manha" and m < 50) or (turno == "tarde" and m > 50)
    if not fora:
        return None, None
    if pf.get("obrigatoria") and m in (0, 100):
        return f"{pf['corretor_nome']} tem preferência OBRIGATÓRIA de turno ({'só manhã' if m == 100 else 'só tarde'})", None
    return None, "Turno fora da preferência do corretor"


# ---------- exceções de quantidade ----------
async def excecoes_qtd(local_ids=None):
    from local_exclusoes import como_excecoes
    q = {"local_id": {"$in": list(local_ids)}} if local_ids is not None else {}
    return await db.escala_qtd_exc.find(q, P).to_list(2000) + await como_excecoes(local_ids)


async def recalc(local_id, inicio=None, fim=None):
    """Atualiza "necessário"/motivo dos plantões já gerados (grade e exceções mudaram)."""
    lc = await db.plantao_locais.find_one({"id": local_id}, P)
    if not lc:
        return
    exc = await excecoes_qtd([local_id])
    pers = {p["id"]: p for p in lc.get("periodos") or []}
    q = {"local_id": local_id, "data": {"$gte": inicio or _hoje(), **({"$lte": fim} if fim else {})}}
    for data, pid in {(p["data"], p["periodo_id"]) async for p in db.plantoes.find(q, {"_id": 0, "data": 1, "periodo_id": 1})}:
        if pid not in pers:
            continue
        nec, mot = escala_gen.qtd_padrao(lc, data, pers[pid], exc)
        await db.plantoes.update_many({"local_id": local_id, "data": data, "periodo_id": pid},
                                      {"$set": {"necessario": nec, "excecao_motivo": mot}, **({"$unset": {"excecao_motivo": ""}} if not mot else {})} if mot else
                                      {"$set": {"necessario": nec}, "$unset": {"excecao_motivo": ""}})
    await completar_vagas(local_id, q)


async def completar_vagas(local_id, q):
    """Quantidade aumentou depois da geração: cria as vagas que faltam (VAGO) de hoje em diante. Nunca remove corretores.
    Rascunho/alterações pendentes: direto. Publicada: na cópia de alterações pendentes (o Gerente Adm aplica)."""
    from escala_manual import em_sem_plantao
    grupos = {}
    async for p in db.plantoes.find(q, {"_id": 0}):
        grupos.setdefault((p["escala_id"], p["data"], p["periodo_id"]), []).append(p)
    escs = {e["id"]: e for e in await db.escalas.find({"id": {"$in": list({k[0] for k in grupos})}}, {"_id": 0}).to_list(500)}
    faltas = {}
    for (eid, data, pid), ps in grupos.items():
        e = escs.get(eid)
        nec = ps[0].get("necessario")
        if not e or nec in (None, "TODOS") or len(ps) >= int(nec) or em_sem_plantao(e, ps[0]):
            continue
        if e["status"] == "publicada" and await db.escalas.find_one({"status": "alteracao", "origem_id": eid}, {"_id": 1}):
            continue  # a cópia pendente já está no grupo e é completada nela
        faltas.setdefault(eid, []).append((ps, int(nec) - len(ps)))
    for eid, itens in faltas.items():
        e = escs[eid]
        alvo = eid
        if e["status"] == "publicada":
            alvo = new_id()
            await db.escalas.insert_one({**e, "id": alvo, "status": "alteracao", "origem_id": eid, "pendente_desde": iso(), "pendente_por": "Sistema"})
            pls = await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(20000)
            if pls:
                await db.plantoes.insert_many([{**p, "id": new_id(), "orig_id": p["id"], "escala_id": alvo} for p in pls])
        novos = []
        for ps, n in itens:
            base = max(ps, key=lambda x: x.get("vaga") or 0)
            for i in range(n):
                novos.append({k: base.get(k) for k in ("data", "local_id", "local_nome", "periodo_id", "periodo_nome", "inicio", "fim", "turno", "necessario", "excecao_motivo") if k in base}
                             | {"id": new_id(), "escala_id": alvo, "vaga": (base.get("vaga") or 0) + 1 + i, "corretor_id": None, "corretor_nome": None, "status": "vago",
                                "historico": [], "lembrete": False, "vaga_completada": "quantidade mudou depois da geração"})
        await db.plantoes.insert_many(novos)
        from routes_escala import log
        from escala_manual import preencher_vagos
        dias = sorted({x["data"] for x in novos})
        n_ok, _ = await preencher_vagos(alvo, dias[0], dias[-1])
        txt = (f"{len(novos)} vaga(s) criada(s) porque a quantidade do local mudou depois da geração ({', '.join(d[8:] + '/' + d[5:7] for d in dias[:8])}{'…' if len(dias) > 8 else ''})"
               f" – {n_ok} preenchida(s) automaticamente" + (f", {len(novos) - n_ok} sem corretor apto (ver motivo na escala)" if n_ok < len(novos) else ""))
        await log(e.get("origem_id") or eid, None, None, txt + (" – em alterações pendentes, aguardando o Gerente Administrativo aplicar" if alvo != eid else ""))
        gest = [u["id"] async for u in db.users.find({"active": True, "role": {"$in": ["GERENTE_ADM", "GERENTE", "ADMIN"]}}, {"_id": 0, "id": 1})]
        await notify("escala.vagas_pendentes", "Escala: vagas preenchidas aguardando aplicação" if alvo != eid else "Escala: vagas preenchidas", f"{e['nome']}: {txt}." + (" Aplique as alterações pendentes para valerem na escala publicada." if alvo != eid else ""),
                     None, extra_users=gest, link="/escala?aba=montar", admins=False)


async def necessario(lc, data, per):
    return escala_gen.qtd_padrao(lc, data, per, await excecoes_qtd([lc["id"]]))


class ExcIn(BaseModel):
    local_id: str
    inicio: str
    fim: str
    dias: list[int] = []
    turnos: str = "ambos"
    qtd: Union[int, str]
    motivo: str


def _valida(body: ExcIn):
    try:
        if date.fromisoformat(body.fim) < date.fromisoformat(body.inicio):
            raise ValueError
    except ValueError:
        raise HTTPException(400, "Período inválido")
    if body.turnos not in ("manha", "tarde", "ambos") or any(d < 0 or d > 6 for d in body.dias):
        raise HTTPException(400, "Turno ou dias inválidos")
    q = str(body.qtd).strip().upper()
    if q != "TODOS" and not (q.isdigit() and int(q) >= 0):
        raise HTTPException(400, "Quantidade inválida (número ou TODOS)")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo")
    return "TODOS" if q == "TODOS" else int(q)


async def _afetadas(x):
    return await db.plantoes.distinct("escala_id", {"local_id": x["local_id"], "data": {"$gte": x["inicio"], "$lte": x["fim"]}})


@router.get("/escala/qtd-excecoes")
async def listar_exc(user=Depends(require("escala.ver"))):
    return await db.escala_qtd_exc.find({}, P).sort("inicio", 1).to_list(1000)


@router.post("/escala/qtd-excecoes")
async def criar_exc(body: ExcIn, user=Depends(require("escala.gerenciar"))):
    q = _valida(body)
    lc = await db.plantao_locais.find_one({"id": body.local_id}, {"_id": 0, "nome": 1})
    if not lc:
        raise HTTPException(400, "Escala inválida")
    d = {"id": new_id(), **body.model_dump(), "qtd": q, "motivo": body.motivo.strip(), "local_nome": lc["nome"], "dias": sorted(set(body.dias)),
         "created_by": user["name"], "created_at": iso()}
    await db.escala_qtd_exc.insert_one(dict(d))
    await recalc(d["local_id"], d["inicio"], d["fim"])
    return {**d, "escalas_afetadas": len(await _afetadas(d))}


@router.put("/escala/qtd-excecoes/{xid}")
async def editar_exc(xid: str, body: ExcIn, user=Depends(require("escala.gerenciar"))):
    q = _valida(body)
    old = await db.escala_qtd_exc.find_one({"id": xid}, P)
    lc = await db.plantao_locais.find_one({"id": body.local_id}, {"_id": 0, "nome": 1})
    if not old or not lc:
        raise HTTPException(404, "Exceção ou escala não encontrada")
    await db.escala_qtd_exc.update_one({"id": xid}, {"$set": {**body.model_dump(), "qtd": q, "dias": sorted(set(body.dias)), "motivo": body.motivo.strip(), "local_nome": lc["nome"]}})
    d = await db.escala_qtd_exc.find_one({"id": xid}, P)
    await recalc(old["local_id"], old["inicio"], old["fim"])
    await recalc(d["local_id"], d["inicio"], d["fim"])
    return {**d, "escalas_afetadas": len(await _afetadas(d))}


@router.delete("/escala/qtd-excecoes/{xid}")
async def remover_exc(xid: str, user=Depends(require("escala.gerenciar"))):
    old = await db.escala_qtd_exc.find_one({"id": xid}, P)
    if not old:
        raise HTTPException(404, "Exceção não encontrada")
    await db.escala_qtd_exc.delete_one({"id": xid})
    await recalc(old["local_id"], old["inicio"], old["fim"])
    return {"ok": True}


@router.post("/escala/qtd-excecoes/{xid}/regerar")
async def regerar(xid: str, user=Depends(require("escala.gerenciar"))):
    """Completa os dias afetados sem retirar os já escalados; avisa os incluídos (push + painel)."""
    from routes_escala import corretores_ativos, avisar, log, br
    from escala_regras import restricoes_de
    x = await db.escala_qtd_exc.find_one({"id": xid}, P)
    if not x:
        raise HTTPException(404, "Exceção não encontrada")
    lc = await db.plantao_locais.find_one({"id": x["local_id"]}, P)
    if not lc:
        raise HTTPException(404, "A escala desta exceção não existe mais")
    await recalc(lc["id"], x["inicio"], x["fim"])
    exc = await excecoes_qtd([lc["id"]])
    ativos = {c["id"]: c for c in await corretores_ativos()}
    novos = 0
    for eid in await _afetadas(x):
        e = await db.escalas.find_one({"id": eid}, P)
        if not e:
            continue
        ini, fim = max(x["inicio"], e["inicio"]), min(x["fim"], e["fim"])
        part = {c: ativos[c] for c in (e.get("participantes") or list(ativos)) if c in ativos}
        exist = await db.plantoes.find({"escala_id": eid, "local_id": lc["id"], "data": {"$gte": ini, "$lte": fim}}, P).to_list(5000)
        cont = {}
        for p in exist:
            cont[(p["data"], p["periodo_id"])] = cont.get((p["data"], p["periodo_id"]), 0) + (1 if p.get("corretor_id") else 0)
        vagos = {(p["data"], p["periodo_id"]) for p in exist if not p.get("corretor_id")}

        def faltando(l, data, per, q):
            if q == "TODOS":
                return q
            return max(0, int(q) - cont.get((data, per["id"]), 0) - sum(1 for p in exist if (p["data"], p["periodo_id"]) == (data, per["id"]) and not p.get("corretor_id")))
        outros = [(o["corretor_id"], o["data"], o["local_id"]) async for o in db.plantoes.find({"data": {"$gte": ini, "$lte": fim}, "corretor_id": {"$ne": None}, "local_id": {"$ne": lc["id"]}}, P)]
        ocup = [(p["corretor_id"], p["data"], p["inicio"], p["fim"]) for p in exist if p.get("corretor_id")]
        from routes_escala import cfg
        c_ = await cfg()
        slots, _ = escala_gen.gerar(ini, fim, [lc], part, e.get("regras") or [], e.get("modo") or "igualitario", e.get("pesos"), e.get("quantidades"),
                                    e.get("excecoes"), externos=outros, restricoes=await restricoes_de(list(part)), prefs=await prefs_map(list(part)),
                                    excecoes_qtd=exc, ocupados=ocup, faltando=faltando, existentes=exist,
                                    regras_on={"dupla": c_.get("regra_dupla", True), "consecutivo": c_.get("regra_consecutivo", True)})
        slots = [s for s in slots if s.get("corretor_id") or (s["data"], s["periodo_id"]) not in vagos]
        incluidos = set()
        for s in slots:
            s.update({"id": new_id(), "escala_id": eid, "status": "escalado" if s["corretor_id"] else "vago", "lembrete": False, "corretor_nome": s.get("corretor_nome"),
                      "vaga": 100 + novos, "historico": [{"data": iso(), "usuario": user["name"], "descricao": f"Incluído pela exceção de quantidade: {x['motivo']}"}]})
            novos += 1
            if s["corretor_id"]:
                incluidos.add(s["corretor_id"])
        if slots:
            await db.plantoes.insert_many([dict(s) for s in slots])
            await log(eid, None, user, f"Dias regerados pela exceção de quantidade ({x['motivo']}) — {len(slots)} vaga(s)")
        if incluidos and e["status"] == "publicada":
            await avisar(list(incluidos), "Você foi incluído na escala", f"Você foi escalado em {lc['nome']} entre {br(ini)} e {br(fim)} ({x['motivo']}). Confira sua escala.")
    return {"incluidos": novos}
