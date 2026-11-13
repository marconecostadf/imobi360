# Iter32b: prazo_min on non-renovação (extra) → 400; list endpoints expose created_at/status used by web filters
import os
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
T0 = datetime.now(timezone.utc).isoformat()
S = {}


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    lid = DB.loteamentos.find_one({"nome": "Residencial Horizontal Botânico"})["id"]
    S["lots"] = [x["id"] for x in DB.lots.find({"loteamento_id": lid, "status": "disponivel"}).skip(5).limit(4)]
    yield s
    ids = [r["id"] for r in DB.reservas.find({"created_at": {"$gte": T0}, "lote_id": {"$in": S["lots"]}}, {"id": 1})]
    DB.lots.update_many({"id": {"$in": S["lots"]}}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None},
                                                    "$pull": {"historico": {"data": {"$gte": T0}}}})
    DB.reservas.delete_many({"id": {"$in": ids}})
    DB.audit.delete_many({"entity_id": {"$in": ids}})
    DB.notifications.delete_many({"created_at": {"$gte": T0}, "event": {"$regex": "reserva"}})
    DB.activities.delete_many({"created_at": {"$gte": T0}, "event": {"$regex": "reserva"}})


def test_prazo_min_em_reserva_extra_400(adm):
    # admin general limit = 3 → 4th becomes 'extra' pending
    made = [adm.post(f"{BASE_URL}/api/reservas", json={"lote_id": l}).json() for l in S["lots"]]
    assert [m["tipo"] for m in made[:3]] == ["simples"] * 3, made
    ext = made[3]
    assert ext["tipo"] == "extra" and ext["status"] == "pendente", ext
    r = adm.post(f"{BASE_URL}/api/reservas/{ext['id']}/decidir", json={"aprovar": True, "prazo_min": 10})
    assert r.status_code == 400 and "renovação" in r.json()["detail"]
    # without prazo_min → full prazo
    r = adm.post(f"{BASE_URL}/api/reservas/{ext['id']}/decidir", json={"aprovar": True})
    assert r.status_code == 200
    assert DB.reservas.find_one({"id": ext["id"]})["status"] == "ativa"


def test_listas_tem_created_at(adm):
    for ep in ("orcamentos", "propostas", "reservas"):
        r = adm.get(f"{BASE_URL}/api/{ep}")
        assert r.status_code == 200
        for x in r.json():
            assert x.get("created_at") and "status" in x, (ep, x.get("id"))
