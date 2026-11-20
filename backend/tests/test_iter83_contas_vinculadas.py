# Iter 83 — Contas vinculadas (mesmo CPF/telefone p/ no máx. 2 usuários: 1 gerência + 1 outro cargo)
import os
import random
import re
import uuid
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
MDB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
CREATED = []  # ids de usuários criados


def gen_cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        for _ in range(2):
            s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
            d = (s * 10) % 11
            n.append(0 if d == 10 else d)
        c = "".join(map(str, n))
        if len(set(c)) > 1 and not MDB.users.find_one({"cpf": c}):
            return c


def gen_phone():
    while True:
        p = "119" + "".join(str(random.randint(0, 9)) for _ in range(8))
        if not MDB.users.find_one({"phone": p}):
            return p


def suf():
    return uuid.uuid4().hex[:6]


@pytest.fixture(scope="module")
def admin():
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    s.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    yield s
    # cleanup only created ids
    ids = list(CREATED)
    if ids:
        MDB.sessions.delete_many({"user_id": {"$in": ids}})
        MDB.notifications.delete_many({"$or": [{"user_id": {"$in": ids}}, {"entity_id": {"$in": ids}}]})
        MDB.audit.delete_many({"$or": [{"entity_id": {"$in": ids}}, {"user_id": {"$in": ids}}]})
        MDB.password_tokens.delete_many({"user_id": {"$in": ids}})
        emails = [u["email"] for u in MDB.users.find({"id": {"$in": ids}}, {"email": 1})]
        for e in emails:
            MDB.notifications.delete_many({"message": {"$regex": re.escape(e)}})
        MDB.users.delete_many({"id": {"$in": ids}})


def mk(admin, role, cpf, phone, email=None, name=None, expect=200):
    email = email or f"test_cv_{role.lower()}_{suf()}@x.com"
    body = {"name": name or f"TEST_CV {role} {suf()}", "cpf": cpf, "phone": phone, "email": email, "role": role,
            "birth_date": "1990-05-10", "active": True}
    r = admin.post(f"{API}/users", json=body)
    if r.status_code == 200:
        CREATED.append(r.json()["id"])
    assert r.status_code == expect, r.text
    return r, body


def detail(r):
    d = r.json().get("detail")
    return d if isinstance(d, str) else str(d)


class TestCriacao:
    def test_gerente_then_corretor_linked(self, admin):
        cpf, ph = gen_cpf(), gen_phone()
        g, gb = mk(admin, "GERENTE", cpf, ph, name="TEST_CV Ger A")
        assert g.json()["aviso_vinculo"] is None
        c, cb = mk(admin, "CORRETOR", cpf, ph)
        av = c.json()["aviso_vinculo"]
        assert av and av.startswith("Já existe o usuário TEST_CV Ger A (Gerente) com este CPF/telefone. Este novo usuário será vinculado")
        # vinculadas both ways
        vg = admin.get(f"{API}/users/{g.json()['id']}/vinculadas").json()
        vc = admin.get(f"{API}/users/{c.json()['id']}/vinculadas").json()
        assert [v["id"] for v in vg] == [c.json()["id"]]
        assert [v["id"] for v in vc] == [g.json()["id"]]
        assert vc[0]["cargo"] == "Gerente" and vc[0]["email"] == gb["email"] and "active" in vc[0] and "pending" in vc[0]
        # 3rd user -> limite
        for role in ("SDR", "CORRETOR", "GERENTE", "SUPERVISOR"):
            r, _ = mk(admin, role, cpf, gen_phone(), expect=400)
            assert detail(r).startswith("Este CPF/telefone já possui o limite de 2 usuários ("), detail(r)
        # 3rd by phone only
        r, _ = mk(admin, "SDR", gen_cpf(), ph, expect=400)
        assert "limite de 2" in detail(r)
        # PUT gerente -> CORRETOR blocked, not saved
        gid = g.json()["id"]
        r = admin.put(f"{API}/users/{gid}", json={**gb, "role": "CORRETOR"})
        assert r.status_code == 400 and "Só é permitido repetir" in detail(r), r.text
        assert MDB.users.find_one({"id": gid})["role"] == "GERENTE"
        # PUT gerente -> GERENTE_ADM allowed (still mgmt + corretor)
        r = admin.put(f"{API}/users/{gid}", json={**gb, "role": "GERENTE_ADM"})
        assert r.status_code == 200 and r.json()["aviso_vinculo"], r.text
        r = admin.put(f"{API}/users/{gid}", json={**gb, "role": "GERENTE"})
        assert r.status_code == 200
        # normal PUT of corretor (same data) ok
        r = admin.put(f"{API}/users/{c.json()['id']}", json=cb)
        assert r.status_code == 200 and r.json()["aviso_vinculo"]
        # vinculo-check
        r = admin.get(f"{API}/users/vinculo-check", params={"cpf": cpf, "phone": "", "email": "new_x@x.com", "role": "SDR"}).json()
        assert r["erro"] and "limite de 2" in r["erro"] and r["aviso"] is None
        r = admin.get(f"{API}/users/vinculo-check", params={"cpf": cpf, "phone": ph, "email": cb["email"], "role": "CORRETOR", "uid": c.json()["id"]}).json()
        assert r["erro"] is None and r["aviso"] and "TEST_CV Ger A" in r["aviso"]

    def test_same_email_blocked(self, admin):
        cpf, ph = gen_cpf(), gen_phone()
        g, gb = mk(admin, "GERENTE", cpf, ph)
        r, _ = mk(admin, "CORRETOR", cpf, ph, email=gb["email"], expect=400)
        assert detail(r) == "Este e-mail já está em uso – use um e-mail diferente para a conta adicional"

    @pytest.mark.parametrize("a,b", [("CORRETOR", "CORRETOR"), ("CORRETOR", "SDR"), ("GERENTE", "GERENTE"), ("GERENTE", "GERENTE_ADM"), ("SDR", "SUPERVISOR")])
    def test_disallowed_pairs_cpf(self, admin, a, b):
        cpf = gen_cpf()
        mk(admin, a, cpf, gen_phone(), name="TEST_CV First")
        r, _ = mk(admin, b, cpf, gen_phone(), expect=400)
        assert detail(r).startswith("Já existe um usuário com este CPF/telefone (TEST_CV First – ") and "Só é permitido repetir" in detail(r), detail(r)

    @pytest.mark.parametrize("a,b,ok", [("CORRETOR", "CORRETOR", False), ("GERENTE", "GERENTE_ADM", False), ("GERENTE_ADM", "SDR", True), ("CORRETOR", "GERENTE", True)])
    def test_phone_only(self, admin, a, b, ok):
        ph = gen_phone()
        mk(admin, a, gen_cpf(), ph)
        r, _ = mk(admin, b, gen_cpf(), ph, expect=200 if ok else 400)
        if ok:
            assert r.json()["aviso_vinculo"]
        else:
            assert "Só é permitido repetir" in detail(r)

    def test_unique_user_normal(self, admin):
        r, b = mk(admin, "CORRETOR", gen_cpf(), gen_phone())
        assert r.json()["aviso_vinculo"] is None and r.json()["temp_password"]
        assert admin.get(f"{API}/users/{r.json()['id']}/vinculadas").json() == []
        r2 = admin.put(f"{API}/users/{r.json()['id']}", json={**b, "name": b["name"] + " Ed"})
        assert r2.status_code == 200 and r2.json()["aviso_vinculo"] is None


class TestLoginEscalaAniversario:
    def test_login_each_and_escala_birthday(self, admin):
        cpf, ph = gen_cpf(), gen_phone()
        g, gb = mk(admin, "GERENTE", cpf, ph, name="TEST_CV Pessoa Ger")
        c, cb = mk(admin, "CORRETOR", cpf, ph, name="TEST_CV Pessoa Cor")
        gid, cid = g.json()["id"], c.json()["id"]
        roles = {}
        for (resp, body) in ((g, gb), (c, cb)):
            r = requests.post(f"{API}/auth/login", json={"email": body["email"], "password": resp.json()["temp_password"], "forcar": True})
            assert r.status_code == 200, r.text
            tok = r.json()["token"]
            h = {"Authorization": f"Bearer {tok}"}
            if r.json()["user"].get("must_change_password"):
                cp = requests.post(f"{API}/auth/change-password", headers=h, json={"current_password": resp.json()["temp_password"], "new_password": "Teste@12345"})
                assert cp.status_code == 200, cp.text
                r = requests.post(f"{API}/auth/login", json={"email": body["email"], "password": "Teste@12345", "forcar": True})
                h = {"Authorization": f"Bearer {r.json()['token']}"}
            me = requests.get(f"{API}/auth/me", headers=h).json()
            roles[me["id"]] = me["role"]
            # own vinculadas visible for self
            v = requests.get(f"{API}/users/{me['id']}/vinculadas", headers=h)
            print("SELF_VINC", me["role"], v.status_code, v.text[:200])
        assert roles == {gid: "GERENTE", cid: "CORRETOR"}
        # make both non-pending w/ today's birthday-month date to test escala & aniversários
        from datetime import date
        t = date.today()
        bd = f"1990-{t.month:02d}-{t.day:02d}"
        MDB.users.update_many({"id": {"$in": [gid, cid]}}, {"$set": {"pending": False, "cadastro_completo": True, "birth_date": bd}})
        esc = admin.get(f"{API}/escala/corretores").json()
        ids = {e["id"] for e in esc}
        assert cid in ids and gid not in ids
        card = admin.get(f"{API}/aniversarios")
        assert card.status_code == 200, card.text
        todos = card.json()["hoje"] + card.json()["proximos"]
        nomes = [a["nome"] for a in todos if a["nome"].startswith("TEST_CV Pessoa")]
        assert len(nomes) == 1, nomes


class TestSignup:
    def _signup(self, cpf, phone, perfil="CORRETOR"):
        MDB.login_attempts.delete_many({"identifier": {"$regex": "^signup:"}})
        e = f"test_cv_su_{suf()}@x.com"
        r = requests.post(f"{API}/auth/signup", json={"name": "TEST_CV Signup Pessoa", "email": e, "password": "Teste@1234", "confirm": "Teste@1234",
                                                      "cpf": cpf, "phone": phone, "birth_date": "1990-03-03", "perfil": perfil, "aceite_termos": True})
        if r.status_code == 200:
            u = MDB.users.find_one({"email": e})
            CREATED.append(u["id"])
        return r

    def test_signup_with_gerente_cpf_allowed(self, admin):
        cpf, ph = gen_cpf(), gen_phone()
        mk(admin, "GERENTE", cpf, ph, name="TEST_CV Ger SU")
        r = self._signup(cpf, ph)
        assert r.status_code == 200, r.text
        assert "TEST_CV Ger SU" in r.json().get("aviso_vinculo", "")
        # 3rd signup -> limite
        r = self._signup(cpf, gen_phone())
        assert r.status_code == 400 and "limite de 2" in r.json()["detail"]["erros"]["cpf"]

    def test_signup_with_corretor_cpf_blocked(self, admin):
        cpf = gen_cpf()
        mk(admin, "CORRETOR", cpf, gen_phone())
        r = self._signup(cpf, gen_phone())
        assert r.status_code == 400
        d = r.json()["detail"]
        assert d["code"] == "campos_invalidos" and "Só é permitido repetir" in d["erros"]["cpf"]

    def test_signup_normal(self, admin):
        r = self._signup(gen_cpf(), gen_phone())
        assert r.status_code == 200 and "aviso_vinculo" not in r.json()

    def test_signup_phone_of_corretor_blocked(self, admin):
        ph = gen_phone()
        mk(admin, "CORRETOR", gen_cpf(), ph)
        r = self._signup(gen_cpf(), ph)
        assert r.status_code == 400, r.text
