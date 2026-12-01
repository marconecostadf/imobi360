"""ORÇAMENTOS: exclusão automática 5 DIAS DEPOIS DE VENCER (passou da validade) ou, na hora, quando VIRA VENDA
(a proposta feita a partir dele foi aprovada e emitida).

A exclusão tira o orçamento de todas as telas, listas e links (inclusive o link/PDF público do cliente),
mas o registro fica no banco marcado como excluído, para não quebrar o que depende dele: a venda guarda
o orcamento_id (Painel do Diretor liga venda → lead por ele) e as métricas de follow-up, rodada e
abertura de links contam orçamentos já feitos.

Não é excluído (ainda) o orçamento usado por uma proposta em andamento (aguardando aprovação ou em
ajuste): o corretor pode precisar recalculá-lo (Editar → Salvar) para reenviar a proposta.
"""
import asyncio
from datetime import timedelta

from core import db, iso, now, logger

PRAZO_VENCIDO_DIAS = 5  # o orçamento vencido ainda fica 5 dias na tela (dá para recalcular) antes de ser excluído
ATIVO = {"excluido": {"$ne": True}}
PROPOSTA_EM_ANDAMENTO = ("aguardando_aprovacao", "em_ajuste")
MOTIVOS = {"vencido": f"excluído automaticamente: vencido há mais de {PRAZO_VENCIDO_DIAS} dias", "venda": "excluído automaticamente: orçamento virou venda"}


async def _em_andamento():
    return set(await db.propostas.distinct("orcamento_id", {"status": {"$in": list(PROPOSTA_EM_ANDAMENTO)}, "excluida": {"$ne": True}})) - {None, ""}


async def _excluir(ids, motivo):
    ids = [i for i in ids if i]
    if not ids:
        return 0
    agora = iso()
    r = await db.orcamentos.update_many({"id": {"$in": ids}, **ATIVO},
                                        {"$set": {"excluido": True, "excluido_em": agora, "excluido_motivo": motivo},
                                         "$push": {"historico": {"data": agora, "usuario": "Sistema", "acao": MOTIVOS[motivo]}}})
    return r.modified_count


async def por_venda(orcamento_id):
    """Chamado na aprovação/emissão da proposta (venda): exclui na hora o orçamento que a originou."""
    if not orcamento_id or orcamento_id in await _em_andamento():
        return 0
    return await _excluir([orcamento_id], "venda")


async def limpar():
    """Varre a imobiliária atual: orçamentos que viraram venda e orçamentos vencidos há mais de 5 dias."""
    andamento = await _em_andamento()
    vendidos = set(await db.propostas.distinct("orcamento_id", {"venda": True, "status": {"$ne": "cancelada"}, "excluida": {"$ne": True}})) - {None, ""} - andamento
    n_venda = await _excluir(list(vendidos), "venda")
    vencidos = [o["id"] async for o in db.orcamentos.find({"validade": {"$lt": iso(now() - timedelta(days=PRAZO_VENCIDO_DIAS))}, **ATIVO}, {"_id": 0, "id": 1}) if o["id"] not in andamento]
    n_venc = await _excluir(vencidos, "vencido")
    if n_venda or n_venc:
        logger.info(f"orçamentos excluídos automaticamente: {n_venc} vencido(s), {n_venda} que viraram venda")
    return {"vencidos": n_venc, "venda": n_venda}


async def job():
    while True:
        try:
            await limpar()
        except Exception as e:
            logger.error(f"orc_limpeza: {e}")
        await asyncio.sleep(600)
