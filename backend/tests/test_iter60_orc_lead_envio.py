# Iteration 60: lead_detail orcamentos (valores, cliente_nome, corretor_id, envio, _orc_scope) + resend link + public open tracking
import os
import re
import random
import secrets
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", open('/app/frontend/.env').read()).group(1).rstrip('/') + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
P1 = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
C = {"leads": [], "orc": [], "users": []}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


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


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    M.orc_links.delete_many({"orcamento_id": {"$in": C["orc"]}})
    M.orcamentos.delete_many({"id": {"$in": C["orc"]}})
    M.leads.delete_many({"id": {"$in": C["leads"]}})
    M.sessions.delete_many({"user_id": {"$in": C["users"]}}) if "sessions" in M.list_collection_names() else None
    M.users.delete_many({"id": {"$in": C["users"]}})


def mk_lead(nome, u):
    lid = f"TESTE-{random.randint(10**8, 10**9)}"
    tel = f"6199{random.randint(1000000, 9999999)}"
    M.leads.insert_one({"id": lid, "nome": nome, "telefone": tel, "email": "", "corretor_id": u["id"], "corretor_nome": u.get("name"),
                        "status": "atribuido", "cliente_id": None, "created_at": datetime.now(timezone.utc).isoformat(), "historico": [], "observacoes": [],
                        "produto": {"id": UNI, "nome": "Unique"}})
    C["leads"].append(lid)
    return lid, tel


def mk_orc(adm, lead_id, cenarios=None):
    r = adm.post(f"{BASE}/orcamentos", json={"lead_id": lead_id, "loteamento_id": UNI, "valor_simulacao": 199990,
                                            "cenarios": cenarios or [{"nome": "TESTE SIM", "params": P1}]})
    assert r.status_code == 200, r.text
    C["orc"].append(r.json()["id"])
    return M.orcamentos.find_one({"id": r.json()["id"]}, {"_id": 0})


def test_new_fields_valores_cliente_corretor(adm):
    lid, _ = mk_lead("TESTE ORC CAMPOS", adm.user)
    o = mk_orc(adm, lid, [{"nome": "TESTE A", "params": P1}, {"nome": "TESTE B", "params": {"entrada_tipo": "pct", "entrada_valor": 10, "entrada_parcelas": 1}}])
    it = adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"][0]
    assert it["id"] == o["id"]
    assert isinstance(it["valores"], list) and len(it["valores"]) == 2
    assert all(isinstance(v, (int, float)) and v > 0 for v in it["valores"]), it["valores"]
    assert it["valores"] == [c["resultado"]["valor_final"] for c in o["cenarios"]]
    assert it["cliente_nome"] and it["corretor_id"] == o["corretor_id"]
    assert "cenarios" not in it and "_id" not in it
    assert it["envio"] is None and it["vencido"] is False and it["simulacao"] is True


def test_resend_whatsapp_then_public_open(adm):
    lid, tel = mk_lead("TESTE ORC REENVIO", adm.user)
    o = mk_orc(adm, lid)
    r = adm.post(f"{BASE}/orcamentos/{o['id']}/links", json={"canal": "whatsapp", "para": "cliente", "destino": tel})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["url"].endswith("/o/" + d["token"])
    it = adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"][0]
    assert it["envio"]["status"] == "enviado" and it["envio"]["qtd"] == 0
    ln = M.orc_links.find_one({"token": d["token"]}, {"_id": 0})
    assert ln["canal"] == "whatsapp" and ln["destino"] == tel
    # public page (anonymous) -> info + count opening
    g = requests.get(f"{BASE}/public/orc/{d['token']}", headers=UA)
    assert g.status_code == 200, g.text
    assert g.json()["numero"] == o["numero"] and g.json()["simulacao"] is True
    a = requests.post(f"{BASE}/public/orc/{d['token']}/aberto", headers=UA)
    assert a.status_code == 200 and a.json()["contado"] is True, a.text
    it = adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"][0]
    assert it["envio"]["status"] == "aberto" and it["envio"]["qtd"] == 1
    # sender opening does not count
    a2 = requests.post(f"{BASE}/public/orc/{d['token']}/aberto", headers={**UA, "Authorization": adm.headers["Authorization"]})
    assert a2.json()["contado"] is False
    assert adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"][0]["envio"]["qtd"] == 1


def test_public_invalid_token_404():
    assert requests.get(f"{BASE}/public/orc/TESTE-invalido", headers=UA).status_code == 404


def test_corretor_scope_filters_others(adm):
    suf = secrets.token_hex(3)
    em = f"test_cor60_{suf}@x.com"
    r = adm.post(f"{BASE}/users", json={"name": f"TEST_Cor60 {suf}", "cpf": cpf(), "phone": "61999990060", "email": em, "role": "CORRETOR"})
    assert r.status_code == 200, r.text
    u = {**r.json(), "email": em}
    C["users"].append(u["id"])
    M.users.update_one({"id": u["id"]}, {"$set": {"cadastro_completo": True, "pending": False}})  # skip onboarding for the TEST user
    s = requests.Session()
    lg = s.post(f"{BASE}/auth/login", json={"email": u["email"], "password": u["temp_password"], "forcar": True})
    assert lg.status_code == 200, lg.text
    s.headers["Authorization"] = f"Bearer {lg.json()['token']}"
    cu = lg.json()["user"]
    if cu.get("must_change_password"):
        cp = s.post(f"{BASE}/auth/change-password", json={"current_password": u["temp_password"], "new_password": "Teste@1234"})
        assert cp.status_code == 200, cp.text
        if cp.json().get("token"):
            s.headers["Authorization"] = f"Bearer {cp.json()['token']}"
    lid, _ = mk_lead("TESTE ORC ESCOPO", {"id": cu["id"], "name": cu["name"]})
    o_adm = mk_orc(adm, lid)  # made by admin -> corretor_id should be admin (other user)
    mine = dict(M.orcamentos.find_one({"id": o_adm["id"]}, {"_id": 0}))
    mine.update({"id": f"TESTE-ORC-{suf}", "numero": 990000 + random.randint(0, 9999), "corretor_id": cu["id"], "corretor_name": cu["name"], "montado_por_id": cu["id"],
                 "created_at": datetime.now(timezone.utc).isoformat()})
    M.orcamentos.insert_one(dict(mine))
    C["orc"].append(mine["id"])
    adm_ids = [x["id"] for x in adm.get(f"{BASE}/leads/{lid}").json()["orcamentos"]]
    assert set(adm_ids) == {o_adm["id"], mine["id"]}
    rr = s.get(f"{BASE}/leads/{lid}")
    assert rr.status_code == 200, rr.text
    cor_ids = [x["id"] for x in rr.json()["orcamentos"]]
    if o_adm["corretor_id"] == cu["id"]:
        assert set(cor_ids) == {o_adm["id"], mine["id"]}
    else:
        assert cor_ids == [mine["id"]], cor_ids
