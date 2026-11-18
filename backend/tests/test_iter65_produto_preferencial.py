"""Iter65 – v1.0.15 Produto preferencial do espelho (somente um): GET/PUT /api/me/produto-preferencial, permitidos por perfil,
corretor focado, invalidação (inativo / deixou de vender) com aviso único, preferências separadas por usuário.
Run: pytest tests/test_iter65_produto_preferencial.py -n 0"""
import os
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
ST = {"users": [], "lots": []}
AVISO = "Seu produto preferencial não está mais disponível. Escolha outro."
BOT = mdb.loteamentos.find_one({"nome": {"$regex": "Botânico"}}, {"_id": 0, "id": 1})["id"]
UNI = mdb.loteamentos.find_one({"nome": {"$regex": "Unique"}}, {"_id": 0, "id": 1})["id"]
RES = mdb.loteamentos.find_one({"nome": "Reserva do Vale"}, {"_id": 0, "id": 1})["id"]
RES_KIDS = [x["id"] for x in mdb.loteamentos.find({"parent_id": RES, "status": "ativo"}, {"_id": 0, "id": 1})]


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def mk_user(key, role, produto=None):
    uid = str(uuid.uuid4())
    email = f"test_pp_{key}_{SUF}@x.com"
    mdb.users.insert_one({"id": uid, "email": email, "name": f"TEST_PP {key.upper()} {SUF}", "role": role, "active": True, "pending": False,
                          "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW), "superior_id": None,
                          "produto": produto or {"modo": "todos", "itens": []}, "permissions_override": None,
                          "created_at": datetime.now(timezone.utc).isoformat()})
    ST["users"].append(uid)
    return uid, email


@pytest.fixture(scope="module", autouse=True)
def setup():
    ST["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    r = ST["adm"].post(f"{BASE}/loteamentos", json={"nome": f"TEST_PP Lot {SUF}"})
    assert r.status_code == 200, r.text
    ST["lots"].append(r.json()["id"])
    ST["tlot"] = r.json()["id"]
    ST["cf_id"], cf = mk_user("cfoc", "CORRETOR", {"modo": "focado", "itens": [BOT, RES]})
    ST["ct_id"], ct = mk_user("ctod", "CORRETOR")
    ST["sdr_id"], sdr = mk_user("sdr", "SDR")
    ST["cf"], ST["ct"], ST["sdr"] = login(cf), login(ct), login(sdr)
    yield
    mdb.users.delete_many({"id": {"$in": ST["users"]}})
    mdb.sessions.delete_many({"user_id": {"$in": ST["users"]}}) if "sessions" in mdb.list_collection_names() else None
    mdb.loteamentos.delete_many({"id": {"$in": ST["lots"]}})
    ST["adm"].put(f"{BASE}/me/produto-preferencial", json={"id": None})


def get(s):
    r = s.get(f"{BASE}/me/produto-preferencial")
    assert r.status_code == 200, r.text
    return r.json()


def put(s, pid):
    return s.put(f"{BASE}/me/produto-preferencial", json={"id": pid})


# --- Admin: any active product, only one, replace/remove
def test_admin_get_shape_and_save_replace_remove():
    adm = ST["adm"]
    d = get(adm)
    assert set(d) >= {"id", "permitidos", "aviso"} and d["permitidos"] is None
    r = put(adm, BOT)
    assert r.status_code == 200 and r.json()["id"] == BOT
    assert get(adm)["id"] == BOT
    r = put(adm, UNI)
    assert r.status_code == 200
    assert get(adm)["id"] == UNI
    assert mdb.users.find_one({"email": "admin@luhimoveis.com.br"})["produto_preferencial"] == UNI
    r = put(adm, None)
    assert r.status_code == 200 and r.json()["id"] is None
    assert get(adm)["id"] is None


def test_put_unknown_and_inactive_400():
    r = put(ST["adm"], "nao-existe-" + SUF)
    assert r.status_code == 400 and r.json()["detail"] == "Produto inativo ou inexistente"
    mdb.loteamentos.update_one({"id": ST["tlot"]}, {"$set": {"status": "inativo"}})
    r = put(ST["adm"], ST["tlot"])
    assert r.status_code == 400 and r.json()["detail"] == "Produto inativo ou inexistente"
    mdb.loteamentos.update_one({"id": ST["tlot"]}, {"$set": {"status": "ativo"}})


# --- Corretor focado
def test_corretor_focado_permitidos_and_block():
    d = get(ST["cf"])
    assert BOT in d["permitidos"] and RES in d["permitidos"]
    for k in RES_KIDS:
        assert k in d["permitidos"]
    assert UNI not in d["permitidos"]
    r = put(ST["cf"], UNI)
    assert r.status_code == 400 and r.json()["detail"] == "Só é possível escolher um produto que você vende"
    r = put(ST["cf"], RES_KIDS[0])
    assert r.status_code == 200 and r.json()["id"] == RES_KIDS[0]
    r = put(ST["cf"], BOT)
    assert r.status_code == 200 and get(ST["cf"])["id"] == BOT


def test_corretor_todos_and_sdr_any_active():
    for k in ("ct", "sdr"):
        assert get(ST[k])["permitidos"] is None
        assert put(ST[k], UNI).status_code == 200
        assert get(ST[k])["id"] == UNI


# --- Separate preferences
def test_separate_preferences():
    assert put(ST["ct"], ST["tlot"]).status_code == 200
    assert put(ST["sdr"], BOT).status_code == 200
    assert get(ST["ct"])["id"] == ST["tlot"]
    assert get(ST["sdr"])["id"] == BOT


# --- Invalidation: product inactivated -> id null + aviso once
def test_invalidation_inactive_aviso_once():
    assert get(ST["ct"])["id"] == ST["tlot"]
    mdb.loteamentos.update_one({"id": ST["tlot"]}, {"$set": {"status": "inativo"}})
    try:
        d = get(ST["ct"])
        assert d["id"] is None and d["aviso"] == AVISO
        d2 = get(ST["ct"])
        assert d2["id"] is None and d2["aviso"] is None
        assert mdb.users.find_one({"id": ST["ct_id"]})["produto_preferencial"] is None
    finally:
        mdb.loteamentos.update_one({"id": ST["tlot"]}, {"$set": {"status": "ativo"}})
    # reactivating does not restore preference
    assert get(ST["ct"])["id"] is None


# --- Invalidation: corretor no longer sells
def test_invalidation_itens_changed():
    assert get(ST["cf"])["id"] == BOT
    mdb.users.update_one({"id": ST["cf_id"]}, {"$set": {"produto.itens": [RES]}})
    d = get(ST["cf"])
    assert d["id"] is None and d["aviso"] == AVISO and BOT not in d["permitidos"]
    assert get(ST["cf"])["aviso"] is None


def test_put_clears_pending_aviso():
    mdb.users.update_one({"id": ST["sdr_id"]}, {"$set": {"produto_preferencial": "x-" + SUF}})
    # PUT should succeed and aviso null
    r = put(ST["sdr"], UNI)
    assert r.status_code == 200 and r.json()["aviso"] is None
    assert get(ST["sdr"])["aviso"] is None


def test_unauth_401():
    r = requests.get(f"{BASE}/me/produto-preferencial")
    assert r.status_code in (401, 403)
