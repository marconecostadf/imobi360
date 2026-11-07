# Iter12: retest - POST/PUT /people must not persist checklist_documentos; checklist regression
import os
import random
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")


def _env(k):
    for line in open("/app/backend/.env"):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


mdb = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
STALE = [{"item": "STALE", "aceita": ["X"], "ok": True}]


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
def created():
    ids = []
    yield ids
    for pid in ids:
        mdb.people.delete_one({"id": pid})


# Create must drop checklist_documentos
def test_post_does_not_persist_checklist(s, created):
    r = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_It12 Post", "doc_numero": cpf(), "tipos": ["cliente"],
                                                "estado_civil": "Solteiro(a)", "checklist_documentos": STALE})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    created.append(pid)
    raw = mdb.people.find_one({"id": pid})
    assert "checklist_documentos" not in raw
    g = s.get(f"{BASE_URL}/api/people/{pid}").json()
    assert all(i["item"] != "STALE" for i in g["checklist_documentos"])


# Update must drop checklist_documentos and still save other fields
def test_put_does_not_persist_checklist(s, created):
    doc = cpf()
    r = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_It12 Put", "doc_numero": doc, "tipos": ["cliente"], "estado_civil": "Solteiro(a)"})
    pid = r.json()["id"]
    created.append(pid)
    g = s.get(f"{BASE_URL}/api/people/{pid}").json()
    body = {k: v for k, v in g.items() if k not in ("documentos", "historico")}
    body.update(estado_civil="Divorciado(a)", checklist_documentos=STALE, nome="TEST_It12 Put2")
    u = s.put(f"{BASE_URL}/api/people/{pid}", json=body)
    assert u.status_code == 200, u.text
    raw = mdb.people.find_one({"id": pid})
    assert "checklist_documentos" not in raw
    assert raw["estado_civil"] == "Divorciado(a)" and raw["nome"] == "TEST_It12 Put2"
    g2 = s.get(f"{BASE_URL}/api/people/{pid}").json()
    items = [i["item"] for i in g2["checklist_documentos"]]
    assert "STALE" not in items and "Comprovante de estado civil" in items
    ec = [i for i in g2["checklist_documentos"] if i["item"] == "Comprovante de estado civil"][0]
    assert "Certidão de casamento com averbação" in ec["aceita"]


# Quick regression of the rule matrix
@pytest.mark.parametrize("ec,expect", [("Casado(a)", True), ("União estável", True), ("Divorciado(a)", True),
                                       ("Viúvo(a)", False), ("", False)])
def test_matrix(s, ec, expect):
    d = s.get(f"{BASE_URL}/api/documentos/checklist", params={"estado_civil": ec}).json()
    assert any(i["item"] == "Comprovante de estado civil" for i in d["itens"]) is expect


def test_solteiro_cond(s):
    d = s.get(f"{BASE_URL}/api/documentos/checklist", params={"estado_civil": "Solteiro(a)"}).json()
    i = [x for x in d["itens"] if x["item"] == "Comprovante de estado civil"][0]
    assert i["condicional"] is True and i["nota"]


def test_demo_leads_intact(s):
    r = s.get(f"{BASE_URL}/api/leads", params={"q": "TESTE"})
    assert r.status_code == 200
    n = mdb.leads.count_documents({"demo_teste": True})
    assert n == 8
