"""Prazo menor na aprovação da renovação e aviso ao gerente da reserva da equipe prestes a vencer."""
import os
import time
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
T0 = datetime.now(timezone.utc).isoformat()
S = {}


def _mins(iso):
    return (datetime.fromisoformat(iso) - datetime.now(timezone.utc)).total_seconds() / 60


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    S["lid"] = DB.loteamentos.find_one({"nome": "Residencial Horizontal Botânico"})["id"]
    S["lots"] = [x["id"] for x in DB.lots.find({"loteamento_id": S["lid"], "status": "disponivel"}).limit(2)]
    yield s
    ids = [r["id"] for r in DB.reservas.find({"created_at": {"$gte": T0}}, {"id": 1})]
    DB.lots.update_many({"id": {"$in": S["lots"]}}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None},
                                                    "$pull": {"historico": {"data": {"$gte": T0}}}})
    DB.reservas.delete_many({"id": {"$in": ids}})
    DB.audit.delete_many({"created_at": {"$gte": T0}, "entity_id": {"$in": ids}})
    DB.notifications.delete_many({"created_at": {"$gte": T0}, "event": {"$regex": "reserva"}})
    DB.activities.delete_many({"created_at": {"$gte": T0}, "event": {"$regex": "reserva"}})
    DB.users.delete_one({"id": "test-iter32-gerente"})
    if "sup" in S:
        DB.users.update_one({"email": "admin@luhimoveis.com.br"}, {"$set": {"superior_id": S["sup"]}})


def _renovacao(s, lote):
    r = s.post(f"{BASE_URL}/api/reservas", json={"lote_id": lote}).json()
    s.post(f"{BASE_URL}/api/reservas/{r['id']}/cancelar", json={"motivo": "teste"})
    return s.post(f"{BASE_URL}/api/reservas", json={"lote_id": lote, "justificativa": "cliente volta amanhã"}).json()


def test_aprovar_renovacao_com_prazo_menor(adm):
    d = _renovacao(adm, S["lots"][0])
    assert d["tipo"] == "renovacao"
    assert adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": True, "prazo_min": 31}).status_code == 400
    assert adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": True, "prazo_min": 0}).status_code == 400
    r = adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": True, "motivo": "ok", "prazo_min": 15})
    assert r.status_code == 200, r.text
    res = DB.reservas.find_one({"id": d["id"]})
    assert res["status"] == "ativa" and res["prazo_min"] == 15 and 14 <= _mins(res["expires_at"]) <= 15.1
    assert "prazo 15 min" in res["historico"][-1]["obs"]


def test_aprovar_sem_prazo_usa_prazo_cheio(adm):
    rid = DB.lots.find_one({"id": S["lots"][0]})["reserva_id"]
    adm.post(f"{BASE_URL}/api/reservas/{rid}/cancelar", json={"motivo": "teste"})
    d = adm.post(f"{BASE_URL}/api/reservas", json={"lote_id": S["lots"][0], "justificativa": "outra"}).json()
    adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": True})
    assert 29 <= _mins(DB.reservas.find_one({"id": d["id"]})["expires_at"]) <= 30.1


def test_aviso_vencendo_vai_ao_gerente(adm):
    ger = {"id": "test-iter32-gerente", "name": "TEST_iter32 Gerente", "email": "test_iter32_gerente@example.com", "role": "GERENTE", "active": True, "created_at": T0}
    DB.users.insert_one(dict(ger))
    me = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    S["sup"] = me.get("superior_id")
    DB.users.update_one({"id": me["id"]}, {"$set": {"superior_id": ger["id"]}})
    d = adm.post(f"{BASE_URL}/api/reservas", json={"lote_id": S["lots"][1]}).json()
    DB.reservas.update_one({"id": d["id"]}, {"$set": {"expires_at": datetime.fromtimestamp(time.time() + 5 * 60, timezone.utc).isoformat()}})
    n = None
    for _ in range(14):
        n = DB.notifications.find_one({"user_id": ger["id"], "event": "reserva.vencendo", "created_at": {"$gte": T0}})
        if n:
            break
        time.sleep(5)
    assert n and "vence em até" in n["message"] and n["link"] == "/reservas"
