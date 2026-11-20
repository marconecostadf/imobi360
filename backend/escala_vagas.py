"""Plantões vagos (preencher / manter vago) e inversão manhã/tarde na montagem manual."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import db, iso
from escala_ciclo import require_any, MONTAR

router = APIRouter()
P = {"_id": 0}


@router.get("/plantoes/{pid}/candidatos")
async def candidatos(pid: str, user=Depends(require_any(*MONTAR))):
    """Corretores para a vaga: disponíveis, disponíveis com quebra de regra (qual e por quê) e indisponíveis (motivo)."""
    from routes_escala import get_pl, elegivel, _editavel
    from escala_regras import avaliar
    p = await get_pl(pid)
    e = await _editavel(p["escala_id"])
    q = {"role": "CORRETOR", "active": True, **({"id": {"$in": e["participantes"]}} if e.get("participantes") else {})}
    disp, quebra, ind = [], [], []
    ocup = {x["corretor_id"] for x in await db.plantoes.find({"escala_id": e["id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"]}, {"_id": 0, "corretor_id": 1}).to_list(50)}
    async for u in db.users.find(q, {"_id": 0, "id": 1, "name": 1}).sort("name", 1):
        if u["id"] in ocup:
            continue
        ok, msg = await elegivel(u["id"], p, ignorar=p["id"], gerente=True)
        if not ok:
            ind.append({**u, "motivo": msg})
            continue
        bloq, avisos, _ = await avaliar(u["id"], p, p["id"])
        duro = [b[1] for b in bloq if b[0] in ("restricao", "prioridade")]
        if duro:
            ind.append({**u, "motivo": "; ".join(duro)})
        elif bloq or avisos:
            quebra.append({**u, "motivo": "; ".join([b[1] for b in bloq] + avisos)})
        else:
            disp.append(u)
    return {"plantao": p, "disponiveis": disp, "com_quebra": quebra, "indisponiveis": ind}


class VagoIn(BaseModel):
    motivo: str


@router.post("/plantoes/{pid}/manter-vago")
async def manter_vago(pid: str, body: VagoIn, user=Depends(require_any(*MONTAR))):
    from routes_escala import get_pl, log, desc_pl, _editavel
    p = await get_pl(pid)
    await _editavel(p["escala_id"])
    if p.get("corretor_id"):
        raise HTTPException(400, "Plantão já tem corretor")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo para manter vago")
    await db.plantoes.update_one({"id": pid}, {"$set": {"vago_confirmado": True, "motivo_vago": body.motivo.strip()},
                                              "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Vago (confirmado): {body.motivo.strip()}"}}})
    await log(p["escala_id"], pid, user, f"Manteve vago — {desc_pl(p)}. Motivo: {body.motivo.strip()}")
    return await get_pl(pid)


class InverterIn(BaseModel):
    data: str
    local_id: str


@router.post("/escalas/{eid}/inverter")
async def inverter(eid: str, body: InverterIn, user=Depends(require_any(*MONTAR))):
    """Troca os corretores da manhã com os da tarde no dia (mesmo local); respeita indisponibilidades e preferências obrigatórias."""
    from routes_escala import elegivel, log, escala_full
    from escala_manual import _esc_editavel
    await _esc_editavel(eid)
    lc = await db.plantao_locais.find_one({"id": body.local_id}, P)
    if not lc or len(lc.get("periodos") or []) != 2:
        raise HTTPException(400, "O local precisa ter manhã e tarde")
    m_id, t_id = lc["periodos"][0]["id"], lc["periodos"][1]["id"]
    q = {"escala_id": eid, "data": body.data, "local_id": body.local_id}
    ms = [p for p in await db.plantoes.find({**q, "periodo_id": m_id}, P).sort("vaga", 1).to_list(50) if p.get("corretor_id")]
    ts = [p for p in await db.plantoes.find({**q, "periodo_id": t_id}, P).sort("vaga", 1).to_list(50) if p.get("corretor_id")]
    if not ms or len(ms) != len(ts):
        raise HTTPException(400, "Manhã e tarde precisam ter a mesma quantidade de corretores para inverter")
    pares = list(zip(ms, ts))
    ign = [p["id"] for p in ms + ts]
    for a, b in pares:
        for uid, alvo in ((b["corretor_id"], a), (a["corretor_id"], b)):
            ok, msg = await elegivel(uid, alvo, ignorar=ign, gerente=False)
            if not ok:
                raise HTTPException(400, f"Não é possível inverter: {msg}")
    for a, b in pares:
        h = {"data": iso(), "usuario": user["name"], "descricao": "Inversão manhã/tarde (montagem manual)"}
        await db.plantoes.update_one({"id": a["id"]}, {"$set": {"corretor_id": b["corretor_id"], "corretor_nome": b["corretor_nome"], "origem": "manual"}, "$push": {"historico": h}})
        await db.plantoes.update_one({"id": b["id"]}, {"$set": {"corretor_id": a["corretor_id"], "corretor_nome": a["corretor_nome"], "origem": "manual"}, "$push": {"historico": h}})
    await log(eid, None, user, f"Inverteu manhã/tarde em {'/'.join(reversed(body.data.split('-')))} – {lc['nome']}")
    return await escala_full(eid)
