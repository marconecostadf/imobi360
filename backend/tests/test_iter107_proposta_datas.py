"""Iteração 107: datas do plano de pagamento na proposta (dia de vencimento repetido, datas ajustadas) sem mudar valores."""
import os, random
import pytest
import requests
from pymongo import MongoClient

B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
U = ("8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2")
BOT = ("99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e")
S = {}


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


@pytest.fixture(scope="module", autouse=True)
def setup():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    S["s"] = s
    S["cli"] = s.post(f"{B}/people", json={"nome": "TEST_PROP107 Cliente", "doc_numero": cpf(), "tipos": ["cliente"]}).json()["id"]
    yield
    DB.people.delete_one({"id": S["cli"]})
    DB.audit.delete_many({"entity_id": S["cli"]})


def validar(lot, params):
    r = S["s"].post(f"{B}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": lot[0], "lote_id": lot[1], "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def partes(v):
    return {p["nome"]: p for p in v["resultado"]["entrada"]["partes"]}


def test_botanico_dia_18_em_todas_sem_mudar_valores():
    v0 = validar(BOT, {})
    lot0 = max((p for p in v0["resultado"]["entrada"]["partes"] if p.get("parcelas")), key=lambda p: len(p["parcelas"]))
    tot = lot0["valor"]
    a = round(tot / 3, 2)
    y, m, _ = "-".join(reversed(lot0["parcelas"][0]["vencimento"].split("/"))).split("-")
    venc = lambda k: f"{int(y) + (int(m) - 1 + k) // 12}-{(int(m) - 1 + k) % 12 + 1:02d}-18"  # noqa: E731
    ajustada = venc(2)[:-2] + "24"
    novos = [{"valor": a, "vencimento": "-".join(reversed(lot0["parcelas"][0]["vencimento"].split("/"))), "editada": False},
             {"valor": a, "vencimento": venc(1), "editada": False}, {"valor": round(tot - 2 * a, 2), "vencimento": ajustada, "editada": False, "data_ajustada": True}]
    v1 = validar(BOT, {"parcelas_lot": novos, "dia_vencimento": 18})
    assert not v1["erros"], v1["erros"]
    p1 = partes(v1)[lot0["nome"]]
    assert round(sum(x["valor"] for x in p1["parcelas"]), 2) == tot
    assert p1["parcelas"][1]["vencimento"].startswith("18/") and p1["parcelas"][2]["vencimento"].startswith("24/")
    assert v1["resultado"]["valor_final"] == v0["resultado"]["valor_final"]
    for a, b in zip(v0["resultado"]["planos"], v1["resultado"]["planos"]):
        assert [x["valor"] for x in a["series"]] == [x["valor"] for x in b["series"]]
        assert all(x["inicio"].startswith("18/") for x in b["series"] if x.get("inicio"))


def test_unique_dia_20_nao_permitido():
    v = validar(U, {"dia_vencimento": 20})
    assert any("não permitido" in e for e in v["erros"])
    v = validar(U, {"dia_vencimento": 25})
    assert not any("não permitido" in e for e in v["erros"])
    assert all(x["inicio"].startswith("25/") for p in v["resultado"]["planos"] for x in p["series"] if x.get("inicio") and "Plano" not in x["descricao"])
