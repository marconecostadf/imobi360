# Iter55 — NOVA RODADA 7 itens: signup validation, Produtos rename, Pix, lead delete cascade, re-entry, roleta forma, notif horario
import os, random, uuid, datetime
import pytest, requests, bcrypt
from pymongo import MongoClient
from dotenv import dotenv_values

FE = dotenv_values("/app/frontend/.env")
BE = dotenv_values("/app/backend/.env")
BASE_URL = FE["REACT_APP_BACKEND_URL"].rstrip("/")
API = BASE_URL + "/api"
DB = MongoClient(BE["MONGO_URL"])[BE["DB_NAME"]]
UNIQUE = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOTANICO = "99475aa1-0ad1-428f-8839-e565634a9fc1"
SUF = uuid.uuid4().hex[:6]
CREATED = {"users": [], "leads": [], "roletas": [], "agenda": []}


def gen_cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    return r


@pytest.fixture(scope="module")
def adm():
    r = login("admin@luhimoveis.com.br", "Admin@123")
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def mk_user(role, produto=None, name=None):
    uid = f"TESTE55-{role}-{SUF}-{uuid.uuid4().hex[:4]}"
    em = f"teste55_{role.lower()}_{uuid.uuid4().hex[:6]}@x.com"
    cpf = gen_cpf()
    DB.users.insert_one({"id": uid, "name": name or f"TESTE CORRETOR {role} {SUF}", "email": em, "role": role, "active": True, "pending": False,
                         "cadastro_completo": True, "must_change_password": False, "cpf": cpf, "password_hash": bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode(),
                         "produto": produto or {"modo": "todos", "itens": []}, "created_at": datetime.datetime.utcnow().isoformat() + "+00:00", "permissions": []})
    CREATED["users"].append(uid)
    return uid, em, cpf


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    s = requests.Session()
    r = login("admin@luhimoveis.com.br", "Admin@123")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    left = [l for l in CREATED["leads"] if DB.leads.find_one({"id": l})]
    if left:
        s.post(f"{API}/leads/excluir", json={"lead_ids": left, "motivo": "Teste", "confirmacao": "EXCLUIR"})
    for rid in CREATED["roletas"]:
        s.delete(f"{API}/roletas/{rid}")
    DB.agenda.delete_many({"id": {"$in": CREATED["agenda"]}})
    for lid in CREATED["leads"]:
        DB.leads_excluidos.delete_many({"lead_id": lid})
        DB.notifications.delete_many({"link": {"$regex": lid}})
    if CREATED["users"]:
        DB.notifications.delete_many({"user_id": {"$in": CREATED["users"]}})
        DB.sessions.delete_many({"user_id": {"$in": CREATED["users"]}})
        DB.users.delete_many({"id": {"$in": CREATED["users"]}})


def new_lead(adm, tel, prod=UNIQUE, corretor_id=None):
    body = {"nome": f"TESTE55 LEAD {SUF}", "telefone": tel, "produto_id": prod, "origem": "Instagram"}
    if corretor_id:
        body["corretor_id"] = corretor_id
    r = adm.post(f"{API}/leads", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    if d["id"] not in CREATED["leads"]:
        CREATED["leads"].append(d["id"])
    return d


def tel():
    return "6199" + str(random.randint(1000000, 9999999))


# ---------- Signup ----------
class TestSignup:
    def test_signup_invalid_returns_field_errors(self):
        r = requests.post(f"{API}/auth/signup", json={"name": "X", "email": "bad", "password": "abc", "confirm": "abd", "cpf": "123", "phone": "1", "birth_date": "2015-01-01", "creci": ""})
        assert r.status_code == 400, r.text
        d = r.json()["detail"]
        assert d["code"] == "campos_invalidos"
        for k in ("name", "cpf", "email", "phone", "birth_date", "creci", "password", "confirm", "aceite_termos"):
            assert k in d["erros"], k

    def test_signup_empty_body_fields(self):
        r = requests.post(f"{API}/auth/signup", json={"name": "", "email": "", "password": ""})
        assert r.status_code == 400, r.text
        assert r.json()["detail"]["code"] == "campos_invalidos"

    def test_signup_duplicate_email(self):
        r = requests.post(f"{API}/auth/signup", json={"name": "TESTE Dup", "email": "admin@luhimoveis.com.br", "password": "abc12345", "confirm": "abc12345",
                                                     "cpf": gen_cpf(), "phone": "61999998888", "birth_date": "1990-01-01", "creci": "X1", "aceite_termos": True})
        assert r.status_code == 400
        assert r.json()["detail"]["erros"]["email"] == "Este e-mail já possui cadastro"

    def test_signup_valid_then_login_no_forced_change(self):
        em = f"teste55_signup_{SUF}@x.com"
        r = requests.post(f"{API}/auth/signup", json={"name": f"TESTE Signup {SUF}", "email": em, "password": "Senha1234", "confirm": "Senha1234", "cpf": gen_cpf(),
                                                     "phone": "61988887777", "birth_date": "1990-05-05", "creci": f"T{SUF}", "aceite_termos": True})
        u = DB.users.find_one({"email": em})
        if u:
            CREATED["users"].append(u["id"])
        assert r.status_code == 200, r.text
        assert "Cadastro enviado para aprovação" in r.json()["message"]
        assert u["must_change_password"] is False and u["pending"] is True
        lg = login(em, "Senha1234")
        assert lg.status_code == 200, lg.text
        assert lg.json()["user"].get("must_change_password") in (False, None)


# ---------- Produtos rename ----------
class TestProdutos:
    def test_meta_permission_label(self, adm):
        r = adm.get(f"{API}/meta")
        assert r.status_code == 200
        perms = r.json()["permissions"]
        assert perms.get("loteamentos.ver") == "Ver produtos"
        assert not any("oteamento" in str(v) for v in perms.values()), [v for v in perms.values() if "oteamento" in str(v)]


# ---------- Pix ----------
class TestPix:
    def test_pix_user_and_cadastro(self, adm):
        uid, em, cpf = mk_user("CORRETOR", name=f"TESTE PIX CORRETOR {SUF}")
        nome = f"TESTE PIX CORRETOR {SUF}"
        bad = adm.put(f"{API}/users/{uid}/pix", json={"tipo": "email", "chave": "naoemail", "titular": nome, "titular_doc": cpf})
        assert bad.status_code == 400
        assert not (DB.users.find_one({"id": uid}).get("pix_historico"))
        ok = adm.put(f"{API}/users/{uid}/pix", json={"tipo": "email", "chave": f"pix{SUF}@x.com", "titular": nome, "titular_doc": cpf})
        assert ok.status_code == 200, ok.text
        u = DB.users.find_one({"id": uid})
        assert u["pix"]["chave"] == f"pix{SUF}@x.com" and len(u["pix_historico"]) == 1
        h = adm.get(f"{API}/users/{uid}/pix-historico").json()
        assert h and "email" in h[0]["para"]
        body = {"name": nome, "cpf": cpf, "birth_date": "1990-01-01", "phone": "61999990000", "creci": f"C{SUF}",
                "endereco": {"cep": "70000000", "logradouro": "Rua A", "numero": "1", "bairro": "B", "cidade": "Brasília", "uf": "DF"},
                "produto": {"modo": "focado", "itens": [BOTANICO]}, "pix": {"tipo": "aleatoria", "chave": str(uuid.uuid4()), "titular": nome, "titular_doc": cpf},
                "notif_horario": {"inicio": "09:00", "fim": "17:00"}}
        r = adm.put(f"{API}/equipe/{uid}/cadastro", json=body)
        assert r.status_code == 200, r.text
        u = DB.users.find_one({"id": uid})
        assert u["pix"]["tipo"] == "aleatoria" and u["pix"]["chave"] == body["pix"]["chave"]
        assert u["notif_horario"] == {"inicio": "09:00", "fim": "17:00"}
        assert len(u["pix_historico"]) == 2
        bad2 = adm.put(f"{API}/equipe/{uid}/cadastro", json={**body, "pix": {"tipo": "cpf", "chave": "11111111111", "titular": nome, "titular_doc": cpf}})
        assert bad2.status_code == 400
        assert len(DB.users.find_one({"id": uid})["pix_historico"]) == 2


# ---------- Lead delete ----------
class TestExcluir:
    def test_preview_and_delete(self, adm):
        d = new_lead(adm, tel())
        lid = d["id"]
        pv = adm.post(f"{API}/leads/exclusao/preview", json={"lead_ids": [lid]})
        assert pv.status_code == 200 and pv.json()[0]["lead"]["id"] == lid and pv.json()[0]["tem_venda"] is False
        r = adm.post(f"{API}/leads/excluir", json={"lead_ids": [lid], "motivo": ""})
        assert r.status_code == 400
        r = adm.post(f"{API}/leads/excluir", json={"lead_ids": [lid], "motivo": "Outro", "motivo_texto": ""})
        assert r.status_code == 400
        r = adm.post(f"{API}/leads/excluir", json={"lead_ids": [lid], "motivo": "Teste"})
        assert r.status_code == 200 and r.json()["excluidos"] == 1
        assert adm.get(f"{API}/leads/{lid}").status_code == 404
        log = adm.get(f"{API}/lead-exclusoes/log").json()
        assert any(x["lead_id"] == lid and x["motivo"] == "Teste" for x in log)

    def test_non_admin_forbidden(self, adm):
        uid, em, _ = mk_user("GERENTE")
        s = requests.Session()
        s.headers["Authorization"] = "Bearer " + login(em, "Teste@123").json()["token"]
        assert s.post(f"{API}/leads/exclusao/preview", json={"lead_ids": ["x"]}).status_code == 403
        assert s.post(f"{API}/leads/excluir", json={"lead_ids": ["x"], "motivo": "Teste"}).status_code == 403
        assert s.get(f"{API}/lead-exclusoes/log").status_code == 403

    def test_bulk_and_venda_confirm(self, adm):
        a, b = new_lead(adm, tel())["id"], new_lead(adm, tel())["id"]
        cid = f"TESTE55-cli-{SUF}"
        DB.people.insert_one({"id": cid, "nome": "TESTE55 CLIENTE", "lead_id": a})
        DB.leads.update_one({"id": a}, {"$set": {"cliente_id": cid}})
        DB.propostas.insert_one({"id": f"TESTE55-prop-{SUF}", "cliente_id": cid, "venda": False, "status": "rascunho", "loteamento": {"nome": "Unique"}, "lote": {}})
        r = adm.post(f"{API}/leads/excluir", json={"lead_ids": [a, b], "motivo": "Teste", "excluir_cliente": True})
        assert r.status_code == 400 and r.json()["detail"]["code"] == "confirmar_venda"
        r = adm.post(f"{API}/leads/excluir", json={"lead_ids": [a, b], "motivo": "Teste", "excluir_cliente": True, "confirmacao": "excluir"})
        assert r.status_code == 200 and r.json()["excluidos"] == 2
        assert not DB.propostas.find_one({"id": f"TESTE55-prop-{SUF}"}) and not DB.people.find_one({"id": cid})


# ---------- Re-entry ----------
class TestReentrada:
    def test_same_product_no_duplicate(self, adm):
        cor, _, _ = mk_user("CORRETOR", {"modo": "todos", "itens": []})
        t = tel()
        d1 = new_lead(adm, t, UNIQUE, corretor_id=cor)
        n0 = DB.leads.count_documents({"telefone": t})
        d2 = adm.post(f"{API}/leads", json={"nome": "TESTE55 LEAD 2", "telefone": t, "produto_id": UNIQUE, "origem": "Site"}).json()
        assert d2.get("reentrada") is True and d2["id"] == d1["id"] and d2["regra"] == "mesmo_produto", d2
        assert DB.leads.count_documents({"telefone": t}) == n0 == 1
        ld = adm.get(f"{API}/leads/{d1['id']}").json()
        assert ld.get("reentrada") and any("Nova entrada" in (h.get("descricao") or h.get("texto") or str(h)) for h in ld.get("historico", []))

    def test_vende_os_dois(self, adm):
        cor, _, _ = mk_user("CORRETOR", {"modo": "focado", "itens": [UNIQUE, BOTANICO]})
        t = tel()
        d1 = new_lead(adm, t, BOTANICO, corretor_id=cor)
        d2 = adm.post(f"{API}/leads", json={"nome": "X", "telefone": t, "produto_id": UNIQUE}).json()
        assert d2["regra"] == "vende_os_dois"
        ld = DB.leads.find_one({"id": d1["id"]})
        assert ld["produto"]["id"] == UNIQUE and ld["corretor_id"] == cor

    def test_transfer_no_agenda(self, adm):
        cor, _, _ = mk_user("CORRETOR", {"modo": "focado", "itens": [BOTANICO]})
        t = tel()
        d1 = new_lead(adm, t, BOTANICO, corretor_id=cor)
        d2 = adm.post(f"{API}/leads", json={"nome": "X", "telefone": t, "produto_id": UNIQUE}).json()
        assert d2["regra"] == "transferido", d2
        ld = DB.leads.find_one({"id": d1["id"]})
        assert ld["produto"]["id"] == UNIQUE and ld.get("corretor_id") != cor

    def test_transfer_pending_and_decide(self, adm):
        cor, _, _ = mk_user("CORRETOR", {"modo": "focado", "itens": [BOTANICO]})
        t = tel()
        d1 = new_lead(adm, t, BOTANICO, corretor_id=cor)
        lid = d1["id"]
        assert adm.post(f"{API}/leads/{lid}/transferencia-pendente", json={"opcao": "manter"}).status_code == 404
        agid = f"TESTE55-ag-{uuid.uuid4().hex[:6]}"
        CREATED["agenda"].append(agid)
        ini = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).isoformat()
        DB.agenda.insert_one({"id": agid, "lead_id": lid, "status": "agendado", "corretor_id": cor, "inicio": ini, "tipo": "visita"})
        d2 = adm.post(f"{API}/leads", json={"nome": "X", "telefone": t, "produto_id": UNIQUE}).json()
        assert d2["regra"] == "transferencia_pendente", d2
        assert DB.leads.find_one({"id": lid})["transferencia_pendente"]["agenda"]["id"] == agid
        assert adm.post(f"{API}/leads/{lid}/transferencia-pendente/observacao", json={"texto": "TESTE obs"}).status_code == 200
        assert adm.post(f"{API}/leads/{lid}/transferencia-pendente", json={"opcao": "xx"}).status_code == 400
        r = adm.post(f"{API}/leads/{lid}/transferencia-pendente", json={"opcao": "manter"})
        assert r.status_code == 200
        ld = DB.leads.find_one({"id": lid})
        assert not ld.get("transferencia_pendente") and ld["corretor_id"] == cor

    def test_reactivate_closed(self, adm):
        t = tel()
        d1 = new_lead(adm, t, UNIQUE)
        DB.leads.update_one({"id": d1["id"]}, {"$set": {"status": "perdido", "encerrado": {"motivo": "x"}}})
        d2 = adm.post(f"{API}/leads", json={"nome": "X", "telefone": t, "produto_id": UNIQUE}).json()
        assert d2["regra"] == "reativado"
        ld = DB.leads.find_one({"id": d1["id"]})
        assert ld["status"] == "novo" and not ld.get("encerrado")


# ---------- Roleta forma ----------
class TestRoleta:
    def test_forma(self, adm):
        c1, _, _ = mk_user("CORRETOR")
        c2, _, _ = mk_user("CORRETOR")
        body = {"nome": f"TESTE55 ROLETA {SUF}", "produto_id": UNIQUE, "membros": [{"user_id": c1}, {"user_id": c2}], "status": "pausada", "forma": "invalida"}
        assert adm.post(f"{API}/roletas", json=body).status_code == 400
        body["forma"] = "aleatoria"
        r = adm.post(f"{API}/roletas", json=body)
        assert r.status_code == 200, r.text
        rid = r.json()["id"]
        CREATED["roletas"].append(rid)
        g = adm.get(f"{API}/roletas/{rid}").json()
        assert g["forma"] == "aleatoria"
        body["forma"] = "sequencial"
        assert adm.put(f"{API}/roletas/{rid}", json=body).status_code == 200
        assert adm.get(f"{API}/roletas/{rid}").json()["forma"] == "sequencial"
        p = adm.get(f"{API}/roletas/{rid}/painel")
        assert p.status_code == 200, p.text
        txt = str(p.json())
        assert "rodada" in txt and "proximo" in txt


# ---------- Notification hours ----------
class TestNotif:
    def test_notif_horario(self, adm):
        uid, em, _ = mk_user("CORRETOR")
        s = requests.Session()
        s.headers["Authorization"] = "Bearer " + login(em, "Teste@123").json()["token"]
        p = s.get(f"{API}/me/notif-prefs").json()
        assert p["horario"] == {"inicio": "08:00", "fim": "18:00"}, p
        assert s.put(f"{API}/me/notif-horario", json={"inicio": "25:00", "fim": "18:00"}).status_code == 400
        assert s.put(f"{API}/me/notif-horario", json={"inicio": "08:00", "fim": "08:00"}).status_code == 400
        r = s.put(f"{API}/me/notif-horario", json={"inicio": "07:30", "fim": "19:00"})
        assert r.status_code == 200 and r.json()["horario"] == {"inicio": "07:30", "fim": "19:00"}
        assert s.get(f"{API}/me/notif-prefs").json()["horario"]["inicio"] == "07:30"
        st = s.get(f"{API}/me/plantao-notif").json()
        assert st["em_plantao"] is False and st["bloqueado"] is False
