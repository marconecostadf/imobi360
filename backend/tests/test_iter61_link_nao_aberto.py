# Iteration 61: "Link não aberto" reminder (links_tick), config orc_nao_aberto_h, GET orçamento envio_status/reenvio_telefone
import asyncio
import os
import re
import random
import secrets
import sys
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
sys.path.insert(0, '/app/backend')
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", open('/app/frontend/.env').read()).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
P1 = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
C = {"leads": [], "orc": [], "users": [], "people": []}
LOOP = asyncio.new_event_loop()
TZ = ZoneInfo("America/Sao_Paulo")


def tick():
    import routes_crm
    LOOP.run_until_complete(routes_crm.links_tick())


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


@pytest.fixture(scope="module")
def cor(adm):
    suf = secrets.token_hex(3)
    r = adm.post(f"{BASE}/users", json={"name": f"TEST_Cor61 {suf}", "cpf": cpf(), "phone": "61999990061", "email": f"test_cor61_{suf}@x.com", "role": "CORRETOR"})
    assert r.status_code == 200, r.text
    C["users"].append(r.json()["id"])
    M.users.update_one({"id": r.json()["id"]}, {"$set": {"notif_horario": {"inicio": "00:00", "fim": "23:59"}}})
    return {**r.json(), "name": M.users.find_one({"id": r.json()["id"]}, {"name": 1})["name"]}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    cfg0 = M.settings.find_one({"id": "leads_cfg"}, {"_id": 0, "orc_nao_aberto_h": 1})
    yield
    M.settings.update_one({"id": "leads_cfg"}, {"$set": {"orc_nao_aberto_h": (cfg0 or {}).get("orc_nao_aberto_h", 24)}})
    nids = [n["id"] for n in M.notifications.find({"event": "orcamento.nao_aberto", "link": {"$regex": "|".join(C["orc"]) or "^$"}}, {"id": 1})]
    M.notifications.delete_many({"id": {"$in": nids}})
    M.push_fila.delete_many({"notif_id": {"$in": nids}})
    M.notifications.delete_many({"user_id": {"$in": C["users"]}})
    M.push_fila.delete_many({"user_id": {"$in": C["users"]}})
    M.activities.delete_many({"event": "orcamento.nao_aberto", "link": {"$regex": "|".join(C["orc"]) or "^$"}})
    M.orc_links.delete_many({"orcamento_id": {"$in": C["orc"]}})
    M.orcamentos.delete_many({"id": {"$in": C["orc"]}})
    M.leads.delete_many({"id": {"$in": C["leads"]}})
    M.people.delete_many({"id": {"$in": C["people"]}})
    M.sessions.delete_many({"user_id": {"$in": C["users"]}})
    M.users.delete_many({"id": {"$in": C["users"]}})


def mk_lead(nome, uid, uname):
    lid = f"TESTE-{random.randint(10**8, 10**9)}"
    tel = f"6199{random.randint(1000000, 9999999)}"
    M.leads.insert_one({"id": lid, "nome": nome, "telefone": tel, "email": "", "corretor_id": uid, "corretor_nome": uname,
                        "status": "atribuido", "cliente_id": None, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                        "produto": {"id": UNI, "nome": "Unique"}})
    C["leads"].append(lid)
    return lid, tel


def mk_orc(adm, cor, nome="TESTE NAOABERTO"):
    lid, tel = mk_lead(nome, cor["id"], cor["name"])
    r = adm.post(f"{BASE}/orcamentos", json={"lead_id": lid, "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": [{"nome": "TESTE SIM", "params": P1}]})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    C["orc"].append(oid)
    M.orcamentos.update_one({"id": oid}, {"$set": {"corretor_id": cor["id"], "corretor_name": cor["name"]}})
    return M.orcamentos.find_one({"id": oid}, {"_id": 0}), tel, lid


def send(adm, oid, tel, canal="whatsapp", age_h=25):
    r = adm.post(f"{BASE}/orcamentos/{oid}/links", json={"canal": canal, "para": "cliente", "destino": tel if canal != "link" else ""})
    assert r.status_code == 200, r.text
    ln = M.orc_links.find_one({"token": r.json()["token"]}, {"_id": 0})
    if age_h:
        M.orc_links.update_one({"id": ln["id"]}, {"$set": {"created_at": (datetime.now(timezone.utc) - timedelta(hours=age_h)).isoformat()}})
    return ln


def notifs(oid):
    return list(M.notifications.find({"event": "orcamento.nao_aberto", "link": f"/orcamentos/{oid}?reenviar=1"}, {"_id": 0}))


def link(lid):
    return M.orc_links.find_one({"id": lid}, {"_id": 0})


# --- config ---
def test_config_default_and_validation(adm):
    g = adm.get(f"{BASE}/config/leads")
    assert g.status_code == 200 and g.json()["orc_nao_aberto_h"] == 24
    body = {k: v for k, v in g.json().items() if k in ("ia_whatsapp_ativo", "timer_min_padrao", "timer_por_produto", "timer_por_roleta", "timer_modo", "horario",
                                                      "aviso_pct", "orc_reabertura_h", "orc_nao_aberto_h", "timer_lead_proprio", "noturno")}
    for bad in (0, 721, -5):
        r = adm.put(f"{BASE}/config/leads", json={**body, "orc_nao_aberto_h": bad})
        assert r.status_code == 400, (bad, r.text)
        assert "720" in r.json()["detail"]
    for ok in (1, 720, 24):
        r = adm.put(f"{BASE}/config/leads", json={**body, "orc_nao_aberto_h": ok})
        assert r.status_code == 200, r.text
        assert adm.get(f"{BASE}/config/leads").json()["orc_nao_aberto_h"] == ok


# --- links_tick ---
def test_tick_creates_one_notification(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    ln = send(adm, o["id"], tel)
    tick()
    ns = notifs(o["id"])
    assert len(ns) == 1, ns
    n = ns[0]
    assert n["user_id"] == cor["id"] and n["title"] == "Orçamento ainda não aberto"
    assert f"#{o['numero']}" in n["message"] and "Toque para reenviar pelo WhatsApp" in n["message"]
    l2 = link(ln["id"])
    assert l2["alerta_nao_aberto"] is True and l2.get("alerta_em")
    tick()
    assert len(notifs(o["id"])) == 1
    # admin must not receive it (admins=False)
    assert not any(x["user_id"] == adm.user["id"] for x in notifs(o["id"]))


def test_tick_email_channel(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    ln = send(adm, o["id"], tel)
    M.orc_links.update_one({"id": ln["id"]}, {"$set": {"canal": "email", "destino": "teste@x.com"}})
    tick()
    assert len(notifs(o["id"])) == 1


def test_tick_skips_opened(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    a = send(adm, o["id"], tel, age_h=30)
    b = send(adm, o["id"], tel, canal="link", age_h=26)
    M.orc_links.update_one({"id": b["id"]}, {"$set": {"qtd": 1, "primeira": datetime.now(timezone.utc).isoformat(), "ultima": datetime.now(timezone.utc).isoformat()}})
    tick()
    assert notifs(o["id"]) == []
    assert link(a["id"])["alerta_nao_aberto"] is True and not link(a["id"]).get("alerta_em")


def test_tick_skips_when_newer_link(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    a = send(adm, o["id"], tel, age_h=30)
    b = send(adm, o["id"], tel, age_h=0)  # fresh resend
    tick()
    assert notifs(o["id"]) == []
    assert link(a["id"])["alerta_nao_aberto"] is True
    assert link(b["id"])["alerta_nao_aberto"] is False


def test_tick_skips_canal_link(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    a = send(adm, o["id"], tel, canal="link")
    tick()
    assert notifs(o["id"]) == [] and link(a["id"])["alerta_nao_aberto"] is False


def test_tick_skips_expired_and_not_valid(adm, cor):
    o1, tel1, _ = mk_orc(adm, cor)
    a = send(adm, o1["id"], tel1)
    M.orcamentos.update_one({"id": o1["id"]}, {"$set": {"validade": "2020-01-01T00:00:00+00:00"}})
    o2, tel2, _ = mk_orc(adm, cor)
    b = send(adm, o2["id"], tel2)
    M.orcamentos.update_one({"id": o2["id"]}, {"$set": {"status": "aguardando_desconto"}})
    tick()
    assert notifs(o1["id"]) == [] and notifs(o2["id"]) == []
    assert link(a["id"])["alerta_nao_aberto"] is True and link(b["id"])["alerta_nao_aberto"] is True


def test_tick_respects_corretor_hours(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    t = datetime.now(TZ)
    fora = {"inicio": (t + timedelta(hours=2)).strftime("%H:%M"), "fim": (t + timedelta(hours=3)).strftime("%H:%M")}
    M.users.update_one({"id": cor["id"]}, {"$set": {"notif_horario": fora}})
    try:
        a = send(adm, o["id"], tel)
        tick()
        assert notifs(o["id"]) == []
        assert link(a["id"])["alerta_nao_aberto"] is False
        M.users.update_one({"id": cor["id"]}, {"$set": {"notif_horario": {"inicio": "00:00", "fim": "23:59"}}})
        tick()
        assert len(notifs(o["id"])) == 1 and link(a["id"])["alerta_nao_aberto"] is True
    finally:
        M.users.update_one({"id": cor["id"]}, {"$set": {"notif_horario": {"inicio": "00:00", "fim": "23:59"}}})


def test_config_hours_change_threshold(adm, cor):
    o, tel, _ = mk_orc(adm, cor)
    M.settings.update_one({"id": "leads_cfg"}, {"$set": {"orc_nao_aberto_h": 48}}, upsert=True)
    try:
        a = send(adm, o["id"], tel, age_h=30)
        tick()
        assert notifs(o["id"]) == [] and link(a["id"])["alerta_nao_aberto"] is False
        assert adm.get(f"{BASE}/orcamentos/{o['id']}").json()["envio_status"]["status"] == "enviado"
        M.settings.update_one({"id": "leads_cfg"}, {"$set": {"orc_nao_aberto_h": 24}})
        assert adm.get(f"{BASE}/orcamentos/{o['id']}").json()["envio_status"]["status"] == "sem_abertura"
        tick()
        assert len(notifs(o["id"])) == 1
        assert "24h" in notifs(o["id"])[0]["message"]
    finally:
        M.settings.update_one({"id": "leads_cfg"}, {"$set": {"orc_nao_aberto_h": 24}})


# --- GET /orcamentos/{id} ---
def test_get_orc_envio_status_and_phone(adm, cor):
    o, tel, lid = mk_orc(adm, cor)
    d = adm.get(f"{BASE}/orcamentos/{o['id']}").json()
    assert d["envio_status"] is None and d["reenvio_telefone"] == tel  # fallback lead telefone
    ln = send(adm, o["id"], "61988887777", age_h=0)
    d = adm.get(f"{BASE}/orcamentos/{o['id']}").json()
    assert d["envio_status"]["status"] == "enviado" and d["reenvio_telefone"] == "61988887777"
    M.orc_links.update_one({"id": ln["id"]}, {"$set": {"created_at": (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()}})
    assert adm.get(f"{BASE}/orcamentos/{o['id']}").json()["envio_status"]["status"] == "sem_abertura"
    UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
    a = requests.post(f"{BASE}/public/orc/{ln['token']}/aberto", headers=UA)
    assert a.status_code == 200 and a.json()["contado"] is True
    d = adm.get(f"{BASE}/orcamentos/{o['id']}").json()
    assert d["envio_status"]["status"] == "aberto" and d["envio_status"]["qtd"] == 1
    assert "_id" not in d


def test_get_orc_phone_fallback_person(adm, cor):
    o, tel, lid = mk_orc(adm, cor)
    pid = f"TESTE-P-{secrets.token_hex(4)}"
    M.people.insert_one({"id": pid, "nome": "TESTE P61", "whatsapp": "61977776666", "telefone": "6133334444"})
    C["people"].append(pid)
    M.orcamentos.update_one({"id": o["id"]}, {"$set": {"cliente_id": pid}})
    assert adm.get(f"{BASE}/orcamentos/{o['id']}").json()["reenvio_telefone"] == "61977776666"
    send(adm, o["id"], "", canal="email", age_h=0) if False else None
    M.orc_links.insert_one({"id": f"TESTE-L-{secrets.token_hex(4)}", "token": secrets.token_hex(8), "orcamento_id": o["id"], "canal": "whatsapp", "destino": "",
                            "created_at": datetime.now(timezone.utc).isoformat(), "qtd": 0, "corretor_id": cor["id"], "corretor_name": cor["name"],
                            "enviado_por_nome": "x", "enviado_por_role": "ADMIN", "alerta_nao_aberto": True, "primeira": None, "ultima": None})
    assert adm.get(f"{BASE}/orcamentos/{o['id']}").json()["reenvio_telefone"] == "61977776666"  # empty destino ignored
