"""Ofertas/trocas de plantão: exclusão automática quando o corretor sai do plantão e exclusão pelos gerentes."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, audit, get_current_user

router = APIRouter()
P = {"_id": 0}
ATIVAS = ("pendente", "aguardando_gerente")
GERENTES = ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
MOTIVO_REMOVIDO = "corretor removido da escala"
APROVADA = "Troca já aprovada – para desfazer, use a edição manual da escala"


def rotulo(t, p=None):
    """'[dd/mm] [turno] no [local]'"""
    if p:
        return f"{p['data'][8:10]}/{p['data'][5:7]} {p.get('periodo_nome') or ''} no {p.get('local_nome') or ''}".replace("  ", " ")
    if t.get("pl_data"):
        return f"{t['pl_data'][8:10]}/{t['pl_data'][5:7]} {t.get('pl_turno') or ''} no {t.get('pl_local') or ''}".replace("  ", " ")
    return t.get("plantao_desc") or "—"


def info_pl(p):
    return {"pl_data": p["data"], "pl_turno": p.get("periodo_nome"), "pl_local": p.get("local_nome"), "escala_id": p.get("escala_id")}


async def _avisar(uids, titulo, msg):
    from routes_escala import avisar
    await avisar(uids, titulo, msg, link="/escala?aba=trocas")


async def _registrar(t, p, motivo, por, status="excluida", extra=None):
    from routes_escala import log
    reg = {"status": status, "excluida_em": iso(), "excluida_motivo": motivo, "excluida_por": (por or {}).get("name") or "Sistema", **(extra or {})}
    await db.escala_trocas.update_one({"id": t["id"]}, {"$set": reg, "$push": {"historico": {"data": iso(), "usuario": reg["excluida_por"], "descricao": f"Oferta excluída – motivo: {motivo}"}}})
    eid = (p or {}).get("escala_id") or t.get("escala_id")
    await log(eid, t["plantao_id"], por, f"Oferta/troca excluída — {t.get('plantao_desc') or rotulo(t, p)} · ofertou: {t['de_nome']} · excluída por: {reg['excluida_por']} · motivo: {motivo}")
    await audit(por, "escala.oferta_excluida", "escala_troca", t["id"], {"motivo": motivo})


async def orfas():
    """Ofertas ativas cujo corretor não está mais no plantão ofertado (ou saiu da escala / foi inativado)."""
    out = []
    for t in await db.escala_trocas.find({"status": {"$in": list(ATIVAS)}, "tipo": {"$ne": "vaga"}}, P).to_list(5000):
        p = await db.plantoes.find_one({"id": t["plantao_id"]}, P)
        u = await db.users.find_one({"id": t["de_id"]}, {"_id": 0, "active": 1})
        e = await db.escalas.find_one({"id": p["escala_id"]}, {"_id": 0, "participantes": 1}) if p else None
        if p and t.get("para_id") and p.get("corretor_id") == t["para_id"]:
            continue  # troca sendo concluída
        if not p:
            motivo = "plantão não existe mais (escala regerada/plantão excluído)"
        elif not u or not u.get("active", True):
            motivo = "corretor inativado/desligado"
        elif p.get("corretor_id") != t["de_id"]:
            motivo = "corretor retirado/substituído do plantão"
        elif e and e.get("participantes") and t["de_id"] not in e["participantes"]:
            motivo = "corretor desmarcado como participante da escala"
        else:
            continue
        out.append((t, p, motivo))
    return out


async def limpar(user=None):
    """Exclui as ofertas órfãs (mantém o registro no histórico) e avisa os interessados."""
    feitas = []
    for t, p, det in await orfas():
        await _registrar(t, p, f"{MOTIVO_REMOVIDO} ({det})", user)
        if t.get("para_id"):
            await _avisar([t["para_id"]], "Oferta de plantão cancelada", f"A oferta do plantão de {rotulo(t, p)} foi cancelada porque {t['de_nome']} não está mais nesse plantão.")
        feitas.append(t["id"])
    return feitas


def _lista(itens):
    return [{"id": t["id"], "tipo": t["tipo"], "plantao": t.get("plantao_desc") or rotulo(t, p), "ofertou": t["de_nome"], "interessado_id": t.get("para_id"),
             "status": t["status"], "criada_em": t.get("created_at"), "motivo": m} for t, p, m in itens]


@router.get("/escala/ofertas-orfas")
async def listar_orfas(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador")
    return _lista(await orfas())


@router.post("/escala/ofertas-orfas/excluir")
async def excluir_orfas(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador")
    return {"excluidas": len(await limpar(user))}


class ExcluirIn(BaseModel):
    motivo: str = ""


@router.post("/escala/trocas/{tid}/excluir")
async def excluir_pelo_gerente(tid: str, body: ExcluirIn, user=Depends(get_current_user)):
    if user["role"] not in GERENTES:
        raise HTTPException(403, "Somente Gerente, Gerente Administrativo/Diretor e Administrador")
    t = await db.escala_trocas.find_one({"id": tid}, P)
    if not t:
        raise HTTPException(404, "Oferta não encontrada")
    if t["status"] == "concluida":
        raise HTTPException(400, APROVADA)
    if t["status"] not in ATIVAS:
        raise HTTPException(400, "Esta oferta não está mais ativa")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da exclusão")
    p = await db.plantoes.find_one({"id": t["plantao_id"]}, P)
    motivo = body.motivo.strip()[:300]
    await _registrar(t, p, motivo, user, extra={"excluida_por_id": user["id"], "excluida_pela_gerencia": True})
    await _avisar([t["de_id"]], "Oferta de plantão excluída", f"Sua oferta do plantão de {rotulo(t, p)} foi excluída por {user['name']}. Motivo: {motivo}")
    if t.get("para_id"):
        await _avisar([t["para_id"]], "Oferta de plantão cancelada", f"A oferta do plantão de {rotulo(t, p)} foi cancelada pela gerência.")
    await db.notifications.update_many({"troca_id": tid}, {"$set": {"read": True, "oferta_excluida": True}})
    return {"ok": True}


async def avisar_gerentes(t, p, user):
    """Nova oferta: aviso NORMAL na central de notificações dos gerentes, com VER e EXCLUIR OFERTA."""
    from core import notify
    from routes_escala import cadeia
    alvo = set(await cadeia(user["id"]))
    alvo |= {u["id"] for u in await db.users.find({"role": {"$in": ["GERENTE_ADM", "DIRETOR", "ADMIN"]}, "active": True}, {"_id": 0, "id": 1}).to_list(100)}
    alvo = [u["id"] for u in await db.users.find({"id": {"$in": list(alvo)}, "role": {"$in": list(GERENTES)}}, {"_id": 0, "id": 1}).to_list(200)]
    if alvo:
        await notify("escala.oferta_nova", "Oferta de plantão", f"{user['name']} ofertou o plantão de {rotulo(t, p)}", extra_users=alvo, admins=False,
                     link=f"/escala?aba=trocas&troca={t['id']}", chave=f"oferta|{t['id']}", extra={"troca_id": t["id"], "acoes": ["ver", "excluir_oferta"] })
