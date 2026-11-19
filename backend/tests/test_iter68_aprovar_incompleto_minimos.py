"""Iter68 – Botão Aprovar sempre visível p/ cadastro incompleto; CRECI opcional no signup; dados mínimos; alerta/notificação de novo cadastro.
Run: cd /app/backend && python -m pytest -n 0 tests/test_iter68_aprovar_incompleto_minimos.py -v"""
import os
import random
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
PW = "Teste@123"
ST = {"users": [], "names": []}
ADMIN_EMAIL = "admin@luhimoveis.com.br"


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
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s, r.json()


def signup(perfil="CORRETOR"):
    email = f"test_i68_{uuid.uuid4().hex[:5]}_{SUF}@x.com"
    name = f"TEST_I68 Signup {uuid.uuid4().hex[:4]}"
    r = requests.post(f"{BASE}/auth/signup", json={"name": name, "email": email, "password": PW, "confirm": PW, "cpf": cpf_valido(), "phone": "11987654321",
                                                     "birth_date": "1990-05-10", "creci": "", "perfil": perfil, "aceite_termos": True})
    u = mdb.users.find_one({"email": email}, {"_id": 0, "id": 1})
    if u:
        ST["users"].append(u["id"])
    ST["names"].append(name)
    return r, email, name, (u or {}).get("id")


@pytest.fixture(scope="module", autouse=True)
def setup():
    t0 = datetime.now(timezone.utc).isoformat()
    signup_before = {d["identifier"]: d for d in mdb.login_attempts.find({"identifier": {"$regex": "^signup:"}}, {"_id": 0})}
    for k in signup_before:  # avoid rate limit during the test
        mdb.login_attempts.delete_one({"identifier": k})
    ST["adm"], _ = login(ADMIN_EMAIL, "Admin@123")
    gid = str(uuid.uuid4())
    mdb.users.insert_one({"id": gid, "email": f"test_i68_ger_{SUF}@x.com", "name": f"TEST_I68 GER {SUF}", "role": "GERENTE", "active": True, "pending": False,
                          "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW), "superior_id": None,
                          "produto": {"modo": "todos", "itens": []}, "created_at": t0})
    ST["users"].append(gid)
    ST["names"].append(f"TEST_I68 GER {SUF}")
    ST["ger_id"] = gid
    yield
    for n in ST["names"]:
        mdb.notifications.delete_many({"message": {"$regex": n}})
    mdb.notifications.delete_many({"user_id": {"$in": ST["users"]}})
    mdb.audit.delete_many({"$or": [{"entity_id": {"$in": ST["users"]}}, {"actor_id": {"$in": ST["users"]}}]})
    mdb.sessions.delete_many({"user_id": {"$in": ST["users"]}})
    mdb.users.delete_many({"id": {"$in": ST["users"]}})
    for d in mdb.login_attempts.find({"identifier": {"$regex": "^signup:"}}, {"_id": 0, "identifier": 1}):
        if d["identifier"] not in signup_before:
            mdb.login_attempts.delete_one({"identifier": d["identifier"]})


def _aprov_item(uid):
    r = ST["adm"].get(f"{BASE}/usuarios/aprovacoes")
    assert r.status_code == 200
    return next((x for x in r.json()["pendentes"] if x["id"] == uid), None)


# signup CORRETOR sem CRECI -> aceito, aparece em aprovações com faltando e minimos=[]
def test_signup_corretor_sem_creci_ok():
    r, email, name, uid = signup("CORRETOR")
    assert r.status_code == 200, r.text
    assert uid
    ST.update(a_id=uid, a_email=email, a_name=name)
    it = _aprov_item(uid)
    assert it is not None
    assert it["minimos"] == []
    for f in ("CRECI", "endereço completo", "chave Pix"):
        assert f in it["faltando"], it["faltando"]
    assert "password_hash" not in it


# /users (Usuários / Minha Equipe) também traz faltando e minimos
def test_list_users_has_faltando_minimos():
    us = ST["adm"].get(f"{BASE}/users").json()
    u = next(x for x in us if x["id"] == ST["a_id"])
    assert u["pending"] is True and u["self_signup"] is True and u["cadastro_completo"] is False
    assert "CRECI" in u["faltando"] and u["minimos"] == []
    assert "password_hash" not in u


# notificação ao admin principal
def test_signup_notifies_admin():
    adm = mdb.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0, "id": 1})
    n = mdb.notifications.find_one({"user_id": adm["id"], "title": "Novo cadastro aguardando aprovação", "message": {"$regex": ST["a_name"]}}, {"_id": 0})
    assert n is not None
    assert n["link"] == "/aprovacoes-usuarios"


# alerta do painel conta cadastros self-signup incompletos
def test_avisos_cadastros_alert():
    r = ST["adm"].get(f"{BASE}/avisos-importantes", params={"versao": "1.0.15", "plataforma": "web"})
    assert r.status_code == 200, r.text
    data = r.json()
    items = data if isinstance(data, list) else data.get("avisos") or data.get("items") or []
    a = next((x for x in items if x.get("id") == "cadastros"), None)
    assert a is not None, data
    n_db = mdb.users.count_documents({"pending": True, "recusado": {"$ne": True}, "$or": [{"cadastro_completo": True}, {"self_signup": True}]})
    assert a["titulo"] == f"{n_db} cadastro(s) aguardando aprovação"


# usuário sem telefone -> minimos e aprovação 400
def test_minimos_sem_telefone_bloqueia():
    r, email, name, uid = signup("SDR")
    assert r.status_code == 200, r.text
    mdb.users.update_one({"id": uid}, {"$unset": {"phone": ""}})
    it = _aprov_item(uid)
    assert it["minimos"] == ["telefone/WhatsApp"]
    us = ST["adm"].get(f"{BASE}/users").json()
    assert next(x for x in us if x["id"] == uid)["minimos"] == ["telefone/WhatsApp"]
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 400
    assert r.json()["detail"] == "Faltam dados mínimos para aprovar: telefone/WhatsApp"
    assert mdb.users.find_one({"id": uid})["pending"] is True


# sem e-mail (string vazia) também bloqueia
def test_minimos_sem_email():
    uid = ST["users"][-1]
    mdb.users.update_one({"id": uid}, {"$set": {"email": ""}})
    it = _aprov_item(uid)
    assert it["minimos"] == ["e-mail", "telefone/WhatsApp"]
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 400 and "e-mail" in r.json()["detail"]


# aprovação do incompleto -> primeiro login 'completar' + 403 cadastro_pendente
def test_aprovar_incompleto_and_first_login():
    r = ST["adm"].post(f"{BASE}/users/{ST['a_id']}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "incompleto": True}
    u = mdb.users.find_one({"id": ST["a_id"]}, {"_id": 0})
    assert u.get("incompleto_aprovado") is True and "pending" not in u
    s, data = login(ST["a_email"])
    assert data["user"]["cadastro_status"] == "completar"
    r = s.get(f"{BASE}/leads")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "cadastro_pendente"
    assert _aprov_item(ST["a_id"]) is None


# cadastro completo -> aprovação normal
def test_aprovar_completo_normal():
    uid = str(uuid.uuid4())
    email = f"test_i68_comp_{SUF}@x.com"
    name = f"TEST_I68 COMP {SUF}"
    mdb.users.insert_one({"id": uid, "email": email, "name": name, "role": "CORRETOR", "active": True, "pending": True, "cadastro_completo": True,
                          "self_signup": True, "cpf": cpf_valido(), "phone": "11987654322", "birth_date": "1990-01-01", "creci": f"T{SUF}".upper(),
                          "endereco": {"cep": "01001000", "logradouro": "Rua A", "numero": "1", "bairro": "Centro", "cidade": "São Paulo", "uf": "SP"},
                          "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"], "pix": {"tipo": "cpf", "chave": "123"},
                          "termos_aceitos_em": datetime.now(timezone.utc).isoformat(), "must_change_password": False, "password_hash": hash_password(PW),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    ST["users"].append(uid)
    ST["names"].append(name)
    it = _aprov_item(uid)
    assert it["faltando"] == [] and it["minimos"] == []
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 200 and r.json()["incompleto"] is False
    s, data = login(email)
    assert data["user"].get("cadastro_status") != "completar"
    assert s.get(f"{BASE}/leads").status_code == 200
