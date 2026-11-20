# Iter75 cleanup: fake propostas (ALFA/LUH) + signature files, LUH TEST autocadastro, test-agency counters/orc_links, then multi_imob_cleanup + orphans
import os
import subprocess
from pymongo import MongoClient
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
res = {}
for pid in ("TEST_prop_alfa_iter75", "TEST_prop_luh_iter75"):
    p = mdb.propostas.find_one({"id": pid}) or {}
    fids = [a.get("file_id") for a in p.get("assinaturas", []) if a.get("file_id")]
    res[pid] = {"files": mdb.files.delete_many({"id": {"$in": fids}}).deleted_count if fids else 0,
                "files_folder": mdb.files.delete_many({"folder": f"propostas/{pid}"}).deleted_count,
                "audit": mdb.audit.delete_many({"entity_id": pid}).deleted_count,
                "notif": mdb.notifications.delete_many({"link": f"/propostas/{pid}"}).deleted_count,
                "prop": mdb.propostas.delete_one({"id": pid}).deleted_count}
aid = "c9115036-76ff-4b6e-af01-9af14ae19976"
res["luh_auto"] = mdb.autocadastros.delete_one({"id": aid, "imobiliaria_id": "luh"}).deleted_count
res["luh_auto_audit"] = mdb.audit.delete_many({"entity_id": aid}).deleted_count
res["luh_auto_act"] = mdb.activities.delete_many({"entity_id": aid}).deleted_count
tids = [i["id"] for i in mdb.imobiliarias.find({"id": {"$ne": "luh"}}, {"_id": 0, "id": 1})]
oids = [o["id"] for o in mdb.orcamentos.find({"imobiliaria_id": {"$in": tids}}, {"_id": 0, "id": 1})]
res["orc_links"] = mdb.orc_links.delete_many({"orcamento_id": {"$in": oids}}).deleted_count if oids else 0
res["counters"] = mdb.counters.delete_many({"id": {"$in": [f"{c}:{t}" for t in tids for c in ("orcamentos", "propostas")]}}).deleted_count
res["signup_locks"] = mdb.login_attempts.delete_many({"identifier": {"$regex": "^signup:"}}).deleted_count
print(res, "tids", tids, "oids", oids)
print(subprocess.run(["python3", "/app/backend/tests/multi_imob_cleanup.py"], capture_output=True, text=True).stdout)
valid = [i["id"] for i in mdb.imobiliarias.find({}, {"_id": 0, "id": 1})]
orph = {}
for c in mdb.list_collection_names():
    n = mdb[c].delete_many({"imobiliaria_id": {"$exists": True, "$nin": valid + [None]}}).deleted_count
    if n:
        orph[c] = n
print("orphans", orph)
