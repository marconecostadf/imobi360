"""ETAPA 3 – escala gerada com 1 vaga e depois o local muda para 2 (rascunho e publicada). Só dados TEST; apaga tudo."""
import asyncio, os, sys
from collections import Counter
import requests
sys.path.insert(0, "/app/backend")
from core import db

API = os.environ["API"].rstrip("/") + "/api"
H = {"Authorization": "Bearer " + os.environ["T"]}


async def cenario(publicar):
    real = await db.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
    p = {k: v for k, v in real["periodos"][0].items() if k != "id"} | {"vagas": 1}
    body = {k: real[k] for k in ("tipo", "empreendimento_id", "dias", "ativo")} | {"nome": f"TEST BOT 1→2 {'PUB' if publicar else 'RASC'}", "prioridade": 99, "periodos": [p], "qtd": {}}
    lid = requests.post(API + "/plantao-locais", headers=H, json=body).json()["id"]
    eid, ids = None, []
    try:
        g = {"inicio": "2026-12-01", "fim": "2026-12-05", "local_ids": [lid], "nome": "TEST 1→2"}
        eid = requests.post(API + "/escalas/gerar", headers=H, json=g).json()["id"]
        if publicar:
            await db.escalas.update_one({"id": eid}, {"$set": {"status": "publicada"}})  # sem avisar corretores reais
        antes = Counter(x["data"] for x in await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100))
        loc = next(x for x in requests.get(API + "/plantao-locais", headers=H).json() if x["id"] == lid)
        loc["periodos"][0]["vagas"] = 2
        r = requests.put(API + f"/plantao-locais/{lid}", headers=H, json={k: loc[k] for k in ("nome", "tipo", "empreendimento_id", "dias", "periodos", "ativo", "prioridade", "qtd")})
        copia = await db.escalas.find_one({"origem_id": eid, "status": "alteracao"}, {"_id": 0, "id": 1})
        alvo = copia["id"] if copia else eid
        ids = [eid] + ([copia["id"]] if copia else [])
        pls = requests.get(API + f"/escalas/{alvo}", headers=H).json()["plantoes"]
        orig = await db.plantoes.count_documents({"escala_id": eid})
        print(f"\n== {'PUBLICADA' if publicar else 'RASCUNHO'}: antes {dict(antes)} | local → 2 vagas ({r.status_code})"
              + (f" | publicada intacta: {orig} plantões; alterações pendentes criadas: {copia['id'][:8]}" if copia else ""))
        for d in sorted({x["data"] for x in pls}):
            ds = [x for x in pls if x["data"] == d]
            print(f"   {d}: necessário {ds[0]['necessario']} | {[x['corretor_nome'] or 'VAGA ABERTA – ' + (x.get('vaga_completada') or '') for x in ds]}")
        if publicar:
            n = await db.notifications.count_documents({"event": "escala.vagas_pendentes"})
            print("   aviso aos gestores (escala.vagas_pendentes):", n)
            await db.notifications.delete_many({"event": "escala.vagas_pendentes"})
            a = requests.post(API + f"/escalas/{copia['id']}/aplicar", headers=H, json={"confirmar": True, "motivo": "TEST"})
            depois = Counter(x["data"] for x in await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100))
            print("   após o Gerente Adm aplicar:", a.status_code, dict(depois))
    finally:
        for e in ids:
            for c in ("plantoes", "escala_log", "escala_snapshots"):
                await db[c].delete_many({"escala_id": e})
            await db.escalas.delete_one({"id": e})
        await db.plantao_locais.delete_one({"id": lid})


async def main():
    await cenario(False)
    await cenario(True)
    print("limpo: escalas", await db.escalas.count_documents({}), "locais", await db.plantao_locais.count_documents({}), "plantoes", await db.plantoes.count_documents({}))


asyncio.run(main())
