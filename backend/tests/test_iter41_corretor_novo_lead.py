# Corretor cadastra lead à mão: atribuído a ele, timer iniciado, deduplicação mantida
import uuid, requests, pytest, sys
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, login, H
from test_iter40_primeiro_acesso_versoes import _cadastro

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    h = H(login(**ADMIN).json()["token"])
    ger = next(x["id"] for x in requests.get(f"{API}/users", headers=h).json() if x["role"] == "GERENTE" and "LUCIANA" in x["name"])
    u = {"name": f"TEST_L41 Corretor {uuid.uuid4().hex[:4]}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_l41_{uuid.uuid4().hex[:6]}@x.com", "role": "CORRETOR", "superior_id": ger}
    r = requests.post(f"{API}/users", json=u, headers=h).json()
    tk = login(u["email"], r["temp_password"]).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "Teste@1234"}, headers=H(tk))
    hc = H(login(u["email"], "Teste@1234").json()["token"])
    assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(u), headers=hc).status_code == 200
    assert requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": "CORRETOR", "superior_id": ger}, headers=h).status_code == 200
    S.update(h=h, hc=H(login(u["email"], "Teste@1234").json()["token"]), uid=r["id"])
    S["prod"] = requests.get(f"{API}/produtos", headers=S["hc"]).json()[0]["id"]
    yield


def test_corretor_tem_permissao_de_cadastrar():
    me = requests.get(f"{API}/auth/me", headers=S["hc"]).json()
    assert "leads.cadastrar" in me["permissions"] and "leads.gerenciar" not in me["permissions"]


def test_corretor_cadastra_lead_atribuido_sem_timer():  # item 3: proprio, no timer by default
    tel = f"6198{uuid.uuid4().int % 10**7:07d}"
    r = requests.post(f"{API}/leads", json={"nome": "TEST_L41 Lead", "telefone": tel, "email": "", "produto_id": S["prod"], "origem": "Indicação"}, headers=S["hc"])
    assert r.status_code == 200, r.text
    assert r.json()["corretor_id"] == S["uid"]
    l = requests.get(f"{API}/leads/{r.json()['id']}", headers=S["hc"]).json()
    assert l["corretor_id"] == S["uid"] and l["status"] == "atribuido" and l.get("proprio") is True
    assert l["origem"] == "Captação própria do corretor"
    assert not (l.get("timer") or {}).get("inicio")  # no timer by default (cfg timer_lead_proprio off)
    assert r.json().get("timer") is False and r.json().get("roleta") is None
    S["tel"] = tel
    mine = requests.get(f"{API}/leads", params={"corretor_id": S["uid"]}, headers=S["hc"]).json()
    assert any(x["id"] == r.json()["id"] for x in mine)


def test_deduplicacao_por_telefone():
    r = requests.post(f"{API}/leads", json={"nome": "TEST_L41 Dup", "telefone": S["tel"], "produto_id": S["prod"]}, headers=S["hc"])
    assert r.status_code in (400, 409), r.text
