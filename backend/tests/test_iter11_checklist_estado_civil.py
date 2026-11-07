# Iter11: checklist de documentos - comprovante de estado civil + demo leads (read-only)
import os
import random
import pytest
import requests
from pymongo import MongoClient


def _mdb():
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    return MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
VDS = "8b1ca920-c88d-4754-8f81-d201c2734f2b"
RDV = "fa83583a-6b70-441b-b9fe-91830f9ffeab"
NOTA = "Exigida para Unique, Vale do Sol e Reserva do Vale (não exigida no Botânico)"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    ss.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return ss


@pytest.fixture(scope="module")
def created(s):
    ids = []
    yield ids
    for pid in ids:
        p = s.get(f"{BASE_URL}/api/people/{pid}").json()
        for d in p.get("documentos", []):
            s.delete(f"{BASE_URL}/api/people/{pid}/documentos/{d['id']}")
        _mdb().people.delete_one({"id": pid})  # no DELETE /people endpoint


def ck(s, **params):
    r = s.get(f"{BASE_URL}/api/documentos/checklist", params=params)
    assert r.status_code == 200, r.text
    return r.json()


def ec_item(data):
    its = [i for i in data["itens"] if i["item"] == "Comprovante de estado civil"]
    return its[0] if its else None


def test_casado(s):
    i = ec_item(ck(s, estado_civil="Casado(a)"))
    assert i["descricao"] == "Certidão de casamento" and i["aceita"] == ["Certidão de casamento"] and i["condicional"] is False


def test_uniao(s):
    i = ec_item(ck(s, estado_civil="União estável"))
    assert set(i["aceita"]) == {"Declaração de união estável", "Certidão de casamento"}


def test_divorciado(s):
    i = ec_item(ck(s, estado_civil="Divorciado(a)"))
    assert i["descricao"] == "Certidão de casamento com averbação do divórcio"
    assert i["aceita"] == ["Certidão de casamento com averbação"]


@pytest.mark.parametrize("lot", [BOT, UNI, VDS, RDV])
def test_casado_all_lots(s, lot):
    assert ec_item(ck(s, estado_civil="Casado(a)", loteamento_id=lot)) is not None
    assert ec_item(ck(s, estado_civil="Divorciado(a)", loteamento_id=lot)) is not None


def test_solteiro_sem_contexto(s):
    i = ec_item(ck(s, estado_civil="Solteiro(a)"))
    assert i["descricao"] == "Certidão de nascimento" and i["condicional"] is True and i["nota"] == NOTA


def test_solteiro_botanico(s):
    d = ck(s, estado_civil="Solteiro(a)", loteamento_id=BOT)
    assert d["motores"] == ["botanico"], d["motores"]
    assert ec_item(d) is None


@pytest.mark.parametrize("lot", [UNI, VDS, RDV])
def test_solteiro_outros(s, lot):
    d = ck(s, estado_civil="Solteiro(a)", loteamento_id=lot)
    i = ec_item(d)
    assert i and i["descricao"] == "Certidão de nascimento" and i["condicional"] is False and i["nota"] == "", d


@pytest.mark.parametrize("ec", ["Viúvo(a)", "Separado(a)", ""])
def test_sem_item(s, ec):
    d = ck(s, estado_civil=ec)
    assert ec_item(d) is None
    assert len(d["itens"]) == 4


def test_pessoa_flow(s, created):
    r = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_Checklist Solteiro", "doc_numero": cpf(), "tipos": ["cliente"], "estado_civil": "Solteiro(a)"})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    created.append(pid)
    p = s.get(f"{BASE_URL}/api/people/{pid}").json()
    assert "checklist_documentos" in p
    i = [x for x in p["checklist_documentos"] if x["item"] == "Comprovante de estado civil"][0]
    assert i["ok"] is False and i["condicional"] is True
    for k in ("item", "descricao", "aceita", "condicional", "nota", "ok"):
        assert k in i
    # attach doc
    r = s.post(f"{BASE_URL}/api/people/{pid}/documentos", data={"tipo": "Certidão de nascimento"},
               files={"file": ("c.pdf", b"%PDF-1.4 test", "application/pdf")})
    assert r.status_code == 200, r.text
    d = ck(s, pessoa_id=pid)
    assert d["estado_civil"] == "Solteiro(a)"
    assert ec_item(d)["ok"] is True
    p = s.get(f"{BASE_URL}/api/people/{pid}").json()
    assert [x for x in p["checklist_documentos"] if x["item"] == "Comprovante de estado civil"][0]["ok"] is True
    # override estado_civil -> casado, doc not accepted
    assert ec_item(ck(s, pessoa_id=pid, estado_civil="Casado(a)"))["ok"] is False
    # PUT with checklist_documentos in body must not persist
    body = {k: v for k, v in p.items() if k not in ("documentos", "historico")}
    body["estado_civil"] = "Divorciado(a)"
    r = s.put(f"{BASE_URL}/api/people/{pid}", json=body)
    assert r.status_code == 200, r.text
    raw = s.get(f"{BASE_URL}/api/people", params={"q": "TEST_Checklist Solteiro"}).json()
    mine = [x for x in raw if x["id"] == pid][0]
    assert "checklist_documentos" not in mine, "checklist_documentos persisted in DB via PUT"
    p = s.get(f"{BASE_URL}/api/people/{pid}").json()
    assert [x for x in p["checklist_documentos"] if x["item"] == "Comprovante de estado civil"][0]["descricao"].startswith("Certidão de casamento com averbação")


def test_pessoa_motor_from_orcamento(s):
    # find an existing person with orçamentos to verify motor derivation (read-only)
    r = s.get(f"{BASE_URL}/api/orcamentos")
    if r.status_code != 200 or not isinstance(r.json(), list) or not r.json():
        pytest.skip("no orcamentos")
    o = next((x for x in r.json() if x.get("cliente_id")), None)
    if not o:
        pytest.skip("no orcamento with cliente")
    d = ck(s, pessoa_id=o["cliente_id"])
    assert len(d["motores"]) >= 1, d


def test_demo_leads_intact(s):
    r = s.get(f"{BASE_URL}/api/leads")
    assert r.status_code == 200
    data = r.json()
    leads = data if isinstance(data, list) else data.get("items", data.get("leads", []))
    demo = [l for l in leads if l["nome"].startswith("TESTE –")]
    print({l["nome"]: (l["status"], l.get("corretor_nome"), (l.get("timer") or {}).get("vencido_em")) for l in demo})
    assert len(demo) == 8
    st = sorted(l["status"] for l in demo)
    assert st.count("novo") == 2 and "perdido" in st and "agendado" in st and "em_atendimento" in st and "vencido" in st
    assert len({l["produto"]["nome"] for l in demo}) >= 4
    assert len({l["origem"] for l in demo}) >= 6
