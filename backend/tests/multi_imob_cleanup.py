# Cleanup for multi-imobiliária tests: removes every non-LUH agency (all are test agencies) and their data + test traces
import os
from pymongo import MongoClient
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
tids = [i["id"] for i in mdb.imobiliarias.find({"id": {"$ne": "luh"}}, {"_id": 0, "id": 1})]
uids = [u["id"] for u in mdb.users.find({"imobiliaria_id": {"$in": tids}}, {"_id": 0, "id": 1})] if tids else []
print("tids", tids, "uids", uids)
tot = {}
for c in mdb.list_collection_names():
    if c == "imobiliarias":
        continue
    n = 0
    if tids:
        n += mdb[c].delete_many({"imobiliaria_id": {"$in": tids}}).deleted_count
    if uids:
        for fld in ("user_id", "actor_id"):
            n += mdb[c].delete_many({fld: {"$in": uids}}).deleted_count
    if n:
        tot[c] = n
if tids:
    tot["imobiliarias"] = mdb.imobiliarias.delete_many({"id": {"$in": tids}}).deleted_count
tot["login_attempts_cad"] = mdb.login_attempts.delete_many({"identifier": {"$regex": "^cad_imob:"}}).deleted_count
tot["notif_cadastro"] = mdb.notifications.delete_many({"event": "imobiliaria.cadastro"}).deleted_count
tot["activities_cadastro"] = mdb.activities.delete_many({"event": "imobiliaria.cadastro"}).deleted_count
tot["audit_imob"] = mdb.audit.delete_many({"action": {"$regex": "^imobiliaria\\."}}).deleted_count
tot["push_fila_cad"] = mdb.push_fila.delete_many({"title": "Nova imobiliária aguardando aprovação"}).deleted_count
tot["test_file_luh"] = mdb.files.delete_many({"filename": "TEST_doc.png"}).deleted_count
print(tot)
