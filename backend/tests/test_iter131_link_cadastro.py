"""Iter131: LINK DE CADASTRO (campos, modelos, 48h, base temporária), opções da avaliação e validade do orçamento – via URL pública, sessão TESTE (X-Modo-Teste)."""
import os
import time
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
MSG_EXP = "Este link expirou. Solicite um novo link ao seu corretor."
CREATED = {"autos": [], "mods": [], "people": []}


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ss.headers.update({"Authorization": f"Bearer {r.json()['token']}", "X-Modo-Teste": "1"})
    yield ss
    # cleanup only by ids created here
    for aid in CREATED["autos"]:
        mdb.autocadastros.delete_one({"id": aid, "teste": True})
    for mid in CREATED["mods"]:
        mdb.cadastro_modelos.delete_one({"id": mid})
    for pid in CREATED["people"]:
        mdb.people.delete_one({"id": pid, "teste": True})


def _tok(aid):
    return mdb.autocadastros.find_one({"id": aid})["token"]


def _link(s, nome, campos=None):
    r = s.post(f"{BASE_URL}/api/autocadastros", json={"nome": nome, "telefone": "61999990022", "canal": "copiar", "campos": campos or {}})
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED["autos"].append(d["id"])
    return d


# Catálogo de campos
def test_catalogo(s):
    r = s.get(f"{BASE_URL}/api/cadastro-link/campos")
    assert r.status_code == 200
    d = r.json()
    assert len(d["campos"]) == 20
    fixos = {c["key"] for c in d["campos"] if c["fixo"]}
    assert fixos == {"nome", "whatsapp"}


# Link 48h + campos marcados + public + envio + encerramento
def test_fluxo_link_envio_encerra(s):
    campos = {"nome": "opcional", "whatsapp": "opcional", "doc_numero": "opcional", "email": "obrigatorio", "profissao": "opcional"}
    d = _link(s, "TEST LINK API UM", campos)
    exp = datetime.fromisoformat(d["expires_at"])
    h = (exp - datetime.now(timezone.utc)).total_seconds() / 3600
    assert 47.8 < h < 48.1, h
    a = mdb.autocadastros.find_one({"id": d["id"]})
    assert a.get("teste") is True
    assert a["campos"]["nome"] == "obrigatorio" and a["campos"]["whatsapp"] == "obrigatorio"
    tok = _tok(d["id"])
    p = requests.get(f"{BASE_URL}/api/public/autocadastro/{tok}")
    assert p.status_code == 200
    pj = p.json()
    assert set(pj["campos"]) == {"nome", "whatsapp", "doc_numero", "email", "profissao"}
    assert pj["expires_at"] == d["expires_at"]
    time.sleep(6)
    # obrigatório (email) faltando
    r = requests.post(f"{BASE_URL}/api/public/autocadastro/{tok}", json={"dados": {"nome": "Test Um", "whatsapp": "61999990022"}, "aceite_lgpd": True})
    assert r.status_code == 400 and "E-mail" in r.json()["detail"], r.text
    # opcional em branco (cpf) ok
    r = requests.post(f"{BASE_URL}/api/public/autocadastro/{tok}", json={"dados": {"nome": "Test Um", "whatsapp": "61999990022", "email": "test_um@example.invalid"}, "aceite_lgpd": True})
    assert r.status_code == 200, r.text
    r = requests.get(f"{BASE_URL}/api/public/autocadastro/{tok}")
    assert r.status_code == 410 and r.json()["detail"] == MSG_EXP
    assert "Test" not in r.text
    v = s.get(f"{BASE_URL}/api/autocadastros/{d['id']}")
    assert v.status_code == 200 and v.json()["status"] == "recebido"
    assert v.json()["dados"]["email"] == "test_um@example.invalid"


# Descartar
def test_descartar(s):
    aid = CREATED["autos"][0]
    r = s.post(f"{BASE_URL}/api/autocadastros/{aid}/descartar", json={"motivo": "  "})
    assert r.status_code == 400
    r = s.post(f"{BASE_URL}/api/autocadastros/{aid}/descartar", json={"motivo": "TEST duplicado"})
    assert r.status_code == 200
    v = s.get(f"{BASE_URL}/api/autocadastros/{aid}").json()
    assert v["status"] == "descartado" and v["dados"] is None and v["documentos"] == []
    assert any("TEST duplicado" in h["descricao"] for h in v["historico"])
    r = s.post(f"{BASE_URL}/api/autocadastros/{aid}/descartar", json={"motivo": "x"})
    assert r.status_code == 400


# Expiração
def test_expirado(s):
    d = _link(s, "TEST LINK API EXP")
    mdb.autocadastros.update_one({"id": d["id"]}, {"$set": {"expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()}})
    r = requests.get(f"{BASE_URL}/api/public/autocadastro/{_tok(d['id'])}")
    assert r.status_code == 410 and r.json()["detail"] == MSG_EXP
    lst = s.get(f"{BASE_URL}/api/autocadastros").json()
    it = next(x for x in lst if x["id"] == d["id"])
    assert it["status"] == "expirado"


# Validar/converter (sem CPF marcado → corretor informa)
def test_validar_converter(s):
    d = _link(s, "TEST LINK API CONV")
    tok = _tok(d["id"])
    requests.get(f"{BASE_URL}/api/public/autocadastro/{tok}")
    time.sleep(6)
    dados = {"nome": "Test Conv", "whatsapp": "61999990023", "doc_numero": "52998224725", "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)", "profissao": "TESTADOR"}
    r = requests.post(f"{BASE_URL}/api/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True})
    assert r.status_code == 200, r.text
    ex_cpf = mdb.people.find_one({"doc_numero": "52998224725"})
    v = s.get(f"{BASE_URL}/api/autocadastros/{d['id']}").json()
    if ex_cpf and not ex_cpf.get("teste"):
        pytest.skip("CPF de teste já existe em dado real – não converter")
    r = s.post(f"{BASE_URL}/api/autocadastros/{d['id']}/validar", json={"dados": {**dados, "nome": "TEST CONV"}})
    assert r.status_code == 200, r.text
    pid = r.json()["pessoa_id"]
    if not r.json()["existente"]:
        CREATED["people"].append(pid)
    x = mdb.autocadastros.find_one({"id": d["id"]})
    assert x["status"] == "validado" and x["dados"] is None and x["documentos"] == []
    pe = mdb.people.find_one({"id": pid})
    assert pe and pe.get("teste") is True and any("convertido em cliente" in h["descricao"] for h in pe["historico"])


# Diferenças com cliente existente pelo CPF
def test_diferencas(s):
    if not CREATED["people"]:
        pytest.skip("sem pessoa TEST criada")
    d = _link(s, "TEST LINK API DIF")
    tok = _tok(d["id"])
    requests.get(f"{BASE_URL}/api/public/autocadastro/{tok}")
    time.sleep(6)
    dados = {"nome": "Test Conv", "whatsapp": "61999990023", "doc_numero": "52998224725", "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)", "profissao": "ENGENHEIRA"}
    assert requests.post(f"{BASE_URL}/api/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True}).status_code == 200
    v = s.get(f"{BASE_URL}/api/autocadastros/{d['id']}").json()
    assert v["existente"] and v["existente"]["id"] == CREATED["people"][0]
    assert any(x["campo"] == "profissao" and x["recebido"] == "ENGENHEIRA" for x in v["diferencas"])
    s.post(f"{BASE_URL}/api/autocadastros/{d['id']}/descartar", json={"motivo": "TEST fim"})


# Modelos da empresa CRUD
def test_modelos_crud(s):
    r = s.post(f"{BASE_URL}/api/cadastro-link/modelos", json={"nome": "TEST Modelo Construtora X", "campos": {"email": "obrigatorio", "rg": "opcional"}})
    assert r.status_code == 200
    m = r.json()
    CREATED["mods"].append(m["id"])
    assert m["campos"] == {"email": "obrigatorio", "rg": "opcional", "nome": "obrigatorio", "whatsapp": "obrigatorio"}
    cat = s.get(f"{BASE_URL}/api/cadastro-link/campos").json()
    assert any(x["id"] == m["id"] for x in cat["modelos"])
    # envio com modelo, sem campos → campos do modelo
    r = s.post(f"{BASE_URL}/api/autocadastros", json={"nome": "TEST LINK MOD", "telefone": "61999990022", "canal": "copiar", "modelo_id": m["id"]})
    assert r.status_code == 200
    CREATED["autos"].append(r.json()["id"])
    a = mdb.autocadastros.find_one({"id": r.json()["id"]})
    assert set(a["campos"]) == {"nome", "whatsapp", "email", "rg"} and a["modelo_id"] == m["id"]
    r = s.put(f"{BASE_URL}/api/cadastro-link/modelos/{m['id']}", json={"nome": "TEST Modelo Y", "campos": {"email": "opcional"}})
    assert r.status_code == 200
    assert mdb.cadastro_modelos.find_one({"id": m["id"]})["nome"] == "TEST Modelo Y"
    assert s.post(f"{BASE_URL}/api/cadastro-link/modelos", json={"nome": "  ", "campos": {}}).status_code == 400
    assert s.delete(f"{BASE_URL}/api/cadastro-link/modelos/{m['id']}").status_code == 200
    assert mdb.cadastro_modelos.find_one({"id": m["id"]}) is None


# Opções da avaliação (somente leitura; não grava em settings reais)
def test_aval_opcoes_get(s):
    r = s.get(f"{BASE_URL}/api/avaliacao/opcoes")
    assert r.status_code == 200
    d = r.json()
    assert d["pode_editar"] is True
    assert "Porcelanato" in d["listas"]["piso"]
    assert any(c["k"] == "sb_banheira" for c in d["por_comodo"]["quartos"])
    assert len(d["problemas"]) == 6


def test_aval_opcoes_sem_auth():
    assert requests.put(f"{BASE_URL}/api/avaliacao/opcoes", json={"listas": {}}).status_code in (401, 403)
