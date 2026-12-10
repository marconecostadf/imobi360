"""Locais de plantão: datas e períodos de exclusão (sem plantão) — dia todo ou só manhã/tarde, dias da semana opcionais."""
from datetime import date, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import escala_gen
from core import db, iso, new_id, require, require_any

router = APIRouter()
P = {"_id": 0}
PERM = "escala.local_exclusoes"
TURNOS = {"dia": "Dia todo", "manha": "Somente manhã", "tarde": "Somente tarde"}
DS = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"]
ATIVAS = ("rascunho", "publicada", "alteracao")


class ExclusaoIn(BaseModel):
    modo: str = "data"  # data | periodo | datas
    datas: list[str] = []
    inicio: Optional[str] = None
    fim: Optional[str] = None
    dias: list[int] = []  # 0=domingo (só no período)
    turno: str = "dia"
    motivo: str = ""
    confirmar: bool = False


def _br(d):
    return date.fromisoformat(d).strftime("%d/%m/%Y")


def _norm(b: ExclusaoIn):
    try:
        if b.modo == "periodo":
            ini, fim = date.fromisoformat(b.inicio or ""), date.fromisoformat(b.fim or "")
            if fim < ini:
                raise ValueError
            datas = []
        elif b.modo in ("data", "datas"):
            datas = sorted({date.fromisoformat(d).isoformat() for d in b.datas})
            if not datas or (b.modo == "data" and len(datas) != 1):
                raise ValueError
            ini, fim = date.fromisoformat(datas[0]), date.fromisoformat(datas[-1])
        else:
            raise ValueError
    except ValueError:
        raise HTTPException(400, "Informe a data, o período (inicial ≤ final) ou as datas avulsas")
    if b.turno not in TURNOS or any(d < 0 or d > 6 for d in b.dias):
        raise HTTPException(400, "Turno ou dias da semana inválidos")
    return {"modo": b.modo, "datas": datas, "inicio": ini.isoformat(), "fim": fim.isoformat(),
            "dias": sorted(set(b.dias)) if b.modo == "periodo" else [], "turno": b.turno, "motivo": b.motivo.strip()}


def bate(x, data, local_id, turno):
    """A exclusão x cobre este dia/turno do local?"""
    return x["local_id"] == local_id and x["inicio"] <= data <= x["fim"] and (not x.get("datas") or data in x["datas"]) \
        and (not x.get("dias") or escala_gen.wd(date.fromisoformat(data)) in x["dias"]) and x.get("turno", "dia") in ("dia", turno)


def descricao(x):
    q = _br(x["inicio"]) if x["modo"] == "data" else (", ".join(_br(d) for d in x["datas"]) if x["modo"] == "datas" else f"{_br(x['inicio'])} a {_br(x['fim'])}")
    ds = f" ({', '.join(DS[d] for d in x['dias'])})" if x.get("dias") else ""
    return f"{q}{ds} – {TURNOS[x.get('turno', 'dia')]}" + (f" – {x['motivo']}" if x.get("motivo") else "")


async def exclusoes(local_ids=None):
    q = {"local_id": {"$in": list(local_ids)}} if local_ids is not None else {}
    return await db.local_exclusoes.find(q, P).to_list(2000)


async def como_excecoes(local_ids=None):
    """Formato usado por escala_gen.qtd_padrao (quantidade 0 = sem plantão)."""
    return [{**x, "exclusao": True} for x in await exclusoes(local_ids)]


async def celulas(inicio, fim, local_ids=None):
    """Dias/turnos excluídos no período: [{data, local_id, periodo_id, motivo}] para o preenchimento -x-x-x-."""
    xs = [x for x in await exclusoes(local_ids) if x["inicio"] <= fim and x["fim"] >= inicio]
    if not xs:
        return []
    lcs = await db.plantao_locais.find({"id": {"$in": list({x["local_id"] for x in xs})}}, P).to_list(200)
    out = []
    d, f = date.fromisoformat(max(inicio, min(x["inicio"] for x in xs))), date.fromisoformat(min(fim, max(x["fim"] for x in xs)))
    while d <= f:
        ds = d.isoformat()
        for lc in lcs:
            for p in lc.get("periodos") or []:
                x = next((x for x in xs if bate(x, ds, lc["id"], escala_gen.turno_de(p))), None)
                if x:
                    out.append({"data": ds, "local_id": lc["id"], "local_nome": lc["nome"], "periodo_id": p["id"], "periodo_nome": p["nome"],
                                "inicio": p["inicio"], "fim": p["fim"], "motivo": x.get("motivo") or "Sem plantão", "exclusao_id": x["id"]})
        d += timedelta(days=1)
    return out


async def excluido(data, local_id, periodo_id):
    """Motivo se o dia/turno do local está excluído (None = tem plantão)."""
    lc = await db.plantao_locais.find_one({"id": local_id}, {"_id": 0, "periodos": 1}) or {}
    per = next((p for p in lc.get("periodos") or [] if p["id"] == periodo_id), None)
    if not per:
        return None
    x = next((x for x in await exclusoes([local_id]) if bate(x, data, local_id, escala_gen.turno_de(per))), None)
    return (x.get("motivo") or "Sem plantão") if x else None


def msg_bloqueio(motivo):
    return f"Dia/turno sem plantão neste local (exclusão: {motivo}). Somente o Gerente/Administrador pode desbloquear, removendo a exclusão no cadastro do local."


async def _afetados(x):
    """Plantões (escalas rascunho/publicada/alteração) que caem na exclusão."""
    eids = [e["id"] async for e in db.escalas.find({"status": {"$in": list(ATIVAS)}}, {"_id": 0, "id": 1})]
    q = {"escala_id": {"$in": eids}, "local_id": x["local_id"], "data": {"$gte": x["inicio"], "$lte": x["fim"]}}
    return [p async for p in db.plantoes.find(q, P) if bate(x, p["data"], p["local_id"], p.get("turno"))]


async def _aplicar(x, lc, user):
    """Retira os plantões que caem na exclusão; avisa os corretores e registra no histórico de cada escala."""
    from routes_escala import avisar, log, desc_pl
    pls = await _afetados(x)
    if not pls:
        return 0
    await db.plantoes.delete_many({"id": {"$in": [p["id"] for p in pls]}})
    motivo = x.get("motivo") or "sem plantão"
    por_esc = {}
    for p in pls:
        por_esc.setdefault(p["escala_id"], []).append(p)
        if p.get("corretor_id"):
            await avisar([p["corretor_id"]], "Plantão cancelado",
                         f"O plantão de {_br(p['data'])} {p.get('periodo_nome') or ''} no {lc['nome']} foi cancelado – motivo: {motivo}", link="/escala?aba=minha")
    for eid, ps in por_esc.items():
        e = await db.escalas.find_one({"id": eid}, {"_id": 0, "origem_id": 1}) or {}
        quem = ", ".join(f"{p['corretor_nome']} ({desc_pl(p)})" for p in ps if p.get("corretor_id"))
        await log(e.get("origem_id") or eid, None, user, f"Exclusão de data no local {lc['nome']} ({descricao(x)}): {len(ps)} plantão(ões) retirado(s)"
                  + (f", corretores avisados: {quem}" if quem else ""))
    return len([p for p in pls if p.get("corretor_id")])


async def _restaurar(x, lc, user):
    """Exclusão removida/alterada: o dia/turno volta como vaga em aberto nas escalas que cobrem a data."""
    from escala_turnos import excecoes_qtd
    from routes_escala import log
    exc = await excecoes_qtd([lc["id"]])
    from escala_manual import em_sem_plantao
    n = 0
    async for e in db.escalas.find({"status": {"$in": list(ATIVAS)}, "local_ids": lc["id"], "inicio": {"$lte": x["fim"]}, "fim": {"$gte": x["inicio"]}}, P):
        novos = []
        for s in escala_gen.montar_slots(max(x["inicio"], e["inicio"]), min(x["fim"], e["fim"]), [lc], exc):
            if not bate(x, s["data"], lc["id"], s["turno"]) or em_sem_plantao(e, s):
                continue
            if await db.plantoes.find_one({"escala_id": e["id"], "data": s["data"], "local_id": s["local_id"], "periodo_id": s["periodo_id"], "vaga": s["vaga"]}, {"_id": 0, "id": 1}):
                continue
            novos.append({**s, "id": new_id(), "escala_id": e["id"], "status": "vago", "historico": [], "lembrete": False, "corretor_nome": None})
        if novos:
            await db.plantoes.insert_many([dict(v) for v in novos])
            n += len(novos)
            await log(e.get("origem_id") or e["id"], None, user, f"Exclusão de data removida/alterada no local {lc['nome']} ({descricao(x)}): {len(novos)} vaga(s) em aberto")
    return n


async def _local(lid):
    lc = await db.plantao_locais.find_one({"id": lid}, P)
    if not lc:
        raise HTTPException(404, "Local não encontrado")
    return lc


async def _hist(lid, user, txt):
    await db.plantao_locais.update_one({"id": lid}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": txt}}})


async def _impacto(x, confirmar):
    com = [p for p in await _afetados(x) if p.get("corretor_id")]
    if com and not confirmar:
        quais = ", ".join(sorted({f"{_br(p['data'])[:5]} {p.get('periodo_nome') or ''}".strip() for p in com}))
        raise HTTPException(409, {"code": "exclusao_com_corretores", "message": f"Existem corretores escalados em {quais}. Ao confirmar, eles serão retirados e avisados.", "qtd": len(com)})


@router.get("/plantao-locais/{lid}/exclusoes")
async def listar(lid: str, user=Depends(require("escala.ver"))):
    return [{**x, "descricao": descricao(x)} for x in sorted(await exclusoes([lid]), key=lambda x: x["inicio"])]


@router.get("/local-exclusoes/celulas")
async def celulas_ep(inicio: str, fim: str, local_id: Optional[str] = None, user=Depends(require_any("escala.ver", "escala.geral"))):
    return await celulas(inicio, fim, [local_id] if local_id else None)


@router.post("/plantao-locais/{lid}/exclusoes")
async def criar(lid: str, body: ExclusaoIn, user=Depends(require(PERM))):
    lc = await _local(lid)
    x = {"id": new_id(), "local_id": lid, **_norm(body), "created_by": user["name"], "created_at": iso()}
    await _impacto(x, body.confirmar)
    await db.local_exclusoes.insert_one(dict(x))
    n = await _aplicar(x, lc, user)
    await _hist(lid, user, f"Incluiu exclusão: {descricao(x)}")
    return {**x, "retirados": n}


@router.put("/local-exclusoes/{xid}")
async def editar(xid: str, body: ExclusaoIn, user=Depends(require(PERM))):
    old = await db.local_exclusoes.find_one({"id": xid}, P)
    if not old:
        raise HTTPException(404, "Exclusão não encontrada")
    lc = await _local(old["local_id"])
    x = {**old, **_norm(body), "updated_by": user["name"], "updated_at": iso()}
    await _impacto(x, body.confirmar)
    await db.local_exclusoes.replace_one({"id": xid}, dict(x))
    n = await _aplicar(x, lc, user)
    await _restaurar(old, lc, user)  # o que saiu da exclusão volta como vaga (o que continua excluído fica sem plantão)
    await _hist(old["local_id"], user, f"Alterou exclusão: {descricao(old)} → {descricao(x)}")
    return {**x, "retirados": n}


@router.delete("/local-exclusoes/{xid}")
async def remover(xid: str, user=Depends(require(PERM))):
    old = await db.local_exclusoes.find_one({"id": xid}, P)
    if not old:
        raise HTTPException(404, "Exclusão não encontrada")
    lc = await _local(old["local_id"])
    await db.local_exclusoes.delete_one({"id": xid})
    n = await _restaurar(old, lc, user)
    await _hist(old["local_id"], user, f"Removeu exclusão: {descricao(old)} ({n} vaga(s) voltaram em aberto)")
    return {"ok": True, "vagas": n}
