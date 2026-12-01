"""Compara cálculos Botânico/Unique (antes × depois da correção da entrada). Uso: python3 tests/manual/cmp_entrada_botanico.py salvar|comparar"""
import asyncio, json, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
import calc

ARQ = "/app/backend/tests/manual/cmp_entrada_botanico_antes.json"
CASOS = [{}, {"entrada_tipo": "pct", "entrada_valor": "6"}, {"entrada_tipo": "pct", "entrada_valor": "8"}, {"entrada_tipo": "pct", "entrada_valor": "10"},
         {"entrada_tipo": "valor", "entrada_valor": "9000"}, {"parc_loteadora_qtd": 3, "parc_inter_qtd": 4}, {"parc_loteadora_qtd": 6, "parc_inter_qtd": 6},
         {"parc_loteadora_qtd": 7}, {"parc_inter_qtd": 8}, {"parc_loteadora_qtd": -1}, {"parc_loteadora_qtd": ""}, {"desconto_tipo": "valor", "desconto_valor": "1000"},
         {"prazo": 60}, {"prazo": 190}]


def resumo(r):
    e = r.get("entrada") or {}
    return {"valor_final": r.get("valor_final"), "entrada": e.get("total"), "pct": e.get("pct"), "erros": r.get("erros"),
            "partes": [(x["nome"], x["valor"], len(x.get("parcelas") or [])) for x in e.get("partes") or []],
            "planos": [(pl.get("prazo"), pl.get("parcela"), pl.get("total")) for pl in (r.get("planos") or [])][:6] if isinstance(r.get("planos"), list) else str(r.get("planos"))[:200]}


async def main(modo):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    out = {}
    async for l in db.loteamentos.find({"motor": {"$in": ["botanico", "unique"]}, "teste": {"$ne": True}}, {"_id": 0}):
        lots = await db.lots.find({"loteamento_id": l["id"], "teste": {"$ne": True}}, {"_id": 0}).limit(3).to_list(3)
        for lot in lots:
            for i, p in enumerate(CASOS):
                try:
                    r = calc.calcular(l["motor"], {**lot, "_loteadora": None}, l["regras"], {"data_base": "2026-11-30", **p})
                    out[f"{l['motor']}|{l['nome']}|Q{lot.get('quadra')}L{lot.get('lote')}|{i}:{json.dumps(p)}"] = resumo(r)
                except Exception as ex:  # noqa: BLE001
                    out[f"{l['motor']}|{l['nome']}|Q{lot.get('quadra')}L{lot.get('lote')}|{i}:{json.dumps(p)}"] = {"exc": str(ex)}
    if modo == "salvar":
        json.dump(out, open(ARQ, "w"), ensure_ascii=False, default=str)
        print("salvos", len(out))
        return
    antes = json.load(open(ARQ))
    dif = {k: (antes.get(k), json.loads(json.dumps(v, default=str))) for k, v in out.items() if antes.get(k) != json.loads(json.dumps(v, default=str))}
    print("casos", len(out), "diferentes", len(dif))
    for k, (a, b) in dif.items():
        print("\n#", k)
        for c in set((a or {}).keys()) | set(b.keys()):
            if (a or {}).get(c) != b.get(c):
                print(f"   {c}: ANTES {(a or {}).get(c)}  →  DEPOIS {b.get(c)}")
    print("\nUnique diferentes:", sum(1 for k in dif if k.startswith("unique")))

asyncio.run(main(sys.argv[1]))
