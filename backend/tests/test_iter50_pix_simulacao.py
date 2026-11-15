# Iter50: Pix "Usar meu CPF/nome" titular rules (users + people) and orçamento por valor (simulação sem lote)
# Requires: python tests/ui_setup_iter48.py setup  (TEST users in /tmp/ui48.json) and TEST client id in /tmp/cli_sim
import os, json, random, io
import pytest, requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/ui48.json"))
CLI = open("/tmp/cli_sim").read().strip()
BOT, UNI, BRI = "99475aa1-0ad1-428f-8839-e565634a9fc1", "8ccbd960-8fcf-470c-a704-a48252529b7e", "4ad03cb8-50c8-4db1-bf48-869630affb65"
LOT_Q10L45 = "536548f2-6907-45b1-9c8f-ed38fae9011f"
CREATED = {"people": [], "orc": []}


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n)); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def cnpj():
    n = [random.randint(0, 9) for _ in range(8)] + [0, 0, 0, 1]
    for w in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        s = sum(a * b for a, b in zip(n, w)); d = 11 - s % 11; n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def cor():
    return login(ST["emails"]["cor"], ST["pw"])


@pytest.fixture(scope="module")
def ger():
    return login(ST["emails"]["ger"], ST["pw"])


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for pid in CREATED["people"]:
        mdb.people.delete_one({"id": pid})
        mdb.notifications.delete_many({"link": f"/proprietarios/{pid}"})
    for oid in CREATED["orc"]:
        mdb.orcamentos.delete_one({"id": oid})


def corretor_doc():
    return mdb.users.find_one({"id": ST["users"]["cor"]}, {"_id": 0})


# ---------- Pix: users ----------
class TestPixUser:
    def test_same_titular_ok_and_hist(self, cor):
        u = corretor_doc(); n0 = len(u.get("pix_historico") or [])
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "cpf", "chave": u["cpf"], "titular": u["name"], "titular_doc": u["cpf"]})
        assert r.status_code == 200, r.text
        assert r.json()["pix"]["chave"] == u["cpf"]
        u2 = corretor_doc()
        assert len(u2["pix_historico"]) == n0 + 1
        assert mdb.notifications.find_one({"title": "Chave Pix alterada", "message": {"$regex": "TEST_CORRETOR I48"}}) is not None or \
            mdb.notifications.find_one({"titulo": "Chave Pix alterada"}) is not None

    def test_accent_case_insensitive_name(self, cor):
        u = corretor_doc()
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "email", "chave": "test_i50@x.com", "titular": "  test_corretor   í48 ", "titular_doc": u["cpf"]})
        assert r.status_code == 200, r.text

    def test_diff_doc_rejected(self, cor):
        u = corretor_doc()
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "email", "chave": "a@x.com", "titular": u["name"], "titular_doc": cpf()})
        assert r.status_code == 400 and "O titular do Pix deve ser o próprio cadastrado" in r.json()["detail"]

    def test_diff_name_rejected(self, cor):
        u = corretor_doc()
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "email", "chave": "a@x.com", "titular": "OUTRA PESSOA", "titular_doc": u["cpf"]})
        assert r.status_code == 400 and "O titular do Pix deve ser o próprio cadastrado" in r.json()["detail"]

    def test_users_pix_non_admin_403(self, ger):
        u = corretor_doc()
        r = ger.put(f"{BASE}/users/{u['id']}/pix", json={"tipo": "cpf", "chave": u["cpf"], "titular": u["name"], "titular_doc": u["cpf"]})
        assert r.status_code == 403

    def test_admin_users_pix_rule(self, adm):
        u = corretor_doc()
        r = adm.put(f"{BASE}/users/{u['id']}/pix", json={"tipo": "email", "chave": "a@x.com", "titular": "OUTRA PESSOA", "titular_doc": cpf()})
        assert r.status_code == 400

    def test_liberacao_non_admin_403(self, ger, cor):
        uid = ST["users"]["cor"]
        assert ger.put(f"{BASE}/pix-liberacao/usuario/{uid}", json={"liberado": True}).status_code == 403
        assert cor.put(f"{BASE}/pix-liberacao/usuario/{uid}", json={"liberado": True}).status_code == 403

    def test_liberacao_admin_allows_other_titular(self, adm, cor):
        uid = ST["users"]["cor"]
        r = adm.put(f"{BASE}/pix-liberacao/usuario/{uid}", json={"liberado": True, "motivo": "TEST"})
        assert r.status_code == 200
        assert corretor_doc()["pix_liberado"] is True
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "email", "chave": "b@x.com", "titular": "OUTRA PESSOA", "titular_doc": cpf()})
        assert r.status_code == 200, r.text
        adm.put(f"{BASE}/pix-liberacao/usuario/{uid}", json={"liberado": False})
        r = cor.put(f"{BASE}/me/pix", json={"tipo": "email", "chave": "b@x.com", "titular": "OUTRA PESSOA", "titular_doc": cpf()})
        assert r.status_code == 400

    def test_liberacao_404(self, adm):
        assert adm.put(f"{BASE}/pix-liberacao/usuario/nao-existe", json={"liberado": True}).status_code == 404
        assert adm.put(f"{BASE}/pix-liberacao/xyz/nao-existe", json={"liberado": True}).status_code == 404


# ---------- Pix: people (proprietários) ----------
class TestPixPessoa:
    def _mk(self, adm, doc, nome):
        r = adm.post(f"{BASE}/people", json={"nome": nome, "doc_numero": doc, "tipos": ["proprietario"]})
        assert r.status_code == 200, r.text
        CREATED["people"].append(r.json()["id"])
        return r.json()["id"]

    def test_pf_rules_hist_notif(self, adm):
        doc = cpf(); nome = "TEST_PROP PIX I50"
        pid = self._mk(adm, doc, nome)
        bad = {"nome": nome, "doc_numero": doc, "tipos": ["proprietario"], "bancario": {"pix": "x@x.com", "pix_tipo": "email", "pix_titular": "OUTRO", "pix_titular_doc": doc}}
        r = adm.put(f"{BASE}/people/{pid}", json=bad)
        assert r.status_code == 400 and "titular do Pix" in r.json()["detail"]
        bad["bancario"] = {"pix": "x@x.com", "pix_tipo": "email", "pix_titular": nome, "pix_titular_doc": cpf()}
        assert adm.put(f"{BASE}/people/{pid}", json=bad).status_code == 400
        ok = {"nome": nome, "doc_numero": doc, "tipos": ["proprietario"], "bancario": {"pix": doc, "pix_tipo": "cpf", "pix_titular": "test_prop pix i50", "pix_titular_doc": doc}}
        r = adm.put(f"{BASE}/people/{pid}", json=ok)
        assert r.status_code == 200, r.text
        p = mdb.people.find_one({"id": pid}, {"_id": 0})
        assert any(h["tipo"] == "pix" for h in p["historico"])
        assert mdb.notifications.find_one({"link": f"/proprietarios/{pid}"}) is not None
        # same data again → no new pix history
        n = len([h for h in p["historico"] if h["tipo"] == "pix"])
        adm.put(f"{BASE}/people/{pid}", json=ok)
        p = mdb.people.find_one({"id": pid}, {"_id": 0})
        assert len([h for h in p["historico"] if h["tipo"] == "pix"]) == n
        # liberação pessoa
        assert adm.put(f"{BASE}/pix-liberacao/pessoa/{pid}", json={"liberado": True}).status_code == 200
        bad["bancario"] = {"pix": "y@x.com", "pix_tipo": "email", "pix_titular": "OUTRO", "pix_titular_doc": cpf()}
        r = adm.put(f"{BASE}/people/{pid}", json=bad)
        assert r.status_code == 200, r.text
        assert mdb.people.find_one({"id": pid})["pix_liberado"] is True  # PUT must not wipe liberação

    def test_pj_allowed(self, adm):
        doc = cnpj(); nome = "TEST_PROP PJ I50"
        pid = self._mk(adm, doc, nome)
        r = adm.put(f"{BASE}/people/{pid}", json={"nome": nome, "doc_numero": doc, "tipos": ["proprietario"], "bancario": {"pix": "z@x.com", "pix_tipo": "email", "pix_titular": "SOCIO QUALQUER", "pix_titular_doc": cpf()}})
        assert r.status_code == 200, r.text

    def test_create_with_bad_pix_rejected(self, adm):
        doc = cpf()
        r = adm.post(f"{BASE}/people", json={"nome": "TEST_PROP BAD I50", "doc_numero": doc, "tipos": ["proprietario"], "bancario": {"pix": "z@x.com", "pix_tipo": "email", "pix_titular": "OUTRO", "pix_titular_doc": doc}})
        if r.status_code == 200:
            CREATED["people"].append(r.json()["id"])
        assert r.status_code == 400


# ---------- Orçamento por valor ----------
def plans(d):
    return {p["id"]: (p["series"][0]["qtd"], p["series"][0]["valor"]) for p in d["planos"]}


class TestSimulacao:
    def test_calc_validations(self, adm):
        assert adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "lote_id": LOT_Q10L45, "valor_simulacao": 1000, "params": {}}).status_code == 400
        assert adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "params": {}}).status_code == 400
        assert adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "valor_simulacao": 0, "params": {}}).status_code == 400

    def test_botanico_same_as_lot(self, adm):
        a = adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "valor_simulacao": 149963.48, "params": {"entrada_tipo": "pct", "entrada_valor": 8}}).json()
        b = adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "lote_id": LOT_Q10L45, "params": {"entrada_tipo": "pct", "entrada_valor": 8}}).json()
        assert plans(b)["228"] == (228, 852.56)
        assert plans(a)["228"] == (228, 1112.12)

    def test_botanico_without_campaign_discount(self, adm):
        a = adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "valor_simulacao": 149963.48, "params": {"entrada_tipo": "pct", "entrada_valor": 8, "aplicar_desconto_tabela": False}}).json()
        assert plans(a)["228"] == (228, 1112.12)  # user example matches when Black Friday discount is not applied

    def test_unique_plano_facil(self, adm):
        r = adm.post(f"{BASE}/calc", json={"loteamento_id": UNI, "valor_simulacao": 199990, "params": {"plano_facil": True}})
        assert r.status_code == 200
        d = r.json(); mem = " ".join(d["memoria"])
        assert not d["erros"] and "Ato Urba" in mem and "Desconto Urba" in mem and "PLANO FÁCIL" in mem

    def test_brisas_by_value(self, adm):
        r = adm.post(f"{BASE}/calc", json={"loteamento_id": BRI, "valor_simulacao": 120000, "params": {}})
        assert r.status_code == 200 and r.json()["planos"] and not r.json()["erros"]

    def test_orc_simulacao_flow(self, adm):
        body = {"cliente_id": CLI, "loteamento_id": BOT, "valor_simulacao": 149963.48, "cenarios": [{"nome": "C1", "params": {"entrada_tipo": "pct", "entrada_valor": 8}, "plano_id": "228"}]}
        r = adm.post(f"{BASE}/orcamentos", json=body)
        assert r.status_code == 200, r.text
        oid = r.json()["id"]; CREATED["orc"].append(oid)
        o = adm.get(f"{BASE}/orcamentos/{oid}").json()
        assert o["simulacao"] is True and o["lote_id"] is None and o["valor_simulacao"] == 149963.48
        pdf = adm.get(f"{BASE}/orcamentos/{oid}/pdf")
        assert pdf.status_code == 200
        cd = pdf.headers.get("content-disposition", "")
        print("PDF header:", cd)
        assert "_SIMULACAO_" in cd and cd.split("filename")[1].count("Orcamento_") == 1
        import pypdf
        txt = " ".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(pdf.content)).pages)
        assert "SIMULAÇÃO POR VALOR" in txt and "sem lote definido" in txt
        p = adm.post(f"{BASE}/propostas", json={"orcamento_id": oid})
        assert p.status_code == 400 and "lote" in p.json()["detail"].lower()
        both = {**body, "lote_id": LOT_Q10L45}
        assert adm.put(f"{BASE}/orcamentos/{oid}", json=both).status_code == 400
        body2 = {**body, "valor_simulacao": None, "lote_id": LOT_Q10L45}
        r = adm.put(f"{BASE}/orcamentos/{oid}", json=body2)
        assert r.status_code == 200, r.text
        o = adm.get(f"{BASE}/orcamentos/{oid}").json()
        assert o["simulacao"] is False and o["lote_id"] == LOT_Q10L45 and o["valor_simulacao"] is None and o["lote"] == "45"

    def test_list_shows_simulacao(self, adm):
        r = adm.get(f"{BASE}/orcamentos")
        assert r.status_code == 200
        items = r.json() if isinstance(r.json(), list) else r.json().get("items", [])
        sim = [x for x in items if x.get("id") == "4f64a2e7-872c-49e0-8964-1b8dfb5ac6d5"]
        assert sim and sim[0].get("simulacao") is True
