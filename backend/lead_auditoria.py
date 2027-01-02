"""AUDITORIA DOS LEADS (tela Atividades → aba Leads) e RETENÇÃO de 6 meses das atividades.

A trilha de cada lead já mora no próprio lead (`historico`: atribuição, roleta, aceite, transferência,
status, agendamentos, follow-up, primeiro atendimento, vencimento...) e nas `observacoes`. Esta aba junta
tudo numa linha do tempo única, com busca por lead, telefone, corretor, quem fez e o que foi feito.

Recepção pelo corretor: quando o corretor dono abre o lead pela primeira vez depois de recebê-lo
(`visto` False → True), fica registrado "Recebido por ... (aberto X após a atribuição)".

Retenção (pedido do Marcone, 11/12/2026): as atividades só ficam 6 meses. O job apaga do feed
(`activities`) e do log de auditoria (`audit`) o que tem mais de 6 meses, e a aba Leads só mostra os
últimos 6 meses. O histórico dentro da ficha do lead não é apagado (é parte do cadastro do lead).
"""
import asyncio
import re
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends

from core import db, iso, now, logger
from routes_leads import require_any, lead_scope

router = APIRouter()

RETENCAO_DIAS = 180
# históricos de cadastro do usuário (tela de aprovações) moram no audit, mas são do cadastro, não atividade
AUDIT_MANTER = ["usuario.autocadastro_aprovado", "usuario.devolvido", "usuario.autocadastro_recusado", "usuario.cadastro_concluido"]

TIPOS = {  # filtro da aba → palavras na descrição
    "atribuicao": r"atribu|roleta|aceitou|ofert|distribu",
    "recepcao": r"^recebido por|primeiro atendimento",
    "transferencia": r"transferi|reatribu|redistribu|voltou para a roleta|vencid",
    "status": r"status|convertido|reativad|encerrad|descart|perdido",
    "edicao": r"^nome:|^andamento (alterado|desfeito)|dados do lead|telefone|origem|interesse|produto",
    "agenda": r"agend|visita|follow-up|remarc",
    "contato": r"liga|whatsapp|contato|observação|simulação",
}


def limite():
    return iso(now() - timedelta(days=RETENCAO_DIAS))


def duracao(seg):
    seg = int(max(seg, 0))
    if seg < 60:
        return f"{seg}s"
    m = seg // 60
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    if h < 24:
        return f"{h}h{m:02d}"
    d, h = divmod(h, 24)
    return f"{d}d {h}h"


async def registrar_recepcao(ld, user):
    """Chamado quando o corretor dono abre o lead ainda não visto."""
    desc = f"Recebido por {user['name']} (abriu o lead"
    try:
        if ld.get("atribuido_em"):
            desc += f" {duracao((now() - datetime.fromisoformat(ld['atribuido_em'])).total_seconds())} após a atribuição"
    except Exception:
        pass
    desc += ")"
    await db.leads.update_one({"id": ld["id"], "visto": {"$ne": True}},
                              {"$set": {"visto": True, "recebido_em": iso()},
                               "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})


CAMPOS = {"nome": "Nome", "email": "E-mail", "telefone": "Telefone", "tipo_imovel": "Tipo de imóvel"}


def diff_dados(ld, novo):
    """'Nome: A → B; Telefone: x → y' para o histórico da edição do lead."""
    out = []
    for k, rot in CAMPOS.items():
        a, b = (ld.get(k) or ""), (novo.get(k) or "")
        if str(a) != str(b):
            out.append(f"{rot}: {a or '—'} → {b or '—'}")
    pa, pb = (ld.get("produto") or {}), (novo.get("produto") or {})
    if (pa.get("id"), pa.get("imovel_id")) != (pb.get("id"), pb.get("imovel_id")):
        na = " / ".join(x for x in (pa.get("nome"), pa.get("imovel_nome")) if x) or "—"
        nb = " / ".join(x for x in (pb.get("nome"), pb.get("imovel_nome")) if x) or "—"
        out.append(f"Produto: {na} → {nb}")
    return "; ".join(out)


@router.get("/auditoria/leads")
async def auditoria_leads(q: Optional[str] = None, tipo: Optional[str] = None, lead_id: Optional[str] = None,
                          user=Depends(require_any("auditoria.ver", "leads.gerenciar"))):
    escopo = await lead_scope(user)
    desde = limite()
    m_lead = {**escopo, **({"id": lead_id} if lead_id else {})}
    busca = re.escape(q.strip()) if q and q.strip() else None
    dig = re.sub(r"\D", "", q or "")
    obs = {"$map": {"input": {"$ifNull": ["$observacoes", []]}, "in": {"data": "$$this.data", "usuario": "$$this.autor",
                                                                        "descricao": {"$concat": ["Observação: ", {"$ifNull": ["$$this.texto", ""]}]}}}}
    pipe = [{"$match": m_lead},
            {"$project": {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "corretor_nome": 1, "produto": "$produto.nome",
                          "ev": {"$filter": {"input": {"$concatArrays": [{"$ifNull": ["$historico", []]}, obs]}, "cond": {"$gte": ["$$this.data", desde]}}}}},
            {"$unwind": "$ev"},
            {"$project": {"lead_id": "$id", "lead_nome": "$nome", "telefone": 1, "corretor_nome": 1, "produto": 1,
                          "data": "$ev.data", "usuario": "$ev.usuario", "descricao": "$ev.descricao"}}]
    if tipo in TIPOS:
        pipe.append({"$match": {"descricao": {"$regex": TIPOS[tipo], "$options": "i"}}})
    if busca:
        rx = {"$regex": busca, "$options": "i"}
        pipe.append({"$match": {"$or": [{"descricao": rx}, {"usuario": rx}, {"lead_nome": rx}, {"corretor_nome": rx}, {"produto": rx}]
                                + ([{"telefone": {"$regex": dig}}] if len(dig) >= 4 else [])}})
    pipe += [{"$sort": {"data": -1}}, {"$limit": 500}]
    return await db.leads.aggregate(pipe).to_list(500)


async def limpar():
    lim = limite()
    a = await db.activities.delete_many({"created_at": {"$lt": lim}})
    b = await db.audit.delete_many({"created_at": {"$lt": lim}, "action": {"$nin": AUDIT_MANTER}})
    if a.deleted_count or b.deleted_count:
        logger.info(f"retenção 6 meses: {a.deleted_count} atividade(s) e {b.deleted_count} registro(s) de auditoria apagados")
    return {"atividades": a.deleted_count, "auditoria": b.deleted_count}


async def job():
    await asyncio.sleep(120)
    while True:
        try:
            await limpar()
        except Exception as e:
            logger.error(f"retenção atividades: {e}")
        await asyncio.sleep(6 * 3600)
