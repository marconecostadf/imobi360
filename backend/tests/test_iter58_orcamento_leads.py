# Iteration 58: Orçamento busca LEADS + CLIENTES (orcamento-leads, lead_id em orçamentos, lead_sem_cliente na proposta, conversão, escopo corretor)
import os
import re
import random
import subprocess
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_P = {"entrada_tipo": "pct", "entrada_valor": 8, "parc_loteadora_qtd": 4}
UNI_P = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
SEED_EMAILS = [f"teste.{k}@luhimoveis.com.br" for k in ("gerente", "supervisor", "ana", "bruno", "carla", "davi")]
C = {"leads": [], "orc": [], "people": [], "prop": []}


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(a * b for a, b in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def login(email, pwd):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pwd, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    s.uid = r.json()["user"]["id"]
    return s


def mk_lead(nome, corretor, status="novo", cliente_id=None):
    lid = f"TESTE-{random.randint(10**8, 10**9)}"
    tel = f"6199{random.randint(1000000, 9999999)}"
    M.leads.insert_one({"id": lid, "nome": nome, "telefone": tel, "email": "", "corretor_id": corretor["id"], "corretor_nome": corretor["name"],
                        "status": status, "cliente_id": cliente_id, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                        "produto": {"id": BOT, "nome": "Residencial Horizontal Botânico"}})
    C["leads"].append(lid)
    return lid, tel


def free_lot(lid):
    used = set(M.orcamentos.distinct("lote_id", {"id": {"$in": C["orc"]}}))
    lot = M.lots.find_one({"loteamento_id": lid, "status": "disponivel", "tabela_id": {"$ne": None}, "id": {"$nin": list(used)}}, {"_id": 0, "id": 1})
    return lot["id"]


@pytest.fixture(scope="module", autouse=True)
def setup():
    pre = {u["email"] for u in M.users.find({"email": {"$in": SEED_EMAILS}}, {"email": 1})}
    subprocess.run(["python", "/app/backend/scripts/seed_teste_escala.py"], check=True, capture_output=True)
    # seed script does not set cadastro_completo -> users get 403 cadastro_pendente; mark the fictitious users as complete
    M.users.update_many({"email": {"$in": SEED_EMAILS}}, {"$set": {"cadastro_completo": True}})
    yield
    M.leads.delete_many({"id": {"$in": C["leads"]}})
    M.orcamentos.delete_many({"id": {"$in": C["orc"]}})
    M.people.delete_many({"id": {"$in": C["people"]}})
    M.propostas.delete_many({"id": {"$in": C["prop"]}})
    created = [e for e in SEED_EMAILS if e not in pre]
    ids = [u["id"] for u in M.users.find({"email": {"$in": created}}, {"id": 1})]
    M.sessions.delete_many({"user_id": {"$in": ids}}) if "sessions" in M.list_collection_names() else None
    M.users.delete_many({"email": {"$in": created}})


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def ana():
    return login("teste.ana@luhimoveis.com.br", "Teste@123")


@pytest.fixture(scope="module")
def bruno():
    return login("teste.bruno@luhimoveis.com.br", "Teste@123")


@pytest.fixture(scope="module")
def leads():
    ua = M.users.find_one({"email": "teste.ana@luhimoveis.com.br"}, {"_id": 0, "id": 1, "name": 1})
    ub = M.users.find_one({"email": "teste.bruno@luhimoveis.com.br"}, {"_id": 0, "id": 1, "name": 1})
    return {"ana": mk_lead("TESTE LEAD ANA", ua), "ana2": mk_lead("TESTE LEAD ANA DOIS", ua), "bruno": mk_lead("TESTE LEAD BRUNO", ub),
            "perdido": mk_lead("TESTE LEAD PERDIDO", ua, status="perdido"), "conv": mk_lead("TESTE LEAD COM CLIENTE", ua, cliente_id="x-cli")}


# --- GET /orcamento-leads ---
def test_orcamento_leads_scope_corretor(ana, leads):
    r = ana.get(f"{BASE}/orcamento-leads")
    assert r.status_code == 200, r.text
    ids = {x["id"]: x for x in r.json()}
    assert leads["ana"][0] in ids and leads["ana2"][0] in ids
    assert leads["bruno"][0] not in ids
    assert leads["perdido"][0] not in ids and leads["conv"][0] not in ids
    x = ids[leads["ana"][0]]
    assert x["nome"] == "TESTE LEAD ANA" and "rotulo" in x
    assert leads["ana"][1] not in x["rotulo"], f"phone not masked: {x['rotulo']}"
    assert "TESTE LEAD ANA" in x["rotulo"]


def test_orcamento_leads_admin_and_gerente(adm, leads):
    ids = {x["id"] for x in adm.get(f"{BASE}/orcamento-leads").json()}
    assert leads["ana"][0] in ids and leads["bruno"][0] in ids and leads["perdido"][0] not in ids
    g = login("teste.gerente@luhimoveis.com.br", "Teste@123")
    r = g.get(f"{BASE}/orcamento-leads")
    assert r.status_code == 200, r.text
    gids = {x["id"] for x in r.json()}
    assert leads["ana"][0] in gids and leads["bruno"][0] in gids, "gerente should see team leads"


# --- POST/PUT /orcamentos with lead_id ---
def test_create_orc_with_lead_and_edit(ana, leads):
    lot = free_lot(BOT)
    body = {"lead_id": leads["ana"][0], "loteamento_id": BOT, "lote_id": lot, "cenarios": [{"nome": "TESTE C1", "params": BOT_P}]}
    r = ana.post(f"{BASE}/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    C["orc"].append(oid)
    o = ana.get(f"{BASE}/orcamentos/{oid}").json()
    assert o["lead_id"] == leads["ana"][0] and o["cliente_id"] is None and o["cliente_nome"] == "TESTE LEAD ANA"
    r = ana.put(f"{BASE}/orcamentos/{oid}", json={**body, "cenarios": [{"nome": "TESTE C1 ED", "params": BOT_P}]})
    assert r.status_code == 200, r.text
    o = ana.get(f"{BASE}/orcamentos/{oid}").json()
    assert o["lead_id"] == leads["ana"][0] and o["cliente_id"] is None and o["cenarios"][0]["nome"] == "TESTE C1 ED"
    open('/tmp/orc58_lot', 'w').write(oid)


def test_create_orc_with_lead_simulacao(adm, leads):
    body = {"lead_id": leads["ana2"][0], "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TESTE SIM", "params": UNI_P}]}
    r = adm.post(f"{BASE}/orcamentos", json=body)
    assert r.status_code == 200, r.text
    C["orc"].append(r.json()["id"])
    o = adm.get(f"{BASE}/orcamentos/{r.json()['id']}").json()
    assert o["lead_id"] == leads["ana2"][0] and o["cliente_id"] is None and o["simulacao"] is True and o["cliente_nome"] == "TESTE LEAD ANA DOIS"


def test_corretor_cannot_use_other_lead(ana, leads):
    body = {"lead_id": leads["bruno"][0], "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TESTE X", "params": UNI_P}]}
    r = ana.post(f"{BASE}/orcamentos", json=body)
    assert r.status_code == 400 and "Lead não encontrado" in r.text, r.text


# --- POST /propostas/validar lead_sem_cliente ---
def test_validar_lead_sem_cliente(adm):
    oid = open('/tmp/orc58_lot').read()
    r = adm.post(f"{BASE}/propostas/validar", json={"orcamento_id": oid, "cenario": 0})
    assert r.status_code == 400, r.text
    d = r.json()["detail"]
    assert d["code"] == "lead_sem_cliente" and d["message"] and d["lead_id"]


# --- conversion via POST /people with lead_id ---
def test_convert_lead_via_people(ana, leads):
    oid = open('/tmp/orc58_lot').read()
    r = ana.post(f"{BASE}/people", json={"nome": "TESTE LEAD ANA", "doc_numero": cpf(), "tipos": ["cliente"], "whatsapp": leads["ana"][1], "lead_id": leads["ana"][0]})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    C["people"].append(pid)
    o = ana.get(f"{BASE}/orcamentos/{oid}").json()
    assert o["cliente_id"] == pid and o["cliente_nome"] == "TESTE LEAD ANA"
    ids = {x["id"] for x in ana.get(f"{BASE}/orcamento-leads").json()}
    assert leads["ana"][0] not in ids
    assert M.leads.find_one({"id": leads["ana"][0]})["status"] == "convertido"


def test_validar_after_conversion(adm):
    oid = open('/tmp/orc58_lot').read()
    r = adm.post(f"{BASE}/propostas/validar", json={"orcamento_id": oid, "cenario": 0})
    assert r.status_code == 200, r.text
    assert "lead_sem_cliente" not in r.text


# --- conversion via POST /leads/{lid}/vincular-cliente ---
def test_convert_via_vincular(adm, leads):
    lid = leads["ana2"][0]
    r = adm.post(f"{BASE}/people", json={"nome": "TESTE CLIENTE EXISTENTE", "doc_numero": cpf(), "tipos": ["cliente"]})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    C["people"].append(pid)
    r = adm.post(f"{BASE}/leads/{lid}/vincular-cliente", json={"cliente_id": pid})
    assert r.status_code == 200, r.text
    for o in M.orcamentos.find({"lead_id": lid, "id": {"$in": C["orc"]}}):
        assert o["cliente_id"] == pid and o["cliente_nome"] == "TESTE CLIENTE EXISTENTE"
    ids = {x["id"] for x in adm.get(f"{BASE}/orcamento-leads").json()}
    assert lid not in ids
