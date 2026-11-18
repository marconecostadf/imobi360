# Iteration 59: GET /api/leads/{id} returns 'orcamentos' (lead_id + linked cliente_id), Meu CRM card data
import os
import re
import random
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_P = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
C = {"leads": [], "orc": [], "people": []}
FIELDS = ["id", "numero", "loteamento_nome", "status", "vencido", "created_at", "corretor_name", "envio", "simulacao", "valor_simulacao"]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(a * b for a, b in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    s.user = r.json()["user"]
    return s


def mk_lead(nome, u, cliente_id=None):
    lid = f"TESTE-{random.randint(10**8, 10**9)}"
    tel = f"6199{random.randint(1000000, 9999999)}"
    M.leads.insert_one({"id": lid, "nome": nome, "telefone": tel, "email": "", "corretor_id": u["id"], "corretor_nome": u["name"],
                        "status": "atribuido", "cliente_id": cliente_id, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                        "produto": {"id": UNI, "nome": "Unique"}})
    C["leads"].append(lid)
    return lid, tel


def mk_orc(adm, **who):
    r = adm.post(f"{BASE}/orcamentos", json={**who, "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TESTE SIM", "params": UNI_P}]})
    assert r.status_code == 200, r.text
    C["orc"].append(r.json()["id"])
    return r.json()["id"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    M.orc_links.delete_many({"orcamento_id": {"$in": C["orc"]}})
    M.orcamentos.delete_many({"id": {"$in": C["orc"]}})
    M.leads.delete_many({"id": {"$in": C["leads"]}})
    M.people.delete_many({"id": {"$in": C["people"]}})


def test_lead_without_orcamentos(adm):
    lid, _ = mk_lead("TESTE LEAD VAZIO", adm.user)
    r = adm.get(f"{BASE}/leads/{lid}")
    assert r.status_code == 200, r.text
    assert r.json()["orcamentos"] == []


def test_lead_orcamentos_listed_and_isolated(adm):
    lid, _ = mk_lead("TESTE LEAD ORC", adm.user)
    other, _ = mk_lead("TESTE LEAD OUTRO", adm.user)
    o1 = mk_orc(adm, lead_id=lid)
    o2 = mk_orc(adm, lead_id=lid)
    ox = mk_orc(adm, lead_id=other)
    lst = adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"]
    ids = [o["id"] for o in lst]
    assert set(ids) == {o1, o2} and ox not in ids
    assert ids[0] == o2, "should be sorted by created_at desc"
    for o in lst:
        for f in FIELDS:
            assert f in o, f
        assert "_id" not in o
        assert o["simulacao"] is True and o["valor_simulacao"] == 199990
        assert o["vencido"] is False and o["envio"] is None
        assert isinstance(o["numero"], int) and o["loteamento_nome"]
    assert [o["id"] for o in adm.get(f"{BASE}/leads/{other}").json()["orcamentos"]] == [ox]


def test_envio_status_after_link(adm):
    lid, _ = mk_lead("TESTE LEAD ENVIO", adm.user)
    oid = mk_orc(adm, lead_id=lid)
    r = adm.post(f"{BASE}/orcamentos/{oid}/links", json={"canal": "link", "para": "cliente", "destino": ""})
    assert r.status_code == 200, r.text
    o = adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"][0]
    assert o["envio"] and o["envio"]["status"] in ("enviado", "sem_abertura"), o["envio"]


def test_converted_lead_includes_cliente_orcamentos(adm):
    lid, tel = mk_lead("TESTE LEAD CONV", adm.user)
    o1 = mk_orc(adm, lead_id=lid)
    r = adm.post(f"{BASE}/people", json={"nome": "TESTE LEAD CONV", "doc_numero": cpf(), "tipos": ["cliente"], "whatsapp": tel, "lead_id": lid})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    C["people"].append(pid)
    o2 = mk_orc(adm, cliente_id=pid)
    d = adm.get(f"{BASE}/leads/{lid}").json()
    assert d["cliente_id"] == pid
    ids = [o["id"] for o in d["orcamentos"]]
    assert set(ids) == {o1, o2} and len(ids) == 2, ids


def test_crm_card_has_cliente_id(adm):
    lid, _ = mk_lead("TESTE LEAD CRM", adm.user)
    d = adm.get(f"{BASE}/crm", params={"corretor_id": adm.user["id"]}).json()
    card = next((x for x in d["leads"] if x["id"] == lid), None)
    assert card is not None, "test lead should appear in Meu CRM"
    assert "cliente_id" in card


def test_lead_404(adm):
    assert adm.get(f"{BASE}/leads/TESTE-nao-existe").status_code == 404
