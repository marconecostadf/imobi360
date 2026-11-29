"""Roleta ligada à escala (Etapa 0): leads REPRESADOS (turno sem presença), decisões dos gerentes, presença com GPS e contador de leads por período."""
import math
from datetime import timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from datetime import datetime

from core import db, iso, now, notify
from routes_leads import require_any


def parse_dt(x):
    return datetime.fromisoformat(x)

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
GEST = ("roleta.gerenciar", "leads.distribuir", "escala.equipe")


async def gerentes():
    """Gerente, Gerente Administrativo/Diretor (e Administrador). A LUH ainda não tem SDR."""
    return [u["id"] async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN", "SDR"]}}, {"_id": 0, "id": 1})]


def distancia_m(a_lat, a_lng, b_lat, b_lng):
    r = 6371000
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lng - a_lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(h)))


async def cfg():
    d = await db.settings.find_one({"id": "roleta_escala_cfg"}, {"_id": 0}) or {}
    return {"aviso_min": int(d.get("represado_aviso_min") or 15)}


def _local(r):
    t = r.get("escala_turno") or r.get("turno") or {}
    return ", ".join(sorted({e.get("local") or "" for e in t.get("escalados") or []} - {""})) or r.get("produto_nome") or r["nome"]


async def represar(lead, r):
    """Turno da escala em andamento e ninguém do plantão marcou presença: o lead fica parado e os gerentes são avisados na hora."""
    t = r.get("escala_turno") or r.get("turno") or {}
    rep = {"roleta_id": r["id"], "roleta_nome": r["nome"], "desde": iso(), "turno_key": t.get("key"), "turno": f"{t.get('inicio')}–{t.get('fim')}", "local": _local(r)}
    res = await db.leads.update_one({"id": lead["id"], "represado": {"$exists": False}}, {"$set": {"represado": rep, "foi_represado": True, "roleta_fila": True, "oferta": None},
                                    "$push": {"historico": {"data": iso(), "usuario": "Roleta", "descricao": f"Roleta {r['nome']}: lead REPRESADO – ninguém do plantão ({rep['local']} · {rep['turno']}) marcou presença"}}})
    if res.modified_count:
        await avisar(r, motivo="novo")
    return None


async def represados(rid):
    return await db.leads.find({"represado.roleta_id": rid, "corretor_id": {"$in": [None, ""]}}, {"_id": 0, "id": 1, "nome": 1, "represado": 1, "origem": 1}).sort("represado.desde", 1).to_list(500)


async def avisar(r, motivo="lembrete"):
    ls = await represados(r["id"])
    if not ls:
        return
    prod = r.get("produto_nome") or r["nome"]
    mins = int((now() - parse_dt(ls[0]["represado"]["desde"])).total_seconds() // 60)
    txt = {"novo": "ninguém do plantão marcou presença", "fim": "o turno terminou e ninguém do plantão marcou presença"}.get(motivo, f"ninguém do plantão marcou presença – o mais antigo está parado há {mins} min")
    await notify("roleta.represados", f"{len(ls)} lead(s) do {prod} represado(s)", f"{len(ls)} lead(s) do {prod} represado(s): {txt}. Escolha: LIBERAR PARA A ROLETA ou CONTINUAR REPRESANDO.",
                 None, extra_users=await gerentes(), link=f"/?represados={r['id']}", admins=False, critico=True, extra={"acao": "represados", "roleta_id": r["id"], "quantidade": len(ls)})
    await db.roletas.update_one({"id": r["id"]}, {"$set": {"represados_aviso_em": iso()}})


async def tick():
    """A cada minuto: distribui represados quando alguém do plantão marcou presença (ou houve liberação); repete o aviso a cada N min; avisa no fim do turno."""
    from routes_sdr import aberta, ofertar
    c = await cfg()
    rids = await db.leads.distinct("represado.roleta_id", {"represado": {"$exists": True}, "corretor_id": {"$in": [None, ""]}})
    for rid in rids:
        r = await db.roletas.find_one({"id": rid}, {"_id": 0})
        if not r or r.get("status") != "ativa":
            continue
        if await aberta(r) and r.get("_modo", "escala") in ("escala", "liberacao") and (r.get("membros") or []):
            n = 0
            for ld in await represados(rid):
                full = await db.leads.find_one({"id": ld["id"]}, {"_id": 0})
                if not await ofertar({**full, "_de_represado": True}, await db.roletas.find_one({"id": rid}, {"_id": 0})):
                    break
                n += 1
            if n:
                modo = "liberação do gerente" if r.get("_modo") == "liberacao" else "presença marcada no plantão"
                await notify("roleta.represados_distribuidos", f"{n} lead(s) represado(s) distribuído(s)", f"Roleta {r['nome']}: {n} lead(s) represado(s) distribuído(s) ({modo}).",
                             None, extra_users=await gerentes(), link="/roleta", admins=False)
            continue
        t = r.get("escala_turno") or r.get("turno") or {}
        ls = await represados(rid)
        if ls and ls[0]["represado"].get("turno_key") and t.get("key") != ls[0]["represado"]["turno_key"] and r.get("represados_fim_avisado") != ls[0]["represado"]["turno_key"]:
            await db.roletas.update_one({"id": rid}, {"$set": {"represados_fim_avisado": ls[0]["represado"]["turno_key"]}})
            await avisar(r, "fim")
        elif not r.get("represados_aviso_em") or parse_dt(r["represados_aviso_em"]) <= now() - timedelta(minutes=c["aviso_min"]):
            await avisar(r)


class DecisaoIn(BaseModel):
    acao: str  # liberar | continuar


@router.get("/roletas/represados")
async def listar(user=Depends(require_any(*GEST))):
    out = []
    for rid in await db.leads.distinct("represado.roleta_id", {"represado": {"$exists": True}, "corretor_id": {"$in": [None, ""]}}):
        r = await db.roletas.find_one({"id": rid}, {"_id": 0, "id": 1, "nome": 1, "produto_nome": 1, "liberacao": 1, "escala_turno": 1})
        ls = await represados(rid)
        if r and ls:
            mins = int((now() - parse_dt(ls[0]["represado"]["desde"])).total_seconds() // 60)
            out.append({"roleta_id": rid, "roleta": r["nome"], "titulo": f"LEADS REPRESADOS – {r.get('produto_nome') or r['nome']} / {ls[0]['represado'].get('local')}", "quantidade": len(ls),
                        "mais_antigo_min": mins, "leads": [{"id": x["id"], "nome": x["nome"], "desde": x["represado"]["desde"]} for x in ls]})
    return out


@router.post("/roletas/{rid}/represados")
async def decidir(rid: str, body: DecisaoIn, user=Depends(require_any(*GEST))):
    if body.acao not in ("liberar", "continuar"):
        raise HTTPException(400, "Ação inválida")
    r = await db.roletas.find_one({"id": rid}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Roleta não encontrada")
    ls = await represados(rid)
    key = ((r.get("escala_turno") or r.get("turno") or {}).get("key")) or (ls[0]["represado"].get("turno_key") if ls else None)
    dec = {"id": f"{rid}|{iso()}", "roleta_id": rid, "roleta": r["nome"], "acao": body.acao, "por_id": user["id"], "por": user["name"], "em": iso(), "quantidade": len(ls), "turno_key": key}
    await db.represados_decisoes.insert_one(dict(dec))
    hist = {"data": iso(), "usuario": user["name"], "descricao": f"{'LIBERAR PARA A ROLETA' if body.acao == 'liberar' else 'CONTINUAR REPRESANDO'}: {len(ls)} lead(s) represado(s)"}
    if body.acao == "continuar":
        await db.roletas.update_one({"id": rid}, {"$push": {"historico": hist}, "$set": {"represados_aviso_em": iso()}})
        return {"ok": True, "distribuidos": 0, "quantidade": len(ls)}
    await db.roletas.update_one({"id": rid}, {"$set": {"liberacao": {"key": key, "por": user["name"], "em": iso()}}, "$push": {"historico": hist}})
    from routes_sdr import ofertar
    n = 0
    for x in ls:
        full = await db.leads.find_one({"id": x["id"]}, {"_id": 0})
        if not await ofertar({**full, "_de_represado": True, "_liberado": True}, await db.roletas.find_one({"id": rid}, {"_id": 0})):
            break
        n += 1
    return {"ok": True, "distribuidos": n, "quantidade": len(ls), **({"aviso": "Nenhum outro corretor disponível na roleta: os leads continuam represados."} if ls and not n else {})}


# ---------- Contador de leads por período ----------
async def registrar_periodo(lead, r, modo):
    t = now().astimezone(TZ)
    await db.leads.update_one({"id": lead["id"], "periodo": {"$exists": False}}, {"$set": {"periodo": {
        "modo": modo, "dia_semana": t.weekday(), "hora": t.hour, "data": t.date().isoformat(), "roleta_id": r["id"], "roleta": r["nome"],
        "produto_id": (lead.get("produto") or {}).get("id") or r.get("produto_id"), "produto": (lead.get("produto") or {}).get("nome") or r.get("produto_nome"), "origem": lead.get("origem") or ""}}})


@router.get("/relatorios/leads-periodo")
async def leads_periodo(dias: int = 30, produto_id: str = "", origem: str = "", user=Depends(require_any("painel.diretor", "relatorios.ver", "roleta.gerenciar"))):
    ini = (now().astimezone(TZ) - timedelta(days=max(1, min(dias, 366)))).date().isoformat()
    q = {"teste": {"$ne": True}, "periodo.data": {"$gte": ini}, **({"periodo.produto_id": produto_id} if produto_id else {}), **({"periodo.origem": origem} if origem else {})}
    tot, por_roleta, mapa, fora_h = {"escala": 0, "fora": 0}, {}, [[0] * 24 for _ in range(7)], [0] * 24
    origens = set()
    async for ld in db.leads.find(q, {"_id": 0, "periodo": 1}):
        p = ld["periodo"]
        m = "escala" if p["modo"] == "escala" else "fora"
        tot[m] += 1
        pr = por_roleta.setdefault(p.get("roleta") or "-", {"roleta": p.get("roleta"), "escala": 0, "fora": 0})
        pr[m] += 1
        mapa[p["dia_semana"]][p["hora"]] += 1
        if m == "fora":
            fora_h[p["hora"]] += 1
        origens.add(p.get("origem") or "")
    reps = await db.leads.count_documents({"teste": {"$ne": True}, "$or": [{"foi_represado": True}, {"represado": {"$exists": True}}], "created_at": {"$gte": ini}})
    decs = await db.represados_decisoes.find({"em": {"$gte": ini}}, {"_id": 0}).sort("em", -1).to_list(200)
    durs = [x["represado_min"] async for x in db.leads.find({"teste": {"$ne": True}, "represado_min": {"$exists": True}, "created_at": {"$gte": ini}}, {"_id": 0, "represado_min": 1})]
    return {"desde": ini, "total": tot, "por_roleta": sorted(por_roleta.values(), key=lambda x: -(x["escala"] + x["fora"])), "mapa": mapa,
            "fora_destaque": sorted([{"hora": h, "leads": n} for h, n in enumerate(fora_h) if n], key=lambda x: -x["leads"])[:5],
            "represados": {"quantidade": reps, "tempo_medio_min": round(sum(durs) / len(durs)) if durs else None,
                           "liberados": sum(1 for d in decs if d["acao"] == "liberar"), "mantidos": sum(1 for d in decs if d["acao"] == "continuar"), "decisoes": decs[:20]},
            "origens": sorted(origens - {""})}
