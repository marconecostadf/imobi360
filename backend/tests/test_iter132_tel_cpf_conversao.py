"""Iter132: conversão do cadastro pelo link – achar cliente pelo telefone (últimos 11 dígitos), conflito de CPF (409/novo/atualizar),
lista (tipo/modelo/restante), filtro Descartados, descarte com motivo e permissões dos prazos (48h/30d). Só TESTE, via URL pública."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
CR = {"autos": [], "people": [], "users": []}


def cpf(base):
    d = [int(x) for x in base]
    for n in (10, 11):
        s = sum(v * (n - i) for i, v in enumerate(d)) % 11
        d.append(0 if s < 2 else 11 - s)
    return "".join(map(str, d))


def iso(dt=None):
    return (dt or datetime.now(timezone.utc)).isoformat()


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ss.headers.update({"Authorization": f"Bearer {r.json()['token']}", "X-Modo-Teste": "1"})
    ss.admin_id = r.json()["user"]["id"]
    yield ss
    for aid in CR["autos"]:
        mdb.autocadastros.delete_one({"id": aid, "teste": True})
    for pid in CR["people"]:
        mdb.people.delete_one({"id": pid, "teste": True})
    for uid in CR["users"]:
        mdb.users.delete_one({"id": uid, "teste": True})
        mdb.sessions.delete_many({"user_id": uid})


def pessoa(nome, tel, doc, owner):
    pid = "TEST_" + uuid.uuid4().hex
    mdb.people.insert_one({"id": pid, "nome": nome, "whatsapp": tel, "doc_numero": doc, "tipos": ["cliente"], "owner_id": owner, "teste": True,
                           "imobiliaria_id": "luh", "created_at": iso(), "historico": []})
    CR["people"].append(pid)
    return pid


def auto(nome, tel, doc, owner, status="recebido", tipo="cliente", horas=48):
    aid = "TEST_" + uuid.uuid4().hex
    mdb.autocadastros.insert_one({"id": aid, "token": uuid.uuid4().hex, "status": status, "teste": True, "imobiliaria_id": "luh", "corretor_id": owner,
                                  "corretor_nome": "TEST ADM", "tipo": tipo, "created_at": iso(), "recebido_em": iso(), "prefill": {"nome": nome, "whatsapp": tel},
                                  "expires_at": iso(datetime.now(timezone.utc) + timedelta(hours=horas)), "documentos": [], "historico": [],
                                  "dados": {"nome": nome, "whatsapp": tel, "doc_numero": doc, "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)"}})
    CR["autos"].append(aid)
    return aid


def n_tel(t):
    return mdb.people.count_documents({"whatsapp": {"$regex": f"{t[-11:]}$"}})


# --- Caso 1: telefone com 55 acha o cliente salvo sem 55 (sem duplicar)
def test_tel_55_vincula_existente(s):
    p1 = pessoa("TEST_I132 UM", "61988887701", "", s.admin_id)
    a1 = auto("TEST_I132 UM", "55 (61) 98888-7701", cpf("529982247"), s.admin_id)
    v = s.get(f"{BASE_URL}/api/autocadastros/{a1}").json()
    assert v["existente"]["id"] == p1 and v["existente"]["por"] == "telefone"
    assert v["conflito_cpf"] is None
    r = s.post(f"{BASE_URL}/api/autocadastros/{a1}/validar", json={"dados": v["dados"]})
    assert r.status_code == 200, r.text
    assert r.json()["pessoa_id"] == p1 and r.json()["existente"] is True
    assert n_tel("61988887701") == 1
    assert mdb.people.find_one({"id": p1})["doc_numero"] == cpf("529982247")


# --- Caso 2: telefone igual, CPF diferente → conflito, 409 sem mudança, 'novo' cria outro
def test_conflito_cpf_409_e_novo(s):
    c_ant, c_novo = cpf("111444777"), cpf("123456789")
    p2 = pessoa("TEST_I132 DOIS", "5561988887702", c_ant, s.admin_id)
    a2 = auto("TEST_I132 DOIS", "+5561988887702", c_novo, s.admin_id)
    v = s.get(f"{BASE_URL}/api/autocadastros/{a2}").json()
    assert v["conflito_cpf"] == {"atual": c_ant, "recebido": c_novo}
    assert v["existente"]["por"] == "telefone"
    r = s.post(f"{BASE_URL}/api/autocadastros/{a2}/validar", json={"dados": v["dados"]})
    assert r.status_code == 409, r.text
    assert mdb.people.find_one({"id": p2})["doc_numero"] == c_ant
    assert mdb.autocadastros.find_one({"id": a2})["status"] == "recebido"
    r = s.post(f"{BASE_URL}/api/autocadastros/{a2}/validar", json={"dados": v["dados"], "acao": "novo"})
    assert r.status_code == 200, r.text
    novo = r.json()["pessoa_id"]
    CR["people"].append(novo)
    assert novo != p2 and r.json()["existente"] is False
    assert mdb.people.find_one({"id": p2})["doc_numero"] == c_ant
    assert mdb.people.find_one({"id": novo})["doc_numero"] == c_novo


# --- Caso 3: 'atualizar' troca o CPF do mesmo cliente e registra no histórico
def test_conflito_cpf_atualizar(s):
    c_ant, c_novo = cpf("987654321"), cpf("135792468")
    p3 = pessoa("TEST_I132 TRES", "61988887703", c_ant, s.admin_id)
    a3 = auto("TEST_I132 TRES", "+5561988887703", c_novo, s.admin_id)
    v = s.get(f"{BASE_URL}/api/autocadastros/{a3}").json()
    r = s.post(f"{BASE_URL}/api/autocadastros/{a3}/validar", json={"dados": v["dados"], "acao": "atualizar"})
    assert r.status_code == 200, r.text
    assert r.json()["pessoa_id"] == p3
    p = mdb.people.find_one({"id": p3})
    assert p["doc_numero"] == c_novo
    assert any("CPF alterado" in (h.get("descricao") or "") and "escolha do usuário" in h["descricao"] for h in p["historico"])
    assert n_tel("61988887703") == 1


# --- CPF igual: vincula por CPF (sem conflito)
def test_mesmo_cpf_por_cpf(s):
    c = cpf("246813579")
    p4 = pessoa("TEST_I132 QUATRO", "61900000004", c, s.admin_id)
    a4 = auto("TEST_I132 QUATRO", "+5561988887704", c, s.admin_id)
    v = s.get(f"{BASE_URL}/api/autocadastros/{a4}").json()
    assert v["existente"]["id"] == p4 and v["existente"]["por"] == "cpf" and v["conflito_cpf"] is None


# --- Lista: tipo, modelo, expires_at, filtro descartado
def test_lista_e_filtros(s):
    a_env = auto("TEST_I132 ENV", "61988887705", cpf("192837465"), s.admin_id, status="enviado", tipo="proprietario", horas=30)
    r = s.get(f"{BASE_URL}/api/autocadastros", params={"status": "enviado"})
    assert r.status_code == 200
    it = next(x for x in r.json() if x["id"] == a_env)
    assert it["tipo"] == "proprietario" and "token" not in it and it["expires_at"]


# --- Descartar: motivo obrigatório, depois aparece em Descartados
def test_descartar(s):
    a = auto("TEST_I132 DESC", "61988887706", cpf("564738291"), s.admin_id)
    r = s.post(f"{BASE_URL}/api/autocadastros/{a}/descartar", json={"motivo": "  "})
    assert r.status_code == 400
    r = s.post(f"{BASE_URL}/api/autocadastros/{a}/descartar", json={"motivo": "TEST motivo"})
    assert r.status_code == 200, r.text
    d = mdb.autocadastros.find_one({"id": a})
    assert d["status"] == "descartado" and d["dados"] is None
    lst = s.get(f"{BASE_URL}/api/autocadastros", params={"status": "descartado"}).json()
    assert any(x["id"] == a for x in lst)
    assert not any(x["id"] == a for x in s.get(f"{BASE_URL}/api/autocadastros", params={"status": "recebido"}).json())


def _user(role):
    uid = "TEST_" + uuid.uuid4().hex
    email = f"test_i132_{role.lower()}_{uid[-6:]}@x.com"
    mdb.users.insert_one({"id": uid, "email": email, "name": f"TEST_I132 {role}", "role": role, "active": True, "pending": False, "teste": True,
                          "imobiliaria_id": "luh", "cadastro_completo": True, "must_change_password": False, "creci": "TEST",
                          "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "created_at": iso(), "produto": {"modo": "todos", "itens": []},
                          "termos_versao_aceita": (mdb.settings.find_one({"id": "sobre", "imobiliaria_id": "luh"}) or {}).get("termos_versao")})
    CR["users"].append(uid)
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": "Teste@1234", "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


# --- Prazos: admin altera e restaura; GERENTE 403; DIRETOR deveria poder
def test_cfg_admin_altera_e_restaura(s):
    orig = s.get(f"{BASE_URL}/api/config/autocadastro").json()
    assert orig["validade_horas"] == 48 and orig["prazo_base_dias"] == 30
    body = {k: orig[k] for k in ("mensagem", "validade_dias", "lembrete_horas")}
    try:
        r = s.put(f"{BASE_URL}/api/config/autocadastro", json={**body, "validade_horas": 72, "prazo_base_dias": 45})
        assert r.status_code == 200, r.text
        g = s.get(f"{BASE_URL}/api/config/autocadastro").json()
        assert g["validade_horas"] == 72 and g["prazo_base_dias"] == 45
        assert s.put(f"{BASE_URL}/api/config/autocadastro", json={**body, "validade_horas": 0, "prazo_base_dias": 30}).status_code == 400
        assert s.put(f"{BASE_URL}/api/config/autocadastro", json={**body, "validade_horas": 48, "prazo_base_dias": 7}).status_code == 400
    finally:
        s.put(f"{BASE_URL}/api/config/autocadastro", json={**body, "validade_horas": 48, "prazo_base_dias": 30})
    g = s.get(f"{BASE_URL}/api/config/autocadastro").json()
    assert g["validade_horas"] == 48 and g["prazo_base_dias"] == 30


def test_cfg_gerente_403(s):
    h = _user("GERENTE")
    orig = s.get(f"{BASE_URL}/api/config/autocadastro").json()
    body = {k: orig[k] for k in ("mensagem", "validade_dias", "lembrete_horas")}
    r = requests.put(f"{BASE_URL}/api/config/autocadastro", headers=h, json={**body, "validade_horas": 24, "prazo_base_dias": 30})
    assert r.status_code == 403
    print("GERENTE 403 detail:", r.json().get("detail"))
    assert s.get(f"{BASE_URL}/api/config/autocadastro").json()["validade_horas"] == 48


def test_cfg_diretor_pode_alterar(s):
    h = _user("DIRETOR")
    orig = s.get(f"{BASE_URL}/api/config/autocadastro").json()
    body = {k: orig[k] for k in ("mensagem", "validade_dias", "lembrete_horas")}
    try:
        r = requests.put(f"{BASE_URL}/api/config/autocadastro", headers=h, json={**body, "validade_horas": 50, "prazo_base_dias": 30})
        print("DIRETOR PUT:", r.status_code, r.text[:200])
        assert r.status_code == 200, f"DIRETOR não consegue alterar os prazos: {r.status_code} {r.text}"
    finally:
        s.put(f"{BASE_URL}/api/config/autocadastro", json={**body, "validade_horas": 48, "prazo_base_dias": 30})
