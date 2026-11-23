"""Setup/cleanup TEST leads (owned by admin) for iter105 UI test. usage: python ui_setup_iter105.py setup|cleanup"""
import os, sys, uuid, json
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient

DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter105_ui.json"

if sys.argv[1] == "setup":
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    seq = DB.settings.find_one({"id": "followup_padrao"})["sequencias"][0]
    now = datetime.now(timezone.utc)
    ids = []
    for i, fu in enumerate((False, True)):
        lid = str(uuid.uuid4())
        d = {"id": lid, "nome": f"TEST_FU105UI Lead {i}", "telefone": "61999990000", "corretor_id": adm["id"], "corretor_nome": adm["name"], "status": "em_atendimento",
             "crm_etapa": "novo", "imobiliaria_id": "luh", "created_at": now.isoformat(), "historico": [], "origem": "TEST_ORIGEM", "termometro": {"valor": "morno"}}
        if fu:
            prev = (now - timedelta(hours=2)).isoformat()
            d.update({"fu_padrao": {"ativo": True, "etapa_n": 1, "seq_id": seq["id"], "etapa_id": seq["etapas"][0]["id"], "canal": "whatsapp", "previsto": prev, "idx": 0},
                      "proximo_followup": prev, "fu_origem": "padrao"})
        DB.leads.insert_one(d)
        ids.append(lid)
    json.dump({"leads": ids, "t0": now.isoformat(), "admin": adm["id"]}, open(F, "w"))
    print(ids)
else:
    s = json.load(open(F))
    L = s["leads"]
    for c in ("fu_contatos", "fu_eventos", "crm_followups", "agenda", "orcamentos", "notifications", "push_fila", "activities", "crm_timers"):
        print(c, DB[c].delete_many({"lead_id": {"$in": L}}).deleted_count)
    print("audit", DB.audit.delete_many({"entity_id": {"$in": L}}).deleted_count)
    print("leads", DB.leads.delete_many({"id": {"$in": L}}).deleted_count)
    print("cfg", DB.settings.delete_many({"id": "fu_canal_cfg"}).deleted_count)
