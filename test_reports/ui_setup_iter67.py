"""UI setup/cleanup iter67 (cadastro incompleto + editar escala). python ui_setup_iter67.py setup|cleanup"""
import json
import os
import random
import sys
import uuid
from datetime import datetime, timezone

import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv

load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui67.json"
PW = "Teste@123"


def cpf_valido():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = (s * 10) % 11
        n.append(0 if d == 10 else d)
    return "".join(map(str, n))


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    r.raise_for_status()
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def setup():
    suf = uuid.uuid4().hex[:5]
    st = {"users": [], "escalas": [], "locais": [], "t0": datetime.now(timezone.utc).isoformat(), "suf": suf,
          "adm": mdb.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "app_plataforma": 1, "app_versao": 1})}

    def mk(key, role, sup=None, **extra):
        uid = str(uuid.uuid4())
        email = f"test_ui67_{key}_{suf}@x.com"
        doc = {"id": uid, "email": email, "name": f"TEST_UI67 {key.capitalize()} {suf}", "role": role, "active": True, "pending": False, "cadastro_completo": True,
               "must_change_password": False, "password_hash": hash_password(PW), "superior_id": sup, "produto": {"modo": "todos", "itens": []},
               "created_at": datetime.now(timezone.utc).isoformat(), **extra}
        mdb.users.insert_one(doc)
        st["users"].append(uid)
        return uid, email
    st["ger_id"], st["ger_email"] = mk("ger", "GERENTE")
    cors = [mk(f"cor{i}", "CORRETOR", st["ger_id"])[0] for i in range(3)]
    # pending self-signup incompleto (no endereço/pix/creci)
    st["pend_id"], st["pend_email"] = mk("pend", "SDR", None, pending=True, cadastro_completo=False, self_signup=True, cpf=cpf_valido(), phone="11987654321",
                                         birth_date="1990-05-10", termos_aceitos_em=datetime.now(timezone.utc).isoformat(), produto=None)
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    r = adm.post(f"{BASE}/plantao-locais", json={"nome": f"TEST_UI67 Local {suf}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6],
                                                "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}]})
    r.raise_for_status()
    lid = r.json()["id"]
    st["locais"].append(lid)
    ger = login(st["ger_email"])
    e = ger.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_UI67 Rascunho {suf}", "inicio": "2027-02-01", "fim": "2027-02-07", "local_ids": [lid], "participantes": cors,
                                                "modo": "personalizado", "quantidades": {cors[0]: 3, cors[1]: 2, cors[2]: 2}}).json()
    st["escalas"].append(e["id"])
    st["rasc_id"] = e["id"]
    p0 = e["plantoes"][0]
    novo = next(c for c in cors if c != p0["corretor_id"])
    ger.put(f"{BASE}/plantoes/{p0['id']}", json={"corretor_id": novo, "confirmar": True}).raise_for_status()
    st["ajuste"] = {"pid": p0["id"], "cor": novo}
    e2 = ger.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_UI67 Publicada {suf}", "inicio": "2027-03-01", "fim": "2027-03-07", "local_ids": [lid], "participantes": cors}).json()
    st["escalas"].append(e2["id"])
    st["pub_id"] = e2["id"]
    ger.post(f"{BASE}/escalas/{e2['id']}/publicar?confirmar=true").raise_for_status()
    st["cors"] = cors
    json.dump(st, open(F, "w"))
    print(json.dumps(st, indent=1))


def cleanup():
    st = json.load(open(F))
    for eid in st["escalas"]:
        cs = [c["id"] for c in mdb.escalas.find({"origem_id": eid}, {"_id": 0, "id": 1})]
        mdb.plantoes.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escalas.delete_many({"id": {"$in": [eid] + cs}})
        mdb.escala_snapshots.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escala_log.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.audit.delete_many({"entity_id": {"$in": [eid] + cs}})
    mdb.plantao_locais.delete_many({"id": {"$in": st["locais"]}})
    mdb.audit.delete_many({"entity_id": {"$in": st["locais"] + st["users"]}})
    mdb.audit.delete_many({"actor_id": {"$in": st["users"]}})
    mdb.audit.delete_many({"action": "config.cadastro_incompleto", "created_at": {"$gte": st["t0"]}})
    mdb.notifications.delete_many({"$or": [{"user_id": {"$in": st["users"]}}, {"message": {"$regex": "TEST_UI67"}}]})
    mdb.sessions.delete_many({"user_id": {"$in": st["users"]}})
    mdb.users.delete_many({"id": {"$in": st["users"]}})
    a = st.get("adm") or {}
    mdb.users.update_one({"email": "admin@luhimoveis.com.br"}, {"$set": {"app_plataforma": a.get("app_plataforma", "desktop"), "app_versao": a.get("app_versao", "1.0.11")}})
    print("cleaned")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else cleanup()
