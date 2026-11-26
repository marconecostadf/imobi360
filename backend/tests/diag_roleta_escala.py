"""Diagnóstico (somente leitura sobre dados reais; cópias de TESTE em imobiliária isolada): crítica "LIGAR À ESCALA" × escala publicada 01/12–31/12."""
import asyncio, os, sys
from datetime import date, datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, roleta_escala as res
from routes_sdr import produtos

db = core.db
TEN, P = "test_diag_escala", "TEST_DG_"


async def main():
    tenant.definir(tenant.LUH)
    prods = {p["id"]: p["nome"] for p in await produtos()}
    uni = next((l for l in await db.plantao_locais.find({}, {"_id": 0}).to_list(50) if "UNIQUE" in l["nome"].upper()), None)
    pid = uni["empreendimento_id"]
    print("REAL preview – produto Unique:", pid, prods.get(pid), "| local:", uni["id"], uni["nome"], "| empreendimento_id do local:", uni.get("empreendimento_id"))
    tenant.definir(TEN)
    try:
        await db.plantao_locais.insert_one({**{k: uni[k] for k in ("nome", "tipo", "periodos", "dias") if k in uni}, "id": f"{P}local_unique", "empreendimento_id": pid, "ativo": True})
        esc = {"id": f"{P}esc_unique_dez", "nome": "Escala UNIQUE dezembro", "status": "publicada", "inicio": "2026-12-01", "fim": "2026-12-31", "local_ids": [f"{P}local_unique"],
               "publicada_em": "2026-11-25T18:00:00-03:00", "copia_id": None}
        await db.escalas.insert_one(dict(esc))
        casos = [("26/11 10:00 (dia do relato)", date(2026, 11, 26)), ("26/11 22:00 BRT (já é 27/11 01:00 UTC)", datetime(2026, 11, 26, 22, tzinfo=ZoneInfo("America/Sao_Paulo")).date()),
                 ("30/11", date(2026, 11, 30)), ("01/12 (início da escala)", date(2026, 12, 1))]
        for rot, hoje in casos:
            for modo, locais in (("locais do produto (vazio)", []), ("local marcado", [f"{P}local_unique"])):
                v = await res.verificar(pid, prods.get(pid), locais, hoje=hoje)
                print(f"{rot:<42} | {modo:<26} | ok={v['ok']} | {v['mensagem']}")
        ids = [f"{P}local_unique"]
        hoje = "2026-11-26"
        q = {"local_ids": {"$in": ids}, "inicio": {"$lte": hoje}, "fim": {"$gte": hoje}}
        print("\nCONSULTA EXATA da crítica (roleta_escala.verificar):\n  1) plantao_locais.find({'empreendimento_id': '%s'}) → locais %s\n  2) escalas.find(%s) e depois status == 'publicada'" % (pid, ids, q))
        print("  resultado:", await db.escalas.count_documents(q), "escala(s); sem o filtro de data:", await db.escalas.count_documents({"local_ids": {"$in": ids}}))
        print("\nLADO A LADO")
        for campo, crit, e in (("produto", f"{pid} ({prods.get(pid)})", f"via local {uni['nome']} → empreendimento_id {pid}"), ("local", ids, esc["local_ids"]),
                               ("status", "publicada", esc["status"]), ("data", f"inicio <= {hoje} <= fim (precisa cobrir HOJE)", f"{esc['inicio']} a {esc['fim']}"),
                               ("fuso", "datetime.now(America/Sao_Paulo).date()", "datas sem hora (AAAA-MM-DD)"), ("coleção", "escalas", "escalas")):
            bate = "NÃO BATE" if campo == "data" else "bate"
            print(f"  {campo:<8} | crítica: {str(crit):<52} | escala: {str(e):<45} | {bate}")
    finally:
        print("limpeza:", (await db.plantao_locais.delete_many({"id": {"$regex": f"^{P}"}})).deleted_count, (await db.escalas.delete_many({"id": {"$regex": f"^{P}"}})).deleted_count)
        tenant.definir(tenant.LUH)

asyncio.run(main())
