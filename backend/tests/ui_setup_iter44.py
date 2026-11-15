# UI setup/cleanup for iter44 (notificações): python ui_setup_iter44.py setup|cleanup|ver <numero> <tipo>|unver
import os
import sys
import uuid
import json
from datetime import datetime, timezone, timedelta
import bcrypt
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/ui_iter44.json"
iso = lambda d=None: (d or datetime.now(timezone.utc)).isoformat()


def setup():
    h = bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode()
    ids = {}
    for key, role, sup in (("ger", "GERENTE", None), ("cor", "CORRETOR", "ger"), ("dir", "DIRETOR", None)):
        uid = str(uuid.uuid4())
        ids[key] = uid
        db.users.insert_one({"id": uid, "email": f"test_ui44{key}@x.com", "name": f"TEST_UI44 {key}", "role": role, "active": True, "pending": False, "cadastro_completo": True,
                             "must_change_password": False, "password_hash": h, "superior_id": ids.get(sup), "produto": {"modo": "todos", "itens": []},
                             "permissions_override": None, "created_at": iso()})
    nids = []
    for i, (tipo, ev, title, link) in enumerate([("leads", "lead.novo", "TEST_UI44 Lead novo Maria", "/meus-leads"), ("agenda", "agenda.visita", "TEST_UI44 Visita amanhã", "/agenda"),
                                                 ("propostas", "proposta.aprovacao", "TEST_UI44 Proposta aguardando", "/propostas"), ("financeiro", "boleto.x", "TEST_UI44 Boleto pago", "/sobre")]):
        nid = str(uuid.uuid4())
        nids.append(nid)
        db.notifications.insert_one({"id": nid, "user_id": ids["ger"], "event": ev, "tipo": tipo, "critico": False, "title": title, "message": f"Mensagem {i}", "link": link,
                                     "read": i == 3, "created_at": iso(datetime.now(timezone.utc) - timedelta(days=i * 3)), "canais": ["dashboard"], "push_status": "sem_aparelho"})
    pid = str(uuid.uuid4())
    db.propostas.insert_one({"id": pid, "numero": 999991, "status": "aguardando_aprovacao", "corretor_id": ids["cor"], "historico": [], "assinaturas": [], "created_at": iso()})
    json.dump({"users": list(ids.values()), "ids": ids, "nids": nids, "pid": pid, "vers": []}, open(ST, "w"))
    print(json.dumps({"ids": ids, "nids": nids, "pid": pid}))


def cleanup():
    s = json.load(open(ST))
    u = s["users"]
    for c in ("notifications", "push_subs", "push_relay_devices", "push_fila"):
        db[c].delete_many({"user_id": {"$in": u}})
    db.propostas.delete_many({"id": s["pid"]})
    db.app_versoes.delete_many({"id": {"$regex": "^TESTUI_"}})
    db.users.delete_many({"id": {"$in": u}})
    print("cleaned")


def ver(numero, tipo):
    db.app_versoes.insert_one({"id": f"TESTUI_{uuid.uuid4().hex[:6]}", "numero": numero, "notas": "TEST notas", "link": "x", "tipo": tipo, "versao_minima": "",
                               "perfis": ["DIRETOR"], "plataformas": ["web", "pwa"], "status": "publicada", "publicada_em": "2026-01-10T12:00:00+00:00", "created_at": iso()})
    print("ver", numero, tipo)


if __name__ == "__main__":
    a = sys.argv[1]
    if a == "setup":
        setup()
    elif a == "cleanup":
        cleanup()
    elif a == "ver":
        ver(sys.argv[2], sys.argv[3])
    elif a == "unver":
        print(db.app_versoes.delete_many({"id": {"$regex": "^TESTUI_"}}).deleted_count)
