# Iter56 — admin restore once, self-reset block, change password, night window timer, clonar acesso, Unique entrada < 3% with commission
import os, sys, random, uuid, datetime
import pytest, requests, bcrypt
from pymongo import MongoClient
from dotenv import dotenv_values

FE = dotenv_values("/app/frontend/.env")
BE = dotenv_values("/app/backend/.env")
BASE_URL = FE["REACT_APP_BACKEND_URL"].rstrip("/")
API = BASE_URL + "/api"
DB = MongoClient(BE["MONGO_URL"])[BE["DB_NAME"]]
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
ADMIN = "admin@luhimoveis.com.br"
SUF = uuid.uuid4().hex[:6]
CREATED = {"users": [], "perfis": [], "leads": []}


def gen_cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def login(email, pw):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})


def sess(email, pw):
    r = login(email, pw)
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s, r.json()["user"]


@pytest.fixture(scope="module")
def adm():
    return sess(ADMIN, "Admin@123")


def mk_user(role="CORRETOR", pw="Teste@123"):
    uid = f"TEST56-{role}-{SUF}-{uuid.uuid4().hex[:4]}"
    em = f"test56_{role.lower()}_{uuid.uuid4().hex[:6]}@x.com"
    DB.users.insert_one({"id": uid, "name": f"TEST_56 {role} {uid[-4:]}", "email": em, "role": role, "active": True, "pending": False,
                         "cadastro_completo": True, "must_change_password": False, "cpf": gen_cpf(), "password_hash": bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode(),
                         "produto": {"modo": "todos", "itens": []}, "created_at": datetime.datetime.utcnow().isoformat() + "+00:00"})
    CREATED["users"].append(uid)
    return uid, em


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if CREATED["users"]:
        DB.users.update_many({"id": {"$in": CREATED["users"]}}, {"$unset": {"perfil_acesso_id": ""}})
    s, _ = sess(ADMIN, "Admin@123")
    for pid in CREATED["perfis"]:
        s.delete(f"{API}/perfis-acesso/{pid}")
    if CREATED["leads"]:
        DB.leads.delete_many({"id": {"$in": CREATED["leads"]}})
    if CREATED["users"]:
        DB.sessions.delete_many({"user_id": {"$in": CREATED["users"]}})
        DB.notifications.delete_many({"user_id": {"$in": CREATED["users"]}})
        DB.users.delete_many({"id": {"$in": CREATED["users"]}})


# ---------- Item 1: admin restore + self reset block ----------
class TestAdmin:
    def test_marker_exists_and_admin_ok(self, adm):
        s, u = adm
        m = DB.settings.find_one({"id": "admin_restore_2026_11"})
        assert m and m.get("feito_em")
        me = s.get(f"{API}/auth/me").json()
        assert me["role"] == "ADMIN" and not me.get("must_change_password")

    def test_self_reset_access_blocked(self, adm):
        s, u = adm
        r = s.post(f"{API}/users/{u['id']}/reset-access")
        assert r.status_code == 400 and "própria senha" in r.json()["detail"]
        r = s.post(f"{API}/users/{u['id']}/reset-senha")
        assert r.status_code == 400 and "Meu perfil" in r.json()["detail"]
        assert s.get(f"{API}/auth/me").status_code == 200  # still logged in


# ---------- Item 3: change password on TEST user ----------
class TestChangePw:
    def test_change_password(self):
        uid, em = mk_user()
        s, _ = sess(em, "Teste@123")
        bad = s.post(f"{API}/auth/change-password", json={"current_password": "errada1", "new_password": "Nova@1234"})
        assert bad.status_code == 400
        ok = s.post(f"{API}/auth/change-password", json={"current_password": "Teste@123", "new_password": "Nova@1234"})
        assert ok.status_code == 200, ok.text
        assert login(em, "Nova@1234").status_code == 200
        assert login(em, "Teste@123").status_code in (400, 401)


# ---------- Item 2: night window ----------
class TestNoturno:
    def test_cfg_default_and_validation(self, adm):
        s, _ = adm
        cfg = s.get(f"{API}/config/leads").json()
        assert cfg["noturno"]["inicio"] and cfg["noturno"]["fim"]
        orig = {k: v for k, v in cfg.items()}
        for bad in ({"ativo": True, "inicio": "25:00", "fim": "09:00"}, {"ativo": True, "inicio": "18:00", "fim": "18:00"}, {"ativo": True, "inicio": "8:00", "fim": "09:00"}):
            r = s.put(f"{API}/config/leads", json={**orig, "noturno": bad})
            assert r.status_code == 400, bad
        r = s.put(f"{API}/config/leads", json={**orig, "noturno": {"ativo": True, "inicio": "19:30", "fim": "08:15"}})
        assert r.status_code == 200
        assert s.get(f"{API}/config/leads").json()["noturno"] == {"ativo": True, "inicio": "19:30", "fim": "08:15"}
        r = s.put(f"{API}/config/leads", json=orig)
        assert r.status_code == 200
        assert s.get(f"{API}/config/leads").json()["noturno"] == orig["noturno"]

    def test_inicio_contagem_unit(self):
        sys.path.insert(0, "/app/backend")
        from routes_crm import inicio_contagem, TZ
        nt = {"ativo": True, "inicio": "18:00", "fim": "09:00"}
        t = datetime.datetime(2026, 1, 14, 20, 30, tzinfo=TZ)
        r = inicio_contagem(t, nt)
        assert (r.day, r.hour, r.minute) == (15, 9, 0)
        t2 = datetime.datetime(2026, 1, 14, 10, 0, tzinfo=TZ)
        assert inicio_contagem(t2, nt) == t2
        t3 = datetime.datetime(2026, 1, 15, 3, 0, tzinfo=TZ)
        r3 = inicio_contagem(t3, nt)
        assert (r3.day, r3.hour) == (15, 9)
        t4 = datetime.datetime(2026, 1, 14, 18, 0, tzinfo=TZ)
        assert inicio_contagem(t4, nt).day == 15
        assert inicio_contagem(t, {**nt, "ativo": False}) == t

    def test_lead_future_timer_paused(self, adm):
        s, _ = adm
        cid, _ = mk_user()
        r = s.post(f"{API}/leads", json={"nome": f"TEST_56 LEAD {SUF}", "telefone": "6199" + str(random.randint(1000000, 9999999)), "produto_id": UNI, "origem": "Instagram", "corretor_id": cid})
        assert r.status_code == 200, r.text
        lid = r.json()["id"]
        CREATED["leads"].append(lid)
        fut = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5)).isoformat()
        DB.leads.update_one({"id": lid}, {"$set": {"corretor_id": cid, "status": "atribuido", "timer": {"inicio": fut, "atribuido_em": fut, "noturno": True, "prazo_s": 7200, "modo": "corrido",
                                                   "horario": {"dias": [1, 2, 3, 4, 5, 6], "hora_ini": "08:00", "hora_fim": "18:00"}, "aviso": False, "atendido_em": None, "vencido_em": None}}})
        lst = s.get(f"{API}/leads").json()
        ld = next(x for x in lst if x["id"] == lid)
        assert ld["timer_pausado"] is True
        assert ld["timer_inicia_em"] == fut
        assert ld["timer_restante_s"] == 7200


# ---------- Item 4: clonar acesso ----------
class TestClonar:
    def test_admin_origin_rejected(self, adm):
        s, _ = adm
        assert s.post(f"{API}/perfis-acesso/clonar", json={"origem": "ADMIN", "nome": f"TEST_56 adm {SUF}"}).status_code == 400
        assert s.post(f"{API}/perfis-acesso/clonar", json={"origem": "NAOEXISTE", "nome": f"TEST_56 x {SUF}"}).status_code == 404
        assert s.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": "ab"}).status_code == 400

    def test_profile_clone_levar_delete(self, adm):
        s, _ = adm
        nome = f"TEST_56 Corretor+ {SUF}"
        r = s.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": nome})
        assert r.status_code == 200, r.text
        p = r.json()
        CREATED["perfis"].append(p["id"])
        assert p["base_role"] == "CORRETOR" and p["nome"] == nome
        dup = s.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": nome.upper()})
        assert dup.status_code == 400
        perm = s.get(f"{API}/settings/permissions").json()
        assert any(x["id"] == p["id"] for x in perm.get("perfis", []))
        corretor_perms = sorted(perm["roles"]["CORRETOR"])
        assert sorted(p["permissions"]) == corretor_perms
        # clone of custom profile
        r2 = s.post(f"{API}/perfis-acesso/clonar", json={"origem": p["id"], "nome": nome + " B"})
        assert r2.status_code == 200
        CREATED["perfis"].append(r2.json()["id"])
        assert r2.json()["clonado_de"] == nome
        # edit custom profile via settings PUT (keeps perfis)
        extra = "config.gerenciar"
        perfis = [{**x, "permissions": x["permissions"] + [extra]} if x["id"] == p["id"] else x for x in perm["perfis"]]
        assert s.put(f"{API}/settings/permissions", json={"roles": perm["roles"], "perfis": perfis}).status_code == 200
        perm2 = s.get(f"{API}/settings/permissions").json()
        pp = next(x for x in perm2["perfis"] if x["id"] == p["id"])
        assert extra in pp["permissions"]
        # levar to destination user
        uid, em = mk_user()
        r = s.post(f"{API}/perfis-acesso/{p['id']}/levar", json={"destino_ids": [uid]})
        assert r.status_code == 200 and r.json()["alterados"] == 1
        us, _ = sess(em, "Teste@123")
        me = us.get(f"{API}/auth/me").json()
        assert sorted(me["permissions"]) == sorted(pp["permissions"])
        # delete blocked while assigned
        d = s.delete(f"{API}/perfis-acesso/{p['id']}")
        assert d.status_code == 400
        # restore default
        assert s.post(f"{API}/users/{uid}/acesso-padrao").status_code == 200
        me = us.get(f"{API}/auth/me").json()
        assert sorted(me["permissions"]) == corretor_perms
        assert s.delete(f"{API}/perfis-acesso/{p['id']}").status_code == 200
        assert not any(x["id"] == p["id"] for x in s.get(f"{API}/settings/permissions").json().get("perfis", []))

    def test_levar_invalid_targets(self, adm):
        s, me = adm
        r = s.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": f"TEST_56 tgt {SUF}"})
        pid = r.json()["id"]
        CREATED["perfis"].append(pid)
        admin_u = DB.users.find_one({"email": ADMIN})
        assert s.post(f"{API}/perfis-acesso/{pid}/levar", json={"destino_ids": [admin_u["id"]]}).status_code == 400
        assert s.post(f"{API}/perfis-acesso/{pid}/levar", json={"destino_ids": []}).status_code == 400
        assert s.post(f"{API}/perfis-acesso/naoexiste/levar", json={"destino_ids": ["x"]}).status_code == 404

    def test_user_to_user_clone(self, adm):
        s, me = adm
        o_id, o_em = mk_user("GERENTE")
        d_id, d_em = mk_user("CORRETOR")
        o_perms = sorted(sess(o_em, "Teste@123")[0].get(f"{API}/auth/me").json()["permissions"])
        r = s.post(f"{API}/users/{o_id}/clonar-acesso", json={"destino_ids": [d_id]})
        assert r.status_code == 200, r.text
        ds, _ = sess(d_em, "Teste@123")
        assert sorted(ds.get(f"{API}/auth/me").json()["permissions"]) == o_perms
        assert DB.users.find_one({"id": d_id})["acesso_clonado_de"]["id"] == o_id
        # cannot target self/origin/admin
        assert s.post(f"{API}/users/{o_id}/clonar-acesso", json={"destino_ids": [o_id]}).status_code == 400
        assert s.post(f"{API}/users/{o_id}/clonar-acesso", json={"destino_ids": [me["id"]]}).status_code == 400
        # users list exposes custom access flag
        lst = s.get(f"{API}/users").json()
        du = next(x for x in lst if x["id"] == d_id)
        print("user fields:", {k: du.get(k) for k in ("permissoes_proprias", "acesso_clonado_de", "perfil_acesso_id")})
        assert s.post(f"{API}/users/{d_id}/acesso-padrao").status_code == 200
        assert "permissoes_proprias" not in DB.users.find_one({"id": d_id})

    def test_non_admin_forbidden(self):
        uid, em = mk_user()
        us, _ = sess(em, "Teste@123")
        assert us.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": "TEST_56 forbid"}).status_code == 403
        assert us.post(f"{API}/users/{uid}/clonar-acesso", json={"destino_ids": [uid]}).status_code == 403

    def test_put_permissions_without_perfis(self, adm):
        """Regression risk: PUT without 'perfis' key wipes custom profiles."""
        s, _ = adm
        r = s.post(f"{API}/perfis-acesso/clonar", json={"origem": "CORRETOR", "nome": f"TEST_56 keep {SUF}"})
        pid = r.json()["id"]
        CREATED["perfis"].append(pid)
        perm = s.get(f"{API}/settings/permissions").json()
        s.put(f"{API}/settings/permissions", json={"roles": perm["roles"]})
        after = s.get(f"{API}/settings/permissions").json()
        kept = any(x["id"] == pid for x in after.get("perfis", []))
        if not kept:  # restore other profiles
            s.put(f"{API}/settings/permissions", json={"roles": perm["roles"], "perfis": perm["perfis"]})
        assert kept, "PUT /settings/permissions without 'perfis' wiped custom profiles"


# ---------- Item 5: Unique entrada < 3% with commission ----------
def calc(s, params):
    r = s.post(f"{API}/calc", json={"loteamento_id": UNI, "lote_id": LOT_199, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


class TestUnique:
    def test_ato2_comissao_parcelada(self, adm):
        s, _ = adm
        d = calc(s, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "prazo": 180})
        assert not d.get("erros"), d["erros"]
        e = d["entrada"]
        assert e.get("comissao_parcelada") is True
        partes = {p["nome"]: p for p in e["partes"]}
        print("partes:", list(partes), "ato:", e.get("ato"))
        assert abs(e["ato"] - 3999.80) < 0.02
        com = partes["Comissão imobiliária"]
        dif = partes["Parcelas da diferença até 3%"]
        assert len(com["parcelas"]) == 3
        assert [x["vencimento"] for x in com["parcelas"]] == [x["vencimento"] for x in dif["parcelas"]]
        assert abs(sum(x["valor"] for x in com["parcelas"]) - com["valor"]) < 0.02
        itens = {i["rotulo"]: i for i in e["quadro"]["itens"]}
        it = itens.get("Parcelas da entrada (Urba + imobiliária)")
        assert it, list(itens)
        assert abs(it["valor"] - (dif["valor"] + com["valor"])) < 0.02
        assert it["detalhe"].startswith("3 ×")

    def test_ato3_unchanged(self, adm):
        s, _ = adm
        d = calc(s, {"entrada_tipo": "pct", "entrada_valor": 3, "entrada_parcelas": 0, "prazo": 180})
        assert not d.get("erros"), d["erros"]
        e = d["entrada"]
        assert not e.get("comissao_parcelada")
        partes = {p["nome"]: p for p in e["partes"]}
        com = partes["Comissão imobiliária"]
        assert len(com["parcelas"]) == 1
        assert abs(e["ato"] - (5999.70 + com["valor"])) < 0.02
