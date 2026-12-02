"""VÍNCULO ENTRE ESCALAS do mesmo produto: escalas vinculadas participam JUNTAS da roleta.
Uma roleta (ligada à escala ou Roleta do Plantão) que lê os locais de uma escala publicada passa a ler também os plantões
das escalas publicadas vinculadas a ela (o vínculo vale nos dois sentidos e em cadeia: A–B e B–C → A, B e C juntas).
Sem vínculo = nada muda no funcionamento da roleta."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, audit

router = APIRouter()
CAMPOS = {"_id": 0, "id": 1, "nome": 1, "status": 1, "inicio": 1, "fim": 1, "local_ids": 1, "vinculadas": 1, "origem_id": 1}


async def _publicadas():
    return {e["id"]: e async for e in db.escalas.find({"status": "publicada"}, CAMPOS)}


def _grupo(es, sementes):
    """Componente conectado (vínculo nos dois sentidos) entre as escalas de `es`, a partir das sementes."""
    viz = {i: set() for i in es}
    for i, e in es.items():
        for o in e.get("vinculadas") or []:
            if o in es:
                viz[i].add(o)
                viz[o].add(i)
    vistos, fila = set(sementes) & set(es), list(set(sementes) & set(es))
    while fila:
        for o in viz[fila.pop()]:
            if o not in vistos:
                vistos.add(o)
                fila.append(o)
    return vistos


async def vinculadas_dos_locais(locais):
    """Escalas PUBLICADAS vinculadas (direta ou indiretamente) às escalas publicadas destes locais, que não cobrem esses locais."""
    if not locais:
        return []
    es = await _publicadas()
    sementes = {i for i, e in es.items() if set(e.get("local_ids") or []) & set(locais)}
    return [es[i] for i in _grupo(es, sementes) - sementes]


async def filtro_plantoes(locais):
    """Filtro de plantões para a roleta: os locais dela + os plantões das escalas vinculadas."""
    extra = [e["id"] for e in await vinculadas_dos_locais(locais)]
    if not extra:
        return {"local_id": {"$in": locais}}
    return {"$or": [{"local_id": {"$in": locais}}, {"escala_id": {"$in": extra}}]}


async def _produtos(e):
    ls = await db.plantao_locais.find({"id": {"$in": e.get("local_ids") or []}}, {"_id": 0, "id": 1, "nome": 1, "empreendimento_id": 1}).to_list(100)
    return {x.get("empreendimento_id") for x in ls}, [x["nome"] for x in ls]


async def _escala(eid):
    e = await db.escalas.find_one({"id": eid}, CAMPOS)
    if e and e["status"] == "alteracao" and e.get("origem_id"):  # cópia de trabalho → o vínculo é da escala publicada
        e = await db.escalas.find_one({"id": e["origem_id"]}, CAMPOS)
    if not e or e["status"] not in ("rascunho", "publicada"):
        raise HTTPException(404, "Escala não encontrada")
    return e


async def _nomes_produtos():
    from routes_sdr import produtos
    return {p["id"]: p["nome"] for p in await produtos()}


def _resumo(e, nomes_locais):
    return {"id": e["id"], "nome": e["nome"], "status": e["status"], "inicio": e["inicio"], "fim": e["fim"], "locais_nomes": nomes_locais}


# ---------------- API ----------------
def _montar():
    from routes_leads import require_any
    return require_any("escala.gerenciar", "escala.montar")


def _vincular():
    from routes_leads import require_any
    return require_any("escala.gerenciar", "roleta.gerenciar")


@router.get("/escalas/{eid}/vinculos")
async def listar(eid: str, user=Depends(_montar())):
    e = await _escala(eid)
    prods, _ = await _produtos(e)
    pn = await _nomes_produtos()
    ids = set(e.get("vinculadas") or [])
    vinc, cand = [], []
    async for o in db.escalas.find({"status": {"$in": ["rascunho", "publicada"]}, "id": {"$ne": e["id"]}}, CAMPOS).sort("inicio", -1):
        op, nomes = await _produtos(o)
        ligada = o["id"] in ids or e["id"] in (o.get("vinculadas") or [])
        if ligada:
            vinc.append(_resumo(o, nomes))
        elif None not in prods and None not in op and prods & op:
            cand.append(_resumo(o, nomes))
    return {"escala": _resumo(e, (await _produtos(e))[1]), "produtos": sorted(pn.get(p, "sem produto") for p in prods if p),
            "sem_produto": None in prods or not prods, "vinculadas": vinc, "candidatas": cand}


class VincularIn(BaseModel):
    outra_id: str


@router.post("/escalas/{eid}/vinculos")
async def vincular(eid: str, body: VincularIn, user=Depends(_vincular())):
    from routes_escala import log
    e, o = await _escala(eid), await _escala(body.outra_id)
    if e["id"] == o["id"]:
        raise HTTPException(400, "Escolha outra escala")
    pe, _ = await _produtos(e)
    po, _ = await _produtos(o)
    if None in pe or None in po or not pe or not po:
        raise HTTPException(400, "Só é possível vincular escalas cujos locais estejam ligados a um produto (cadastro do local de plantão)")
    if not pe & po:
        pn = await _nomes_produtos()
        raise HTTPException(400, f"Só é possível vincular escalas do mesmo produto: {e['nome']} é de {', '.join(sorted(pn.get(p, '?') for p in pe))} "
                                 f"e {o['nome']} é de {', '.join(sorted(pn.get(p, '?') for p in po))}")
    await db.escalas.update_one({"id": e["id"]}, {"$addToSet": {"vinculadas": o["id"]}})
    await db.escalas.update_one({"id": o["id"]}, {"$addToSet": {"vinculadas": e["id"]}})
    await log(e["id"], None, user, f"Escala vinculada a {o['nome']} (participam juntas da roleta)")
    await log(o["id"], None, user, f"Escala vinculada a {e['nome']} (participam juntas da roleta)")
    await audit(user, "escala.vinculada", "escala", e["id"], {"outra": o["id"]})
    return {"ok": True}


@router.delete("/escalas/{eid}/vinculos/{outra}")
async def desvincular(eid: str, outra: str, user=Depends(_vincular())):
    from routes_escala import log
    e, o = await _escala(eid), await _escala(outra)
    await db.escalas.update_one({"id": e["id"]}, {"$pull": {"vinculadas": o["id"]}})
    await db.escalas.update_one({"id": o["id"]}, {"$pull": {"vinculadas": e["id"]}})
    await db.escalas.update_many({"status": "alteracao", "origem_id": {"$in": [e["id"], o["id"]]}}, {"$pull": {"vinculadas": {"$in": [e["id"], o["id"]]}}})
    await log(e["id"], None, user, f"Vínculo com {o['nome']} desfeito")
    await log(o["id"], None, user, f"Vínculo com {e['nome']} desfeito")
    await audit(user, "escala.desvinculada", "escala", e["id"], {"outra": o["id"]})
    return {"ok": True}
