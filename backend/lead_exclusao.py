"""Exclusão definitiva de leads (somente ADMINISTRADOR) com cascata de tudo o que está ligado ao lead."""
import logging
from zoneinfo import ZoneInfo
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, get_current_user, audit, notify

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
logger = logging.getLogger("central")
MOTIVOS = ("Lead duplicado", "Teste", "Spam / número inválido", "Cadastro indevido", "Outro")


def _admin(user):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o ADMINISTRADOR pode excluir leads")


def _rx(lid):
    return {"$regex": lid}


async def _alvos(ld):
    """Ids de tudo o que está ligado ao lead (cliente opcional)."""
    lid = ld["id"]
    cli_ids = list({x for x in [ld.get("cliente_id")] if x} | {p["id"] async for p in db.people.find({"lead_id": lid}, {"_id": 0, "id": 1})})
    sols = [s["id"] async for s in db.solicitacoes.find({"lead_id": lid}, {"_id": 0, "id": 1})]
    orcs = [o["id"] async for o in db.orcamentos.find({"$or": [{"lead_id": lid}, {"solicitacao_id": {"$in": sols}}]}, {"_id": 0, "id": 1})]
    props = await db.propostas.find({"cliente_id": {"$in": cli_ids}}, {"_id": 0}).to_list(200) if cli_ids else []
    return lid, cli_ids, sols, orcs, props


async def _preview(ld):
    lid, cli_ids, sols, orcs, props = await _alvos(ld)
    pids = [p["id"] for p in props]
    parc = await db.fin_parcelas.find({"venda_id": {"$in": pids}}, {"_id": 0}).to_list(2000) if pids else []
    coms = await db.comissoes.find({"venda_id": {"$in": pids}}, {"_id": 0}).to_list(2000) if pids else []
    cont = {
        "acompanhamentos": await db.crm_followups.count_documents({"lead_id": lid}) + len([h for h in (ld.get("historico") or [])]),
        "anotacoes": len(ld.get("observacoes") or []) if isinstance(ld.get("observacoes"), list) else (1 if ld.get("observacoes") else 0),
        "agenda": await db.agenda.count_documents({"lead_id": lid}),
        "visitas_agendadas": await db.agenda.count_documents({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}),
        "solicitacoes_orcamento": len(sols), "orcamentos": len(orcs),
        "links_orcamento": await db.orc_links.count_documents({"orcamento_id": {"$in": orcs}}) if orcs else 0,
        "autocadastros": await db.autocadastros.count_documents({"lead_id": lid}),
        "notificacoes": await db.notifications.count_documents({"link": _rx(lid)}),
    }
    vendas = [{"id": p["id"], "numero": p.get("numero"), "venda": bool(p.get("venda")), "status": p.get("status"), "produto": (p.get("loteamento") or {}).get("nome"),
               "quadra": (p.get("lote") or {}).get("quadra"), "lote": (p.get("lote") or {}).get("lote"), "valor": (p.get("lote") or {}).get("valor_final"),
               "data": p.get("venda_em") or p.get("created_at")} for p in props]
    pagas = [c for c in coms if c.get("status") == "paga"]
    return {"lead": {"id": lid, "nome": ld.get("nome"), "telefone": ld.get("telefone"), "corretor_nome": ld.get("corretor_nome")},
            "contagem": cont, "clientes": [{"id": p["id"], "nome": p.get("nome")} async for p in db.people.find({"id": {"$in": cli_ids}}, {"_id": 0, "id": 1, "nome": 1})],
            "propostas": vendas,
            "boletos": {"qtd": len(parc), "abertos": len([x for x in parc if x.get("status") in ("boleto_gerado", "vencido", "previsto", "pendente")]),
                        "pagos": len([x for x in parc if x.get("status") == "pago"]), "valor": round(sum(x.get("valor") or 0 for x in parc), 2)},
            "comissoes": {"qtd": len(coms), "valor": round(sum(c.get("valor") or 0 for c in coms), 2), "em_lote": len([c for c in coms if c.get("lote_id")]),
                          "pagas": [{"pessoa": c.get("pessoa_nome"), "funcao": c.get("funcao"), "valor": c.get("valor")} for c in pagas],
                          "pagas_valor": round(sum(c.get("valor") or 0 for c in pagas), 2)},
            "tem_venda": bool(props)}


class PreviewIn(BaseModel):
    lead_ids: list


@router.post("/leads/exclusao/preview")
async def preview(body: PreviewIn, user=Depends(get_current_user)):
    _admin(user)
    out = []
    for lid in body.lead_ids[:500]:
        ld = await db.leads.find_one({"id": lid}, {"_id": 0})
        if ld:
            out.append(await _preview(ld))
    return out


class ExcluirIn(BaseModel):
    lead_ids: list
    motivo: str
    motivo_texto: str = ""
    excluir_cliente: bool = False
    confirmacao: Optional[str] = None


async def _cancelar_asaas(parc):
    from routes_financeiro import asaas
    ok, falhas = [], []
    for pc in parc:
        if pc.get("asaas_id") and pc.get("status") in ("boleto_gerado", "vencido", "pendente"):
            try:
                await asaas("DELETE", f"/payments/{pc['asaas_id']}")
                ok.append(pc["asaas_id"])
            except HTTPException as e:
                falhas.append({"asaas_id": pc["asaas_id"], "erro": str(e.detail)[:200]})
    return ok, falhas


async def excluir_um(ld, body, user):
    pv = await _preview(ld)
    lid, cli_ids, sols, orcs, props = await _alvos(ld)
    pids = [p["id"] for p in props]
    apagados = dict(pv["contagem"])
    venda_log = None
    if props:
        parc = await db.fin_parcelas.find({"venda_id": {"$in": pids}}, {"_id": 0}).to_list(2000)
        coms = await db.comissoes.find({"venda_id": {"$in": pids}}, {"_id": 0, "id": 1}).to_list(2000)
        cancelados, falhas = await _cancelar_asaas(parc)
        com_ids = [c["id"] for c in coms]
        await db.lotes.update_many({"comissao_ids": {"$in": com_ids}}, {"$pull": {"comissao_ids": {"$in": com_ids}}}) if com_ids else None
        for p in props:
            if (p.get("lote") or {}).get("id"):
                await db.lots.update_one({"id": p["lote"]["id"], **({"reserva_id": p["reserva_id"]} if p.get("reserva_id") else {})}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
                from lote_preco import preco_do_mes
                await preco_do_mes(p["lote"]["id"])
        files = [d.get("id") or d.get("file_id") for p in props for d in (p.get("documentos") or []) if isinstance(d, dict)]
        apagados.update(propostas=len(props), boletos=len(parc), comissoes=len(com_ids),
                        reservas=(await db.reservas.delete_many({"$or": [{"proposta_id": {"$in": pids}}, {"id": {"$in": [p.get("reserva_id") for p in props if p.get("reserva_id")]}}]})).deleted_count,
                        documentos_venda=(await db.files.delete_many({"id": {"$in": [f for f in files if f]}})).deleted_count if files else 0)
        await db.fin_parcelas.delete_many({"venda_id": {"$in": pids}})
        await db.comissoes.delete_many({"venda_id": {"$in": pids}})
        await db.propostas.delete_many({"id": {"$in": pids}})
        venda_log = {"propostas": pv["propostas"], "boletos_cancelados_asaas": cancelados, "falhas_asaas": falhas, "comissoes_excluidas": pv["comissoes"]}
        for p in props:
            txt = f"A venda do lead {ld.get('nome')} – {(p.get('loteamento') or {}).get('nome')}, quadra {(p.get('lote') or {}).get('quadra')}/lote {(p.get('lote') or {}).get('lote')} foi excluída pela administração."
            fin = [u["id"] async for u in db.users.find({"role": "FINANCEIRO", "active": True}, {"_id": 0, "id": 1})]
            dest = [x for x in fin + [p.get("corretor_id"), (p.get("gerente") or {}).get("id")] if x]
            await notify("venda.excluida", "Venda excluída", txt, None, extra_users=dest, admins=False, link="/minhas-vendas")
    # agenda: avisa o corretor das visitas canceladas
    vis = await db.agenda.find({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}, {"_id": 0, "corretor_id": 1, "inicio": 1}).to_list(100)
    await db.agenda.delete_many({"lead_id": lid})
    await db.crm_followups.delete_many({"lead_id": lid})
    await db.cadencia_regs.delete_many({"lead_id": lid})
    await db.solicitacoes.delete_many({"id": {"$in": sols}})
    if orcs:
        await db.orc_links.delete_many({"orcamento_id": {"$in": orcs}})
        await db.orcamentos.delete_many({"id": {"$in": orcs}})
    await db.autocadastros.delete_many({"lead_id": lid})
    for c in ("notifications", "push_fila", "activities", "mensagens"):
        await db[c].delete_many({"link": _rx(lid)})
    if cli_ids:
        if body.excluir_cliente:
            docs = [d.get("id") async for p in db.people.find({"id": {"$in": cli_ids}}, {"_id": 0, "documentos": 1}) for d in (p.get("documentos") or []) if isinstance(d, dict)]
            await db.files.delete_many({"id": {"$in": [d for d in docs if d]}})
            await db.card_envios.delete_many({"cliente_id": {"$in": cli_ids}})
            await db.orcamentos.delete_many({"cliente_id": {"$in": cli_ids}})
            for c in ("notifications", "push_fila", "activities"):
                for cid in cli_ids:
                    await db[c].delete_many({"link": _rx(cid)})
            apagados["clientes"] = (await db.people.delete_many({"id": {"$in": cli_ids}})).deleted_count
        else:
            await db.people.update_many({"id": {"$in": cli_ids}}, {"$unset": {"lead_id": ""}, "$push": {"historico": {"data": iso(), "tipo": "lead", "descricao": "Lead vinculado excluído pela administração (cliente mantido)", "usuario": user["name"]}}})
    await db.leads.delete_one({"id": lid})
    for v in vis:
        if v.get("corretor_id"):
            from datetime import datetime
            try:
                quando = datetime.fromisoformat(v["inicio"]).astimezone(TZ).strftime("%d/%m/%Y %H:%M")
            except (ValueError, TypeError):
                quando = v.get("inicio") or ""
            await notify("lead.excluido", "Visita cancelada", f"O lead {ld.get('nome')} foi excluído pela administração e a visita de {quando} foi cancelada.",
                         None, extra_users=[v["corretor_id"]], admins=False, link="/agenda")
    log = {"id": new_id(), "tipo": "exclusao_admin", "lead_id": lid, "nome": ld.get("nome"), "telefone": ld.get("telefone"), "corretor_id": ld.get("corretor_id"),
           "corretor_nome": ld.get("corretor_nome"), "motivo": body.motivo, "texto": body.motivo_texto, "excluido_por": user["name"], "excluido_por_id": user["id"],
           "excluido_em": iso(), "aprovado_por": user["name"], "aprovado_em": iso(), "apagados": apagados, "cliente_excluido": bool(cli_ids and body.excluir_cliente),
           "venda": venda_log, "saidas": [s for s in (ld.get("saidas") or []) if isinstance(s, dict)]}
    await db.leads_excluidos.insert_one(dict(log))
    await audit(user, "lead.excluido_admin", "lead", lid, {"motivo": body.motivo, "apagados": apagados, "venda": bool(venda_log)})
    return log


@router.post("/leads/excluir")
async def excluir(body: ExcluirIn, user=Depends(get_current_user)):
    _admin(user)
    if body.motivo not in MOTIVOS:
        raise HTTPException(400, "Escolha o motivo da exclusão")
    if body.motivo == "Outro" and not body.motivo_texto.strip():
        raise HTTPException(400, "Descreva o motivo")
    lds = [x for x in [await db.leads.find_one({"id": i}, {"_id": 0}) for i in body.lead_ids[:500]] if x]
    if not lds:
        raise HTTPException(404, "Lead não encontrado")
    pvs = [await _preview(x) for x in lds]
    if any(p["tem_venda"] for p in pvs) and (body.confirmacao or "").strip().upper() != "EXCLUIR":
        raise HTTPException(400, {"code": "confirmar_venda", "message": "Este lead possui VENDA/PROPOSTA vinculada: digite EXCLUIR para prosseguir."})
    res = [await excluir_um(x, body, user) for x in lds]
    return {"ok": True, "excluidos": len(res), "apagados": [r["apagados"] for r in res]}


@router.get("/lead-exclusoes/log")
async def log(user=Depends(get_current_user)):
    _admin(user)
    return await db.leads_excluidos.find({"tipo": "exclusao_admin"}, {"_id": 0}).sort("excluido_em", -1).to_list(500)
