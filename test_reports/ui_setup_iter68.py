"""UI setup/cleanup iter68 (Aprovar incompleto/minimos). python ui_setup_iter68.py setup|cleanup"""
import json
import random
import os
import sys
import uuid
from datetime import datetime, timezone

from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
from core import hash_password  # noqa: E402

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui68.json"
PW = "Teste@123"


def cpf_valido():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = (s * 10) % 11
        n.append(0 if d == 10 else d)
    return "".join(map(str, n))


def setup():
    suf = uuid.uuid4().hex[:5]
    now = datetime.now(timezone.utc).isoformat()
    st = {"users": [], "t0": now, "suf": suf, "signup_before": [d["identifier"] for d in mdb.login_attempts.find({"identifier": {"$regex": "^signup:"}}, {"_id": 0})]}
    for k in st["signup_before"]:
        mdb.login_attempts.delete_one({"identifier": k})

    def mk(key, role, **extra):
        uid = str(uuid.uuid4())
        email = f"test_ui68_{key}_{suf}@x.com"
        doc = {"id": uid, "email": email, "name": f"TEST_UI68 {key.capitalize()} {suf}", "role": role, "active": True, "pending": False, "cadastro_completo": True,
               "must_change_password": False, "password_hash": hash_password(PW), "superior_id": None, "produto": {"modo": "todos", "itens": []},
               "created_at": now, **extra}
        mdb.users.insert_one(doc)
        st["users"].append(uid)
        return uid, email
    pend = dict(pending=True, cadastro_completo=False, self_signup=True, phone="11987654321", birth_date="1990-05-10", termos_aceitos_em=now, produto=None)
    st["ger_id"], st["ger_email"] = mk("ger", "GERENTE")
    for k in ("inca", "incb", "incc"):
        st[k] = mk(k, "CORRETOR", cpf=cpf_valido(), **pend)
    st["semtel"] = mk("semtel", "SDR", cpf=cpf_valido(), **{**pend, "phone": None})
    st["comp"] = mk("comp", "CORRETOR", pending=True, self_signup=True, cpf=cpf_valido(), phone="11987654329", birth_date="1990-01-01", creci=f"U{suf}".upper(),
                    endereco={"cep": "01001000", "logradouro": "Rua A", "numero": "1", "bairro": "Centro", "cidade": "São Paulo", "uf": "SP"},
                    produto={"modo": "todos", "itens": []}, perfil_atendimento=["Todos"], pix={"tipo": "cpf", "chave": "123"}, termos_aceitos_em=now)
    json.dump(st, open(F, "w"))
    print(json.dumps(st, indent=1))


def cleanup():
    st = json.load(open(F))
    extra = [u["id"] for u in mdb.users.find({"email": {"$regex": f"^test_ui68_.*{st['suf']}"}}, {"_id": 0, "id": 1})]
    ids = list(set(st["users"] + extra))
    names = [u["name"] for u in mdb.users.find({"id": {"$in": ids}}, {"_id": 0, "name": 1})]
    for n in names:
        mdb.notifications.delete_many({"message": {"$regex": n}})
    mdb.notifications.delete_many({"user_id": {"$in": ids}})
    mdb.audit.delete_many({"$or": [{"entity_id": {"$in": ids}}, {"actor_id": {"$in": ids}}]})
    mdb.sessions.delete_many({"user_id": {"$in": ids}})
    mdb.users.delete_many({"id": {"$in": ids}})
    for d in mdb.login_attempts.find({"identifier": {"$regex": "^signup:"}}, {"_id": 0, "identifier": 1}):
        if d["identifier"] not in st["signup_before"]:
            mdb.login_attempts.delete_one({"identifier": d["identifier"]})
    print("cleaned", len(ids))


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
