"""UI data for iter96 (TEST_ only). usage: python ui_setup_iter96.py setup|cleanup"""
import os, sys, json, uuid, bcrypt
from datetime import datetime
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from pymongo import MongoClient
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui96.json"
U = "8ccbd960-8fcf-470c-a704-a48252529b7e"
def iso(): return datetime.utcnow().isoformat() + "+00:00"
if sys.argv[1] == "setup":
    tv = (D.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")
    us = []
    for k, role in (("c1", "CORRETOR"), ("c2", "CORRETOR")):
        uid = str(uuid.uuid4()); us.append(uid)
        D.users.insert_one({"id": uid, "email": f"test_ui96{k}@x.com", "name": f"TEST_UI96 Corretor {k}", "role": role, "superior_id": None, "active": True, "pending": False,
                            "cadastro_completo": True, "must_change_password": False, "produto": {"modo": "todos", "itens": []}, "termos_versao_aceita": tv,
                            "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "created_at": iso(), "imobiliaria_id": "luh"})
    ls = []
    for i in range(3):
        lid = str(uuid.uuid4()); ls.append(lid)
        D.leads.insert_one({"id": lid, "nome": f"TEST_UI96 Lead {i}", "telefone": "61900000000", "produto": {"id": U, "nome": "Condomínio Unique Club Residence One", "imovel_id": None, "imovel_nome": None},
                            "produtos_interesse": [], "origem": "Teste", "status": "atribuido", "corretor_id": us[0], "corretor_nome": "TEST_UI96 Corretor c1", "crm_etapa": "novo",
                            "encerrado": None, "created_at": iso(), "observacoes": [], "historico": [], "proprio": False, "imobiliaria_id": "luh", "created_by": None})
    json.dump({"users": us, "leads": ls, "lots": []}, open(F, "w"))
    print(json.dumps({"users": us, "leads": ls}))
else:
    d = json.load(open(F))
    lots = d.get("lots", []) + [x["id"] for x in D.loteamentos.find({"nome": {"$regex": "^TESTE UI96"}}, {"_id": 0, "id": 1})]
    L = d["leads"]
    for c, f in (("leads", {"id": {"$in": L}}), ("fu_eventos", {"lead_id": {"$in": L}}), ("crm_followups", {"lead_id": {"$in": L}}), ("agenda", {"lead_id": {"$in": L}}),
                 ("leads_excluidos", {"lead_id": {"$in": L}}), ("notifications", {"user_id": {"$in": d["users"]}}), ("notifications", {"message": {"$regex": "TEST_UI96|TESTE UI96"}}),
                 ("loteamentos", {"id": {"$in": lots}}), ("produtos_excluidos", {"produto_id": {"$in": lots}}), ("users", {"id": {"$in": d["users"]}})):
        print(c, D[c].delete_many(f).deleted_count)
