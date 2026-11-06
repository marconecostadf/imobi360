"""Apaga os dados de teste mantendo o ADMINISTRADOR principal e a estrutura (loteamentos reais, regras, configurações)."""
import asyncio
import sys

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/backend/.env")
from core import db  # noqa: E402

ADMIN = "admin@luhimoveis.com.br"
REAIS = {"Residencial Horizontal Botânico", "Condomínio Unique Club Residence One", "Vale do Sol", "Reserva do Vale",
         "Mirante do Vale", "Brisas do Vale", "Vista do Vale", "Casas do Vale"}


async def main():
    admin = await db.users.find_one({"email": ADMIN}, {"_id": 0, "id": 1})
    out = {"users": (await db.users.delete_many({"email": {"$ne": ADMIN}})).deleted_count}
    out["loteamentos"] = (await db.loteamentos.delete_many({"nome": {"$nin": list(REAIS)}})).deleted_count
    reais = [x["id"] for x in await db.loteamentos.find({}, {"_id": 0, "id": 1}).to_list(100)]
    for c in ("lots", "price_tables"):
        out[c] = (await db[c].delete_many({"loteamento_id": {"$nin": reais}})).deleted_count
    await db.lots.update_many({"status": {"$in": ["reservado", "vendido", "bloqueado"]}}, {"$set": {"status": "disponivel"}, "$unset": {"reserva": "", "reserva_tipo": ""}})
    await db.lots.update_many({"status": "disponivel", "tabela_id": None}, {"$set": {"status": "indisponivel"}})
    for c in ("people", "orcamentos", "reservas", "propostas", "imoveis", "notifications", "activities",
              "push_subs", "login_attempts", "password_tokens", "card_envios", "status_checks"):
        out[c] = (await db[c].delete_many({})).deleted_count
    out["audit"] = (await db.audit.delete_many({"action": {"$nin": ["tabela.publicada", "lote.valor_alterado"]}})).deleted_count
    await db.loteamentos.update_many({}, {"$set": {"arquivos": [], "foto_principal_id": None}})
    keep = {s.get(k) for s in await db.settings.find({}, {"_id": 0}).to_list(50) for k in ("logo_id", "file_id")} - {None}
    keep |= {t.get("arquivo_id") for t in await db.price_tables.find({}, {"_id": 0, "arquivo_id": 1}).to_list(500)} - {None}
    out["files"] = (await db.files.delete_many({"id": {"$nin": list(keep)}})).deleted_count
    await db.counters.update_many({}, {"$set": {"seq": 0}})
    await db.users.update_one({"id": admin["id"]}, {"$unset": {"temp_password_hash": "", "temp_expires": ""}})
    print(out)


asyncio.run(main())
