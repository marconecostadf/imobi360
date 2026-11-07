# Iter14: Unique intermediárias string coercion (calc/orcamentos/propostas) + PUT regras merge/validation
import os
import random
import uuid
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
UNQ = "8ccbd960-8fcf-470c-a704-a48252529b7e"


def _env(k):
    for line in open("/app/backend/.env"):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


mdb = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def price(s, i, n):
    return s / n if i == 0 else s * i / (1 - (1 + i) ** -n)


def r2(x):
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    ss.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return ss


@pytest.fixture(scope="module")
def cleanup():
    c = {"people": [], "orcs": [], "props": [], "lots": []}
    yield c
    for pr in c["props"]:
        p = mdb.propostas.find_one({"id": pr}) or {}
        for d in p.get("documentos", []):
            mdb.files.delete_one({"id": d.get("file_id")})
        if p.get("reserva_id"):
            mdb.reservas.delete_one({"id": p["reserva_id"]})
        mdb.notifications.delete_many({"link": f"/propostas/{pr}"})
        mdb.propostas.delete_one({"id": pr})
    for lid, orig in c["lots"]:
        mdb.lots.update_one({"id": lid}, {"$set": orig})
    for o in c["orcs"]:
        mdb.orcamentos.delete_one({"id": o})
    for p in c["people"]:
        mdb.people.delete_one({"id": p})
    if c["props"]:
        mdb.activities.delete_many({"message": {"$regex": "TEST_It14"}})
        mdb.notifications.delete_many({"message": {"$regex": "TEST_It14"}})


def lot_of(s, lid):
    d = [x for x in s.get(f"{API}/lots", params={"loteamento_id": lid}).json() if x["status"] == "disponivel"]
    assert d
    return d[0]


def calc_raw(s, lid, lote, **p):
    return s.post(f"{API}/calc", json={"loteamento_id": lid, "lote_id": lote["id"], "params": p})


def inter_series(res, pid="180"):
    pl = next(p for p in res["planos"] if p["id"] == pid)
    return [x for x in pl["series"] if x["descricao"].startswith("Intermedi")]


# ---------- Unique intermediárias as strings ----------
class TestInterCoercion:
    def test_string_inters_calc(self, s):
        lot = lot_of(s, UNQ)
        base = calc_raw(s, UNQ, lot, prazo=180).json()
        r = calc_raw(s, UNQ, lot, prazo=180, intermediarias=[{"qtd": "4", "periodicidade": "anual", "total": "20000"}])
        assert r.status_code == 200, r.text
        d = r.json()
        assert not d["erros"], d["erros"]
        assert d["saldo"] == r2(base["saldo"] - 20000)
        it = inter_series(d)
        assert it and it[0]["qtd"] == 4 and it[0]["valor"] == r2(price(20000, 1.005 ** 12 - 1, 4))
        assert "anual" in it[0]["descricao"].lower()

    def test_comma_decimal(self, s):
        lot = lot_of(s, UNQ)
        r = calc_raw(s, UNQ, lot, prazo=180, intermediarias=[{"qtd": "4", "periodicidade": "anual", "total": "20000,50"}])
        assert r.status_code == 200, r.text
        assert inter_series(r.json())

    @pytest.mark.parametrize("q,t", [("1.5", "20000"), ("4", "x"), ("", ""), (None, None), ("abc", "-5"), ("0", "1000")])
    def test_invalid_no_500(self, s, q, t):
        lot = lot_of(s, UNQ)
        r = calc_raw(s, UNQ, lot, prazo=180, intermediarias=[{"qtd": q, "periodicidade": "anual", "total": t}])
        assert r.status_code == 200, f"{q},{t}: {r.status_code} {r.text[:200]}"
        if t in ("x", "", None, "-5") or q in ("", None, "abc", "0"):
            assert not inter_series(r.json())

    def test_orcamento_and_proposta_with_string_inters(self, s, cleanup):
        p = s.post(f"{API}/people", json={"nome": "TEST_It14 Cliente", "doc_numero": cpf(), "tipos": ["cliente"], "estado_civil": "Solteiro(a)",
                                          "rg": "1234567", "data_nascimento": "1990-01-01", "profissao": "Analista", "email": "test_it14@example.com",
                                          "whatsapp": "61988887777", "endereco": {"cep": "70000000", "logradouro": "Rua TEST", "cidade": "Brasília", "uf": "DF"}})
        assert p.status_code == 200, p.text
        pid = p.json()["id"]
        cleanup["people"].append(pid)
        lot = lot_of(s, UNQ)
        params = {"prazo": 180, "intermediarias": [{"qtd": "4", "periodicidade": "anual", "total": "20000"}]}
        o = s.post(f"{API}/orcamentos", json={"cliente_id": pid, "loteamento_id": UNQ, "lote_id": lot["id"], "cenarios": [{"nome": "A", "params": params, "plano_id": "180"}]})
        assert o.status_code == 200, o.text
        cleanup["orcs"].append(o.json()["id"])
        v = s.post(f"{API}/propostas/validar", json={"orcamento_id": o.json()["id"]})
        assert v.status_code == 200, v.text
        assert inter_series(v.json()["resultado"])
        raw_lot = mdb.lots.find_one({"id": lot["id"]}, {"_id": 0, "status": 1, "reserva_id": 1, "reserva_tipo": 1, "reserva_corretor_id": 1})
        cleanup["lots"].append((lot["id"], {k: raw_lot.get(k) for k in ("status", "reserva_id", "reserva_tipo", "reserva_corretor_id")}))
        pr = s.post(f"{API}/propostas", json={"cliente_id": pid, "loteamento_id": UNQ, "lote_id": lot["id"], "params": params, "plano_id": "180"})
        assert pr.status_code == 200, pr.text
        cleanup["props"].append(pr.json()["id"])
        pd = mdb.propostas.find_one({"id": pr.json()["id"]})
        assert inter_series(pd["resultado"])


# ---------- PUT regras merge ----------
class TestRegrasMerge:
    def test_partial_merge_history_restore(self, s):
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        try:
            r = s.put(f"{API}/loteamentos/{BOT}/regras", json={"taxa_mensal_pct": 0.65})
            assert r.status_code == 200, r.text
            now = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
            assert now["taxa_mensal_pct"] == 0.65
            assert {k: v for k, v in now.items() if k != "taxa_mensal_pct"} == {k: v for k, v in orig.items() if k != "taxa_mensal_pct"}
            h = s.get(f"{API}/loteamentos/{BOT}/regras/historico").json()
            assert h[0]["campo"] == "taxa_mensal_pct" and h[0]["de"] == orig["taxa_mensal_pct"] and h[0]["para"] == 0.65
            lot = lot_of(s, BOT)
            assert calc_raw(s, BOT, lot).status_code == 200
        finally:
            s.put(f"{API}/loteamentos/{BOT}/regras", json=orig)
        assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"] == orig

    @pytest.mark.parametrize("val", ["abc", "0.6", True, None, [1]])
    def test_non_numeric_400(self, s, val):
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        try:
            r = s.put(f"{API}/loteamentos/{BOT}/regras", json={"taxa_mensal_pct": val})
            assert r.status_code == 400, f"{val!r}: {r.status_code} {r.text[:200]}"
        finally:
            if s.get(f"{API}/loteamentos/{BOT}").json()["regras"] != orig:
                s.put(f"{API}/loteamentos/{BOT}/regras", json=orig)
        assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"] == orig

    def test_empty_body_noop(self, s):
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        r = s.put(f"{API}/loteamentos/{BOT}/regras", json={})
        assert r.status_code == 200
        assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"] == orig
