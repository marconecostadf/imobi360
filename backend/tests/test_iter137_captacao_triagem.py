# Iter137 – Etapa 1 Captação: integrações, mapeamentos, simulação TESTE, Triagem SDR (lock/ações), webhook Meta
import os
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
VALE = "8b1ca920-c88d-4754-8f81-d201c2734f2b"  # Vale do Sol: sem roleta (não mexe em roleta real)
CREATED = {"leads": [], "maps": []}


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return s


@pytest.fixture(scope="module")
def adm():
    s = login("admin@luhimoveis.com.br", "Admin@123")
    s.headers["X-Modo-Teste"] = "1"
    return s


@pytest.fixture(scope="module")
def adm_real(adm):
    s = requests.Session()
    s.headers["Authorization"] = adm.headers["Authorization"]
    return s


@pytest.fixture(scope="module")
def sdr1():
    return login("test_cap137_sdr1@x.com", "Teste@123")


@pytest.fixture(scope="module")
def sdr2():
    return login("test_cap137_sdr2@x.com", "Teste@123")


@pytest.fixture(scope="module")
def ger():
    return login("test_cap137_ger@x.com", "Teste@123")


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if CREATED["leads"]:
        mdb.leads.delete_many({"id": {"$in": CREATED["leads"]}, "teste": True})
    mids = CREATED["maps"] + [m["id"] for m in mdb.origem_mapeamentos.find({"chave": {"$regex": "^test_form_137"}}, {"id": 1})]
    if mids:
        mdb.origem_mapeamentos.delete_many({"id": {"$in": mids}})


def simular(s, canal="link", **kw):
    r = s.post(f"{API}/captacao/testar/{canal}", json={"simular": True, **kw})
    assert r.status_code == 200, r.text
    d = r.json()
    if d.get("simulacao"):
        CREATED["leads"].append(d["simulacao"]["lead_id"])
    return d


def real_notifs():
    real = [u["id"] for u in mdb.users.find({"teste": {"$ne": True}}, {"id": 1})]
    return mdb.notifications.count_documents({"user_id": {"$in": real}})


# ---- Status / config / permissões ----
class TestStatus:
    def test_status_admin(self, adm):
        r = adm.get(f"{API}/captacao/status")
        assert r.status_code == 200
        d = r.json()
        assert [c["canal"] for c in d["canais"]] == ["link", "lead_ads", "direct", "central"]
        assert d["webhook_url"].endswith("/api/meta/webhook") and d["exclusao_url"].endswith("/api/meta/exclusao-dados")
        assert isinstance(d["verify_token"], str) and len(d["verify_token"]) > 10
        assert all(not c["conectado"] for c in d["canais"])

    def test_status_perms(self, ger, sdr1):
        assert ger.get(f"{API}/captacao/status").status_code == 403
        assert sdr1.get(f"{API}/captacao/status").status_code == 403
        assert requests.get(f"{API}/captacao/status").status_code in (401, 403)
        assert sdr1.get(f"{API}/triagem").status_code == 200
        assert ger.get(f"{API}/captacao/mapeamentos").status_code == 200  # triagem.mapear
        assert ger.post(f"{API}/captacao/mapeamentos", json={"tipo": "formulario", "chave": "x", "produto_id": VALE}).status_code == 403

    def test_config_and_restore(self, adm):
        try:
            assert adm.put(f"{API}/captacao/config", json={"triagem_min": 30, "numero_central": "+55 (62) 99999-0137"}).status_code == 200
            d = adm.get(f"{API}/captacao/status").json()
            assert d["triagem_min"] == 30 and d["numero_central"] == "62999990137"
            adm.put(f"{API}/captacao/config", json={"triagem_min": 1, "numero_central": ""})
            assert adm.get(f"{API}/captacao/status").json()["triagem_min"] == 5
        finally:
            adm.put(f"{API}/captacao/config", json={"triagem_min": 15, "numero_central": ""})
        d = adm.get(f"{API}/captacao/status").json()
        assert d["triagem_min"] == 15 and d["numero_central"] == ""

    def test_testar_sem_simular(self, adm):
        for c in ("link", "lead_ads", "direct", "central"):
            r = adm.post(f"{API}/captacao/testar/{c}", json={"simular": False})
            assert r.status_code == 200 and r.json()["conectado"] is False and r.json()["simulacao"] is None
        assert adm.post(f"{API}/captacao/testar/xyz", json={}).status_code == 404


# ---- Simulação TESTE + mapeamento ----
class TestSimulacao:
    def test_sem_mapeamento_vai_triagem_teste(self, adm, sdr1):
        before = real_notifs()
        d = simular(adm, "lead_ads", nome="TEST_ Form 137", formulario="TEST_FORM_137_NOMAP")
        assert d["simulacao"]["triagem"] is True
        ld = mdb.leads.find_one({"id": d["simulacao"]["lead_id"]})
        assert ld["teste"] is True and ld["status"] == "triagem" and ld["triagem"]["status"] == "aguardando"
        assert ld["captacao"]["formulario"]["id"] == "TEST_FORM_137_NOMAP"
        assert real_notifs() == before, "lead TESTE notificou usuário real"
        assert mdb.notifications.count_documents({"user_id": "test-cap137-sdr1", "event": "triagem.nova"}) >= 1
        ids = [x["id"] for x in sdr1.get(f"{API}/triagem").json()["leads"]]
        assert ld["id"] in ids

    def test_simular_sem_header_nao_notifica_real(self, adm_real):
        before = real_notifs()
        d = simular(adm_real, "direct")
        ld = mdb.leads.find_one({"id": d["simulacao"]["lead_id"]})
        assert ld["teste"] is True and ld["instagram"]["usuario"] == "teste_instagram"
        assert real_notifs() == before
        # lead TESTE não aparece na fila real
        assert ld["id"] not in [x["id"] for x in adm_real.get(f"{API}/triagem").json()["leads"]]

    def test_dedupe_telefone(self, adm):
        d1 = simular(adm, "link", nome="TEST_ Dup", telefone="5562900137137")
        d2 = simular(adm, "central", nome="TEST_ Dup2", telefone="62900137137")
        assert d2["simulacao"].get("duplicado") is True and d2["simulacao"]["lead_id"] == d1["simulacao"]["lead_id"]
        ld = mdb.leads.find_one({"id": d1["simulacao"]["lead_id"]})
        assert len(ld["contatos"]) == 2

    def test_mapeamento_crud_e_roleta(self, adm):
        r = adm.post(f"{API}/captacao/mapeamentos", json={"canal": "qualquer", "tipo": "formulario", "chave": "TEST_FORM_137_MAP", "nome": "TEST_ map", "produto_id": VALE})
        assert r.status_code == 200, r.text
        m = r.json()
        CREATED["maps"].append(m["id"])
        assert m["chave"] == "test_form_137_map" and m["produto_nome"]
        assert any(x["id"] == m["id"] for x in adm.get(f"{API}/captacao/mapeamentos").json()["itens"])
        assert adm.post(f"{API}/captacao/mapeamentos", json={"tipo": "formulario", "chave": "test_form_137_map", "produto_id": VALE}).status_code == 409
        assert adm.post(f"{API}/captacao/mapeamentos", json={"tipo": "bogus", "chave": "a", "produto_id": VALE}).status_code == 400
        assert adm.post(f"{API}/captacao/mapeamentos", json={"tipo": "formulario", "chave": "a", "produto_id": "nope"}).status_code == 400
        assert adm.put(f"{API}/captacao/mapeamentos/{m['id']}", json={"canal": "qualquer", "tipo": "formulario", "chave": "TEST_FORM_137_MAP", "nome": "TEST_ map2", "produto_id": VALE}).status_code == 200
        assert mdb.origem_mapeamentos.find_one({"id": m["id"]})["nome"] == "TEST_ map2"
        assert adm.put(f"{API}/captacao/mapeamentos/nao-existe", json={"tipo": "formulario", "chave": "zz_test_137", "produto_id": VALE}).status_code == 404
        d = simular(adm, "lead_ads", nome="TEST_ Mapeado", formulario="TEST_FORM_137_MAP")
        assert not d["simulacao"].get("triagem")
        assert "roleta" in d["simulacao"]
        ld = mdb.leads.find_one({"id": d["simulacao"]["lead_id"]})
        assert ld["produto"]["id"] == VALE and ld["captacao"]["mapeamento_id"] == m["id"] and ld["status"] != "triagem"
        assert adm.delete(f"{API}/captacao/mapeamentos/{m['id']}").status_code == 200
        assert mdb.origem_mapeamentos.find_one({"id": m["id"]}) is None


# ---- Triagem: trava, ações ----
class TestTriagem:
    def _novo(self, adm, form=None):
        d = simular(adm, "lead_ads", nome="TEST_ Triagem", **({"formulario": form} if form else {}))
        return d["simulacao"]["lead_id"]

    def test_lock_e_descartar(self, adm, sdr1, sdr2, ger):
        lid = self._novo(adm)
        r = sdr1.post(f"{API}/triagem/{lid}/abrir")
        assert r.status_code == 200 and r.json()["triagem"]["por_id"] == "test-cap137-sdr1"
        r2 = sdr2.post(f"{API}/triagem/{lid}/abrir")
        assert r2.status_code == 409 and "Em triagem por TEST_ SDR Um" in r2.text
        assert sdr2.post(f"{API}/triagem/{lid}/acao", json={"acao": "atender"}).status_code == 409
        assert ger.post(f"{API}/triagem/{lid}/abrir").status_code == 200  # gestor pode abrir
        assert sdr1.post(f"{API}/triagem/{lid}/abrir").json()["triagem"]["por_id"] == "test-cap137-sdr1"
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "descartar"}).status_code == 400
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "xpto"}).status_code == 400
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "descartar", "motivo": "Spam"}).status_code == 200
        ld = mdb.leads.find_one({"id": lid})
        assert ld["status"] == "perdido" and ld["triagem"]["status"] == "descartada" and ld["triagem"]["destino"] == "descartado"
        assert sdr1.post(f"{API}/triagem/{lid}/abrir").status_code == 404

    def test_atender(self, adm, sdr1):
        lid = self._novo(adm)
        sdr1.post(f"{API}/triagem/{lid}/abrir")
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "atender"}).status_code == 200
        ld = mdb.leads.find_one({"id": lid})
        assert ld["status"] == "atribuido" and ld["corretor_id"] == "test-cap137-sdr1" and ld["triagem"]["destino"] == "atender"

    def test_roleta_com_mapeamento(self, adm, sdr1, ger):
        lid = self._novo(adm, "TEST_FORM_137_TRI")
        sdr1.post(f"{API}/triagem/{lid}/abrir")
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "roleta"}).status_code == 400
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "roleta", "produto_id": VALE, "criar_mapeamento": True}).status_code == 403
        r = ger.post(f"{API}/triagem/{lid}/acao", json={"acao": "roleta", "produto_id": VALE, "criar_mapeamento": True})
        assert r.status_code == 200, r.text
        mp = r.json()["mapeamento"]
        CREATED["maps"].append(mp["id"])
        assert mp["chave"] == "test_form_137_tri" and mp["via"] == "triagem"
        ld = mdb.leads.find_one({"id": lid})
        assert ld["produto"]["id"] == VALE and ld["triagem"]["destino"] == "roleta" and ld["status"] != "triagem"
        # próximo lead do mesmo formulário vai direto para a roleta
        d = simular(adm, "lead_ads", nome="TEST_ Tri2", formulario="TEST_FORM_137_TRI")
        assert not d["simulacao"].get("triagem")

    def test_corretor(self, adm, sdr1):
        lid = self._novo(adm)
        sdr1.post(f"{API}/triagem/{lid}/abrir")
        cs = sdr1.get(f"{API}/triagem/corretores", params={"produto_id": VALE})
        assert cs.status_code == 200
        assert sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "corretor", "corretor_id": "test-cap137-cor"}).status_code == 400
        r = sdr1.post(f"{API}/triagem/{lid}/acao", json={"acao": "corretor", "corretor_id": "test-cap137-cor", "produto_id": VALE})
        assert r.status_code == 200, r.text
        ld = mdb.leads.find_one({"id": lid})
        assert ld["corretor_id"] == "test-cap137-cor" and ld["triagem"]["destino"] == "corretor" and ld["produto"]["id"] == VALE

    def test_relatorio(self, adm):
        r = adm.get(f"{API}/relatorios/triagem")
        assert r.status_code == 200 and {"quantidade", "aguardando", "destinos", "tempo_medio_min"} <= set(r.json())


# ---- Webhook Meta ----
class TestMeta:
    def test_verify(self, adm):
        tok = adm.get(f"{API}/captacao/status").json()["verify_token"]
        r = requests.get(f"{API}/meta/webhook", params={"hub.mode": "subscribe", "hub.verify_token": tok, "hub.challenge": "137abc"})
        assert r.status_code == 200 and r.text == "137abc"
        assert requests.get(f"{API}/meta/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"}).status_code == 403

    def test_post_sem_assinatura(self):
        assert requests.post(f"{API}/meta/webhook", json={"object": "page"}).status_code == 401
        assert requests.post(f"{API}/meta/webhook", json={"object": "page"}, headers={"X-Hub-Signature-256": "sha256=00"}).status_code == 401

    def test_exclusao(self):
        assert requests.post(f"{API}/meta/exclusao-dados", data={"signed_request": "a.b"}).status_code == 503
