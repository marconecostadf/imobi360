# Iter71: snapshot/restore loteamentos (Unique, Mirante do Vale, Vale do Sol E1) regras + lots. Usage: python3 iter71_snapshot.py save|restore
import json, os, sys, asyncio
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
LIDS = ["8ccbd960-8fcf-470c-a704-a48252529b7e", "70277624-f6e4-4a4b-b547-4fb64b764fa2", "2d4975fc-84ef-4a11-b881-d081faa54c46"]
F = "/tmp/iter71_snap.json"


async def main(op):
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    if op == "save":
        st = {"lot": {l: await db.loteamentos.find_one({"id": l}, {"_id": 0, "regras": 1, "regras_comissao": 1}) for l in LIDS},
              "lots": await db.lots.find({"loteamento_id": {"$in": LIDS}}, {"_id": 0}).to_list(2000)}
        json.dump(st, open(F, "w"), default=str)
        print("saved", len(st["lots"]))
        return
    st = json.load(open(F))
    for l, v in st["lot"].items():
        s = {k: v[k] for k in ("regras", "regras_comissao") if k in v}
        u = {k: "" for k in ("regras", "regras_comissao") if k not in v}
        await db.loteamentos.update_one({"id": l}, {**({"$set": s} if s else {}), **({"$unset": u} if u else {})})
    n = 0
    for l in st["lots"]:
        if await db.lots.find_one({"id": l["id"]}, {"_id": 0}) != l:
            await db.lots.replace_one({"id": l["id"]}, l)
            n += 1
    print("restored lots", n)


asyncio.run(main(sys.argv[1]))
