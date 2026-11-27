"""ETAPA 2 - Dados de TESTE: modo teste / ver teste headers, /api/dados-teste resumo, marcar validations, levantamento, 403 non-admin. No deletion here."""
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
ADM = {"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}
LOCAL = {"nome": "TEST ETAPA2 Local", "tipo": "avulso", "dias": [1, 3], "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1, "turno": "manha"}], "ativo": False}
ST = {}


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json=ADM)
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    ST["admin_id"] = r.json()["user"]["id"]
    return s


# Modo teste: create stored with teste=True, hidden from normal list, visible with X-Ver-Teste
def test_create_local_in_modo_teste(adm):
    r = adm.post(f"{BASE_URL}/api/plantao-locais", json=LOCAL, headers={"X-Modo-Teste": "1"})
    assert r.status_code == 200, r.text
    ST["lid"] = r.json()["id"]


def test_normal_list_hides_test(adm):
    ids = [x["id"] for x in adm.get(f"{BASE_URL}/api/plantao-locais").json()]
    assert ST["lid"] not in ids


def test_ver_teste_list_shows_test_with_flag(adm):
    r = adm.get(f"{BASE_URL}/api/plantao-locais", headers={"X-Ver-Teste": "1"})
    it = [x for x in r.json() if x["id"] == ST["lid"]]
    assert it and it[0].get("teste") is True


def test_users_list_hides_test_user(adm):
    r = adm.get(f"{BASE_URL}/api/users")
    assert r.status_code == 200
    data = r.json()
    lst = data if isinstance(data, list) else data.get("items", data.get("users", []))
    assert "TEST_I120_COR" not in [u["id"] for u in lst]
    r2 = adm.get(f"{BASE_URL}/api/users", headers={"X-Ver-Teste": "1"})
    d2 = r2.json()
    l2 = d2 if isinstance(d2, list) else d2.get("items", d2.get("users", []))
    t = [u for u in l2 if u["id"] == "TEST_I120_COR"]
    assert t and t[0].get("teste") is True


# /api/dados-teste resumo
def test_resumo_lists_marked(adm):
    r = adm.get(f"{BASE_URL}/api/dados-teste")
    assert r.status_code == 200
    d = r.json()
    cols = {g["colecao"]: [i["id"] for i in g["itens"]] for g in d["colecoes"]}
    assert ST["lid"] in cols.get("plantao_locais", [])
    assert "TEST_I120_COR" in cols.get("users", [])
    assert "TEST_I120_LEAD" in cols.get("leads", [])
    assert isinstance(d["historico"], list)


# marcar validations
def test_marcar_without_confirm_400(adm):
    r = adm.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": "plantao_locais", "ids": [ST["lid"]], "teste": False})
    assert r.status_code == 400


def test_marcar_own_user_400(adm):
    r = adm.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": "users", "ids": [ST["admin_id"]], "confirmar": True})
    assert r.status_code == 400


def test_marcar_invalid_collection_400(adm):
    for c in ("nao_existe", "settings", "sessions"):
        r = adm.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": c, "ids": ["x"], "confirmar": True})
        assert r.status_code == 400, c


def test_desmarcar_and_remarcar_own_test_record(adm):
    r = adm.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": "plantao_locais", "ids": [ST["lid"]], "teste": False, "confirmar": True})
    assert r.status_code == 200 and r.json()["alterados"] == 1
    assert ST["lid"] in [x["id"] for x in adm.get(f"{BASE_URL}/api/plantao-locais").json()]
    r = adm.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": "plantao_locais", "ids": [ST["lid"]], "teste": True, "confirmar": True})
    assert r.status_code == 200 and r.json()["alterados"] == 1
    assert ST["lid"] not in [x["id"] for x in adm.get(f"{BASE_URL}/api/plantao-locais").json()]


# levantamento: list only
def test_levantamento_list_only(adm):
    before = adm.get(f"{BASE_URL}/api/dados-teste").json()["total"]
    r = adm.get(f"{BASE_URL}/api/dados-teste/levantamento")
    assert r.status_code == 200
    d = r.json()
    ST["lev"] = d
    assert "colecoes" in d and "total" in d
    print("LEVANTAMENTO", d["total"], [(g["colecao"], [i["rotulo"] for i in g["itens"]]) for g in d["colecoes"]])
    assert adm.get(f"{BASE_URL}/api/dados-teste").json()["total"] == before


# non-admin TEST corretor -> 403
def test_non_admin_403():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "test_i120_cor@example.invalid", "password": "Teste@1234", "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"TEST corretor login failed {r.status_code} {r.text[:200]}")
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    me = s.get(f"{BASE_URL}/api/auth/me").json()
    assert "dados_teste.gerenciar" not in (me.get("permissions") or [])
    calls = [s.get(f"{BASE_URL}/api/dados-teste"), s.get(f"{BASE_URL}/api/dados-teste/levantamento"),
             s.post(f"{BASE_URL}/api/dados-teste/marcar", json={"colecao": "leads", "ids": ["x"], "confirmar": True}),
             s.post(f"{BASE_URL}/api/dados-teste/apagar", json={"confirmar": False})]
    assert [c.status_code for c in calls] == [403] * 4, [(c.status_code, c.text[:100]) for c in calls]
    # non-admin headers ignored except own teste flag: X-Ver-Teste on non-admin non-test? (user is teste so ver=on)


# preview only marked
def test_apagar_preview_only_marked(adm):
    r = adm.post(f"{BASE_URL}/api/dados-teste/apagar", json={"confirmar": False})
    assert r.status_code == 200
    d = r.json()
    ids = {i["id"] for g in d["previa"] for i in g["itens"]}
    assert {ST["lid"], "TEST_I120_COR", "TEST_I120_LEAD"} <= ids
    print("PREVIA", d["total"], [(g["colecao"], g["total"]) for g in d["previa"]])
    # still present
    assert ST["lid"] in [x["id"] for x in adm.get(f"{BASE_URL}/api/plantao-locais", headers={"X-Ver-Teste": "1"}).json()]
