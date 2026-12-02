# Iteration 23: PUT /api/orcamentos/{id} (edit same quote, keep numero/links, historico+audit) and Unique prazo_direto (outro prazo até 180)
import os
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_A = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # Conjunto 01 Lote 14
LOT_B = "5448315f-2f43-4d6d-9448-c0772404b9a7"   # Conjunto 01 Lote 18
CLI = "b3e8cc81-10fc-4dbc-a9c7-e76f961208e0"     # TEST_Edit Cliente (main agent's)
CREATED = []
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


def _login(email, pwd):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pwd})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def adm():
    s = _login("admin@luhimoveis.com.br", "Admin@123")
    criou = not DB.people.find_one({"id": CLI})
    if criou:
        DB.people.insert_one({"id": CLI, "nome": "TEST_Edit Cliente", "tipos": ["cliente"], "doc_numero": "TEST-" + CLI[:8], "historico": [], "created_at": "2026-01-01T00:00:00+00:00"})
    yield s
    if criou:
        DB.people.delete_one({"id": CLI})
    if CREATED:
        nums = [d["numero"] for d in DB.orcamentos.find({"id": {"$in": CREATED}}, {"numero": 1})]
        DB.orcamentos.delete_many({"id": {"$in": CREATED}})
        DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED}})
        for nm in nums:
            DB.people.update_one({"id": CLI}, {"$pull": {"historico": {"descricao": {"$regex": f"^Orçamento #{nm} "}}}})


def body(lote, params=None, plano="180"):
    return {"cliente_id": CLI, "loteamento_id": UNI, "lote_id": lote,
            "cenarios": [{"nome": "TEST_C1", "params": params or {"entrada_tipo": "pct", "entrada_valor": 5, "prazo": 180}, "plano_id": plano}]}


@pytest.fixture(scope="module")
def quote(adm):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body(LOT_A))
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    o = adm.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    lk = adm.post(f"{BASE_URL}/api/orcamentos/{oid}/links", json={"canal": "link", "para": "cliente", "destino": ""})
    assert lk.status_code == 200, lk.text
    return {"id": oid, "numero": o["numero"]}


def test_put_same_lot_keeps_numero_and_links(adm, quote):
    n_before = DB.orcamentos.count_documents({})
    r = adm.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_A, {"entrada_tipo": "pct", "entrada_valor": 10, "prazo": 120}, "120"))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["id"] == quote["id"] and d["numero"] == quote["numero"] and d["status"] == "valido"
    assert DB.orcamentos.count_documents({}) == n_before
    o = adm.get(f"{BASE_URL}/api/orcamentos/{quote['id']}").json()
    assert o["numero"] == quote["numero"]
    assert o["cenarios"][0]["params"]["entrada_valor"] == 10 and o["cenarios"][0]["plano_id"] == "120"
    h = o["historico"][-1]
    assert h["descricao"] == f"Simulação #{quote['numero']} editada por {o['editado_por_nome']}"
    assert "→" not in h["descricao"]
    assert h["anterior"]["cenarios"][0]["params"]["entrada_valor"] == 5
    links = adm.get(f"{BASE_URL}/api/orcamentos/{quote['id']}/links").json()
    assert len(links) == 1


def test_put_change_lot_desc_audit_person(adm, quote):
    r = adm.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_B))
    assert r.status_code == 200, r.text
    o = adm.get(f"{BASE_URL}/api/orcamentos/{quote['id']}").json()
    assert o["lote_id"] == LOT_B and o["lote"] == "18"
    desc = o["historico"][-1]["descricao"]
    assert "→" in desc and "01/14" in desc and "01/18" in desc, desc
    assert o["historico"][-1]["anterior"]["lote_id"] == LOT_A
    a = DB.audit.find_one({"action": "orcamento.editado", "entity_id": quote["id"]}, sort=[("created_at", -1)])
    assert a and a["details"]["numero"] == quote["numero"]
    p = DB.people.find_one({"id": CLI}, {"historico": 1})
    assert any(x["descricao"] == desc for x in p["historico"])
    assert len(adm.get(f"{BASE_URL}/api/orcamentos/{quote['id']}/links").json()) == 1


def test_put_keep_lot_not_available_ok_and_change_to_unavailable_400(adm, quote):
    # quote currently on LOT_B; block LOT_B and LOT_A temporarily
    for lid in (LOT_A, LOT_B):
        assert adm.put(f"{BASE_URL}/api/lots/{lid}/status", json={"status": "bloqueado"}).status_code == 200
    try:
        r = adm.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_B))
        assert r.status_code == 200, r.text
        r = adm.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_A))
        assert r.status_code == 400, r.text
        assert "disponível" in r.json()["detail"]
    finally:
        for lid in (LOT_A, LOT_B):
            adm.put(f"{BASE_URL}/api/lots/{lid}/status", json={"status": "disponivel"})


def test_put_out_of_scope_404(quote):
    s = _login("teste.ana@luhimoveis.com.br", "Teste@123")
    r = s.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_B))
    assert r.status_code == 404, r.text


def test_put_nonexistent_404(adm):
    r = adm.put(f"{BASE_URL}/api/orcamentos/nao-existe", json=body(LOT_A))
    assert r.status_code == 404


def test_put_solicitacao_quote_400(adm, quote):
    DB.orcamentos.update_one({"id": quote["id"]}, {"$set": {"solicitacao_id": "TEST_fake_sol"}})
    try:
        r = adm.put(f"{BASE_URL}/api/orcamentos/{quote['id']}", json=body(LOT_B))
        assert r.status_code == 400, r.text
    finally:
        DB.orcamentos.update_one({"id": quote["id"]}, {"$set": {"solicitacao_id": None}})


def test_calc_prazo_campo_unico(adm):
    for n, taxa in ((150, 0.6), (48, 0.5), (36, 0.0)):
        d = adm.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_A, "params": {"entrada_tipo": "pct", "entrada_valor": 5, "prazo": n}}).json()
        assert not d["erros"], d["erros"]
        p = next((x for x in d["planos"] if x["id"] == str(n)), None)
        assert p and abs(p["taxa_mensal"] - taxa) < 1e-9, [x["id"] for x in d["planos"]]


def test_calc_prazo_200_error(adm):
    r = adm.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_A, "params": {"entrada_tipo": "pct", "entrada_valor": 5, "prazo": 200}})
    d = r.json()
    assert any("1 a 180 meses" in e for e in d["erros"])
    assert not any(x["id"] == "200" for x in d["planos"])
