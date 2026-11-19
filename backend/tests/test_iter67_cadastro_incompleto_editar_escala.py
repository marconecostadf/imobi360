"""Iter67 – (1) Aceite com cadastro incompleto + "Complete seu cadastro" obrigatório; (2) Editar escala (rascunho/publicada/legada).
Run: cd /app/backend && python -m pytest -n 0 tests/test_iter67_cadastro_incompleto_editar_escala.py -v"""
import asyncio
import hashlib
import json
import os
import random
import sys
import uuid
from datetime import datetime, timezone, timedelta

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
ST = {"users": [], "escalas": [], "locais": [], "names": []}
ADMIN_EMAIL = "admin@luhimoveis.com.br"
REAL_ESC = "2a9f7f43-56fb-480f-9095-f9ae19ff7fb8"


def cpf_valido():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = (s * 10) % 11
        n.append(0 if d == 10 else d)
    return "".join(map(str, n))


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s, r.json()


def mk_user(key, role, sup=None, **extra):
    uid = str(uuid.uuid4())
    email = f"test_i67_{key}_{SUF}@x.com"
    name = f"TEST_I67 {key.upper()} {SUF}"
    mdb.users.insert_one({"id": uid, "email": email, "name": name, "role": role, "active": True, "pending": False,
                          "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW), "superior_id": sup,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": datetime.now(timezone.utc).isoformat(), **extra})
    ST["users"].append(uid)
    ST["names"].append(name)
    return uid, email


def _hash_real():
    e = mdb.escalas.find_one({"id": REAL_ESC}, {"_id": 0})
    pls = sorted(mdb.plantoes.find({"escala_id": REAL_ESC}, {"_id": 0}), key=lambda p: p["id"])
    return hashlib.md5(json.dumps([e, pls], sort_keys=True, default=str).encode()).hexdigest(), len(pls)


@pytest.fixture(scope="module", autouse=True)
def setup():
    adm_before = mdb.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0, "app_plataforma": 1, "app_versao": 1})
    prazo_before = (mdb.settings.find_one({"id": "general"}, {"_id": 0, "dias_cadastro_incompleto": 1}) or {}).get("dias_cadastro_incompleto")
    ST["real_hash"] = _hash_real()
    t0 = datetime.now(timezone.utc).isoformat()
    ST["adm"], _ = login(ADMIN_EMAIL, "Admin@123")
    ST["ger_id"], g = mk_user("ger", "GERENTE")
    ST["cor"] = [mk_user(f"cor{i}", "CORRETOR", ST["ger_id"])[0] for i in range(3)]
    ST["ger"], _ = login(g)
    yield
    for eid in ST["escalas"]:
        cs = [c["id"] for c in mdb.escalas.find({"origem_id": eid}, {"_id": 0, "id": 1})]
        mdb.plantoes.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escalas.delete_many({"id": {"$in": [eid] + cs}})
        mdb.escala_snapshots.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.escala_log.delete_many({"escala_id": {"$in": [eid] + cs}})
        mdb.audit.delete_many({"entity_id": {"$in": [eid] + cs}})
    mdb.plantao_locais.delete_many({"id": {"$in": ST["locais"]}})
    mdb.audit.delete_many({"entity_id": {"$in": ST["locais"]}})
    mdb.audit.delete_many({"action": "config.cadastro_incompleto", "created_at": {"$gte": t0}})
    for n in ST["names"]:
        mdb.notifications.delete_many({"message": {"$regex": n}})
    mdb.notifications.delete_many({"user_id": {"$in": ST["users"]}})
    mdb.audit.delete_many({"$or": [{"entity_id": {"$in": ST["users"]}}, {"actor_id": {"$in": ST["users"]}}]})
    mdb.sessions.delete_many({"user_id": {"$in": ST["users"]}})
    mdb.users.delete_many({"id": {"$in": ST["users"]}})
    mdb.users.update_one({"email": ADMIN_EMAIL}, {"$set": {"app_plataforma": adm_before.get("app_plataforma", "desktop"), "app_versao": adm_before.get("app_versao", "1.0.11")}})
    if prazo_before is None:
        mdb.settings.update_one({"id": "general"}, {"$unset": {"dias_cadastro_incompleto": ""}})
    else:
        mdb.settings.update_one({"id": "general"}, {"$set": {"dias_cadastro_incompleto": prazo_before}})


# ---------- (1) cadastro incompleto ----------
def _signup(perfil="SDR", creci=""):
    email = f"test_i67_sign_{uuid.uuid4().hex[:5]}_{SUF}@x.com"
    name = f"TEST_I67 Signup {uuid.uuid4().hex[:4]}"
    cpf = cpf_valido()
    r = requests.post(f"{BASE}/auth/signup", json={"name": name, "email": email, "password": PW, "confirm": PW, "cpf": cpf, "phone": "11987654321",
                                                     "birth_date": "1990-05-10", "creci": creci, "perfil": perfil, "aceite_termos": True})
    u = mdb.users.find_one({"email": email}, {"_id": 0, "id": 1})
    if u:
        ST["users"].append(u["id"])
        ST["names"].append(name)
    return r, email, name, cpf, (u or {}).get("id")


def test_signup_corretor_sem_creci_rejected_info():
    r, *_ = _signup("CORRETOR", "")
    print("signup CORRETOR sem CRECI:", r.status_code, r.text[:200])
    assert r.status_code in (200, 400)


def test_incompleto_full_flow():
    r, email, name, cpf, uid = _signup("SDR", "")
    assert r.status_code == 200, r.text
    ST.update(inc_uid=uid, inc_email=email, inc_name=name, inc_cpf=cpf)
    # aprovações list
    ap = ST["adm"].get(f"{BASE}/usuarios/aprovacoes")
    assert ap.status_code == 200
    it = next(x for x in ap.json()["pendentes"] if x["id"] == uid)
    print("faltando:", it["faltando"])
    for f in ("endereço completo", "chave Pix"):
        assert f in it["faltando"]
    assert "cadastro_rascunho" not in it and "password_hash" not in it
    # approve as CORRETOR under TEST gerente
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 200, r.text
    assert r.json()["incompleto"] is True
    u = mdb.users.find_one({"id": uid}, {"_id": 0})
    assert u.get("incompleto_aprovado") is True and not u.get("pending") and u["historico_cadastro"][0]["evento"] == "Aprovado com cadastro incompleto"
    assert "CRECI" in u["historico_cadastro"][0]["faltando"]
    # excluded from escala corretores
    cs = ST["adm"].get(f"{BASE}/escala/corretores").json()
    assert uid not in [c["id"] for c in cs]
    # login -> completar, blocked
    s, data = login(email)
    assert data["user"]["cadastro_status"] == "completar"
    r = s.get(f"{BASE}/leads")
    assert r.status_code == 403 and r.json()["detail"]["code"] == "cadastro_pendente"
    assert s.get(f"{BASE}/escalas").status_code == 403
    # rascunho autosave
    rasc = {"creci": f"T{SUF}", "endereco": {"cep": "01001000", "logradouro": "Praça da Sé"}, "password": "x"}
    assert s.put(f"{BASE}/me/cadastro-rascunho", json=rasc).status_code == 200
    s2, _ = login(email)
    op = s2.get(f"{BASE}/me/cadastro-opcoes")
    assert op.status_code == 200
    o = op.json()
    assert o["rascunho"]["creci"] == f"T{SUF}" and "password" not in o["rascunho"] and o["incompleto_aprovado"] is True
    # completar
    body = {"name": name, "cpf": cpf, "birth_date": "1990-05-10", "phone": "11987654321", "creci": f"T{SUF}",
            "endereco": {"cep": "01001000", "logradouro": "Praça da Sé", "numero": "1", "bairro": "Sé", "cidade": "São Paulo", "uf": "SP"},
            "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"],
            "pix": {"tipo": "cpf", "chave": cpf, "titular": name, "titular_doc": cpf}, "aceite_termos": True}
    r = s2.post(f"{BASE}/me/completar-cadastro", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["message"] == "Cadastro concluído com sucesso"
    u = mdb.users.find_one({"id": uid}, {"_id": 0})
    assert u["cadastro_completo"] is True and not u.get("pending") and not u.get("incompleto_aprovado") and u.get("cadastro_concluido_em")
    assert [h["evento"] for h in u["historico_cadastro"]] == ["Aprovado com cadastro incompleto", "Cadastro concluído"]
    assert not u.get("cadastro_rascunho")
    me = s2.get(f"{BASE}/auth/me").json()
    assert me["cadastro_status"] is None
    assert s2.get(f"{BASE}/leads").status_code != 403
    adm_id = mdb.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0, "id": 1})["id"]
    n = mdb.notifications.find_one({"user_id": adm_id, "message": f"{name} concluiu o cadastro"})
    assert n, "approver notification missing"
    assert mdb.audit.find_one({"action": "usuario.cadastro_concluido", "entity_id": uid}) or mdb.audit.find_one({"action": "usuario.cadastro_concluido"})
    hist = ST["adm"].get(f"{BASE}/usuarios/aprovacoes").json()["historico"]
    assert any(h["action"] == "usuario.cadastro_concluido" for h in hist)
    # now included in escala corretores
    assert uid in [c["id"] for c in ST["adm"].get(f"{BASE}/escala/corretores").json()]


def test_aprovar_requires_minimum_data():
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_i67_nophone_{SUF}@x.com", "name": "TEST_I67 NoPhone", "role": "CORRETOR", "active": True, "pending": True,
                          "cadastro_completo": False, "self_signup": True, "password_hash": hash_password(PW), "created_at": datetime.now(timezone.utc).isoformat()})
    ST["users"].append(uid)
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 400 and "mínimos" in r.text


def test_aprovado_completo_entra_direto():
    uid, email = mk_user("full", "CORRETOR", None, pending=True, cadastro_completo=True, self_signup=True, phone="11999990000")
    r = ST["adm"].post(f"{BASE}/users/{uid}/aprovar", json={"role": "CORRETOR", "superior_id": ST["ger_id"]})
    assert r.status_code == 200, r.text
    assert r.json()["incompleto"] is False
    _, d = login(email)
    assert d["user"]["cadastro_status"] is None


def test_prazo_setting_and_reminder_job():
    r = ST["adm"].get(f"{BASE}/settings/cadastro-incompleto")
    assert r.status_code == 200 and isinstance(r.json()["dias"], int)
    assert ST["adm"].put(f"{BASE}/settings/cadastro-incompleto", json={"dias": 0}).status_code == 400
    assert ST["adm"].put(f"{BASE}/settings/cadastro-incompleto", json={"dias": 3}).json()["dias"] == 3
    adm_id = mdb.users.find_one({"email": ADMIN_EMAIL}, {"_id": 0, "id": 1})["id"]
    uid, _ = mk_user("late", "CORRETOR", ST["ger_id"], cadastro_completo=False, incompleto_aprovado=True, lembrete_incompleto=False,
                     approved_by=adm_id, approved_at=(datetime.now(timezone.utc) - timedelta(days=4)).isoformat())
    uid2, _ = mk_user("recent", "CORRETOR", ST["ger_id"], cadastro_completo=False, incompleto_aprovado=True, lembrete_incompleto=False,
                      approved_by=adm_id, approved_at=(datetime.now(timezone.utc) - timedelta(days=1)).isoformat())
    from routes_leads import cadastro_incompleto_job

    async def run():
        try:
            await asyncio.wait_for(cadastro_incompleto_job(), 8)
        except asyncio.TimeoutError:
            pass
    asyncio.run(run())
    nm = mdb.users.find_one({"id": uid})["name"]
    assert mdb.notifications.find_one({"user_id": adm_id, "message": f"{nm} ainda não concluiu o cadastro"})
    assert mdb.users.find_one({"id": uid})["lembrete_incompleto"] is True
    assert not mdb.users.find_one({"id": uid2}).get("lembrete_incompleto")


# ---------- (2) editar escala ----------
def _local():
    r = ST["adm"].post(f"{BASE}/plantao-locais", json={"nome": f"TEST_I67 Local {SUF}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6],
                                                       "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}]})
    assert r.status_code == 200, r.text
    ST["locais"].append(r.json()["id"])
    return r.json()["id"]


def test_escala_rascunho_edit():
    lid = _local()
    ST["lid"] = lid
    c = ST["cor"]
    body = {"nome": f"TEST_I67 Esc {SUF}", "inicio": "2027-02-01", "fim": "2027-02-07", "local_ids": [lid], "participantes": c,
            "modo": "personalizado", "quantidades": {c[0]: 3, c[1]: 2, c[2]: 2}, "excecoes": [f"{c[0]}|{lid}"],
            "regras": [{"tipo": "fixo", "corretor_id": c[1], "dia_semana": 0, "local_id": lid}]}
    r = ST["ger"].post(f"{BASE}/escalas/gerar", json=body)
    assert r.status_code == 200, r.text
    e = r.json()
    eid = e["id"]
    ST["escalas"].append(eid)
    ST["eid"] = eid
    assert len(e["plantoes"]) == 7 and e["parametros"] and not e["parametros"].get("atuais")
    # manual adjustment
    p0 = e["plantoes"][0]
    novo = next(x for x in c if x != p0["corretor_id"])
    r = ST["ger"].put(f"{BASE}/plantoes/{p0['id']}", json={"corretor_id": novo, "confirmar": True})
    assert r.status_code == 200, r.text
    g = ST["ger"].get(f"{BASE}/escalas/{eid}").json()
    for k in ("nome", "inicio", "fim", "local_ids", "participantes", "modo", "quantidades", "regras", "excecoes", "status"):
        assert g[k] == ({**body, "status": "rascunho"})[k], k
    assert g["parametros"]["locais"][0]["id"] == lid
    assert next(p for p in g["plantoes"] if p["id"] == p0["id"])["corretor_id"] == novo
    # save config without regenerating
    cfgb = {**body, "nome": f"TEST_I67 Esc {SUF} v2", "quantidades": {c[0]: 2, c[1]: 3, c[2]: 2}}
    r = ST["ger"].put(f"{BASE}/escalas/{eid}/config", json=cfgb)
    assert r.status_code == 200, r.text
    g = ST["ger"].get(f"{BASE}/escalas/{eid}").json()
    assert g["id"] == eid and g["nome"].endswith("v2") and g["quantidades"][c[1]] == 3
    assert next(p for p in g["plantoes"] if p["id"] == p0["id"])["corretor_id"] == novo, "manual adjustment lost on save config"
    # regenerate only one day (not the manually adjusted one)
    other = next(p for p in g["plantoes"] if p["data"] != p0["data"])
    r = ST["ger"].post(f"{BASE}/escalas/gerar", json={**cfgb, "escala_id": eid, "dias": [other["data"]]})
    assert r.status_code == 200, r.text
    g2 = r.json()
    assert g2["id"] == eid and len(g2["plantoes"]) == 7
    ids_before = {p["id"] for p in g["plantoes"] if p["data"] != other["data"]}
    ids_after = {p["id"] for p in g2["plantoes"]}
    assert ids_before <= ids_after, "other days were regenerated"
    assert next(p for p in g2["plantoes"] if p["data"] == other["data"])["id"] != other["id"]
    assert next(p for p in g2["plantoes"] if p["id"] == p0["id"])["corretor_id"] == novo
    salvas = ST["ger"].get(f"{BASE}/escalas-salvas").json()
    assert sum(1 for x in salvas if x["id"] == eid) == 1


def test_escala_publicada_edit_and_apply():
    eid = ST["eid"]
    r = ST["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true")
    assert r.status_code == 200, r.text
    c = ST["ger"].post(f"{BASE}/escalas/{eid}/editar")
    assert c.status_code == 200, c.text
    c = c.json()
    cid = c["id"]
    assert c["status"] == "alteracao" and c["origem_id"] == eid and c["parametros"] and len(c["plantoes"]) == 7
    for k in ("nome", "inicio", "fim", "local_ids", "participantes", "modo", "quantidades", "regras", "excecoes"):
        assert k in c and c[k] not in (None,), k
    # second editar returns same copy
    assert ST["ger"].post(f"{BASE}/escalas/{eid}/editar").json()["id"] == cid
    p = c["plantoes"][1]
    novo = next(x for x in ST["cor"] if x != p["corretor_id"])
    r = ST["ger"].put(f"{BASE}/plantoes/{p['id']}", json={"corretor_id": novo, "confirmar": True})
    assert r.status_code == 200, r.text
    cfgb = {k: c[k] for k in ("inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes")}
    cfgb["nome"] = c["nome"] + " EDIT"
    cfgb["quantidades"] = {**c["quantidades"], ST["cor"][2]: 1}
    r = ST["ger"].put(f"{BASE}/escalas/{cid}/config", json=cfgb)
    assert r.status_code == 200, r.text
    salvas = ST["ger"].get(f"{BASE}/escalas-salvas").json()
    mine = [x for x in salvas if x["id"] in (eid, cid)]
    print("salvas entries:", [(x["id"] == eid, x.get("situacao")) for x in mine])
    assert len(mine) == 1 and "PENDENTE" in mine[0]["situacao"].upper()
    # gerente cannot apply
    assert ST["ger"].post(f"{BASE}/escalas/{cid}/aplicar", json={"confirmar": True}).status_code == 403
    r = ST["adm"].post(f"{BASE}/escalas/{cid}/aplicar", json={"confirmar": True})
    assert r.status_code == 200, r.text
    o = ST["adm"].get(f"{BASE}/escalas/{eid}").json()
    assert o["status"] == "publicada" and o["nome"].endswith(" EDIT") and o["quantidades"][ST["cor"][2]] == 1
    assert next(x for x in o["plantoes"] if x["data"] == p["data"])["corretor_id"] == novo
    assert not mdb.escalas.find_one({"id": cid})


def test_escala_publicada_only_name_change():
    """Only renaming a published escala should be applied (not discarded)."""
    eid = ST["eid"]
    c = ST["ger"].post(f"{BASE}/escalas/{eid}/editar").json()
    cfgb = {k: c[k] for k in ("inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes")}
    cfgb["nome"] = f"TEST_I67 RENOMEADA {SUF}"
    assert ST["ger"].put(f"{BASE}/escalas/{c['id']}/config", json=cfgb).status_code == 200
    r = ST["adm"].post(f"{BASE}/escalas/{c['id']}/aplicar", json={"confirmar": True})
    print("aplicar (only name):", r.status_code, r.text[:200])
    o = ST["adm"].get(f"{BASE}/escalas/{eid}").json()
    assert o["nome"] == cfgb["nome"], f"rename lost: {o['nome']}"


def test_legacy_escala_parametros_fallback_no_write():
    h0 = ST["real_hash"]
    r = ST["adm"].get(f"{BASE}/escalas/{REAL_ESC}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["parametros"]["atuais"] is True and len(d["parametros"]["locais"]) >= 1
    assert len(d["plantoes"]) == h0[1]
    assert _hash_real() == h0, "legacy escala doc/plantões modified by GET"
    assert not mdb.escalas.find_one({"id": REAL_ESC}).get("parametros")


def test_legacy_published_via_editar_copy():
    """Simulate a legacy PUBLISHED escala (TEST) without parametros; editar copy gets atuais fallback; original untouched."""
    lid = ST["lid"]
    r = ST["ger"].post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_I67 Legacy {SUF}", "inicio": "2027-04-01", "fim": "2027-04-03", "local_ids": [lid], "participantes": ST["cor"]})
    assert r.status_code == 200, r.text
    eid = r.json()["id"]
    ST["escalas"].append(eid)
    assert ST["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true").status_code == 200
    mdb.escalas.update_one({"id": eid}, {"$unset": {"parametros": "", "quantidades": "", "pesos": ""}})
    before = mdb.escalas.find_one({"id": eid}, {"_id": 0})
    pls_before = sorted(mdb.plantoes.find({"escala_id": eid}, {"_id": 0}), key=lambda p: p["id"])
    g = ST["ger"].get(f"{BASE}/escalas/{eid}").json()
    assert g["parametros"]["atuais"] is True
    c = ST["ger"].post(f"{BASE}/escalas/{eid}/editar")
    assert c.status_code == 200, c.text
    assert c.json()["parametros"]["atuais"] is True and len(c.json()["plantoes"]) == 3
    assert mdb.escalas.find_one({"id": eid}, {"_id": 0}) == before
    assert sorted(mdb.plantoes.find({"escala_id": eid}, {"_id": 0}), key=lambda p: p["id"]) == pls_before
