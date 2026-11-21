# Setup/cleanup TESTE_ORC clientes for UI test iter90. Usage: python ui_setup_iter90.py setup|cleanup|show
import os, sys, uuid, json
from pymongo import MongoClient

D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter90_ids.json"
cmd = sys.argv[1]
if cmd == "setup":
    ids = {}
    for k, kw in (("full", {"whatsapp": "61999998888", "email": "teste_orc_full@teste.local"}), ("wa", {"whatsapp": "61988887777"}), ("nada", {})):
        pid = str(uuid.uuid4())
        D.people.insert_one({"id": pid, "nome": f"TESTE_ORC UI {k}", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "historico": [], "created_at": "2026-01-10", **kw})
        ids[k] = pid
    lt = D.loteamentos.find_one({"ativo": {"$ne": False}, "motor": {"$ne": "unique"}}, {"_id": 0, "id": 1, "nome": 1})
    ids["lid"] = lt["id"]
    json.dump(ids, open(F, "w"))
    print(json.dumps(ids))
elif cmd == "show":
    ids = json.load(open(F))
    for k in ("full", "wa", "nada"):
        print(k, D.people.find_one({"id": ids[k]}, {"_id": 0, "whatsapp": 1, "email": 1}))
    for o in D.orcamentos.find({"cliente_id": {"$in": [ids[k] for k in ("full", "wa", "nada")]}}, {"_id": 0, "id": 1, "numero": 1, "cliente_id": 1, "cliente_whatsapp": 1, "cliente_email": 1, "cenarios.resultado.total": 1}):
        print(o)
else:
    ids = json.load(open(F))
    pids = [ids[k] for k in ("full", "wa", "nada")]
    oids = [o["id"] for o in D.orcamentos.find({"cliente_id": {"$in": pids}}, {"id": 1})]
    print("orc_links", D.orc_links.delete_many({"orcamento_id": {"$in": oids}}).deleted_count,
          "orcamentos", D.orcamentos.delete_many({"id": {"$in": oids}}).deleted_count,
          "audit", D.audit.delete_many({"entity_id": {"$in": oids}}).deleted_count,
          "people", D.people.delete_many({"id": {"$in": pids}}).deleted_count)
