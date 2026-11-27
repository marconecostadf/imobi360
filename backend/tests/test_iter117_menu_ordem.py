# Iter117: personal menu order prefs (GET/PUT /api/me/prefs/menu_ordem), per-user isolation
import os, uuid, requests, pytest
from pymongo import MongoClient
from dotenv import load_dotenv
from test_central_vendas import gen_cpf

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def adm():
    h = login("admin@luhimoveis.com.br", "Admin@123")
    orig = requests.get(f"{API}/me/prefs/menu_ordem", headers=h).json()
    yield h
    requests.put(f"{API}/me/prefs/menu_ordem", json=orig if orig else {}, headers=h)


@pytest.fixture(scope="module")
def outro(adm):
    suf = uuid.uuid4().hex[:5]
    email = f"test_mo_{suf}@x.com"
    r = requests.post(f"{API}/users", json={"name": f"TEST_MO {suf}", "cpf": gen_cpf(), "phone": "61988880000", "email": email, "role": "CORRETOR"}, headers=adm)
    assert r.status_code == 200, r.text
    u = r.json()
    t = requests.post(f"{API}/auth/login", json={"email": email, "password": u["temp_password"], "forcar": True}).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": u["temp_password"], "new_password": "Teste@1234"}, headers={"Authorization": f"Bearer {t}"})
    tv = (MDB.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")
    MDB.users.update_one({"id": u["id"]}, {"$set": {"termos_versao_aceita": tv, "cadastro_completo": True, "pending": False, "active": True, "must_change_password": False}})
    h = login(email, "Teste@1234")
    yield h
    MDB.users.delete_one({"id": u["id"]})
    MDB.sessions.delete_many({"user_id": u["id"]})


def test_put_get_menu_ordem(adm):
    body = {"web": ["/agenda", "/espelho", "/"], "app": ["/leads"], "app_grupos": ["crm"]}
    r = requests.put(f"{API}/me/prefs/menu_ordem", json=body, headers=adm)
    assert r.status_code == 200 and r.json() == body
    g = requests.get(f"{API}/me/prefs/menu_ordem", headers=adm).json()
    assert g == body


def test_me_has_prefs(adm):
    me = requests.get(f"{API}/auth/me", headers=adm).json()
    assert (me.get("prefs") or {}).get("menu_ordem", {}).get("web") == ["/agenda", "/espelho", "/"]


def test_other_user_isolated(outro):
    g = requests.get(f"{API}/me/prefs/menu_ordem", headers=outro)
    assert g.status_code == 200 and g.json() == {}
    r = requests.put(f"{API}/me/prefs/menu_ordem", json={"web": ["/leads"]}, headers=outro)
    assert r.status_code == 200


def test_admin_unchanged_after_other(adm, outro):
    assert requests.get(f"{API}/me/prefs/menu_ordem", headers=adm).json()["web"][0] == "/agenda"


def test_restore_empty(adm):
    assert requests.put(f"{API}/me/prefs/menu_ordem", json={}, headers=adm).status_code == 200
    assert requests.get(f"{API}/me/prefs/menu_ordem", headers=adm).json() == {}


def test_too_large_and_unknown(adm):
    r = requests.put(f"{API}/me/prefs/menu_ordem", json={"web": ["/x" * 10] * 400}, headers=adm)
    assert r.status_code == 400
    assert requests.get(f"{API}/me/prefs/naoexiste", headers=adm).status_code == 404
    assert requests.get(f"{API}/me/prefs/menu_ordem").status_code in (401, 403)
