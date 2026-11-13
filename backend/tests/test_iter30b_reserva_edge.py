"""Edge cases iter30: vincular cliente em reserva extra PENDENTE -> prazo ao aprovar; validação de regras de prazo."""
import os
import random
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
T0 = datetime.now(timezone.utc).isoformat()
S = {"res": []}


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if s % 11 < 2 else 11 - s % 11)
    return "".join(map(str, n))


def _mins(iso):
    return (datetime.fromisoformat(iso) - datetime.now(timezone.utc)).total_seconds() / 60


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    S["cli"] = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter30b Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]}).json()["id"]
    lt = DB.loteamentos.find_one({"nome": "Residencial Horizontal Botânico"})
    S["lid"] = lt["id"]
    S["regras"] = dict(lt["regras"])
    S["lots"] = [x["id"] for x in DB.lots.find({"loteamento_id": S["lid"], "status": "disponivel"}).skip(10).limit(3)]
    yield s
    for rid in S["res"]:
        r = DB.reservas.find_one({"id": rid})
        if r:
            DB.lots.update_one({"id": r["lote_id"], "reserva_id": rid}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    DB.reservas.delete_many({"id": {"$in": S["res"]}})
    DB.lots.update_many({"id": {"$in": S["lots"]}}, {"$pull": {"historico": {"data": {"$gte": T0}}}})
    DB.loteamentos.update_one({"id": S["lid"]}, {"$set": {"regras": S["regras"]}})
    DB.regras_historico.delete_many({"loteamento_id": S["lid"], "em": {"$gte": T0}})
    DB.people.delete_one({"id": S["cli"]})
    DB.audit.delete_many({"created_at": {"$gte": T0}, "entity_id": {"$in": S["res"]}})


def _res(s, lote, cli=None):
    r = s.post(f"{BASE_URL}/api/reservas", json={"lote_id": lote, "cliente_id": cli})
    if r.status_code == 200:
        S["res"].append(r.json()["id"])
    return r


def test_vincular_em_extra_pendente_e_aprovar_usa_prazo_com_cliente(adm):
    assert adm.put(f"{BASE_URL}/api/loteamentos/{S['lid']}/regras", json={"limite_reservas": 1}).status_code == 200
    a = _res(adm, S["lots"][0])
    assert a.status_code == 200 and a.json()["status"] == "ativa"
    b = _res(adm, S["lots"][1])
    assert b.status_code == 200, b.text
    assert b.json()["tipo"] == "extra" and b.json()["status"] == "pendente"
    v = adm.post(f"{BASE_URL}/api/reservas/{b.json()['id']}/vincular-cliente", json={"cliente_id": S["cli"]})
    assert v.status_code == 200, v.text
    d = adm.post(f"{BASE_URL}/api/reservas/{b.json()['id']}/decidir", json={"aprovar": True, "motivo": "ok"})
    assert d.status_code == 200
    res = DB.reservas.find_one({"id": b.json()["id"]})
    m = _mins(res["expires_at"])
    print("prazo ao aprovar extra com cliente vinculado:", m)
    assert 119 <= m <= 120.1, f"esperado ~120 min (com cliente), obtido {m:.1f}"


def test_regra_prazo_negativa_ou_zero(adm):
    r = adm.put(f"{BASE_URL}/api/loteamentos/{S['lid']}/regras", json={"prazo_reserva_sem_cliente_min": -5})
    print("PUT prazo -5 ->", r.status_code, r.text[:200])
    assert r.status_code in (400, 422), "prazo negativo deveria ser rejeitado"
