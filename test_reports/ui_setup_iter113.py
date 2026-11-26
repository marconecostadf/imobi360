"""UI setup/cleanup iter113 (agendamento vencido). python ui_setup_iter113.py setup|info|cleanup"""
import json, os, sys, uuid
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui113.json"
P = "TEST_AV_UI"
T = "luh"
now = datetime.now(timezone.utc)
iso = lambda h: (now + timedelta(hours=h)).isoformat()
cmd = sys.argv[1]
if cmd == "setup":
    st = {"uid": f"{P}_cor_{uuid.uuid4().hex[:6]}", "leads": [], "ags": {}}
    db.users.insert_one({"id": st["uid"], "name": f"{P} Corretor", "email": f"{st['uid'].lower()}@example.invalid", "role": "CORRETOR", "superior_id": None,
                         "active": False, "pending": True, "acesso_pendente": True, "produto": {"modo": "todos", "itens": []}, "created_at": iso(0), "imobiliaria_id": T})
    for n in (1, 2, 3):
        lid = str(uuid.uuid4())
        st["leads"].append(lid)
        db.leads.insert_one({"id": lid, "nome": f"{P} Cliente {n}", "telefone": f"6190000000{n}", "produto": {"id": "x", "nome": "Unique"}, "origem": "Indicação", "status": "agendado",
                             "crm_etapa": "novo", "corretor_id": st["uid"], "corretor_nome": f"{P} Corretor", "historico": [], "observacoes": [], "created_at": iso(-200), "imobiliaria_id": T})
    def ag(lid, h, s="agendado", desc="Stand Unique"):
        a = {"id": str(uuid.uuid4()), "lead_id": lid, "lead_nome": "x", "lead_telefone": "x", "produto_nome": "Unique", "corretor_id": st["uid"], "corretor_nome": f"{P} Corretor",
             "inicio": iso(h), "tipo": "ligacao", "descricao": desc, "status": s, "alertas": [], "lembretes": [], "historico": [], "created_at": iso(-300), "imobiliaria_id": T}
        db.agenda.insert_one(a)
        return a["id"]
    st["ags"]["l1"] = [ag(st["leads"][0], -24)]
    st["ags"]["l2"] = [ag(st["leads"][1], -72, desc="Ligação A"), ag(st["leads"][1], -3, desc="Ligação B")]
    st["ags"]["l3"] = [ag(st["leads"][2], 30), ag(st["leads"][2], -30, "visitou")]
    json.dump(st, open(F, "w"))
    print(json.dumps(st))
elif cmd == "info":
    st = json.load(open(F))
    for a in db.agenda.find({"lead_id": {"$in": st["leads"]}}, {"_id": 0, "id": 1, "lead_id": 1, "status": 1, "inicio": 1, "remarcado_para": 1, "remarcado_de": 1, "observacao": 1, "tipo": 1}).sort("created_at", 1):
        print(a)
elif cmd == "cleanup":
    st = json.load(open(F))
    L = st["leads"]
    print("agenda", db.agenda.delete_many({"lead_id": {"$in": L}}).deleted_count)
    for c in ("audit", "activities"):
        print(c, db[c].delete_many({"$or": [{"lead_id": {"$in": L}}, {"entity_id": {"$in": L}}, {"user_id": st["uid"]}]}).deleted_count)
    print("notif", db.notifications.delete_many({"$or": [{"user_id": st["uid"]}, {"lead_id": {"$in": L}}]}).deleted_count)
    print("leads", db.leads.delete_many({"id": {"$in": L}}).deleted_count)
    print("users", db.users.delete_many({"id": st["uid"]}).deleted_count)
    os.remove(F)
