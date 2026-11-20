"""Exclusão de escala (rascunho / publicada: dias futuros ou inteira) com lixeira e restauração."""
from datetime import datetime, timedelta, date
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import db, iso, new_id, audit, require, logger
from escala_ciclo import require_any

router = APIRouter()
P = {"_id": 0}
MOTIVOS = ["Escala montada errada", "Plantão cancelado", "Substituída por outra escala", "Outro"]


def _br(d):
    return "/".join(reversed(d.split("-"))) if d else ""


def _agora():
    from routes_escala import TZ
    return datetime.now(TZ)


async def purgar():
    r = await db.escalas_lixeira.delete_many({"expira_em": {"$lte": iso()}})
    if r.deleted_count:
        logger.info(f"escala lixeira: {r.deleted_count} item(ns) excluído(s) definitivamente (prazo vencido)")


async def _impacto(e):
    agora = _agora()
    hj, hm = agora.date().isoformat(), agora.strftime("%H:%M")
    pls = await db.plantoes.find({"escala_id": e["id"]}, P).to_list(20000)
    andamento = [p for p in pls if p["data"] == hj and p.get("corretor_id") and p["inicio"] <= hm < p["fim"]]
    corte = (agora.date() + timedelta(days=1)).isoformat() if andamento else hj
    iniciada = e["inicio"] < corte  # já há dia mantido (passado ou turno em andamento hoje)
    fut = [p for p in pls if p["data"] >= corte]
    ids = [p["id"] for p in fut]
    trocas = await db.escala_trocas.count_documents({"status": {"$in": ["pendente", "aguardando_gerente"]}, "$or": [{"plantao_id": {"$in": ids}}, {"plantao_contra_id": {"$in": ids}}]}) if ids else 0
    alt = await db.escalas.count_documents({"origem_id": e["id"], "status": "alteracao"})
    nomes = {}
    for p in fut:
        if p.get("corretor_id"):
            nomes.setdefault(p["corretor_nome"] or "—", []).append(p["data"])
    lcs = [lc["nome"] async for lc in db.plantao_locais.find({"id": {"$in": e.get("local_ids") or []}}, {"_id": 0, "nome": 1})]
    return {"id": e["id"], "nome": e.get("nome"), "status": e["status"], "inicio": e["inicio"], "fim": e["fim"], "locais": lcs, "iniciada": iniciada,
            "corte": corte, "plantoes_futuros": len([p for p in fut if p.get("corretor_id")]), "total_plantoes": len(pls),
            "corretores": [{"nome": n, "datas": sorted(set(ds))} for n, ds in sorted(nomes.items())],
            "trocas_pendentes": trocas, "alteracoes_pendentes": alt,
            "turno_andamento": [f"{p['local_nome']} {p.get('periodo_nome') or ''} ({p['inicio']}–{p['fim']}) – {p.get('corretor_nome')}" for p in andamento],
            "modo_padrao": "futuros" if iniciada and e["status"] == "publicada" else "inteira", "motivos": MOTIVOS}


def _pode(user, p):
    return p in user["permissions"]


def _checar_rascunho(user, e):
    if not _pode(user, "escala.excluir_rascunho"):
        raise HTTPException(403, "Sem permissão para excluir rascunho")
    if user["role"] == "SUPERVISOR" and e.get("created_by") != user["name"]:
        raise HTTPException(403, "Supervisor só exclui os rascunhos que ele mesmo criou")


@router.get("/escalas/{eid}/impacto-exclusao")
async def impacto(eid: str, user=Depends(require_any("escala.excluir_rascunho", "escala.excluir_publicada"))):
    from routes_escala import get_esc
    return await _impacto(await get_esc(eid))


class ExcluirIn(BaseModel):
    modo: str = "inteira"
    motivo: str = ""
    palavra: str = ""


async def excluir(eid, body: ExcluirIn, user):
    from routes_escala import get_esc, log, avisar, cfg
    e = await get_esc(eid)
    if e["status"] == "alteracao":
        raise HTTPException(400, "Use \"Descartar alterações\"")
    imp = await _impacto(e)
    motivo = body.motivo.strip()
    if e["status"] == "rascunho":
        _checar_rascunho(user, e)
        modo = "inteira"
    else:
        if not _pode(user, "escala.excluir_publicada"):
            raise HTTPException(403, "Sem permissão para excluir escala publicada")
        if motivo not in MOTIVOS[:-1] and not (motivo.startswith("Outro:") and motivo[6:].strip()):
            raise HTTPException(400, "Informe o motivo da exclusão (lista; em \"Outro\", descreva o motivo)")
        if body.palavra.strip().upper() != "EXCLUIR":
            raise HTTPException(400, "Digite a palavra EXCLUIR para confirmar")
        modo = body.modo if body.modo in ("futuros", "inteira") else "inteira"
        if modo == "futuros" and imp["corte"] <= e["inicio"]:
            modo = "inteira"
        if modo == "inteira" and imp["iniciada"] and not _pode(user, "escala.excluir_total"):
            raise HTTPException(403, "Escala já iniciada: somente o Administrador pode excluir a escala inteira (use \"Excluir somente os dias futuros\")")
        if modo == "futuros" and imp["corte"] > e["fim"]:
            raise HTTPException(400, "Não há dias futuros para excluir nesta escala")
    for c in await db.escalas.find({"origem_id": eid, "status": "alteracao"}, {"_id": 0, "id": 1}).to_list(5):
        await db.plantoes.delete_many({"escala_id": c["id"]})
        await db.escalas.delete_one({"id": c["id"]})
    pls = await db.plantoes.find({"escala_id": eid}, P).to_list(20000)
    rem = pls if modo == "inteira" else [p for p in pls if p["data"] >= imp["corte"]]
    ids = [p["id"] for p in rem]
    if ids:
        await db.escala_trocas.update_many({"status": {"$in": ["pendente", "aguardando_gerente"]}, "$or": [{"plantao_id": {"$in": ids}}, {"plantao_contra_id": {"$in": ids}}]},
                                           {"$set": {"status": "cancelada", "motivo_cancelamento": "Escala excluída"}})
    ini_rem = e["inicio"] if modo == "inteira" else imp["corte"]
    dias = int((await cfg()).get("lixeira_dias") or 30)
    await db.escalas_lixeira.insert_one({"id": new_id(), "escala_id": eid, "nome": e.get("nome"), "local_ids": e.get("local_ids") or [], "locais": imp["locais"],
                                         "inicio": ini_rem, "fim": e["fim"], "situacao_antes": e["status"], "modo": modo, "por": user["name"], "por_id": user["id"],
                                         "em": iso(), "motivo": motivo, "n_plantoes": len(ids), "escala": e, "plantoes": rem,
                                         "expira_em": (datetime.fromisoformat(iso()) + timedelta(days=dias)).isoformat()})
    await db.plantoes.delete_many({"id": {"$in": ids}})
    if modo == "inteira":
        await db.escalas.delete_one({"id": eid})
    else:
        novo_fim = (date.fromisoformat(imp["corte"]) - timedelta(days=1)).isoformat()
        await db.escalas.update_one({"id": eid}, {"$set": {"fim": novo_fim}})
        await log(eid, None, user, f"Dias futuros excluídos ({_br(imp['corte'])} a {_br(e['fim'])}) — {len(ids)} plantão(ões). Motivo: {motivo}")
    per = f"{_br(ini_rem)} a {_br(e['fim'])}"
    await audit(user, "escala.excluida", "escala", eid, {"nome": e.get("nome"), "status": e["status"], "modo": modo, "periodo": per, "plantoes": len(ids), "motivo": motivo})
    avisados = 0
    if e["status"] == "publicada":
        hj = _agora().date().isoformat()
        por_c = {}
        for p in rem:
            if p.get("corretor_id") and p["data"] >= hj:
                por_c.setdefault(p["corretor_id"], set()).add(p["data"])
        for uid, ds in por_c.items():
            await avisar([uid], "Escala cancelada", f"A escala {e.get('nome') or ''} foi cancelada a partir de {_br(ini_rem)}. Seus plantões de {', '.join(_br(d) for d in sorted(ds))} foram removidos.")
        avisados = len(por_c)
        g = await db.users.find_one({"name": e.get("created_by"), "active": True}, {"_id": 0, "id": 1})
        if g and g["id"] != user["id"]:
            from core import notify
            await notify("escala", "Escala excluída", f"{user['name']} excluiu {'os dias futuros da' if modo == 'futuros' else 'a'} escala {e.get('nome') or ''} ({per}). Motivo: {motivo}",
                         extra_users=[g["id"]], link="/escala", admins=False)
    await purgar()
    return {"ok": True, "modo": modo, "removidos": len(ids), "avisados": avisados}


@router.post("/escalas/{eid}/excluir")
async def excluir_ep(eid: str, body: ExcluirIn, user=Depends(require_any("escala.excluir_rascunho", "escala.excluir_publicada"))):
    return await excluir(eid, body, user)


@router.get("/escalas-lixeira")
async def lixeira(user=Depends(require_any("escala.restaurar", "escala.excluir_total"))):
    await purgar()
    return await db.escalas_lixeira.find({}, {"_id": 0, "escala": 0, "plantoes": 0}).sort("em", -1).to_list(500)


@router.post("/escalas-lixeira/{tid}/restaurar")
async def restaurar(tid: str, user=Depends(require("escala.restaurar"))):
    from escala_ciclo import checar_sobreposicao
    from routes_escala import log
    t = await db.escalas_lixeira.find_one({"id": tid}, P)
    if not t:
        raise HTTPException(404, "Item não encontrado na lixeira")
    e = dict(t["escala"])
    eid = e["id"] if t["modo"] == "inteira" else new_id()
    try:
        await checar_sobreposicao(t["local_ids"], t["inicio"], t["fim"], exceto=[e["id"]] if t["modo"] == "inteira" else None)
    except HTTPException as ex:
        msg = ex.detail.get("message") if isinstance(ex.detail, dict) else ex.detail
        raise HTTPException(409, f"Não foi possível restaurar: o período está ocupado. {msg}")
    e.update({"id": eid, "status": "rascunho", "inicio": t["inicio"], "fim": t["fim"], "updated_at": iso(), "updated_by": user["name"]})
    if t["modo"] == "futuros":
        e["nome"] = f"{e.get('nome') or 'Escala'} (restaurada)"
    e.pop("published_at", None)
    e.pop("published_by", None)
    await db.escalas.insert_one(e)
    if t["plantoes"]:
        await db.plantoes.insert_many([{**p, "escala_id": eid} for p in t["plantoes"]])
    await db.escalas_lixeira.delete_one({"id": tid})
    await log(eid, None, user, f"Escala restaurada da lixeira como rascunho ({t['n_plantoes']} plantão(ões))")
    await audit(user, "escala.restaurada", "escala", eid, {"nome": e["nome"], "periodo": f"{_br(t['inicio'])} a {_br(t['fim'])}", "plantoes": t["n_plantoes"], "situacao_antes": t["situacao_antes"]})
    return {"ok": True, "id": eid, "nome": e["nome"]}


@router.delete("/escalas-lixeira/{tid}")
async def excluir_definitivo(tid: str, user=Depends(require("escala.excluir_total"))):
    t = await db.escalas_lixeira.find_one({"id": tid}, {"_id": 0, "escala": 0, "plantoes": 0})
    if not t:
        raise HTTPException(404, "Item não encontrado na lixeira")
    await db.escalas_lixeira.delete_one({"id": tid})
    await audit(user, "escala.excluida_definitivamente", "escala", t["escala_id"], {"nome": t["nome"], "periodo": f"{_br(t['inicio'])} a {_br(t['fim'])}", "plantoes": t["n_plantoes"], "motivo": t.get("motivo")})
    return {"ok": True}


async def conflitos_dois(lid):
    """Dias (de escalas publicadas, de hoje em diante) em que um corretor está nos dois plantões do dia neste local, com sugestões de substituto."""
    from routes_escala import elegivel
    hj = _agora().date().isoformat()
    pub = [x["id"] async for x in db.escalas.find({"status": "publicada", "local_ids": lid}, {"_id": 0, "id": 1})]
    dia = {}
    async for p in db.plantoes.find({"escala_id": {"$in": pub}, "local_id": lid, "data": {"$gte": hj}, "corretor_id": {"$ne": None}}, P):
        dia.setdefault((p["corretor_id"], p["data"]), []).append(p)
    cands = [u async for u in db.users.find({"role": "CORRETOR", "active": True}, {"_id": 0, "id": 1, "name": 1})]
    out = []
    for (uid, d), ps in sorted(dia.items(), key=lambda x: x[0][1]):
        if len({p["periodo_id"] for p in ps}) < 2:
            continue
        alvo = sorted(ps, key=lambda p: p["inicio"])[-1]
        sug = []
        for c in cands:
            if c["id"] == uid or len(sug) >= 3:
                continue
            ok, _ = await elegivel(c["id"], alvo, ignorar=alvo["id"])
            if ok:
                sug.append(c["name"])
        out.append({"data": d, "corretor": ps[0]["corretor_nome"], "plantoes": [f"{p.get('periodo_nome')} ({p['inicio']}–{p['fim']})" for p in ps],
                    "plantao_id": alvo["id"], "sugestoes": sug, "texto": f"{_br(d)} – {ps[0]['corretor_nome']} nos dois plantões" + (f" · sugestão: {', '.join(sug)}" if sug else " · sem substituto disponível")})
    return out
