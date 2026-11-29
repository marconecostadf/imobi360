# Iteration 133: PWA Etapa 2 — manifest/icons/sw, /api/pwa/pendencias, impressão do orçamento (IMPRIMIR file = preview + rodapé)
import io
import os
import random
from datetime import datetime

import pytest
import requests
from pymongo import MongoClient
from pypdf import PdfReader

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_L14 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
CREATED = {"orc": [], "people": []}
T0 = datetime.utcnow().isoformat()
H = {"X-Modo-Teste": "1"}


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def _pages(content):
    return [p.extract_text() for p in PdfReader(io.BytesIO(content)).pages]


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    s.headers.update(H)
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    yield s
    s.post(f"{BASE_URL}/api/pwa/pendencias", json={"n": 0})
    DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED["orc"]}})
    DB.orcamentos.delete_many({"id": {"$in": CREATED["orc"]}})
    DB.people.delete_many({"id": {"$in": CREATED["people"]}})


@pytest.fixture(scope="module")
def cli(adm):
    r = adm.post(f"{BASE_URL}/api/people", json={"nome": "TEST_ITER133 CLIENTE", "doc_numero": _cpf(), "tipos": ["cliente"], "aceite_lgpd": True})
    assert r.status_code == 200, r.text
    CREATED["people"].append(r.json()["id"])
    return r.json()["id"]


def _body(cli):
    return {"cliente_id": cli, "loteamento_id": UNI, "lote_id": UNI_L14, "cenarios": [{"nome": "TEST_C1", "params": {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180}, "plano_id": "156"}]}


# --- manifest / static ---
def test_manifest():
    m = requests.get(f"{BASE_URL}/manifest.json").json()
    assert m["name"] == "Imobi360 – LUH Imóveis" and m["short_name"] == "Imobi360"
    assert m["display"] == "standalone" and m["theme_color"] == "#0D5C3A" and m["background_color"] == "#0D5C3A"
    assert m["id"] == "/" and m["scope"] == "/"
    ic = {(i["src"], i["sizes"], i["purpose"]) for i in m["icons"]}
    assert ("icon-192.png", "192x192", "any") in ic and ("icon-512.png", "512x512", "any") in ic
    assert ("icon-maskable-192.png", "192x192", "maskable") in ic and ("icon-maskable-512.png", "512x512", "maskable") in ic
    for i in m["icons"]:
        r = requests.get(f"{BASE_URL}/{i['src']}")
        assert r.status_code == 200 and r.headers["content-type"].startswith("image/png"), i


def test_index_and_sw():
    html = requests.get(f"{BASE_URL}/").text
    assert 'name="apple-mobile-web-app-title" content="Imobi360"' in html
    assert 'rel="manifest"' in html
    sw = requests.get(f"{BASE_URL}/sw.js?v=abc").text
    assert "imobi-offline-${V}" in sw and 'searchParams.get("v")' in sw


# --- /api/pwa/pendencias ---
def test_pendencias_set_and_clear(adm):
    me = adm.get(f"{BASE_URL}/api/auth/me").json()
    uid = me.get("id") or me.get("user", {}).get("id")
    r = adm.post(f"{BASE_URL}/api/pwa/pendencias", json={"n": 2, "ids": ["TEST_a1", "TEST_a2"], "aparelho": "TEST Chrome · Android"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    u = DB.users.find_one({"id": uid}, {"_id": 0, "fichas_pendentes": 1})
    fp = u["fichas_pendentes"]
    assert fp["n"] == 2 and fp["ids"] == ["TEST_a1", "TEST_a2"] and fp["aparelho"] == "TEST Chrome · Android" and fp["em"]
    r = adm.post(f"{BASE_URL}/api/pwa/pendencias", json={"n": 0})
    assert r.status_code == 200
    assert "fichas_pendentes" not in DB.users.find_one({"id": uid}, {"_id": 0, "fichas_pendentes": 1})


def test_pendencias_requires_auth():
    r = requests.post(f"{BASE_URL}/api/pwa/pendencias", json={"n": 1})
    assert r.status_code in (401, 403)


def test_pendencias_validation(adm):
    r = adm.post(f"{BASE_URL}/api/pwa/pendencias", json={"ids": []})
    assert r.status_code == 422


# --- impressão do orçamento ---
def test_imprimir_previa_equals_preview_plus_footer(adm, cli):
    a = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=_body(cli))
    b = adm.post(f"{BASE_URL}/api/imprimir/orcamento", json=_body(cli))
    assert a.status_code == 200 and b.status_code == 200, (a.text[:200], b.text[:200])
    assert b.headers["content-type"].startswith("application/pdf")
    assert "filename=" in b.headers.get("content-disposition", "")
    pa, pb = _pages(a.content), _pages(b.content)
    assert len(pa) == len(pb)
    for i, (x, y) in enumerate(zip(pa, pb)):
        lx, ly = x.splitlines(), y.splitlines()
        extra = [l for l in ly if l not in lx]
        missing = [l for l in lx if l not in ly]
        assert not missing, missing
        assert any("Impresso em" in l for l in extra), extra
        assert any(f"Página {i + 1} de {len(pb)}" in l for l in extra), extra
        assert all(("Impresso em" in l) or ("Página" in l) for l in extra), extra


def test_imprimir_saved_orcamento(adm, cli):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=_body(cli))
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    CREATED["orc"].append(oid)
    p = adm.get(f"{BASE_URL}/api/imprimir/orcamento/{oid}")
    assert p.status_code == 200 and p.headers["content-type"].startswith("application/pdf")
    t = "\n".join(_pages(p.content))
    assert "Impresso em" in t and "Página 1 de" in t
    assert "content-disposition" in p.headers.get("access-control-expose-headers", "").lower()
