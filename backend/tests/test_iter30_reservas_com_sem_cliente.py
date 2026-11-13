"""Reserva com/sem cliente, prazos parametrizáveis, vinculação, renovação com justificativa e nota dos 0,5% (Unique)."""
import os
import random
import time
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_199 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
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
    S["cli"] = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_iter30 Cliente", "doc_numero": _cpf(), "tipos": ["cliente"]}).json()["id"]
    S["lid"] = DB.loteamentos.find_one({"nome": "Residencial Horizontal Botânico"})["id"]
    S["regras"] = dict(DB.loteamentos.find_one({"id": S["lid"]})["regras"])
    S["lots"] = [x["id"] for x in DB.lots.find({"loteamento_id": S["lid"], "status": "disponivel"}).limit(6)]
    yield s
    for rid in S["res"]:
        r = DB.reservas.find_one({"id": rid})
        if r:
            DB.lots.update_one({"id": r["lote_id"], "reserva_id": rid}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    DB.reservas.delete_many({"id": {"$in": S["res"]}})
    DB.reservas.delete_many({"lote_id": {"$in": S["lots"]}, "created_at": {"$gte": T0}})
    DB.lots.update_many({"id": {"$in": S["lots"]}}, {"$pull": {"historico": {"data": {"$gte": T0}}}})
    DB.loteamentos.update_one({"id": S["lid"]}, {"$set": {"regras": S["regras"]}})
    DB.regras_historico.delete_many({"loteamento_id": S["lid"], "em": {"$gte": T0}})
    DB.people.delete_one({"id": S["cli"]})
    DB.audit.delete_many({"created_at": {"$gte": T0}, "entity_id": {"$in": S["res"]}})
    DB.notifications.delete_many({"created_at": {"$gte": T0}, "message": {"$regex": "TEST_iter30|reserv", "$options": "i"}})


def reservar(s, lote, cli=None, just=""):
    r = s.post(f"{BASE_URL}/api/reservas", json={"lote_id": lote, "cliente_id": cli, "justificativa": just})
    if r.status_code == 200:
        S["res"].append(r.json()["id"])
    return r


def test_sem_cliente_30min(adm):
    r = reservar(adm, S["lots"][0])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["com_cliente"] is False and 29 <= _mins(d["expires_at"]) <= 30.1
    lot = next(x for x in adm.get(f"{BASE_URL}/api/lots", params={"loteamento_id": S["lid"]}).json() if x["id"] == S["lots"][0])
    assert lot["status"] == "reservado" and lot["reserva"]["cliente_nome"] is None
    assert any("sem cliente" in h["acao"] for h in DB.lots.find_one({"id": S["lots"][0]})["historico"])


def test_com_cliente_2h(adm):
    d = reservar(adm, S["lots"][1], S["cli"]).json()
    assert d["com_cliente"] is True and 119 <= _mins(d["expires_at"]) <= 120.1
    lot = next(x for x in adm.get(f"{BASE_URL}/api/lots", params={"loteamento_id": S["lid"]}).json() if x["id"] == S["lots"][1])
    assert lot["reserva"]["cliente_nome"] == "TEST_iter30 Cliente"


def test_vincular_recalcula_prazo(adm):
    rid = S["res"][0]
    DB.reservas.update_one({"id": rid}, {"$set": {"expires_at": datetime.fromtimestamp(time.time() + 20 * 60, timezone.utc).isoformat()}})
    r = adm.post(f"{BASE_URL}/api/reservas/{rid}/vincular-cliente", json={"cliente_id": S["cli"]})
    assert r.status_code == 200, r.text
    assert 119 <= _mins(r.json()["expires_at"]) <= 120.1
    res = DB.reservas.find_one({"id": rid})
    assert res["cliente_nome"] == "TEST_iter30 Cliente" and res["vinculado_em"]
    assert any(h["acao"] == "cliente vinculado" for h in res["historico"])
    assert adm.post(f"{BASE_URL}/api/reservas/{rid}/vincular-cliente", json={"cliente_id": S["cli"]}).status_code == 400


def test_contrato_exige_cliente(adm):
    d = reservar(adm, S["lots"][2]).json()
    r = adm.post(f"{BASE_URL}/api/reservas/{d['id']}/contrato")
    assert r.status_code == 400 and "Vincule um cliente" in r.text
    adm.post(f"{BASE_URL}/api/reservas/{d['id']}/cancelar", json={"motivo": "teste"})


def test_novos_prazos_nao_afetam_reservas_em_andamento(adm):
    antes = DB.reservas.find_one({"id": S["res"][1]})["expires_at"]
    r = adm.put(f"{BASE_URL}/api/loteamentos/{S['lid']}/regras", json={"prazo_reserva_sem_cliente_min": 45, "prazo_reserva_com_cliente_min": 180, "limite_reservas": 20})
    assert r.status_code == 200, r.text
    assert DB.reservas.find_one({"id": S["res"][1]})["expires_at"] == antes
    a = reservar(adm, S["lots"][3]).json()
    assert 44 <= _mins(a["expires_at"]) <= 45.1
    b = reservar(adm, S["lots"][4], S["cli"]).json()
    assert 179 <= _mins(b["expires_at"]) <= 180.1


def test_renovacao_exige_justificativa_e_aprovacao(adm):
    lote = S["lots"][3]
    rid = next(x for x in S["res"] if DB.reservas.find_one({"id": x})["lote_id"] == lote)
    adm.post(f"{BASE_URL}/api/reservas/{rid}/cancelar", json={"motivo": "teste renovação"})
    r = reservar(adm, lote)
    assert r.status_code == 409 and "RENOVACAO" in r.text
    r = reservar(adm, lote, just="Cliente pediu mais um dia para decidir")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["tipo"] == "renovacao" and d["status"] == "pendente"
    res = DB.reservas.find_one({"id": d["id"]})
    assert res["justificativa"] == "Cliente pediu mais um dia para decidir"
    assert "justificativa" in res["historico"][0]["obs"]
    r = adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": True, "motivo": "ok"})
    assert r.status_code == 200
    res = DB.reservas.find_one({"id": d["id"]})
    assert res["status"] == "ativa" and 44 <= _mins(res["expires_at"]) <= 45.1
    hist = [h["acao"] for h in DB.lots.find_one({"id": lote})["historico"]]
    assert "renovação aprovada" in hist


def test_renovacao_recusada_libera_lote(adm):
    lote = S["lots"][3]
    rid = DB.lots.find_one({"id": lote})["reserva_id"]
    adm.post(f"{BASE_URL}/api/reservas/{rid}/cancelar", json={"motivo": "teste"})
    d = reservar(adm, lote, just="nova tentativa").json()
    adm.post(f"{BASE_URL}/api/reservas/{d['id']}/decidir", json={"aprovar": False, "motivo": "não"})
    assert DB.lots.find_one({"id": lote})["status"] == "disponivel"
    assert "renovação recusada" in [h["acao"] for h in DB.lots.find_one({"id": lote})["historico"]]


def test_expira_volta_disponivel(adm):
    rid = S["res"][1]
    DB.reservas.update_one({"id": rid}, {"$set": {"expires_at": datetime.fromtimestamp(time.time() - 5, timezone.utc).isoformat()}})
    for _ in range(14):
        if DB.reservas.find_one({"id": rid})["status"] == "expirada":
            break
        time.sleep(5)
    assert DB.reservas.find_one({"id": rid})["status"] == "expirada"
    assert DB.lots.find_one({"id": S["lots"][1]})["status"] == "disponivel"


def test_nota_sem_acrescimo_unique(adm):
    d = adm.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_199, "params": {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 4, "prazo": 180}}).json()
    it = next(i for i in d["entrada"]["quadro"]["itens"] if i["rotulo"].startswith("Parcelas da diferença"))
    assert it["detalhe"].replace("\xa0", " ") == "4 × R$ 499,98" and abs(it["valor"] - 1999.92) < 0.005
    assert "Sem o acréscimo de 0,50%" in it["nota"] and "a partir de 3,00%" in it["nota"]
