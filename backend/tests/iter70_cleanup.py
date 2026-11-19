# Iter70 cleanup: delete TEST propostas/people/reservas/fin/comissoes/notifications/files/users; restore company, loteamento, lots, counter; reset modelos_doc
import json, os, asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
LID = "99475aa1-0ad1-428f-8839-e565634a9fc1"


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    snap = json.load(open("/tmp/iter70_snap.json"))
    S = json.load(open("/tmp/iter70.json"))
    uids = [S["ger"]["id"], S["cor"]["id"]]
    pids = [p["id"] for p in await db.propostas.find({"corretor_id": {"$in": uids}}, {"_id": 0, "id": 1}).to_list(100)]
    print("propostas", pids)
    files = []
    for p in await db.propostas.find({"id": {"$in": pids}}, {"_id": 0, "documentos": 1, "assinaturas": 1}).to_list(100):
        files += [d.get("file_id") for d in p.get("documentos") or []] + [a.get("file_id") for a in p.get("assinaturas") or []]
    files = [f for f in files if f]
    for coll in ("files", "fs.files"):
        if coll in await db.list_collection_names():
            print(coll, (await db[coll].delete_many({"id": {"$in": files}})).deleted_count)
    print("file meta by folder", [(c, (await db[c].delete_many({"folder": {"$in": [f"propostas/{p}" for p in pids]}})).deleted_count) for c in ("files",)])
    print("fin_parcelas", (await db.fin_parcelas.delete_many({"venda_id": {"$in": pids}})).deleted_count)
    print("comissoes", (await db.comissoes.delete_many({"venda_id": {"$in": pids}})).deleted_count)
    print("reservas", (await db.reservas.delete_many({"proposta_id": {"$in": pids}})).deleted_count)
    print("propostas", (await db.propostas.delete_many({"id": {"$in": pids}})).deleted_count)
    print("people", (await db.people.delete_many({"id": {"$in": [S["cli_cj"], S["cli_sol"]]}})).deleted_count)
    print("notifications", (await db.notifications.delete_many({"id": {"$nin": snap["notif_ids"]}, "$or": [{"message": {"$regex": "TEST_I70"}}, {"title": {"$regex": "TEST_I70"}}, {"link": {"$in": [f"/propostas/{p}" for p in pids]}}, {"user_id": {"$in": uids}}]})).deleted_count)
    for c in ("sessions", "sessoes", "sessoes_hist", "refresh_tokens"):
        if c in await db.list_collection_names():
            await db[c].delete_many({"user_id": {"$in": uids}})
    print("users", (await db.users.delete_many({"id": {"$in": uids}})).deleted_count)
    await db.settings.replace_one({"id": "company"}, snap["company"])
    lt = snap["lot"]
    s = {k: lt.get(k) for k in ("cidade", "coligada", "uf", "regras", "regras_comissao")}
    u = {k: "" for k in ("foro_cidade", "foro_uf") if k not in lt}
    await db.loteamentos.update_one({"id": LID}, {"$set": s, **({"$unset": u} if u else {})})
    for l in snap["lots"]:
        cur = await db.lots.find_one({"id": l["id"]}, {"_id": 0})
        if cur != l:
            print("restore lot", l["quadra"], l["lote"])
            await db.lots.replace_one({"id": l["id"]}, l)
    await db.counters.replace_one({"id": "propostas"}, snap["counter"])
    print("modelos", (await db.settings.delete_many({"id": {"$in": ["modelo_doc_precontrato_botanico_verso", "modelo_doc_contrato_corretagem"]}})).deleted_count)


asyncio.run(main())
