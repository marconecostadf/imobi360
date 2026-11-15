# Setup/cleanup TEST_ users + leads for iter48 (lead edit, extração, install offer): python ui_setup_iter48.py setup|cleanup
import os, sys, json, uuid, random
from datetime import datetime, timezone, timedelta
import bcrypt
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui48.json"
PW = "Teste@123"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n)); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def tel():
    return "119" + "".join(str(random.randint(0, 9)) for _ in range(8))


def mkuser(role, name, email, sup=None):
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": email, "name": name, "role": role, "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "superior_id": sup,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "genero": "M", "phone": tel(), "cpf": cpf(),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    return uid


def mklead(nome, corretor, proprio, created_by, horas=0, etapa="novo", sdr=None):
    lid = str(uuid.uuid4())
    p = mdb.loteamentos.find_one({"$or": [{"parent_id": None}, {"parent_id": {"$exists": False}}, {"parent_id": ""}]}, {"_id": 0, "id": 1, "nome": 1}) or mdb.loteamentos.find_one({}, {"_id": 0, "id": 1, "nome": 1})
    mdb.leads.insert_one({"id": lid, "nome": nome, "telefone": tel(), "email": "", "produto": {"id": p["id"], "nome": p["nome"], "imovel_id": None, "imovel_nome": None},
                          "origem": "TEST_ORIGEM", "status": "atribuido" if corretor else "novo", "corretor_id": corretor, "corretor_nome": "TEST" if corretor else None,
                          "proprio": proprio, "crm_etapa": etapa, "created_by": created_by, "sdr_id": sdr, "tipo_imovel": "", "encerrado": None,
                          "created_at": (datetime.now(timezone.utc) - timedelta(hours=horas)).isoformat(), "observacoes": [], "historico": []})
    return lid


MODO = sys.argv[1] if len(sys.argv) > 1 else "setup"
if MODO == "setup":
    suf = uuid.uuid4().hex[:6]
    ger = mkuser("GERENTE", "TEST_GERENTE I48", f"test_i48ger_{suf}@x.com")
    sup = mkuser("SUPERVISOR", "TEST_SUPERVISOR I48", f"test_i48sup_{suf}@x.com", ger)
    cor = mkuser("CORRETOR", "TEST_CORRETOR I48", f"test_i48cor_{suf}@x.com", sup)
    sdr = mkuser("SDR", "TEST_SDR I48", f"test_i48sdr_{suf}@x.com", ger)
    leads = {
        "own_new": mklead("TEST_LEAD PROPRIO NOVO", cor, True, cor),
        "own_old": mklead("TEST_LEAD PROPRIO VELHO", cor, True, cor, horas=13),
        "own_etapa": mklead("TEST_LEAD PROPRIO ETAPA", cor, True, cor, etapa="em_contato"),
        "assigned": mklead("TEST_LEAD ROLETA", cor, False, sdr, sdr=sdr),
        "sdr_lead": mklead("TEST_LEAD SDR", None, False, sdr, sdr=sdr),
    }
    st = {"suf": suf, "pw": PW, "users": {"ger": ger, "sup": sup, "cor": cor, "sdr": sdr},
          "emails": {k: f"test_i48{k}_{suf}@x.com" for k in ("ger", "sup", "cor", "sdr")}, "leads": leads}
    json.dump(st, open(ST, "w"))
    print(json.dumps(st))
else:
    if not os.path.exists(ST):
        sys.exit("nada a limpar")
    s = json.load(open(ST)); ids = list(s["users"].values())
    lids = list(s["leads"].values()) + [l["id"] for l in mdb.leads.find({"$or": [{"corretor_id": {"$in": ids}}, {"created_by": {"$in": ids}}]}, {"_id": 0, "id": 1})]
    mdb.leads.delete_many({"id": {"$in": lids}})
    mdb.propostas.delete_many({"id": {"$in": s.get("propostas", [])}})
    mdb.people.delete_many({"$or": [{"owner_id": {"$in": ids}}, {"created_by": {"$in": ids}}, {"id": {"$in": s.get("people", [])}}]})
    lk = {"$regex": "|".join(lids)}
    for col in ("notifications", "push_fila", "activities"):
        mdb[col].delete_many({"$or": [{"user_id": {"$in": ids}}, {"actor_id": {"$in": ids}}, {"link": lk}]})
    mdb.extracoes.delete_many({"usuario_id": {"$in": ids}})
    mdb.extracao_modelos.delete_many({"usuario_id": {"$in": ids}})
    mdb.sessions.delete_many({"user_id": {"$in": ids}})
    mdb.audit_logs.delete_many({"user_id": {"$in": ids}})
    mdb.audit.delete_many({"actor_id": {"$in": ids}})
    mdb.users.delete_many({"id": {"$in": ids}})
    mdb.sessoes_hist.delete_many({"user_id": {"$in": ids}})
    os.remove(ST)
    print("cleaned users", len(ids), "leads", len(set(lids)))
