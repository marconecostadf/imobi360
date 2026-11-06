# Iteration 7: persistent sessions (refresh rotation/logout/expiry), revocation flows, encerrar-acessos, settings/sessao, Unique printed table
# Run serially: pytest tests/test_iter7_sessoes_biometria_unique.py -n 0
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from calc import calcular  # noqa: E402
from test_central_vendas import API, ADMIN, gen_cpf, H  # noqa: E402

mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = {}
NEWPW = "TestPw1234"


def lg(email, pw, manter=None):
    body = {"email": email, "password": pw}
    if manter is not None:
        body["manter"] = manter
    return requests.post(f"{API}/auth/login", json=body)


@pytest.fixture(scope="module")
def admin():
    r = lg(ADMIN["email"], ADMIN["password"], True)
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    return H(r.json()["token"])


def make_user(admin, tag):
    email = f"test_i7_{tag}_{uuid.uuid4().hex[:6]}@x.com"
    body = {"name": f"TEST_I7 {tag}", "cpf": gen_cpf(), "phone": "61999990000", "email": email, "role": "CORRETOR", "active": True}
    r = requests.post(f"{API}/users", json=body, headers=admin)
    assert r.status_code == 200, r.text
    uid, temp = r.json()["id"], r.json()["temp_password"]
    t = lg(email, temp, True).json()["token"]
    c = requests.post(f"{API}/auth/change-password", json={"current_password": temp, "new_password": NEWPW}, headers=H(t))
    assert c.status_code == 200, c.text
    S.setdefault("users", []).append(uid)
    return {"id": uid, "email": email, "body": body}


def sess_of(tok):
    import jwt
    return jwt.decode(tok, options={"verify_signature": False})


# ---------- login / refresh / logout ----------
class TestSessions:
    def test_login_returns_session(self, admin):
        u = make_user(admin, "sess")
        S["u"] = u
        r = lg(u["email"], NEWPW, True)
        assert r.status_code == 200
        d = r.json()
        assert d["persistent"] is True and isinstance(d["refresh_token"], str) and len(d["refresh_token"]) > 30
        assert "password_hash" not in d["user"]
        p = sess_of(d["token"])
        assert p.get("sid") and (p["exp"] - datetime.now(timezone.utc).timestamp()) < 31 * 60
        r2 = lg(u["email"], NEWPW, False).json()
        assert r2["persistent"] is False
        S["np"] = r2

    def test_expiry_persistent_vs_non(self, admin):
        dias = requests.get(f"{API}/settings/sessao", headers=admin).json()["dias"]
        r = lg(S["u"]["email"], NEWPW, True).json()
        s = mdb.sessions.find_one({"id": sess_of(r["token"])["sid"]})
        exp = datetime.fromisoformat(s["expires_at"])
        assert abs((exp - datetime.now(timezone.utc)) - timedelta(days=dias)) < timedelta(minutes=5)
        s2 = mdb.sessions.find_one({"id": sess_of(S["np"]["token"])["sid"]})
        exp2 = datetime.fromisoformat(s2["expires_at"])
        assert abs((exp2 - datetime.now(timezone.utc)) - timedelta(hours=12)) < timedelta(minutes=5)

    def test_refresh_rotates(self):
        r = lg(S["u"]["email"], NEWPW, True).json()
        old = r["refresh_token"]
        f = requests.post(f"{API}/auth/refresh", json={"refresh_token": old})
        assert f.status_code == 200, f.text
        new = f.json()
        assert new["refresh_token"] != old and new["token"]
        assert requests.get(f"{API}/auth/me", headers=H(new["token"])).json()["email"] == S["u"]["email"]
        assert requests.post(f"{API}/auth/refresh", json={"refresh_token": old}).status_code == 401
        assert requests.post(f"{API}/auth/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 401  # reuso do token antigo revoga a sessão inteira

    def test_refresh_garbage_401(self):
        assert requests.post(f"{API}/auth/refresh", json={"refresh_token": "nope"}).status_code == 401

    def test_logout_revokes(self):
        r = lg(S["u"]["email"], NEWPW, True).json()
        assert requests.get(f"{API}/auth/me", headers=H(r["token"])).status_code == 200
        assert requests.post(f"{API}/auth/logout", headers=H(r["token"])).status_code == 200
        assert requests.get(f"{API}/auth/me", headers=H(r["token"])).status_code == 401
        assert requests.post(f"{API}/auth/refresh", json={"refresh_token": r["refresh_token"]}).status_code == 401


# ---------- settings/sessao ----------
class TestSessaoCfg:
    def test_get_put_validation(self, admin):
        cur = requests.get(f"{API}/settings/sessao", headers=admin).json()["dias"]
        S["dias_orig"] = cur
        assert requests.put(f"{API}/settings/sessao", json={"dias": 0}, headers=admin).status_code == 400
        assert requests.put(f"{API}/settings/sessao", json={"dias": 366}, headers=admin).status_code == 400
        r = requests.put(f"{API}/settings/sessao", json={"dias": 7}, headers=admin)
        assert r.status_code == 200 and r.json()["dias"] == 7
        assert requests.get(f"{API}/settings/sessao", headers=admin).json()["dias"] == 7
        t = lg(S["u"]["email"], NEWPW, True).json()["token"]
        s = mdb.sessions.find_one({"id": sess_of(t)["sid"]})
        assert abs((datetime.fromisoformat(s["expires_at"]) - datetime.now(timezone.utc)) - timedelta(days=7)) < timedelta(minutes=5)
        # non-admin forbidden
        assert requests.put(f"{API}/settings/sessao", json={"dias": 9}, headers=H(t)).status_code == 403
        requests.put(f"{API}/settings/sessao", json={"dias": cur}, headers=admin)
        assert requests.get(f"{API}/settings/sessao", headers=admin).json()["dias"] == cur


# ---------- revocation ----------
def _both(u, manter=True):
    return lg(u["email"], NEWPW, manter).json()


def _dead(sess):
    return (requests.get(f"{API}/auth/me", headers=H(sess["token"])).status_code == 401 and
            requests.post(f"{API}/auth/refresh", json={"refresh_token": sess["refresh_token"]}).status_code == 401)


class TestRevocation:
    def test_deactivate(self, admin):
        u = make_user(admin, "deact")
        s = _both(u)
        r = requests.put(f"{API}/users/{u['id']}", json={**u["body"], "cpf": u["body"]["cpf"], "active": False}, headers=admin)
        assert r.status_code == 200, r.text
        assert _dead(s)
        assert lg(u["email"], NEWPW, True).status_code == 403

    def test_manager_reset_senha(self, admin):
        u = make_user(admin, "reset")
        s = _both(u)
        r = requests.post(f"{API}/users/{u['id']}/reset-senha", headers=admin)
        assert r.status_code == 200
        assert _dead(s)

    def test_reset_access(self, admin):
        u = make_user(admin, "racc")
        s = _both(u)
        r = requests.post(f"{API}/users/{u['id']}/reset-access", headers=admin)
        assert r.status_code == 200
        assert _dead(s)

    def test_temp_password_use(self, admin):
        u = make_user(admin, "tmp")
        s = _both(u)
        # simulate forgot-password temp (avoid e-mail rate limit): set temp hash directly like /auth/forgot does
        import bcrypt
        mdb.users.update_one({"id": u["id"]}, {"$set": {"temp_password_hash": bcrypt.hashpw(b"Tmp@9999", bcrypt.gensalt()).decode(),
                                                      "temp_expires": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}})
        r = lg(u["email"], "Tmp@9999", True)
        assert r.status_code == 200 and r.json()["user"]["must_change_password"] is True
        assert _dead(s)
        assert requests.get(f"{API}/auth/me", headers=H(r.json()["token"])).status_code == 200

    def test_encerrar_acessos(self, admin):
        u = make_user(admin, "enc")
        s1, s2 = _both(u, True), _both(u, False)
        mdb.webauthn_credentials.insert_one({"id": str(uuid.uuid4()), "user_id": u["id"], "credential_id": "TEST_" + uuid.uuid4().hex,
                                             "public_key": "x", "sign_count": 0, "device_name": "TEST_dev", "created_at": datetime.now(timezone.utc).isoformat()})
        d = requests.get(f"{API}/users/{u['id']}/dispositivos", headers=admin).json()
        assert len(d["biometrias"]) == 1 and d["sessoes_ativas"] >= 2
        r = requests.post(f"{API}/users/{u['id']}/encerrar-acessos", headers=admin)
        assert r.status_code == 200 and r.json()["biometrias_removidas"] == 1
        assert _dead(s1) and _dead(s2)
        d = requests.get(f"{API}/users/{u['id']}/dispositivos", headers=admin).json()
        assert d["biometrias"] == [] and d["sessoes_ativas"] == 0

    def test_encerrar_non_admin_forbidden(self, admin):
        t = _both(S["u"])["token"]
        assert requests.post(f"{API}/users/{S['u']['id']}/encerrar-acessos", headers=H(t)).status_code == 403
        assert requests.get(f"{API}/users/{S['u']['id']}/dispositivos", headers=H(t)).status_code == 403


# ---------- webauthn endpoints (no authenticator) ----------
class TestWebauthnApi:
    def test_login_options_requires_origin(self):
        assert requests.post(f"{API}/auth/webauthn/login/options").status_code == 400
        r = requests.post(f"{API}/auth/webauthn/login/options", headers={"Origin": API.split("/api")[0]})
        assert r.status_code == 200
        d = r.json()
        assert d["challenge_id"] and d["options"]["rpId"] == API.split("//")[1].split("/")[0]
        assert d["options"]["userVerification"] == "required"

    def test_register_options(self):
        t = _both(S["u"])["token"]
        r = requests.post(f"{API}/auth/webauthn/register/options", headers={**H(t), "Origin": API.split("/api")[0]})
        assert r.status_code == 200
        o = r.json()
        assert o["authenticatorSelection"]["authenticatorAttachment"] == "platform"
        assert o["authenticatorSelection"]["userVerification"] == "required"

    def test_verify_unknown_credential(self):
        o = requests.post(f"{API}/auth/webauthn/login/options", headers={"Origin": API.split("/api")[0]}).json()
        r = requests.post(f"{API}/auth/webauthn/login/verify", json={"challenge_id": o["challenge_id"], "credential": {"id": "nope", "rawId": "nope", "response": {}}},
                          headers={"Origin": API.split("/api")[0]})
        assert r.status_code == 401

    def test_devices_and_delete_404(self):
        t = _both(S["u"])["token"]
        assert requests.get(f"{API}/auth/webauthn/devices", headers=H(t)).json() == []
        assert requests.delete(f"{API}/auth/webauthn/devices/xyz", headers=H(t)).status_code == 404


# ---------- Unique printed table ----------
class TestUniqueTable:
    def test_all_130_lots_match_printed(self, admin):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        l = next(x for x in ls if x["nome"].startswith("Condomínio Unique"))
        lots = requests.get(f"{API}/lots", params={"loteamento_id": l["id"]}, headers=admin).json()
        assert len(lots) == 130
        bad, checked = [], 0
        for lo in lots:
            imp = lo.get("planos_impressos") or {}
            if not imp:
                continue
            r = calcular("unique", lo, l["regras"], {"plano_facil": True})
            pf = next(p for p in r["planos"] if p["id"] == "plano_facil")
            got = {"ato": r["entrada"]["ato"], "pf_24": pf["series"][0]["valor"], "plano_facil": pf["series"][-1]["valor"]}
            checked += 1
            for k, v in imp.items():
                if k in got and abs(got[k] - v) > 0.011:
                    bad.append((lo["quadra"], lo["lote"], k, v, got[k]))
        print("checked", checked)
        assert checked == 130 and bad == [], bad[:10]

    def test_c01_l14_api(self, admin):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        l = next(x for x in ls if x["nome"].startswith("Condomínio Unique"))
        lots = requests.get(f"{API}/lots", params={"loteamento_id": l["id"]}, headers=admin).json()
        lo = next(x for x in lots if x["quadra"] == "01" and x["lote"] == "14")
        from datetime import date
        pv = (date.today() + timedelta(days=10)).isoformat()
        r = requests.post(f"{API}/calc", json={"loteamento_id": l["id"], "lote_id": lo["id"], "params": {"plano_facil": True, "primeiro_vencimento": pv}}, headers=admin)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["entrada"]["ato"] == 15999.20
        pf = next(p for p in d["planos"] if p["id"] == "plano_facil")
        assert (pf["series"][0]["qtd"], pf["series"][0]["valor"]) == (24, 1299)
        assert (pf["series"][-1]["qtd"], pf["series"][-1]["valor"]) == (156, 1824.41)


@pytest.fixture(scope="module", autouse=True)
def _cleanup():
    yield
    # leave TEST_ users (main agent cleans); just revoke their sessions/creds created here
    for uid in S.get("users", []):
        mdb.webauthn_credentials.delete_many({"user_id": uid, "credential_id": {"$regex": "^TEST_"}})
