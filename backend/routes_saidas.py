# CRM: Descartar (análise do gerente) e painel de saídas (encerrados x descartados); lembrete de recontato dos encerrados
import asyncio
from datetime import datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, get_current_user, require, audit, notify, logger
from routes_leads import get_lead, lead_scope, hist, require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
DECISORES = ("GERENTE", "ADMIN")


def _decisor(user):
    if user["role"] not in DECISORES:
        raise HTTPException(403, "Somente o gerente e o gerente master analisam os leads para descarte")


class DescartarIn(BaseModel):
    motivo: str
    texto: str = ""


@router.post("/crm/leads/{lid}/descartar")
async def descartar(lid: str, body: DescartarIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    from routes_meucrm import crm_cfg
    ld = await get_lead(lid, user)
    cfg = await crm_cfg()
    if body.motivo not in cfg["motivos_descarte"]:
        raise HTTPException(400, "Selecione o motivo do descarte")
    if body.motivo == "Outro" and not body.texto.strip():
        raise HTTPException(400, "Descreva o motivo em 'Outro'")
    d = {"motivo": body.motivo, "texto": body.texto.strip(), "em": iso(), "por_id": user["id"], "por_nome": user["name"],
         "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"), "etapa": ld.get("crm_etapa") or "novo"}
    await db.leads.update_one({"id": lid}, {"$set": {"descarte": d, "descarte_pendente": True, "status": "aguardando_descarte", "corretor_id": None, "corretor_nome": None,
                                                     "oferta": None, "proximo_followup": None},
                                            "$push": {"saidas": {"tipo": "descartados", "motivo": body.motivo, "corretor_id": d["corretor_id"], "corretor_nome": d["corretor_nome"], "em": d["em"]},
                                                      "historico": hist(user, f"Descarte solicitado — motivo: {body.motivo}" + (f" ({d['texto']})" if d["texto"] else "")
                                                                         + f" · corretor: {ld.get('corretor_nome') or '-'}")}})
    from routes_crm import parar_timer
    await parar_timer(lid, user, "descarte")
    await db.agenda.update_many({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}, {"$set": {"status": "cancelado"}})
    await audit(user, "lead.descarte_solicitado", "lead", lid, {"motivo": body.motivo})
    await notify("lead.descarte", "Lead para análise de descarte", f"{user['name']} pediu o descarte de {ld.get('nome')} ({body.motivo}).", actor_id=user["id"], link="/leads-descarte")
    return {"ok": True}


@router.get("/crm/descartes")
async def descartes(user=Depends(require("leads.gerenciar"))):
    _decisor(user)
    f = {"$and": [await lead_scope(user), {"descarte_pendente": True}]}
    return await db.leads.find(f, {"_id": 0, "observacoes": 0}).sort("descarte.em", -1).to_list(2000)


class DecidirIn(BaseModel):
    lead_ids: list
    acao: str
    corretor_id: Optional[str] = None
    roleta: bool = False
    motivo: str = ""
    confirmar_excecao: bool = False


def _anonimizar(ld):
    return "não ser" in ((ld.get("descarte") or {}).get("motivo") or "").lower()


@router.post("/crm/descartes/decidir")
async def decidir(body: DecidirIn, user=Depends(require("leads.gerenciar"))):
    _decisor(user)
    if body.acao not in ("excluir", "encerrar", "reativar"):
        raise HTTPException(400, "Ação inválida")
    if body.acao == "reativar" and len(body.lead_ids) != 1:
        raise HTTPException(400, "Reative um lead por vez")
    if body.acao == "reativar" and not (body.corretor_id or body.roleta):
        raise HTTPException(400, "Escolha o corretor ou envie para a roleta")
    feitos = []
    for lid in body.lead_ids:
        ld = await db.leads.find_one({"id": lid, "descarte_pendente": True, **(await lead_scope(user))}, {"_id": 0})
        if not ld:
            continue
        d = ld.get("descarte") if isinstance(ld.get("descarte"), dict) else {}
        aviso = None
        if body.acao == "excluir":
            anon = _anonimizar(ld)
            await db.leads_excluidos.insert_one({"id": new_id(), "lead_id": lid, "nome": "ANONIMIZADO (LGPD)" if anon else ld.get("nome"), "telefone": None if anon else ld.get("telefone"),
                                                 "motivo": d.get("motivo"), "texto": d.get("texto"), "pedido_por": d.get("por_nome"), "pedido_em": d.get("em"),
                                                 "corretor_id": d.get("corretor_id"), "corretor_nome": d.get("corretor_nome"), "aprovado_por": user["name"], "aprovado_em": iso(), "anonimizado": anon,
                                                 "saidas": [s for s in (ld.get("saidas") or []) if isinstance(s, dict)]})
            await db.leads.delete_one({"id": lid})
            await db.agenda.delete_many({"lead_id": lid}) if anon else None
            aviso = "excluído"
        elif body.acao == "encerrar":
            enc = {"motivo": d.get("motivo") or "-", "texto": d.get("texto") or "", "em": iso(), "por_id": user["id"], "por_nome": user["name"],
                   "corretor_id": d.get("corretor_id"), "corretor_nome": d.get("corretor_nome"), "etapa": d.get("etapa"), "recontatar_em": None, "recontato_avisado": True}
            await db.leads.update_one({"id": lid}, {"$set": {"encerrado": enc, "status": "perdido", "descarte_pendente": False, "descarte.decisao": "encerrado"},
                                                    "$push": {"historico": hist(user, f"Descarte não aprovado → Encerrados – pode contatar (aprovado por {user['name']})")}})
            aviso = "não excluído — foi para Encerrados (pode contatar)"
        else:
            reab = {"descarte_pendente": False, "descarte.decisao": "reativado", "crm_etapa": "novo", "encerrado": None}
            hst = {"historico": hist(user, f"Descarte recusado e lead reativado por {user['name']}" + (f" — {body.motivo}" if body.motivo else ""))}
            if body.roleta:
                from routes_sdr import roleta_do_produto, enviar_para_roleta
                r = await roleta_do_produto((ld.get("produto") or {}).get("id"))
                if not r:
                    raise HTTPException(400, "Nenhuma roleta ativa para o produto; atribua a um corretor")
                await db.leads.update_one({"id": lid}, {"$set": {**reab, "status": "novo"}, "$push": hst})
                await enviar_para_roleta({**ld, "corretor_id": None}, r, user)
            else:
                # valida e atribui ANTES de tirar da lista de descarte (se falhar, o lead continua pendente)
                from routes_leads import atribuir, AtribuirIn
                await atribuir(AtribuirIn(lead_ids=[lid], corretor_id=body.corretor_id, confirmar_excecao=body.confirmar_excecao, motivo=body.motivo), user)
                await db.leads.update_one({"id": lid}, {"$set": {**reab, "status": "atribuido"}, "$push": hst})
            aviso = "reativado e atribuído"
        await audit(user, f"lead.descarte_{body.acao}", "lead", lid, {"motivo": d.get("motivo"), "pedido_por": d.get("por_nome")})
        if d.get("por_id") and d["por_id"] != user["id"]:
            await notify("lead.descarte_decisao", "Decisão sobre o descarte", ("O lead que você pediu para descartar" if body.acao == "excluir" and _anonimizar(ld) else f"O lead {ld.get('nome')}, que você pediu para descartar,") + f" foi {aviso} por {user['name']}.",
                         extra_users=[d["por_id"]], admins=False, link="/meu-crm")
        feitos.append(lid)
    return {"ok": True, "feitos": len(feitos)}


@router.get("/crm/saidas-painel")
async def saidas_painel(de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require("leads.gerenciar"))):
    sc = await lead_scope(user)
    rows = {}

    def add(cid, nome, tipo, motivo):
        r = rows.setdefault(cid or "-", {"corretor_nome": nome or "—", "encerrados": 0, "descartados": 0, "motivos_encerramento": {}, "motivos_descarte": {}})
        r[tipo] += 1
        k = "motivos_encerramento" if tipo == "encerrados" else "motivos_descarte"
        r[k][motivo or "-"] = r[k].get(motivo or "-", 0) + 1
    def no_periodo(em):
        return (not de or (em or "") >= de) and (not ate or (em or "")[:10] <= ate)
    # histórico de saídas (sobrevive à reativação); leads antigos sem histórico contam pelo encerramento/descarte atual
    async for x in db.leads.find({"$and": [sc, {"$or": [{"saidas.0": {"$exists": True}}, {"encerrado": {"$type": "object"}}, {"descarte": {"$type": "object"}}]}]},
                                 {"_id": 0, "saidas": 1, "encerrado": 1, "descarte": 1}):
        ss = [s for s in (x.get("saidas") or []) if isinstance(s, dict)]
        if not ss:
            ss = [{**x[k], "tipo": t} for k, t in (("encerrado", "encerrados"), ("descarte", "descartados")) if isinstance(x.get(k), dict)]
        for e in ss:
            if no_periodo(e.get("em")):
                add(e.get("corretor_id"), e.get("corretor_nome"), e["tipo"], e.get("motivo"))
    async for x in db.leads_excluidos.find({}, {"_id": 0}):
        for e in (x.get("saidas") or [{"tipo": "descartados", "motivo": x.get("motivo"), "corretor_id": x.get("corretor_id"), "corretor_nome": x.get("corretor_nome"), "em": x.get("pedido_em")}]):
            if no_periodo(e.get("em")):
                add(e.get("corretor_id"), e.get("corretor_nome"), e.get("tipo") or "descartados", e.get("motivo"))
    return sorted(rows.values(), key=lambda r: r["corretor_nome"])


async def recontatos():
    hoje = datetime.now(TZ).date().isoformat()
    async for ld in db.leads.find({"encerrado.recontatar_em": {"$ne": None, "$lte": hoje}, "encerrado.recontato_avisado": False}, {"_id": 0, "id": 1, "nome": 1, "encerrado": 1, "created_by": 1}):
        r = await db.leads.update_one({"id": ld["id"], "encerrado.recontato_avisado": False}, {"$set": {"encerrado.recontato_avisado": True}})
        if r.modified_count:
            await notify("lead.recontato", "Recontatar lead encerrado", f"Hoje é o dia sugerido para recontatar {ld.get('nome')} (encerrado: {ld['encerrado'].get('motivo')}).",
                         actor_id=ld["encerrado"].get("corretor_id"), link="/meu-crm?aba=encerrados")


async def recontato_job():
    while True:
        try:
            await recontatos()
            from lead_reentrada import pendentes_tick
            await pendentes_tick()
        except Exception as e:
            logger.warning(f"recontato_job: {e}")
        await asyncio.sleep(1800)


@router.get("/crm/motivos")
async def motivos(user=Depends(get_current_user)):
    from routes_meucrm import crm_cfg
    c = await crm_cfg()
    return {"encerramento": c["motivos"], "descarte": c["motivos_descarte"]}
