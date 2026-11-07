import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db
from routes_loteamentos import _diff


async def main():
    total = 0
    async for l in db.loteamentos.find({}, {"_id": 0}):
        lots = await db.lots.find({"loteamento_id": l["id"]}, {"_id": 0}).to_list(5000)
        if not lots:
            continue
        r = await _diff(l, lots)
        total += len(lots)
        com = sum(1 for x in lots if x.get("planos_impressos"))
        dv = r["divergencias"]
        print(f"{l['nome']}: lotes {len(lots)} (com valores impressos {com}) divergencias {len(dv)} em {len({d['lote'] for d in dv})} lotes")
        por = {}
        for d in dv:
            por.setdefault(d["plano"], []).append(d)
        for pl, ds in por.items():
            gaps = [round(d["calculado"] - d["tabela"], 2) for d in ds]
            print(f"   {pl}: {len(ds)} lotes, diferença calc−tabela de {min(gaps)} a {max(gaps)}; ex. {ds[0]['lote']} tabela {ds[0]['tabela']} calc {ds[0]['calculado']}")
    print("total lotes", total)


asyncio.run(main())
