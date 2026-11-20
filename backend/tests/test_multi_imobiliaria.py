# Multi-imobiliária (iteration 72): isolation between agencies, self-registration, owner approval/suspension, LUH data unchanged
import os
import time
import uuid
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
LUH_ADMIN = {"email": "admin@luhimoveis.com.br", "password": "Admin@123"}
ALFA_ADMIN = {"email": "resp@alfa-teste.com", "password": "Senha1234"}
LUH_ESCALA = "2a9f7f43-56fb-480f-9095-f9ae19ff7fb8"
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
CREATED = {"imobiliarias": [], "leads": [], "loteamentos": [], "people": []}


def login(cred, expect=200):
    r = requests.post(f"{API}/auth/login", json={**cred, "forcar": True}, timeout=30)
    assert r.status_code == expect, r.text
    return r


def client(cred):
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + login(cred).json()["token"]
    return s


@pytest.fixture(scope="module")
def luh():
    return client(LUH_ADMIN)


@pytest.fixture(scope="module")
def alfa():
    return client(ALFA_ADMIN)


@pytest.fixture(scope="module")
def luh_ids():
    return {"lead": mdb.leads.find_one({"imobiliaria_id": "luh"})["id"],
            "lot": mdb.loteamentos.find_one({"imobiliaria_id": "luh"})["id"],
            "user": mdb.users.find_one({"imobiliaria_id": "luh", "role": {"$ne": "ADMIN"}})["id"]}


# --- Isolation: ALFA sees only its own data
class TestIsolation:
    def test_alfa_me(self, alfa):
        me = alfa.get(f"{API}/auth/me").json()
        assert me["email"] == ALFA_ADMIN["email"]
        assert me.get("dono_imobi360") in (False, None)

    def test_alfa_empty_lists(self, alfa):
        for ep in ("leads", "propostas", "loteamentos", "people", "escalas"):
            r = alfa.get(f"{API}/{ep}")
            assert r.status_code == 200, (ep, r.text)
            j = r.json()
            items = j if isinstance(j, list) else (j.get("items") or j.get("leads") or j.get("data") or [])
            assert len(items) == 0, (ep, str(j)[:300])

    def test_alfa_users_only_itself(self, alfa):
        us = alfa.get(f"{API}/users").json()
        assert [u["email"] for u in us] == [ALFA_ADMIN["email"]]
        opts = alfa.get(f"{API}/users/options").json()
        assert len(opts) == 1

    def test_alfa_company_settings(self, alfa, luh):
        a = alfa.get(f"{API}/settings/company").json()
        l = luh.get(f"{API}/settings/company").json()
        assert a.get("razao_social") == "TESTE IMOB ALFA"
        assert a.get("razao_social") != l.get("razao_social")

    def test_alfa_direct_access_luh_ids(self, alfa, luh_ids):
        checks = [("get", f"leads/{luh_ids['lead']}"), ("get", f"loteamentos/{luh_ids['lot']}"), ("get", f"escalas/{LUH_ESCALA}"),
                  ("get", f"people/{luh_ids['user']}"), ("get", f"leads/{luh_ids['lead']}/edicao")]
        for m, ep in checks:
            r = getattr(alfa, m)(f"{API}/{ep}")
            assert r.status_code in (403, 404), (ep, r.status_code, r.text[:300])

    def test_alfa_cannot_read_luh_user_devices(self, alfa, luh_ids):
        # known bug: /users/{uid}/dispositivos and /encerrar-acessos have no tenant check (sessions/webauthn are global)
        r = alfa.get(f"{API}/users/{luh_ids['user']}/dispositivos")
        assert r.status_code in (403, 404), (r.status_code, r.text[:200])

    def test_alfa_put_delete_luh_ids_no_effect(self, alfa, luh_ids):
        lot_before = mdb.loteamentos.find_one({"id": luh_ids["lot"]}, {"_id": 0})
        r = alfa.put(f"{API}/loteamentos/{luh_ids['lot']}", json={"nome": "HACK"})
        assert r.status_code in (403, 404, 422), r.text[:300]
        r = alfa.put(f"{API}/leads/{luh_ids['lead']}", json={"nome": "HACK", "telefone": "61999990000"})
        assert r.status_code in (403, 404, 422), r.text[:300]
        r = alfa.delete(f"{API}/escalas/{LUH_ESCALA}")
        assert r.status_code in (403, 404), r.text[:300]
        r = alfa.put(f"{API}/users/{luh_ids['user']}", json={"name": "HACK", "email": "hack@x.com", "role": "CORRETOR"})
        assert r.status_code in (403, 404, 422), r.text[:300]
        assert mdb.loteamentos.find_one({"id": luh_ids["lot"]}, {"_id": 0}) == lot_before
        assert mdb.escalas.find_one({"id": LUH_ESCALA}) is not None
        assert mdb.users.find_one({"id": luh_ids["user"]})["name"] != "HACK"

    def test_alfa_forbidden_imobiliarias(self, alfa):
        assert alfa.get(f"{API}/imobiliarias").status_code == 403
        assert alfa.post(f"{API}/imobiliarias/luh/status", json={"status": "suspensa", "motivo": "x"}).status_code == 403

    def test_alfa_create_dup_email_user_no_500(self, alfa):
        r = alfa.post(f"{API}/users", json={"name": "TEST DUP", "email": LUH_ADMIN["email"], "role": "CORRETOR", "phone": "61999998888"})
        assert r.status_code in (400, 409, 422), (r.status_code, r.text[:300])


# --- Create data as ALFA and check LUH does not see it
class TestCreateIsolation:
    def test_create_loteamento(self, alfa, luh):
        r = alfa.post(f"{API}/loteamentos", json={"nome": "TEST_LOT_ALFA"})
        assert r.status_code == 200, r.text[:300]
        lid = r.json()["id"]
        CREATED["loteamentos"].append(lid)
        assert mdb.loteamentos.find_one({"id": lid})["imobiliaria_id"] != "luh"
        assert any(x["id"] == lid for x in alfa.get(f"{API}/loteamentos").json())
        assert not any(x["id"] == lid for x in luh.get(f"{API}/loteamentos").json())
        assert luh.get(f"{API}/loteamentos/{lid}").status_code == 404

    def test_create_person(self, alfa, luh):
        r = alfa.post(f"{API}/people", json={"nome": "TEST PESSOA ALFA", "doc_numero": "52998224725", "tipos": ["cliente"], "whatsapp": "61999997777"})
        assert r.status_code == 200, r.text[:300]
        pid = r.json()["id"]
        CREATED["people"].append(pid)
        assert alfa.get(f"{API}/people/{pid}").status_code == 200
        assert luh.get(f"{API}/people/{pid}").status_code == 404

    def test_create_lead(self, alfa, luh):
        lot = CREATED["loteamentos"][0] if CREATED["loteamentos"] else ""
        origens = alfa.get(f"{API}/origens").json()
        if not origens:  # new agency starts without lead origins (reported) -> create one to proceed
            ro = alfa.post(f"{API}/origens", json={"descricao": "TEST_ORIGEM"})
            assert ro.status_code == 200, ro.text[:300]
        r = alfa.post(f"{API}/leads", json={"nome": "TEST LEAD ALFA", "telefone": "61999996666", "produto_id": lot, "origem": "TEST_ORIGEM" if not origens else origens[0]["descricao"]})
        assert r.status_code == 200, r.text[:300]
        lid = r.json()["id"]
        CREATED["leads"].append(lid)
        assert alfa.get(f"{API}/leads/{lid}").status_code == 200
        assert luh.get(f"{API}/leads/{lid}").status_code == 404
        assert mdb.leads.find_one({"id": lid})["imobiliaria_id"] != "luh"


# --- Self-registration + owner approval / suspension
class TestSelfRegistration:
    suf = uuid.uuid4().hex[:6]
    email = f"test_cad_{suf}@example.com"

    def test_owner_flag(self, luh):
        assert luh.get(f"{API}/auth/me").json().get("dono_imobi360") is True

    def test_cadastro_validation(self):
        r = requests.post(f"{API}/public/imobiliarias/cadastro", json={"nome": "TEST X", "email": "x@x.com", "resp_nome": "A", "resp_email": "bad", "resp_whatsapp": "1", "senha": "Senha1234"})
        assert r.status_code in (400, 429)

    def test_cadastro_pending_and_login_blocked(self, luh):
        r = requests.post(f"{API}/public/imobiliarias/cadastro", json={"nome": f"TEST_IMOB_{self.suf}", "cnpj": "12.345.678/0001-90", "email": f"imob_{self.suf}@example.com",
                                                                     "resp_nome": "TEST RESP", "resp_email": self.email, "resp_whatsapp": "61988887777", "senha": "Senha1234"})
        if r.status_code == 429:
            pytest.skip("rate limited")
        assert r.status_code == 200, r.text
        im = mdb.imobiliarias.find_one({"responsavel.email": self.email})
        CREATED["imobiliarias"].append(im["id"])
        assert im["status"] == "pendente"
        r = login({"email": self.email, "password": "Senha1234"}, 403)
        assert "aguardando aprova" in r.text
        lst = luh.get(f"{API}/imobiliarias").json()
        assert any(i["id"] == im["id"] and i["status"] == "pendente" for i in lst)

    def test_approve_suspend_reactivate(self, luh):
        if not CREATED["imobiliarias"]:
            pytest.skip("no agency")
        tid = CREATED["imobiliarias"][-1]
        cred = {"email": self.email, "password": "Senha1234"}
        assert luh.post(f"{API}/imobiliarias/{tid}/status", json={"status": "ativa"}).status_code == 200
        tok = login(cred).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        assert requests.get(f"{API}/auth/me", headers=h).status_code == 200
        assert requests.get(f"{API}/loteamentos", headers=h).json() == []
        assert luh.post(f"{API}/imobiliarias/{tid}/status", json={"status": "suspensa"}).status_code == 400  # motivo obrigatório
        assert luh.post(f"{API}/imobiliarias/{tid}/status", json={"status": "suspensa", "motivo": "TEST motivo"}).status_code == 200
        assert requests.get(f"{API}/auth/me", headers=h).status_code in (401, 403)
        r = login(cred, 403)
        assert "suspensa" in r.text
        assert luh.post(f"{API}/imobiliarias/{tid}/status", json={"status": "ativa"}).status_code == 200
        login(cred)
        im = mdb.imobiliarias.find_one({"id": tid})
        assert [x["acao"] for x in im["historico"]] == ["aprovada", "suspensa", "reativada"]

    def test_luh_cannot_be_suspended(self, luh):
        r = luh.post(f"{API}/imobiliarias/luh/status", json={"status": "suspensa", "motivo": "x"})
        assert r.status_code == 400
        assert mdb.imobiliarias.find_one({"id": "luh"})["status"] == "ativa"

    def test_duplicate_email_rejected(self):
        r = requests.post(f"{API}/public/imobiliarias/cadastro", json={"nome": "TEST DUP", "email": "d@example.com", "resp_nome": "A", "resp_email": LUH_ADMIN["email"], "resp_whatsapp": "61988887777", "senha": "Senha1234"})
        assert r.status_code in (400, 429)


# --- LUH data unchanged
class TestLuhUnchanged:
    def test_luh_counts(self, luh):
        assert len(luh.get(f"{API}/users").json()) == 13
        lots = [x for x in luh.get(f"{API}/loteamentos").json() if x["id"] not in CREATED["loteamentos"]]
        assert len(lots) == 11
        es = luh.get(f"{API}/escalas/{LUH_ESCALA}")
        assert es.status_code == 200
        assert "BOTANICO" in str(es.json()).upper()

    def test_no_doc_without_tenant(self):
        from tenant import GLOBAIS, SETTINGS_GLOBAIS
        for c in mdb.list_collection_names():
            if c in GLOBAIS:
                continue
            q = {"imobiliaria_id": {"$exists": False}}
            if c == "settings":
                q["id"] = {"$nin": list(SETTINGS_GLOBAIS)}
            assert mdb[c].count_documents(q) == 0, c


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for c in ("leads", "loteamentos", "people"):
        for i in CREATED[c]:
            mdb[c].delete_one({"id": i, "imobiliaria_id": {"$ne": "luh"}})
