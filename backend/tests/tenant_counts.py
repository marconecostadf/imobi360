# Multi-imobiliária: snapshot counts per collection (LUH vs others vs missing imobiliaria_id)
import asyncio, os, json, sys
from motor.motor_asyncio import AsyncIOMotorClient
sys.path.insert(0, "/app/backend")
from tenant import GLOBAIS, SETTINGS_GLOBAIS


async def main():
    db = AsyncIOMotorClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
    out = {}
    for c in sorted(await db.list_collection_names()):
        if c in GLOBAIS:
            out[c] = {"global_total": await db[c].count_documents({})}
            continue
        q = {"imobiliaria_id": {"$exists": False}}
        if c == "settings":
            q["id"] = {"$nin": list(SETTINGS_GLOBAIS)}
        out[c] = {"luh": await db[c].count_documents({"imobiliaria_id": "luh"}),
                  "other": await db[c].count_documents({"imobiliaria_id": {"$nin": ["luh", None], "$exists": True}}),
                  "missing": await db[c].count_documents(q)}
    out["_imobiliarias"] = [{k: i.get(k) for k in ("id", "nome", "status")} async for i in db.imobiliarias.find({}, {"_id": 0})]
    print(json.dumps(out, indent=0, default=str))

asyncio.run(main())
