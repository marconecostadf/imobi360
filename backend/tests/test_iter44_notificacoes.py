# Iter44: Central de Notificações (feed, prefs, aparelhos, fila push, painel master, avisos importantes) + Controle de Versão
import os
import sys
import time
import uuid
import asyncio
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
PW = "Teste@123"
CREATED = {"users": [], "propostas": [], "app_versoes": []}


def _hash(p):
    import bcrypt
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def _mk_user(key, role, sup=None):
    uid = str(uuid.uuid4())
    from datetime import datetime, timezone
    mdb.users.insert_one({"id": uid, "email": f"test_i44{key}_{SUF}@x.com", "name": f"TEST_I44 {key} {SUF}", "role": role, "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": _hash(PW), "superior_id": sup, "produto": {"modo": "todos", "itens": []},
                          "permissions_override": None, "created_at": datetime.now(timezone.utc).isoformat()})
    CREATED["users"].append(uid)
    return uid


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return s


@pytest.fixture(scope="module")
def ctx():
    ger = _mk_user("ger", "GERENTE")
    cor = _mk_user("cor", "CORRETOR", ger)
    adm = _login("admin@luhimoveis.com.br", "Admin@123")
    g = _login(f"test_i44ger_{SUF}@x.com", PW)
    c = _login(f"test_i44cor_{SUF}@x.com", PW)
    yield {"ger": ger, "cor": cor, "adm": adm, "g": g, "c": c}
    ids = CREATED["users"]
    mdb.notifications.delete_many({"user_id": {"$in": ids}})
    mdb.push_subs.delete_many({"user_id": {"$in": ids}})
    mdb.push_relay_devices.delete_many({"user_id": {"$in": ids}})
    mdb.push_fila.delete_many({"user_id": {"$in": ids}})
    mdb.propostas.delete_many({"id": {"$in": CREATED["propostas"]}})
    mdb.app_versoes.delete_many({"id": {"$in": CREATED["app_versoes"]}})
    mdb.users.delete_many({"id": {"$in": ids}})
    mdb.activities.delete_many({"title": {"$regex": "^TEST_I44"}, "message": {"$regex": SUF}})
    mdb.activities.delete_many({"message": {"$regex": "#999990"}})


def _notify(*a, **k):
    from core import notify
    import core
    import motor.motor_asyncio
    async def run():
        core.db = motor.motor_asyncio.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        await notify(*a, **k)
        await asyncio.sleep(4)
    asyncio.run(run())


# ---------- feed + dedupe ----------
def test_feed_filters_and_dedupe(ctx):
    cor = ctx["cor"]
    _notify("lead.novo_TEST", "TEST_I44 Lead novo", f"msg {SUF}", extra_users=[cor], link="/meus-leads", admins=False)
    _notify("lead.novo_TEST", "TEST_I44 Lead novo", f"msg {SUF}", extra_users=[cor], link="/meus-leads", admins=False)
    assert mdb.notifications.count_documents({"user_id": cor, "title": "TEST_I44 Lead novo"}) == 1, "dedupe failed"
    _notify("agenda.visita_TEST", "TEST_I44 Visita", f"vis {SUF}", extra_users=[cor], link="/agenda", admins=False)
    r = ctx["c"].get(f"{API}/notifications")
    d = r.json()
    assert r.status_code == 200 and {"items", "total", "unread", "tipos"} <= set(d)
    assert d["total"] >= 2 and d["unread"] >= 2
    n = d["items"][0]
    for k in ("tipo", "critico", "canais", "push_status"):
        assert k in n, k
    assert "chave" not in n and "_id" not in n
    d = ctx["c"].get(f"{API}/notifications", params={"tipo": "leads"}).json()
    assert all(i["tipo"] == "leads" for i in d["items"]) and d["total"] == 1
    d = ctx["c"].get(f"{API}/notifications", params={"q": "visita"}).json()
    assert d["total"] == 1 and d["items"][0]["title"] == "TEST_I44 Visita"
    hoje = time.strftime("%Y-%m-%d", time.gmtime())
    assert ctx["c"].get(f"{API}/notifications", params={"de": hoje, "ate": hoje}).json()["total"] == 2
    assert ctx["c"].get(f"{API}/notifications", params={"de": "2000-01-01", "ate": "2000-01-02"}).json()["total"] == 0
    d = ctx["c"].get(f"{API}/notifications", params={"limit": 1, "page": 2}).json()
    assert len(d["items"]) == 1 and d["total"] == 2


def test_read_only_own_and_read_all(ctx):
    nid = mdb.notifications.find_one({"user_id": ctx["cor"], "read": False})["id"]
    ctx["g"].post(f"{API}/notifications/{nid}/read")
    assert mdb.notifications.find_one({"id": nid})["read"] is False, "other user marked read"
    assert ctx["c"].post(f"{API}/notifications/{nid}/read").status_code == 200
    assert mdb.notifications.find_one({"id": nid})["read"] is True
    assert ctx["c"].get(f"{API}/notifications", params={"lidas": "sim"}).json()["total"] == 1
    assert ctx["c"].get(f"{API}/notifications", params={"lidas": "nao"}).json()["total"] == 1
    ctx["c"].post(f"{API}/notifications/read-all")
    assert ctx["c"].get(f"{API}/notifications").json()["unread"] == 0


def test_push_status_sem_aparelho(ctx):
    time.sleep(3)
    n = mdb.notifications.find_one({"user_id": ctx["cor"], "title": "TEST_I44 Visita"})
    assert n["push_status"] == "sem_aparelho", n["push_status"]


# ---------- prefs ----------
def test_prefs_get_put_and_invalid(ctx):
    d = ctx["c"].get(f"{API}/me/notif-prefs").json()
    assert d["push_off"] == [] and d["silencio"]["inicio"] == "22:00" and "lead.atribuido" in d["criticos"]
    r = ctx["c"].put(f"{API}/me/notif-prefs", json={"push_off": ["agenda"], "silencio": {"ativo": True, "inicio": "25:00", "fim": "07:00"}})
    assert r.status_code == 400
    r = ctx["c"].put(f"{API}/me/notif-prefs", json={"push_off": ["agenda", "bogus"], "silencio": {"ativo": False, "inicio": "22:00", "fim": "07:00"}})
    assert r.status_code == 200
    assert ctx["c"].get(f"{API}/me/notif-prefs").json()["push_off"] == ["agenda"]


# ---------- devices ----------
FAKE = {"endpoint": f"https://fcm.googleapis.com/fcm/send/TEST_{SUF}", "keys": {
    "p256dh": "BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQtUbVlUls0VJXg7A8u-Ts1XbjhazAkj7I99e8QcYP7DkM", "auth": "tBHItJI5svbpez7KI4CCXg"}}


def test_push_test_no_device_400(ctx):
    r = ctx["g"].post(f"{API}/push/test", json={})
    assert r.status_code == 400


def test_prefs_off_gives_desativado_but_in_bell(ctx):
    r = ctx["c"].post(f"{API}/push/subscribe", json={"subscription": FAKE, "nome": "TEST_I44 Chrome", "plataforma": "navegador"})
    assert r.status_code == 200 and r.json()["id"]
    ctx["did"] = r.json()["id"]
    _notify("agenda.nova_TEST", "TEST_I44 Agenda off", f"x {SUF}", extra_users=[ctx["cor"]], link="/agenda", admins=False)
    time.sleep(4)
    n = mdb.notifications.find_one({"user_id": ctx["cor"], "title": "TEST_I44 Agenda off"})
    assert n["push_status"] == "desativado_pelo_usuario", n["push_status"]
    assert any(i["id"] == n["id"] for i in ctx["c"].get(f"{API}/notifications").json()["items"])


def test_critico_ignores_prefs_and_retry(ctx):
    # set push_off for leads; lead.atribuido is critical -> should attempt delivery (fake endpoint fails -> retry/falhou/sem_aparelho)
    ctx["c"].put(f"{API}/me/notif-prefs", json={"push_off": ["agenda", "leads"], "silencio": {"ativo": True, "inicio": "00:00", "fim": "23:59"}})
    _notify("lead.atribuido", "TEST_I44 Lead atribuido", f"y {SUF}", extra_users=[ctx["cor"]], link="/meus-leads", admins=False)
    time.sleep(6)
    n = mdb.notifications.find_one({"user_id": ctx["cor"], "title": "TEST_I44 Lead atribuido"})
    assert n["critico"] is True
    f = mdb.push_fila.find_one({"notif_id": n["id"]})
    print("push_status", n["push_status"], "fila", f.get("status"), f.get("tentativas"), f.get("erro"))
    assert n["push_status"] not in ("desativado_pelo_usuario", "horario_silencio")
    assert f["tentativas"] >= 1 or n["push_status"] in ("sem_aparelho", "falhou", "entregue")
    # non-critical during quiet hours -> horario_silencio
    ctx["c"].put(f"{API}/me/notif-prefs", json={"push_off": [], "silencio": {"ativo": True, "inicio": "00:00", "fim": "23:59"}})
    _notify("financeiro.x_TEST", "TEST_I44 Silencio", f"z {SUF}", extra_users=[ctx["cor"]], link="/", admins=False)
    time.sleep(4)
    n = mdb.notifications.find_one({"user_id": ctx["cor"], "title": "TEST_I44 Silencio"})
    print("silencio status", n["push_status"])
    ctx["c"].put(f"{API}/me/notif-prefs", json={"push_off": [], "silencio": {"ativo": False}})
    assert n["push_status"] in ("horario_silencio",) or time.strftime("%H:%M") >= "23:59"


def test_devices_list_estado_relay_delete(ctx):
    c = ctx["c"]
    r = c.post(f"{API}/push/subscribe", json={"subscription": {**FAKE, "endpoint": FAKE["endpoint"] + "B"}, "nome": "TEST_I44 Edge", "plataforma": "navegador"})
    assert r.status_code == 200
    d2 = r.json()["id"]
    r = c.post(f"{API}/register-push", json={"platform": "android", "device_token": f"TEST_I44_token_{SUF}_xxxxxxxxxxxx"})
    assert r.status_code == 201 and r.json()["status"] == "aguardando chave do build", r.text
    assert c.post(f"{API}/register-push", json={"platform": "windows", "device_token": "x" * 30}).status_code == 400
    ap = c.get(f"{API}/me/dispositivos").json()
    tipos = [a["tipo"] for a in ap["aparelhos"]]
    assert "app" in tipos and tipos.count("web") >= 1, ap
    assert c.post(f"{API}/push/estado", json={"permissao": "bogus"}).status_code == 400
    assert c.post(f"{API}/push/estado", json={"permissao": "denied"}).status_code == 200
    assert c.post(f"{API}/push/test", json={"endpoint": "https://nao.inscrito/x"}).status_code == 400
    r = c.post(f"{API}/push/test", json={"endpoint": FAKE["endpoint"] + "B"})
    print("push test", r.status_code, r.text[:200])
    app_id = next(a["id"] for a in ap["aparelhos"] if a["tipo"] == "app")
    assert c.delete(f"{API}/me/dispositivos/{app_id}").status_code == 200
    assert ctx["g"].delete(f"{API}/me/dispositivos/{d2}").status_code == 404
    c.delete(f"{API}/me/dispositivos/{d2}")
    assert c.delete(f"{API}/me/dispositivos/{d2}").status_code == 404


# ---------- master ----------
def test_master_endpoints_and_403(ctx):
    for path in ("/push/status", "/push/painel"):
        assert ctx["g"].get(f"{API}{path}").status_code == 403
    assert ctx["g"].post(f"{API}/push/pedir-ativacao", json={"user_ids": [ctx["ger"]]}).status_code == 403
    s = ctx["adm"].get(f"{API}/push/status").json()
    assert s["web_push"] is True and s["app_relay"] is False
    p = ctx["adm"].get(f"{API}/push/painel").json()
    assert set(p["contagem"]) == {"ativo", "bloqueado", "sem_aparelho"} and "entregas_7d" in p and "pendentes" in p["fila"]
    me = next(u for u in p["usuarios"] if u["id"] == ctx["ger"])
    assert me["status"] == "sem_aparelho"
    r = ctx["adm"].post(f"{API}/push/pedir-ativacao", json={"user_ids": [ctx["ger"]]})
    assert r.status_code == 200 and r.json()["enviados"] == 1
    assert mdb.users.find_one({"id": ctx["ger"]})["pedir_push"] is True
    assert mdb.notifications.find_one({"user_id": ctx["ger"], "event": "sistema.ativar_push"})
    av = ctx["g"].get(f"{API}/avisos-importantes").json()
    assert any(a["id"] == "push" for a in av)


# ---------- avisos importantes: proposta ----------
def test_aviso_propostas_disappears_after_decision(ctx):
    pid = str(uuid.uuid4())
    CREATED["propostas"].append(pid)
    mdb.propostas.insert_one({"id": pid, "numero": 999990, "status": "aguardando_aprovacao", "corretor_id": ctx["cor"], "gerente_id": ctx["ger"],
                              "historico": [], "assinaturas": [], "created_at": "2026-01-01T00:00:00+00:00"})
    av = ctx["g"].get(f"{API}/avisos-importantes").json()
    assert any(a["id"] == "propostas" for a in av), av
    assert not any(a["id"] == "propostas" for a in ctx["c"].get(f"{API}/avisos-importantes").json())
    r = ctx["g"].post(f"{API}/propostas/{pid}/decisao", json={"acao": "devolver", "motivo": "TEST ajuste"})
    print("decisao", r.status_code, r.text[:200])
    if r.status_code != 200:
        mdb.propostas.update_one({"id": pid}, {"$set": {"status": "em_ajuste"}})
    av = ctx["g"].get(f"{API}/avisos-importantes").json()
    assert not any(a["id"] == "propostas" for a in av)
    assert r.status_code == 200


# ---------- version ----------
def _ver(numero, tipo="opcional", plats=("android", "pwa", "web"), minima=""):
    vid = f"TEST_{uuid.uuid4().hex[:8]}"
    CREATED["app_versoes"].append(vid)
    mdb.app_versoes.insert_one({"id": vid, "numero": numero, "notas": "TEST", "link": "x", "tipo": tipo, "versao_minima": minima,
                                "perfis": ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"], "plataformas": list(plats),
                                "status": "publicada", "publicada_em": "2026-01-10T12:00:00+00:00", "created_at": "2026-01-10T12:00:00+00:00"})
    return vid


def test_version_logic(ctx):
    g = ctx["g"]
    try:
        d = g.get(f"{API}/app/versao", params={"versao": "1.0.0", "plataforma": "web"}).json()
        assert d["nova"] is None and d["bloqueado"] is False and d["intervalo_min"] >= 5
        v1 = _ver("1.2.9", plats=("android",))
        v2 = _ver("1.2.10", plats=("android",))
        d = g.get(f"{API}/app/versao", params={"versao": "1.2.9", "plataforma": "android"}).json()
        assert d["nova"]["numero"] == "1.2.10" and d["bloqueado"] is False
        assert g.get(f"{API}/app/versao", params={"versao": "1.0.0", "plataforma": "web"}).json()["nova"] is None, "platform filter failed"
        assert g.get(f"{API}/app/versao", params={"versao": "", "plataforma": "android"}).json()["nova"] is None
        d = g.get(f"{API}/app/versao", params={"versao": "1.2.10", "plataforma": "android"}).json()
        assert d["nova"] is None and d["atual"]["numero"] == "1.2.10"
        v3 = _ver("1.3.0", plats=("pwa",), minima="1.1.0")
        d = g.get(f"{API}/app/versao", params={"versao": "1.0.0", "plataforma": "ios_pwa"}).json()
        assert d["nova"]["numero"] == "1.3.0" and d["bloqueado"] is True
        d = g.get(f"{API}/app/versao", params={"versao": "1.2.0", "plataforma": "pwa"}).json()
        assert d["bloqueado"] is False
        av = g.get(f"{API}/avisos-importantes", params={"versao": "1.0.0", "plataforma": "pwa"}).json()
        assert any(a["id"] == "versao" for a in av)
    finally:
        mdb.app_versoes.delete_many({"id": {"$in": CREATED["app_versoes"]}})


def test_versoes_cfg(ctx):
    before = mdb.settings.find_one({"id": "versoes_cfg"}, {"_id": 0})
    try:
        assert ctx["adm"].put(f"{API}/app-versoes-config", json={"intervalo_min": 4}).status_code == 400
        assert ctx["adm"].put(f"{API}/app-versoes-config", json={"intervalo_min": 721}).status_code == 400
        assert ctx["g"].put(f"{API}/app-versoes-config", json={"intervalo_min": 10}).status_code == 403
        assert ctx["adm"].put(f"{API}/app-versoes-config", json={"intervalo_min": 10}).status_code == 200
        assert ctx["g"].get(f"{API}/app/versao", params={"versao": "1.0.0"}).json()["intervalo_min"] == 10
    finally:
        if before:
            mdb.settings.replace_one({"id": "versoes_cfg"}, before)
        else:
            mdb.settings.delete_one({"id": "versoes_cfg"})
