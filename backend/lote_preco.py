"""Lote que volta a Disponível (reserva caiu por prazo, foi cancelada, ou a venda/proposta foi cancelada) passa a valer o
PREÇO DO MÊS, isto é, o da tabela publicada agora para o loteamento. No espelho aparece só o preço atual: o marcador
"antes R$ ..." (preco_anterior) é apagado, para não destacar que o valor mudou."""
from core import db, iso

CAMPOS_PRECO = ("area", "valor_tabela", "desconto_tabela", "valor_final", "planos_impressos")


async def preco_do_mes(lote_id):
    lot = await db.lots.find_one({"id": lote_id}, {"_id": 0, "id": 1, "loteamento_id": 1, "quadra": 1, "lote": 1, "status": 1})
    if not lot or lot.get("status") != "disponivel":
        return None
    t = await db.price_tables.find_one({"loteamento_id": lot["loteamento_id"], "status": "publicada"}, {"_id": 0, "id": 1, "items": 1}, sort=[("published_at", -1)])
    limpar = {"preco_anterior": "", "preco_tabela_id": "", "preco_alterado_em": ""}
    if not t:
        await db.lots.update_one({"id": lote_id}, {"$unset": limpar})
        return None
    it = next((x for x in t.get("items") or [] if str(x.get("quadra")) == str(lot["quadra"]) and str(x.get("lote")) == str(lot["lote"])), None)
    if not it:  # fora da tabela do mês: igual à publicação, não fica Disponível
        await db.lots.update_one({"id": lote_id, "status": "disponivel"}, {"$set": {"status": "indisponivel", "updated_at": iso()}, "$unset": limpar})
        return None
    vals = {k: (it.get(k) or {}) if k == "planos_impressos" else it.get(k) for k in CAMPOS_PRECO}
    vals.update(tabela_id=t["id"], updated_at=iso())
    if (it.get("disponibilidade") or "Disponível").lower() not in ("disponível", "disponivel"):
        vals["status"] = "indisponivel"
    await db.lots.update_one({"id": lote_id, "status": "disponivel"}, {"$set": vals, "$unset": limpar})
    return vals["valor_final"]
