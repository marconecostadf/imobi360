# Etapa 5 – API edge cases for tickets/descarte/aprovação (TEST data only, X-Modo-Teste)
import os, pytest, requests
from datetime import datetime, timedelta

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0]
BASE = BASE.rstrip('/') + "/api"


@pytest.fixture(scope="module")
def s():
    x = requests.Session()
    r = x.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip("login failed")
    x.headers.update({"Authorization": f"Bearer {r.json()['token']}", "X-Modo-Teste": "1"})
    return x


@pytest.fixture(scope="module")
def aid(s):
    a = s.post(f"{BASE}/avaliacoes", json={"proprietario": {"nome": "TEST API E5", "telefone": "61999990077"}, "imovel": {"tipo": "casa"},
                                          "inicio": (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%dT10:00"), "duracao_min": 60}).json()["id"]
    return a


def test_descartar_before_concluir_400(s, aid):
    r = s.post(f"{BASE}/avaliacoes/{aid}/descartar", json={"motivo": "Cliente desistiu"})
    assert r.status_code == 400


def test_concluir_opens_ticket(s, aid):
    r = s.post(f"{BASE}/avaliacoes/{aid}/ficha/concluir", json={"dados": {"tipo": "Casa", "fachada": [{"uid": "u1", "fid": None}], "preco_estudar": True, "preco_pretendido": "500.000"}, "rev": 1})
    assert r.status_code == 200
    t = [x for x in s.get(f"{BASE}/avaliacoes/tickets").json() if x["avaliacao_id"] == aid]
    assert len(t) == 1 and t[0]["numero"].startswith("T") and t[0]["preco_pretendido"] == "500.000" and t[0]["cor"] == "verde"


def test_motivo_validation(s, aid):
    assert s.post(f"{BASE}/avaliacoes/{aid}/descartar", json={"motivo": ""}).status_code == 400
    assert s.post(f"{BASE}/avaliacoes/{aid}/descartar", json={"motivo": "xyz"}).status_code == 400
    assert s.post(f"{BASE}/avaliacoes/{aid}/descartar", json={"motivo": "Outro", "obs": "  "}).status_code == 400


def test_comentario_empty_400(s, aid):
    t = [x for x in s.get(f"{BASE}/avaliacoes/tickets").json() if x["avaliacao_id"] == aid][0]
    assert s.post(f"{BASE}/avaliacoes/tickets/{t['id']}/comentario", json={"texto": " "}).status_code == 400


def test_aprovar_sem_preco_400(s, aid):
    assert s.post(f"{BASE}/avaliacoes/{aid}/aprovar-captacao", json={"preco": ""}).status_code == 400


def test_aprovar_then_twice_400(s, aid):
    r = s.post(f"{BASE}/avaliacoes/{aid}/aprovar-captacao", json={"preco": "470.000"})
    assert r.status_code == 200 and r.json()["imovel_id"]
    im = s.get(f"{BASE}/imoveis/{r.json()['imovel_id']}")
    assert im.status_code == 200 and im.json()["status"] == "aguardando_autorizacao"
    assert s.post(f"{BASE}/avaliacoes/{aid}/aprovar-captacao", json={"preco": "470.000"}).status_code == 400
    assert not [x for x in s.get(f"{BASE}/avaliacoes/tickets").json() if x["avaliacao_id"] == aid]


def test_descartar_after_aprovada_should_be_blocked(s, aid):
    # an avaliação already approved as captação (imóvel created) should not be discardable (would be purged at day 60)
    r = s.post(f"{BASE}/avaliacoes/{aid}/descartar", json={"motivo": "Cliente desistiu"})
    assert r.status_code == 400, f"descartar aprovada returned {r.status_code}"


def test_retornar_not_discarded_400(s):
    a = s.post(f"{BASE}/avaliacoes", json={"proprietario": {"nome": "TEST API E5 R", "telefone": "61999990077"}, "imovel": {"tipo": "casa"},
                                          "inicio": (datetime.now() + timedelta(days=4)).strftime("%Y-%m-%dT10:00"), "duracao_min": 60}).json()["id"]
    assert s.post(f"{BASE}/avaliacoes/{a}/retornar").status_code == 400


def test_no_auth_401():
    assert requests.get(f"{BASE}/avaliacoes/tickets").status_code in (401, 403)
