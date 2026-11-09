# Iteration 27: Percentual mínimo de entrada (PUT /loteamentos/{lid}/percentual-minimo-entrada), sync Unique Ato ref, role 403
import os
import uuid
import bcrypt
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_LOT = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
BOT = None
BOT_LOT = "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
PW = "Teste@123"


def _env(k):
    for line in open("/app/backend/.env"):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    yield s
    # always restore Unique to 3
    r = s.put(f"{BASE_URL}/api/loteamentos/{UNI}/percentual-minimo-entrada", json={"percentual": 3})
    assert r.status_code == 200


@pytest.fixture(scope="module")
def temp_users():
    """Temporary users of each role inserted directly; deleted by id afterwards."""
    db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
    ids = {}
    h = bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode()
    for role in ("CORRETOR", "SUPERVISOR", "SDR", "GERENTE"):
        uid = str(uuid.uuid4())
        email = f"test_iter27_{role.lower()}_{uid[:6]}@luhimoveis.com.br"
        db.users.insert_one({"id": uid, "email": email, "name": f"TEST_iter27 {role}", "role": role, "active": True, "pending": False,
                             "must_change_password": False, "password_hash": h, "superior_id": None,
                             "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": "2026-01-01T00:00:00"})
        ids[role] = (uid, email)
    yield ids
    for uid, _ in ids.values():
        db.users.delete_one({"id": uid})
        db.sessions.delete_many({"user_id": uid})


def login(email):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def put(s, lid, v):
    return s.put(f"{BASE_URL}/api/loteamentos/{lid}/percentual-minimo-entrada", json={"percentual": v})


def calc(s, lid, lote, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": lid, "lote_id": lote, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def get_lot(s, lid):
    r = s.get(f"{BASE_URL}/api/loteamentos/{lid}")
    assert r.status_code == 200, r.text
    return r.json()


def test_unique_default_3(adm):
    l = get_lot(adm, UNI)
    assert l.get("percentual_minimo_entrada") == 3
    assert l["regras"]["entrada_urba_pct"] == 3


def test_put_validations(adm):
    assert put(adm, UNI, 101).status_code == 400
    assert put(adm, UNI, 0).status_code == 400
    assert put(adm, UNI, -1).status_code == 400
    r = put(adm, UNI, None)
    assert r.status_code == 400 and "obrigatório" in r.json()["detail"]
    assert put(adm, "nao-existe", 3).status_code == 404


def test_unique_4_changes_calc_and_restore(adm):
    r = put(adm, UNI, 4)
    assert r.status_code == 200 and r.json()["percentual_minimo_entrada"] == 4
    l = get_lot(adm, UNI)
    assert l["regras"]["entrada_urba_pct"] == 4
    d = calc(adm, UNI, UNI_LOT, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": 3})
    assert any("Ato abaixo de 4,00%" in a for a in d["alertas"]), d["alertas"]
    assert put(adm, UNI, 3).status_code == 200
    d = calc(adm, UNI, UNI_LOT, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3})
    assert any("Ato abaixo de 3,00% – diferença de R$ 1.999,90 parcelada em 3 vezes de R$ 666,63" in a for a in d["alertas"]), d["alertas"]
    assert get_lot(adm, UNI)["regras"]["entrada_urba_pct"] == 3


def test_unique_ato3_avista(adm):
    d = calc(adm, UNI, UNI_LOT, {"entrada_tipo": "pct", "entrada_valor": 3, "urba_avista": True})
    assert not d["erros"], d["erros"]
    assert d["urba_avista"] is True
    d = calc(adm, UNI, UNI_LOT, {"entrada_tipo": "pct", "entrada_valor": 2})
    assert any("informe o nº de parcelas" in e for e in d["erros"]), d["erros"]


def _botanico_id(adm):
    r = adm.get(f"{BASE_URL}/api/loteamentos")
    assert r.status_code == 200
    lots = r.json() if isinstance(r.json(), list) else r.json().get("items", [])
    return next(l["id"] for l in lots if l["id"].startswith("99475aa1"))


def test_non_unique_set_and_clear(adm):
    bid = _botanico_id(adm)
    before = get_lot(adm, bid)
    orig = before.get("percentual_minimo_entrada")
    c0 = calc(adm, bid, BOT_LOT, {})
    r = put(adm, bid, 10)
    assert r.status_code == 200
    assert get_lot(adm, bid).get("percentual_minimo_entrada") == 10
    assert get_lot(adm, bid).get("regras", {}).get("entrada_urba_pct") == before.get("regras", {}).get("entrada_urba_pct")
    r = put(adm, bid, orig)
    assert r.status_code == 200
    assert get_lot(adm, bid).get("percentual_minimo_entrada") == orig
    c1 = calc(adm, bid, BOT_LOT, {})
    assert c0.get("erros") == c1.get("erros")
    assert c0.get("saldo") == c1.get("saldo")


@pytest.mark.parametrize("role", ["CORRETOR", "SUPERVISOR", "SDR"])
def test_forbidden_roles(adm, temp_users, role):
    s = login(temp_users[role][1])
    r = put(s, UNI, 4)
    assert r.status_code == 403, r.text
    assert get_lot(adm, UNI)["percentual_minimo_entrada"] == 3


def test_gerente_allowed(adm, temp_users):
    s = login(temp_users["GERENTE"][1])
    r = put(s, UNI, 3.5)
    assert r.status_code == 200, r.text
    assert put(adm, UNI, 3).status_code == 200
    assert get_lot(adm, UNI)["percentual_minimo_entrada"] == 3
