"""Iter66 – (B) version control/PWA update fix (version.json, /app/versao build filter, painel, publish guards, download nocache)
and (A) Escalas ciclo: draft -> salvas -> publish -> geral -> pending changes; permission: only ADMIN/GERENTE_ADM apply/delete published.
Run: cd /app/backend && python -m pytest -n 0 tests/test_iter66_versao_escala.py"""
import os
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

ROOT = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
BASE = ROOT + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
PW = "Teste@123"
ST = {"users": [], "versoes": [], "escalas": [], "locais": []}
ADMIN_EMAIL = "admin@luhimoveis.com.br"


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def mk_user(key, role, sup=None):
    uid = str(uuid.uuid4())
    email = f"test_i66_{key}_{SUF}@x.com"
    mdb.users.insert_one({"id": uid, "email": email, "name": f"TEST_I66 {key.upper()} {SUF}", "role": role, "active": True, "pending": False,
                          "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW), "superior_id": sup,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": datetime.now(timezone.utc).isoformat()})
    ST["users"].append(uid)
    return uid, email


@pytest.fixture(scope="module", autouse=True)
def setup():
    adm_before = mdb.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0, "app_plataforma": 1, "app_versao": 1, "versao_aviso": 1})
    bw_before = mdb.settings.find_one({"id": "build_web"}, {"_id": 0})
    ST["adm"] = login(ADMIN_EMAIL, "Admin@123")
    ST["ger_id"], g = mk_user("ger", "GERENTE")
    ST["sup_id"], s = mk_user("sup", "SUPERVISOR", ST["ger_id"])
    ST["gadm_id"], ga = mk_user("gadm", "GERENTE_ADM")
    ST["cor"] = [mk_user(f"cor{i}", "CORRETOR", ST["sup_id"])[0] for i in range(3)]
    ST["ger"], ST["sup"], ST["gadm"] = login(g), login(s), login(ga)
    yield
    for eid in ST["escalas"]:
        cs = [c["id"] for c in mdb.escalas.find({"origem_id": eid}, {"_id": 0, "id": 1})]
        mdb.plantoes.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escalas.delete_many({"id": {"$in": [eid] + cs}})
        mdb.escala_snapshots.delete_many({"escala_id": eid})
        mdb.escala_log.delete_many({"escala_id": eid})
    mdb.plantao_locais.delete_many({"id": {"$in": ST["locais"]}})
    mdb.app_versoes.delete_many({"id": {"$in": ST["versoes"]}})
    mdb.notifications.delete_many({"user_id": {"$in": ST["users"]}})
    mdb.users.delete_many({"id": {"$in": ST["users"]}})
    mdb.users.update_one({"email": ADMIN_EMAIL}, {"$set": {"app_plataforma": adm_before.get("app_plataforma", "desktop"), "app_versao": adm_before.get("app_versao", "1.0.11")}})
    if bw_before:
        mdb.settings.update_one({"id": "build_web"}, {"$set": {"versao": bw_before["versao"]}})


# ---------- (B) version ----------
def test_version_json_no_store():
    r = requests.get(f"{ROOT}/version.json?t=1")
    assert r.status_code == 200
    assert r.json()["versao"] == "1.0.15"
    cc = r.headers.get("cache-control", "")
    print("version.json Cache-Control:", cc)
    assert "no-store" in cc or "no-cache" in cc, f"cache-control: {cc}"


def test_app_versao_pwa_build_filter():
    r = ST["adm"].get(f"{BASE}/app/versao", params={"versao": "1.0.11", "plataforma": "pwa", "build": "1.0.13"})
    assert r.status_code == 200, r.text
    assert "no-store" in r.headers.get("cache-control", "")
    assert r.json()["nova"] is None
    r = ST["adm"].get(f"{BASE}/app/versao", params={"versao": "1.0.11", "plataforma": "pwa", "build": "1.0.15"})
    assert r.status_code == 200
    d = r.json()
    assert d["nova"] and d["nova"]["numero"] == "1.0.14"
    assert d["bloqueado"] is False


def test_app_versao_android_not_filtered_by_build():
    r = ST["adm"].get(f"{BASE}/app/versao", params={"versao": "1.0.11", "plataforma": "android", "build": "1.0.13"})
    assert r.status_code == 200
    assert (r.json()["nova"] or {}).get("numero") == "1.0.14"


def test_painel_build_and_counts():
    r = ST["adm"].get(f"{BASE}/app-versoes/painel")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["build_web"] == "1.0.15"
    assert d["apk_link"] == "1.0.14"
    por = {p["numero"]: p for p in d["por_versao"]}
    assert "1.0.14" in por and "1.0.5" in por

    def vk(s):
        try:
            return tuple(int(x) for x in str(s).split("."))
        except ValueError:
            return (0,)
    us = list(mdb.users.find({"active": True, "pending": {"$ne": True}, "app_plataforma": {"$ne": "desktop"}}, {"_id": 0, "role": 1, "app_versao": 1}))
    for num in ("1.0.14", "1.0.5"):
        at = sum(1 for u in us if vk(u.get("app_versao") or "0") >= vk(num))
        assert por[num]["atualizados"] == at, (num, por[num], at)
        assert por[num]["pendentes"] == len(us) - at


def _nova(numero, plataformas, versao_apk=""):
    return ST["adm"].post(f"{BASE}/app-versoes", json={"numero": numero, "notas": "TEST_I66", "link": "", "tipo": "opcional",
                                                       "versao_apk": versao_apk, "plataformas": plataformas, "perfis": ["SDR"]})


def test_create_android_apk_mismatch_400():
    r = _nova("9.8.1", ["android", "pwa"], "9.8.0")
    if r.status_code == 200:
        ST["versoes"].append(r.json()["id"])
    assert r.status_code == 400, r.text
    assert "APK" in r.json()["detail"]


def test_publish_android_without_apk_400():
    r = _nova("9.8.2", ["android"])
    assert r.status_code == 200, r.text
    vid = r.json()["id"]
    ST["versoes"].append(vid)
    mdb.app_versoes.update_one({"id": vid}, {"$set": {"teste": {"status": "ativo", "label": "Link ativo"}}})
    r = ST["adm"].post(f"{BASE}/app-versoes/{vid}/publicar")
    assert r.status_code == 400, r.text
    assert "versionName" in r.json()["detail"]
    assert mdb.app_versoes.find_one({"id": vid})["status"] == "rascunho"


def test_publish_pwa_above_build_400():
    r = _nova("9.8.3", ["pwa", "web"])
    assert r.status_code == 200, r.text
    vid = r.json()["id"]
    ST["versoes"].append(vid)
    mdb.app_versoes.update_one({"id": vid}, {"$set": {"teste": {"status": "ativo", "label": "Link ativo"}}})
    r = ST["adm"].post(f"{BASE}/app-versoes/{vid}/publicar")
    assert r.status_code == 400, r.text
    assert "build" in r.json()["detail"]
    # cleanup via API (rascunho)
    assert ST["adm"].delete(f"{BASE}/app-versoes/{vid}").status_code == 200


def test_download_nocache():
    vid = mdb.app_versoes.find_one({"numero": "1.0.14"}, {"_id": 0, "id": 1})["id"]
    before = mdb.app_versoes.find_one({"id": vid})["downloads"]
    r = ST["adm"].post(f"{BASE}/app/versao/{vid}/download")
    assert r.status_code == 200, r.text
    assert "&nocache=" in r.json()["link"]
    # don't pollute real counters
    mdb.app_versoes.update_one({"id": vid}, {"$set": {"downloads": before}})
    mdb.app_downloads.delete_many({"versao_id": vid, "user_id": mdb.users.find_one({"email": ADMIN_EMAIL})["id"], "em": {"$gte": datetime.now(timezone.utc).date().isoformat()}})


def test_sobre_endpoint():
    r = ST["adm"].get(f"{BASE}/sobre", params={"versao": "1.0.15", "plataforma": "desktop"})
    assert r.status_code == 200, r.text[:300]


# ---------- (A) escalas ----------
def _local():
    r = ST["adm"].post(f"{BASE}/plantao-locais", json={"nome": f"TEST_I66 Local {SUF}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6],
                                                       "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}]})
    assert r.status_code == 200, r.text
    ST["locais"].append(r.json()["id"])
    return r.json()["id"]


def _gerar(s, lid, ini, fim):
    r = s.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_I66 {ini}", "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": ST["cor"]})
    assert r.status_code == 200, r.text
    ST["escalas"].append(r.json()["id"])
    return r.json()


def test_escala_full_cycle():
    lid = _local()
    ST["lid"] = lid
    e = _gerar(ST["ger"], lid, "2027-03-01", "2027-03-07")
    eid = e["id"]
    assert e["status"] == "rascunho" and len(e["plantoes"]) == 7
    # saved list
    r = ST["sup"].get(f"{BASE}/escalas-salvas")
    assert r.status_code == 200
    it = next(x for x in r.json() if x["id"] == eid)
    assert it["situacao"] == "RASCUNHO"
    # supervisor cannot publish (no escala.gerenciar)
    assert ST["sup"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true").status_code == 403
    r = ST["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true")
    assert r.status_code == 200, r.text
    g = ST["ger"].get(f"{BASE}/escala/geral", params={"inicio": "2027-03-01", "fim": "2027-03-07"}).json()
    assert sum(1 for p in g if p["escala_id"] == eid) == 7
    # direct edit of published plantão blocked
    pid = e["plantoes"][0]["id"]
    assert ST["ger"].put(f"{BASE}/plantoes/{pid}", json={"corretor_id": None}).status_code == 400
    # supervisor prepares pending change
    c = ST["sup"].post(f"{BASE}/escalas/{eid}/editar")
    assert c.status_code == 200, c.text
    c = c.json()
    assert c["status"] == "alteracao"
    cp = c["plantoes"][0]["id"]
    r = ST["sup"].put(f"{BASE}/plantoes/{cp}", json={"corretor_id": None, "confirmar": True})
    assert r.status_code == 200, r.text
    it = next(x for x in ST["ger"].get(f"{BASE}/escalas-salvas").json() if x["id"] == eid)
    assert it["situacao"] == "PUBLICADA – ALTERAÇÕES PENDENTES" and it["copia_id"] == c["id"]
    # gerente / supervisor cannot apply
    for s in (ST["ger"], ST["sup"]):
        r = s.post(f"{BASE}/escalas/{c['id']}/aplicar", json={"confirmar": True})
        assert r.status_code == 403, r.text
    # gerente / supervisor cannot delete published
    for s in (ST["ger"], ST["sup"]):
        r = s.delete(f"{BASE}/escalas/{eid}?confirmar=true")
        assert r.status_code == 403, r.text
    # GERENTE_ADM applies
    r = ST["gadm"].post(f"{BASE}/escalas/{c['id']}/aplicar", json={"confirmar": True})
    assert r.status_code == 200, r.text
    assert r.json()["alteracoes"] == 1
    full = ST["ger"].get(f"{BASE}/escalas/{eid}").json()
    assert sum(1 for p in full["plantoes"] if not p["corretor_id"]) == 1
    assert mdb.escalas.count_documents({"origem_id": eid, "status": "alteracao"}) == 0
    # GERENTE_ADM deletes published: 409 confirm then 200
    r = ST["gadm"].delete(f"{BASE}/escalas/{eid}")
    assert r.status_code == 409
    r = ST["gadm"].delete(f"{BASE}/escalas/{eid}?confirmar=true&motivo=TEST")
    assert r.status_code == 200, r.text
    assert ST["ger"].get(f"{BASE}/escalas/{eid}").status_code == 404


def test_admin_apply_and_delete_published_and_draft_by_gerente():
    lid = ST.get("lid") or _local()
    e = _gerar(ST["ger"], lid, "2027-04-05", "2027-04-07")
    assert ST["ger"].post(f"{BASE}/escalas/{e['id']}/publicar?confirmar=true").status_code == 200
    c = ST["ger"].post(f"{BASE}/escalas/{e['id']}/editar").json()
    assert ST["ger"].put(f"{BASE}/plantoes/{c['plantoes'][0]['id']}", json={"corretor_id": None, "confirmar": True}).status_code == 200
    r = ST["adm"].post(f"{BASE}/escalas/{c['id']}/aplicar", json={"confirmar": True})
    assert r.status_code == 200, r.text
    # gerente can discard pending changes
    c2 = ST["ger"].post(f"{BASE}/escalas/{e['id']}/editar").json()
    assert ST["ger"].post(f"{BASE}/escalas/{c2['id']}/descartar").status_code == 200
    assert ST["adm"].delete(f"{BASE}/escalas/{e['id']}?confirmar=true").status_code == 200
    # drafts: gerente adjusts (rename + regenerate) and deletes; supervisor can delete drafts too
    d = _gerar(ST["ger"], lid, "2027-05-03", "2027-05-04")
    r = ST["ger"].put(f"{BASE}/escalas/{d['id']}", json={"nome": f"TEST_I66 renamed {SUF}"})
    assert r.status_code == 200 and r.json()["nome"] == f"TEST_I66 renamed {SUF}"
    r = ST["ger"].post(f"{BASE}/escalas/gerar", json={"escala_id": d["id"], "inicio": "2027-05-03", "fim": "2027-05-05", "local_ids": [lid], "participantes": ST["cor"]})
    assert r.status_code == 200, r.text
    assert len(r.json()["plantoes"]) == 3
    assert ST["ger"].delete(f"{BASE}/escalas/{d['id']}").status_code == 200
    d2 = _gerar(ST["ger"], lid, "2027-05-10", "2027-05-11")
    assert ST["sup"].delete(f"{BASE}/escalas/{d2['id']}").status_code == 200
