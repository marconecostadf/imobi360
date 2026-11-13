# Iteration 22: Unique quadro order (no 'Entrada total equivalente', Desconto Urba right after Ato Urba), switches saved in quote, PDF
import os
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_LOT = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"   # Conjunto 01 Lote 14, 199.990,00
CLI = "4b43d588-be01-49b3-9922-94a3123b49e4"       # TEST_Cliente Admin
CREATED = []


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    global CLI
    import random
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    pr = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter22 Cliente", "doc_numero": "".join(map(str, d)), "tipos": ["cliente"]})
    CLI = pr.json()["id"]
    yield s
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
    db.people.delete_one({"id": CLI})
    if CREATED:
        db.orcamentos.delete_many({"id": {"$in": CREATED}})


def _old_cleanup():
    if CREATED:
        env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
        db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
        nums = [d["numero"] for d in db.orcamentos.find({"id": {"$in": CREATED}}, {"numero": 1})]
        db.orcamentos.delete_many({"id": {"$in": CREATED}})
        for nm in nums:
            db.people.update_one({"id": CLI}, {"$pull": {"historico": {"tipo": "orcamento", "descricao": {"$regex": f"^Orçamento #{nm} "}}}})


def calc(s, params):
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": UNI_LOT, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def rotulos(d):
    return [i["rotulo"] for i in d["entrada"]["quadro"]["itens"] if not i.get("pretendida")]


def test_quadro_order_avista(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "urba_avista": True, "plano_facil": True})
    rot = rotulos(d)
    assert rot[0] == "Ato Urba" and rot[1] == "Desconto Urba (À VISTA)", rot
    assert rot[-1] == "Comissão da imobiliária"
    assert not any("equivalente" in r.lower() for r in rot)
    assert d["desconto_total"] == 5999.70


def test_quadro_order_full(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3})
    rot = rotulos(d)
    assert rot[0] == "Ato Urba"
    assert rot[1].startswith("Parcelas da diferença")
    assert rot[2] == "Comissão da imobiliária"
    assert "Parcelas da entrada parcelada" not in rot
    q = d["entrada"]["quadro"]
    assert "equivalente" not in str(q).lower()


def test_ato5_avista_5pct(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 5, "urba_avista": True})
    assert d["desconto_faixa_pct"] == pytest.approx(5)
    assert d["urba_avista"] is True


def test_memoria_order(adm):
    d = calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "urba_avista": True})
    mem = d["memoria"]
    ia = next(i for i, m in enumerate(mem) if "ATO URBA" in m)
    idd = next(i for i, m in enumerate(mem) if "DESCONTO URBA" in m)
    assert idd == ia + 1, mem[:5]
    assert not any("equivalente" in m.lower() for m in mem)


def test_save_quote_keeps_switches_and_pdf(adm):
    body = {"cliente_id": CLI, "loteamento_id": UNI, "lote_id": UNI_LOT,
            "cenarios": [{"nome": "TEST_iter22", "params": {"entrada_tipo": "pct", "entrada_valor": 3, "urba_avista": True, "plano_facil": True, "prazo": 120}, "plano_id": None}]}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=body)
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED.append(oid)
    g = adm.get(f"{BASE_URL}/api/orcamentos/{oid}")
    assert g.status_code == 200
    p = g.json()["cenarios"][0]["params"]
    assert p["urba_avista"] is True and p["plano_facil"] is True
    pdf = adm.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200, pdf.text[:300]
    assert pdf.content[:4] == b"%PDF"
