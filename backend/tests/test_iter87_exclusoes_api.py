# iter87: Datas e períodos de exclusão (sem plantão) — permissões, validação, editar, 404, celulas; KLESIA fora=true
import os
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"login {email} falhou {r.status_code}")
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def ctx():
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    L = adm.post(f"{BASE}/plantao-locais", json={"nome": "TEST_IT87 Stand", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 71,
                                                  "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}).json()
    yield {"adm": adm, "lid": L["id"]}
    MDB.local_exclusoes.delete_many({"local_id": L["id"]})
    MDB.plantao_locais.delete_one({"id": L["id"]})


def test_corretor_forbidden(ctx):
    c = login("teste.bruno@luhimoveis.com.br", "Teste@123")
    r = c.post(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes", json={"modo": "data", "datas": ["2027-03-10"]})
    assert r.status_code == 403
    assert c.get(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes").status_code == 200  # ver ok


def test_supervisor_forbidden(ctx):
    c = login("teste.supervisor@luhimoveis.com.br", "Teste@123")
    r = c.post(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes", json={"modo": "data", "datas": ["2027-03-10"]})
    assert r.status_code == 403


def test_gerente_can_crud(ctx):
    g = login("teste.gerente@luhimoveis.com.br", "Teste@123")
    r = g.post(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes", json={"modo": "datas", "datas": ["2027-03-12", "2027-03-10"], "turno": "tarde", "motivo": "TEST g"})
    assert r.status_code == 200, r.text
    x = r.json()
    assert x["datas"] == ["2027-03-10", "2027-03-12"] and x["inicio"] == "2027-03-10" and x["fim"] == "2027-03-12"
    cel = g.get(f"{BASE}/local-exclusoes/celulas", params={"inicio": "2027-03-01", "fim": "2027-03-31", "local_id": ctx["lid"]}).json()
    assert sorted(c["data"] for c in cel) == ["2027-03-10", "2027-03-12"]  # 11/03 not included
    assert all(c["periodo_nome"] == "Tarde" for c in cel)
    r = g.put(f"{BASE}/local-exclusoes/{x['id']}", json={"modo": "periodo", "inicio": "2027-03-01", "fim": "2027-03-14", "dias": [0, 6], "turno": "dia", "motivo": "TEST fds"})
    assert r.status_code == 200, r.text
    lst = g.get(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes").json()
    assert lst[0]["descricao"] == "01/03/2027 a 14/03/2027 (Dom, Sáb) – Dia todo – TEST fds"
    cel = g.get(f"{BASE}/local-exclusoes/celulas", params={"inicio": "2027-03-01", "fim": "2027-03-31", "local_id": ctx["lid"]}).json()
    assert len(cel) == 4 * 2  # 06,07,13,14 x 2 turnos
    r = g.delete(f"{BASE}/local-exclusoes/{x['id']}")
    assert r.status_code == 200 and r.json()["ok"]
    assert g.delete(f"{BASE}/local-exclusoes/{x['id']}").status_code == 404


@pytest.mark.parametrize("body", [
    {"modo": "periodo", "inicio": "2027-03-10", "fim": "2027-03-01"},
    {"modo": "data", "datas": ["2027-03-10", "2027-03-11"]},
    {"modo": "data", "datas": []},
    {"modo": "xx", "datas": ["2027-03-10"]},
    {"modo": "data", "datas": ["2027-03-10"], "turno": "noite"},
    {"modo": "periodo", "inicio": "2027-03-01", "fim": "2027-03-10", "dias": [7]},
    {"modo": "data", "datas": ["10/03/2027"]},
])
def test_validation_400(ctx, body):
    r = ctx["adm"].post(f"{BASE}/plantao-locais/{ctx['lid']}/exclusoes", json=body)
    assert r.status_code == 400, r.text


def test_local_404(ctx):
    assert ctx["adm"].post(f"{BASE}/plantao-locais/nao-existe/exclusoes", json={"modo": "data", "datas": ["2027-03-10"]}).status_code == 404
    assert ctx["adm"].put(f"{BASE}/local-exclusoes/nao-existe", json={"modo": "data", "datas": ["2027-03-10"]}).status_code == 404


def test_corretores_fora(ctx):
    r = ctx["adm"].get(f"{BASE}/escala/corretores", params={"fora": "true"})
    assert r.status_code == 200
    d = r.json()
    sup = next(u for u in d if u.get("email", "") == "teste.supervisor@luhimoveis.com.br" or u["name"].startswith("TESTE – Supervisora"))
    assert "Perfil Supervisor não é Corretor" in sup["motivo_fora"]
    ana = next(u for u in d if u["name"] == "TESTE – Corretora Ana")
    assert not ana.get("motivo_fora")
    r2 = ctx["adm"].get(f"{BASE}/escala/corretores").json()
    assert all(not u.get("motivo_fora") for u in r2)
    assert {u["id"] for u in r2} == {u["id"] for u in d if not u.get("motivo_fora")}
