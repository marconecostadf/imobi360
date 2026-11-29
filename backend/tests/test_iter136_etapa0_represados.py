# Etapa 0 – roleta ligada à escala: represados, presença com GPS, config, locais GPS, contador de leads por período.
# Pré-requisito: python tests/iter136_etapa0_setup.py setup  (dados teste=True, prefixo TEST_E0_)
import os
import pytest
import requests
from pymongo import MongoClient
from dotenv import dotenv_values

FE = dotenv_values("/app/frontend/.env")
BE = dotenv_values("/app/backend/.env")
BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or FE["REACT_APP_BACKEND_URL"]).rstrip("/")
DB = MongoClient(BE["MONGO_URL"])[BE["DB_NAME"]]
P = "TEST_E0_"
REAIS = [u["id"] for u in DB.users.find({"teste": {"$ne": True}, "role": {"$in": ["ADMIN", "GERENTE", "GERENTE_ADM", "DIRETOR", "SDR"]}}, {"_id": 0, "id": 1})]
NQ = {"user_id": {"$in": REAIS}, "event": {"$not": {"$regex": "^sessao"}}}  # ignora o aviso de novo acesso do próprio login do admin
NOTIF0 = DB.notifications.count_documents(NQ)


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def adm_teste(adm):
    s = requests.Session()
    s.headers.update(adm.headers)
    s.headers["X-Modo-Teste"] = "1"
    return s


@pytest.fixture(scope="module")
def ger():
    return login("test_e0_ger@example.com", "Teste@123")


@pytest.fixture(scope="module")
def cor():
    return {k: login(f"test_e0_{k.lower()}@example.com", "Teste@123") for k in "AB"}


# ---- represados
class TestRepresados:
    def test_lista_sem_teste_para_admin_real(self, adm):
        r = adm.get(f"{BASE_URL}/api/roletas/represados")
        assert r.status_code == 200
        assert all(not x["roleta_id"].startswith(P) for x in r.json())  # TESTE não aparece na sessão real

    def test_lista_gerente_teste(self, ger):
        r = ger.get(f"{BASE_URL}/api/roletas/represados")
        assert r.status_code == 200, r.text
        d = {x["roleta_id"]: x for x in r.json()}
        assert P + "ROL_UI" in d and d[P + "ROL_UI"]["quantidade"] == 2
        x = d[P + "ROL_UI"]
        assert x["titulo"].startswith("LEADS REPRESADOS") and x["mais_antigo_min"] >= 20 and len(x["leads"]) == 2

    def test_acao_invalida(self, ger):
        assert ger.post(f"{BASE_URL}/api/roletas/{P}ROL_API/represados", json={"acao": "xpto"}).status_code == 400

    def test_roleta_inexistente(self, ger):
        assert ger.post(f"{BASE_URL}/api/roletas/NAO_EXISTE_E0/represados", json={"acao": "continuar"}).status_code == 404

    def test_corretor_sem_permissao(self, cor):
        assert cor["A"].get(f"{BASE_URL}/api/roletas/represados").status_code == 403

    def test_continuar(self, ger):
        r = ger.post(f"{BASE_URL}/api/roletas/{P}ROL_API/represados", json={"acao": "continuar"})
        assert r.status_code == 200, r.text
        assert r.json()["distribuidos"] == 0 and r.json()["quantidade"] == 1
        assert DB.leads.find_one({"id": f"{P}LEAD_{P}ROL_API_0"})["represado"]
        assert DB.represados_decisoes.count_documents({"roleta_id": P + "ROL_API", "acao": "continuar"}) == 1

    def test_liberar_distribui(self, ger):
        r = ger.post(f"{BASE_URL}/api/roletas/{P}ROL_API/represados", json={"acao": "liberar"})
        assert r.status_code == 200, r.text
        d = r.json()
        x = DB.leads.find_one({"id": f"{P}LEAD_{P}ROL_API_0"}, {"_id": 0})
        print(d, x.get("oferta"), x.get("corretor_id"), x.get("represado"))
        assert d["distribuidos"] == 1
        assert not x.get("represado") and ((x.get("oferta") or {}).get("corretor_id") == P + "A" or x.get("corretor_id") == P + "A")


# ---- config da roleta ligada à escala
class TestConfig:
    def test_get_put_revert(self, adm):
        g = adm.get(f"{BASE_URL}/api/roletas/escala/config")
        assert g.status_code == 200
        orig = g.json()
        assert "aviso_dias" in orig and "represado_aviso_min" in orig and "fora" not in orig, orig
        try:
            p = adm.put(f"{BASE_URL}/api/roletas/escala/config", json={"aviso_dias": 9, "represado_aviso_min": 25})
            assert p.status_code == 200, p.text
            g2 = adm.get(f"{BASE_URL}/api/roletas/escala/config").json()
            assert g2["aviso_dias"] == 9 and g2["represado_aviso_min"] == 25
            assert adm.put(f"{BASE_URL}/api/roletas/escala/config", json={"aviso_dias": 7, "represado_aviso_min": 3}).status_code == 400
            assert adm.put(f"{BASE_URL}/api/roletas/escala/config", json={"aviso_dias": 0, "represado_aviso_min": 15}).status_code == 400
        finally:
            adm.put(f"{BASE_URL}/api/roletas/escala/config", json={"aviso_dias": orig["aviso_dias"], "represado_aviso_min": orig["represado_aviso_min"]})


# ---- local de plantão com GPS (criado em sessão de teste)
class TestLocalGPS:
    def test_cria_local_lat_lng(self, adm_teste):
        body = {"nome": "TEST_E0 Local API", "tipo": "avulso", "dias": [1, 2], "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}],
                "lat": -15.5, "lng": -47.5, "raio_m": 150}
        r = adm_teste.post(f"{BASE_URL}/api/plantao-locais", json=body)
        assert r.status_code in (200, 201), r.text
        lid = r.json()["id"]
        try:
            d = DB.plantao_locais.find_one({"id": lid}, {"_id": 0})
            assert d["lat"] == -15.5 and d["lng"] == -47.5 and d["raio_m"] == 150 and d.get("teste") is True
            u = adm_teste.put(f"{BASE_URL}/api/plantao-locais/{lid}", json={**body, "lat": -15.6, "raio_m": 200})
            assert u.status_code == 200, u.text
            d = DB.plantao_locais.find_one({"id": lid}, {"_id": 0})
            assert d["lat"] == -15.6 and d["raio_m"] == 200
        finally:
            DB.plantao_locais.delete_one({"id": lid, "teste": True})


# ---- presença com GPS
class TestPresenca:
    def test_meu_hoje(self, cor):
        r = cor["A"].get(f"{BASE_URL}/api/plantao/meu-hoje")
        assert r.status_code == 200
        x = [p for p in r.json() if p["id"] == P + "PL_A"]
        assert x and x[0]["pode_marcar"] is True and x[0]["situacao"] == "atrasado", r.json()

    def test_fora_do_raio(self, cor):
        r = cor["A"].post(f"{BASE_URL}/api/plantoes/{P}PL_A/presenca", json={"lat": -15.7901, "lng": -47.9292})
        assert r.status_code == 400
        assert "Você está a" in r.json()["detail"] and "metros" in r.json()["detail"]

    def test_sem_coordenadas(self, cor):
        r = cor["A"].post(f"{BASE_URL}/api/plantoes/{P}PL_A/presenca", json={})
        assert r.status_code == 400 and "localização" in r.json()["detail"]

    def test_plantao_de_outro(self, cor):
        assert cor["A"].post(f"{BASE_URL}/api/plantoes/{P}PL_B/presenca", json={"lat": -15.7801, "lng": -47.9292}).status_code == 404

    def test_dentro_do_raio(self, cor):
        r = cor["A"].post(f"{BASE_URL}/api/plantoes/{P}PL_A/presenca", json={"lat": -15.7805, "lng": -47.9290, "precisao": 10})
        assert r.status_code == 200, r.text
        p = r.json()["presenca"]
        assert p["via"] == "gps" and p["distancia_m"] < 300
        assert DB.plantoes.find_one({"id": P + "PL_A"})["presenca"]["via"] == "gps"

    def test_falhou_pendente(self, cor):
        r = cor["B"].post(f"{BASE_URL}/api/plantoes/{P}PL_B/presenca", json={"falhou": True, "motivo": "TEST sem sinal"})
        assert r.status_code == 200 and r.json()["pendente"] is True
        d = DB.plantoes.find_one({"id": P + "PL_B"})
        assert d["presenca"] is None and d["presenca_pendente"]["motivo"] == "TEST sem sinal"

    def test_corretor_nao_decide(self, cor):
        assert cor["A"].post(f"{BASE_URL}/api/plantoes/{P}PL_B/presenca/decidir", json={"aprovar": True}).status_code == 403

    def test_gerente_aprova(self, ger):
        r = ger.post(f"{BASE_URL}/api/plantoes/{P}PL_B/presenca/decidir", json={"aprovar": True})
        assert r.status_code == 200 and r.json()["aprovada"] is True
        d = DB.plantoes.find_one({"id": P + "PL_B"})
        assert d["presenca"]["via"] == "aprovada_gerente" and not d.get("presenca_pendente")

    def test_decidir_sem_pendente(self, ger):
        assert ger.post(f"{BASE_URL}/api/plantoes/{P}PL_B/presenca/decidir", json={"aprovar": True}).status_code == 404


# ---- contador de leads por período
class TestLeadsPeriodo:
    def test_estrutura_e_exclui_teste(self, adm):
        r = adm.get(f"{BASE_URL}/api/relatorios/leads-periodo?dias=30")
        assert r.status_code == 200, r.text
        d = r.json()
        assert set(d["total"]) == {"escala", "fora"} and len(d["mapa"]) == 7 and all(len(x) == 24 for x in d["mapa"])
        assert {"quantidade", "tempo_medio_min", "liberados", "mantidos", "decisoes"} <= set(d["represados"])
        assert all(not (x.get("roleta") or "").startswith("TEST_E0") for x in d["por_roleta"])
        real = DB.leads.count_documents({"teste": {"$ne": True}, "periodo": {"$exists": True}})
        assert d["total"]["escala"] + d["total"]["fora"] <= real
        assert all(not str(x.get("roleta_id", "")).startswith(P) for x in d["represados"]["decisoes"]), "decisões TESTE aparecem no relatório real"

    def test_corretor_403(self, cor):
        assert cor["A"].get(f"{BASE_URL}/api/relatorios/leads-periodo").status_code == 403


# ---- quem recebe (roleta ligada à escala TESTE)
def test_quem_recebe_escala(ger):
    r = ger.get(f"{BASE_URL}/api/roletas/{P}ROL_ESC/quem-recebe")
    print(r.status_code, r.text[:800])
    assert r.status_code == 200
    d = r.json()
    assert "modo" in d and "presencas" in d and "represados" in d


def test_nenhum_aviso_para_usuario_real():
    novos = list(DB.notifications.find(NQ, {"_id": 0, "event": 1, "title": 1}).sort("created_at", -1).limit(5))
    assert DB.notifications.count_documents(NQ) == NOTIF0, novos
