"""Cria as subdivisões Etapa 1/Etapa 2 do Vale do Sol com as regras lidas das tabelas de outubro/2026 (idempotente)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, iso, new_id
from calc import DEFAULT_RULES, COMMON_RULES

COMUM = {"taxa_mensal_pct": 0, "entrada_padrao_pct": 5, "entrada_min_pct": 5, "prazo_max": 300, "planos_anuais": [180, 240, 300],
         "coordenacao_pct": 0.5, "indice": "IPCA + juros 6% a.a.", "periodicidade_correcao": "anual (a cada 12 meses)"}
ETAPAS = {
    "Vale do Sol – Etapa 1": {**COMUM, "planos": [24, 120, 180, 240, 300], "previsao_entrega": "180 dias"},
    "Vale do Sol – Etapa 2": {**COMUM, "planos": [24, 48, 120, 180, 240, 300], "previsao_entrega": "24 meses"},
}


async def main():
    pai = await db.loteamentos.find_one({"nome": "Vale do Sol", "parent_id": None}, {"_id": 0})
    for nome, regras in ETAPAS.items():
        ex = await db.loteamentos.find_one({"nome": nome, "parent_id": pai["id"]}, {"_id": 0, "id": 1})
        full = {**COMMON_RULES, **DEFAULT_RULES["padrao"], **{k: v for k, v in pai["regras"].items() if k in COMMON_RULES}, **regras, "regras_versao": 2}
        if ex:
            await db.loteamentos.update_one({"id": ex["id"]}, {"$set": {"regras": full}})
            print("atualizada", nome, ex["id"])
            continue
        d = {k: v for k, v in pai.items() if k not in ("id", "regras", "created_at", "arquivos", "foto_principal_id")}
        d.update({"id": new_id(), "nome": nome, "parent_id": pai["id"], "motor": "padrao", "regras": full,
                  "previsao_entrega": regras["previsao_entrega"], "arquivos": [], "foto_principal_id": None, "created_at": iso()})
        await db.loteamentos.insert_one(d)
        print("criada", nome, d["id"])


asyncio.run(main())
