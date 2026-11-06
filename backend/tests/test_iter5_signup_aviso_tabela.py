# Iteration 5: self-signup with master approval (signup/aprovar/recusar/login pending) + price-change notice (publicar preco_anterior, /avisos-tabela, notify)
# Run serially: pytest tests/test_iter5_signup_aviso_tabela.py -n 0
import json
import os
import sys
import uuid

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx  # noqa: E402

S = {}
SUF = uuid.uuid4().hex[:5]
STATE_FILE = "/tmp/iter5_state.json"


def _db():
    from pymongo import MongoClient
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    return MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


def xff(tag):
    import hashlib
    h = hashlib.md5((tag + SUF).encode()).digest()
    return {"X-Forwarded-For": f"10.{h[0]}.{h[1]}.{h[2]}"}


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    S["admin_id"] = r.json()["user"]["id"]
    return H(r.json()["token"])


def _signup(key, ip_tag=None, **over):
    body = {"name": f"TEST_I5 {key} {SUF}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_i5{key}_{SUF}@x.com",
            "birth_date": "1991-03-10", "creci": "", "password": "Signup@123"}
    body.update(over)
    S.setdefault("ips", set()).add(xff(ip_tag or key)["X-Forwarded-For"])
    return requests.post(f"{API}/auth/signup", json=body, headers=xff(ip_tag or key)), body


def _mk_user(admin, key, role, superior=None):
    u = {"name": f"TEST_I5 {key} {SUF}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_i5{key}_{SUF}@x.com", "role": role}
    if superior:
        u["superior_id"] = superior
    r = requests.post(f"{API}/users", json=u, headers=admin)
    assert r.status_code == 200, r.text
    tp = r.json()["temp_password"]
    tok = login(u["email"], tp).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@1234"}, headers=H(tok))
    S[key] = {**u, "id": r.json()["id"], "h": H(login(u["email"], "Teste@1234").json()["token"])}


class TestASignup:
    def test_setup_users(self, admin):
        _mk_user(admin, "ger", "GERENTE")
        _mk_user(admin, "cor", "CORRETOR", S["ger"]["id"])

    def test_signup_validation(self):
        r, _ = _signup("v1", ip_tag="val", cpf="11111111111")
        assert r.status_code == 400 and "CPF" in r.json()["detail"]
        r, _ = _signup("v2", ip_tag="val2", password="abc")
        assert r.status_code == 400 and "8 caracteres" in r.json()["detail"]

    def test_signup_ok_and_pending_login(self, admin):
        r, b = _signup("p1")
        assert r.status_code == 200 and r.json()["ok"] is True, r.text
        u = _db().users.find_one({"email": b["email"]}, {"_id": 0})
        assert u["pending"] is True and u["active"] is False and u["role"] == "CORRETOR"
        assert u["password_hash"].startswith("$2b$")
        S["p1"] = {**b, "id": u["id"]}
        lr = login(b["email"], b["password"])
        assert lr.status_code == 403 and "aguardando aprovação" in lr.json()["detail"]

    def test_master_notification(self, admin):
        ns = requests.get(f"{API}/notifications", headers=admin).json()
        items = ns if isinstance(ns, list) else ns.get("items", ns.get("notifications", []))
        hit = [n for n in items if n.get("title") == "Novo pedido de conta" and S["p1"]["email"] in n.get("message", "")]
        assert hit and hit[0]["link"] == "/usuarios?pendentes=1"

    def test_duplicate_email_generic(self):
        r, _ = _signup("p1dup", email=S["p1"]["email"])
        assert r.status_code == 200 and r.json()["message"].startswith("Pedido enviado")
        assert _db().users.count_documents({"email": S["p1"]["email"]}) == 1

    def test_pending_in_users_list_flagged(self, admin):
        us = requests.get(f"{API}/users", headers=admin).json()
        p = [u for u in us if u["id"] == S["p1"]["id"]]
        assert p and p[0].get("pending") is True

    def test_gerente_cannot_approve(self):
        r = requests.post(f"{API}/users/{S['p1']['id']}/aprovar", json={"role": "CORRETOR", "superior_id": S["ger"]["id"]}, headers=S["ger"]["h"])
        assert r.status_code == 403
        r = requests.post(f"{API}/users/{S['p1']['id']}/recusar", headers=S["ger"]["h"])
        assert r.status_code == 403

    def test_approve_requires_superior(self, admin):
        r = requests.post(f"{API}/users/{S['p1']['id']}/aprovar", json={"role": "CORRETOR"}, headers=admin)
        assert r.status_code == 400
        r = requests.post(f"{API}/users/{S['p1']['id']}/aprovar", json={"role": "ADMIN"}, headers=admin)
        assert r.status_code == 400

    def test_approve_and_login(self, admin):
        r = requests.post(f"{API}/users/{S['p1']['id']}/aprovar", json={"role": "CORRETOR", "superior_id": S["ger"]["id"]}, headers=admin)
        assert r.status_code == 200, r.text
        lr = login(S["p1"]["email"], S["p1"]["password"])
        assert lr.status_code == 200, lr.text
        u = lr.json()["user"]
        assert u["role"] == "CORRETOR" and u["superior_id"] == S["ger"]["id"] and not u.get("must_change_password")
        # approve again -> 404
        assert requests.post(f"{API}/users/{S['p1']['id']}/aprovar", json={"role": "GERENTE"}, headers=admin).status_code == 404

    def test_reject(self, admin):
        r, b = _signup("p2")
        assert r.status_code == 200
        uid = _db().users.find_one({"email": b["email"]})["id"]
        assert requests.post(f"{API}/users/{uid}/recusar", headers=admin).status_code == 200
        assert _db().users.find_one({"id": uid}) is None
        assert requests.post(f"{API}/users/{uid}/recusar", headers=admin).status_code == 404

    def test_rate_limit(self):
        _db().login_attempts.delete_many({"identifier": {"$regex": "^signup:"}})
        codes = []
        for i in range(6):
            r, _ = _signup(f"rl{i}", ip_tag="ratelimit")
            codes.append(r.status_code)
        assert codes[:5] == [200] * 5 and codes[5] == 429, codes
        _db().login_attempts.delete_many({"identifier": {"$regex": "^signup:"}})
        # clean up the 5 pending ones we created
        _db().users.delete_many({"email": {"$in": [f"test_i5rl{i}_{SUF}@x.com" for i in range(5)]}, "pending": True})


class TestBAvisoTabela:
    def test_create_lot_and_v1(self, admin):
        r = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_I5 Lot {SUF}", "motor": "reserva_vale", "organizacao": "Quadra"}, headers=admin)
        assert r.status_code == 200, r.text
        S["lid"] = r.json()["id"]
        f = xlsx([["01", "01", 250, 100000, 0, 100000], ["01", "02", 250, 120000, 0, 120000], ["01", "03", 300, 150000, 0, 150000]])
        r = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": S["lid"], "metodo": "planilha"},
                          files={"file": ("v1.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=admin)
        assert r.status_code == 200, r.text
        S["t1"] = r.json()["id"]
        assert r.json()["versao"] == 1 and r.json()["diff"]["resumo"]["novos"] == 3
        assert requests.post(f"{API}/tabelas/{S['t1']}/publicar", headers=admin).status_code == 200
        a = requests.get(f"{API}/avisos-tabela", params={"loteamento_id": S["lid"]}, headers=admin).json()
        assert a["versao"] == 1 and a["mudou"] == []

    def test_v2_gerente_cannot_publish(self, admin):
        f = xlsx([["01", "01", 250, 110000, 0, 110000], ["01", "02", 250, 108000, 0, 108000], ["01", "03", 300, 150000, 0, 150000],
                  ["01", "04", 300, 160000, 0, 160000]])
        r = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": S["lid"], "metodo": "planilha"},
                          files={"file": ("v2.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=admin)
        assert r.status_code == 200, r.text
        S["t2"] = r.json()["id"]
        assert r.json()["diff"]["resumo"]["mudou"] == 2
        assert requests.post(f"{API}/tabelas/{S['t2']}/publicar", headers=S["ger"]["h"]).status_code == 403
        assert requests.post(f"{API}/tabelas/{S['t2']}/publicar", headers=S["cor"]["h"]).status_code == 403

    def test_v2_publish_and_lots(self, admin):
        assert requests.post(f"{API}/tabelas/{S['t2']}/publicar", headers=admin).status_code == 200
        lots = {f"{x['quadra']}|{x['lote']}": x for x in requests.get(f"{API}/lots", params={"loteamento_id": S["lid"]}, headers=S["cor"]["h"]).json()}
        assert lots["01|01"]["preco_anterior"] == 100000 and lots["01|01"]["preco_tabela_id"] == S["t2"] == lots["01|01"]["tabela_id"]
        assert lots["01|02"]["preco_anterior"] == 120000 and lots["01|02"]["valor_final"] == 108000
        assert "preco_anterior" not in lots["01|03"]
        assert lots["01|04"]["status"] == "disponivel" and "preco_anterior" not in lots["01|04"]

    def test_avisos_endpoint_corretor(self):
        a = requests.get(f"{API}/avisos-tabela", params={"loteamento_id": S["lid"]}, headers=S["cor"]["h"]).json()
        assert a["versao"] == 2 and a["resumo"]["mudou"] == 2 and a["novos"] == ["01|04"]
        m = {x["lote"]: x for x in a["mudou"]}
        assert m["01|01"]["de"] == 100000 and m["01|01"]["para"] == 110000
        assert m["01|02"]["de"] == 120000 and m["01|02"]["para"] == 108000

    def test_notifications_all_users(self, admin):
        db = _db()
        link = f"/espelho?l={S['lid']}&aviso=1"
        title = f"Nova tabela: TEST_I5 Lot {SUF}"
        for uid in (S["cor"]["id"], S["ger"]["id"], S["p1"]["id"], S["admin_id"]):
            n = list(db.notifications.find({"user_id": uid, "title": title, "link": link}, {"_id": 0}))
            assert len(n) == 2, (uid, len(n))  # v1 + v2, one each (no duplicates)
        v2 = [x for x in db.notifications.find({"user_id": S["cor"]["id"], "title": title}) if "v2" in x["message"]]
        assert v2 and "2 lote(s) mudaram de preço" in v2[0]["message"]
        # pending users must not get notifications
        assert db.notifications.count_documents({"user_id": {"$in": [u["id"] for u in db.users.find({"pending": True})]}, "title": title}) == 0

    def test_save_state(self):
        json.dump({"lid": S["lid"], "cor_email": S["cor"]["email"], "suf": SUF, "ger_id": S["ger"]["id"], "ger_email": S["ger"]["email"]}, open(STATE_FILE, "w"))


class TestZCleanup:
    def test_cleanup_ips(self):
        _db().login_attempts.delete_many({"identifier": {"$in": [f"signup:{ip}" for ip in S.get("ips", [])]}})
