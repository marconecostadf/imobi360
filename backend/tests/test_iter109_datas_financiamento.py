"""Iteração 109: proposta – datas orientadas pelo DIA DE VENCIMENTO + DATA DO 1º PAGAMENTO DO FINANCIAMENTO (valores intactos)."""
import calendar
import os
import random
from datetime import date

import pytest
import requests
from pymongo import MongoClient

B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
U = ("8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2")
BOT = ("99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e")
S = {}
HOJE = date.today()


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


def mes(k, dia, iso=False):
    t = HOJE.month - 1 + k
    y, m = HOJE.year + t // 12, t % 12 + 1
    d = date(y, m, min(dia, calendar.monthrange(y, m)[1]))
    return d.isoformat() if iso else d.strftime("%d/%m/%Y")


@pytest.fixture(scope="module", autouse=True)
def setup():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    S["s"] = s
    S["cli"] = s.post(f"{B}/people", json={"nome": "TEST_PROP109 Cliente", "doc_numero": cpf(), "tipos": ["cliente"]}).json()["id"]
    rv = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"  # Vista do Vale (motor Reserva do Vale, dia livre)
    S["rv"] = (rv, DB.lots.find_one({"loteamento_id": rv, "status": "disponivel"}, {"id": 1})["id"])
    yield
    DB.people.delete_one({"id": S["cli"]})
    DB.audit.delete_many({"entity_id": S["cli"]})


def validar(lot, params):
    r = S["s"].post(f"{B}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": lot[0], "lote_id": lot[1], "params": params})
    assert r.status_code == 200, r.text
    return r.json()["resultado"]


def partes(r):
    return {p["nome"]: [x["vencimento"] for x in p["parcelas"]] for p in r["entrada"]["partes"]}


def valores(r):
    return (r["valor_final"], r["entrada"]["total"], [(p["nome"], p["valor"]) for p in r["entrada"]["partes"]], [[(s["descricao"], s["qtd"], s["valor"]) for s in pl["series"]] for pl in r["planos"]])


def lista(total, datas):
    a = round(total / len(datas), 2)
    return [{"valor": a if i < len(datas) - 1 else round(total - a * (len(datas) - 1), 2), "vencimento": d, "editada": False} for i, d in enumerate(datas)]


def serie(r, pid, desc):
    return next(s for s in next(p for p in r["planos"] if p["id"] == pid)["series"] if s["descricao"].startswith(desc))


def test_dia10_entrada3_sem_pf():
    base = validar(BOT, {})
    pt = {p["nome"]: p["valor"] for p in base["entrada"]["partes"]}
    datas = [mes(1, 10, True), mes(2, 10, True), mes(3, 10, True)]
    r = validar(BOT, {"dia_vencimento": 10, "parcelas_lot": lista(pt["GRUPOCAP"], datas), "parcelas_imob": lista(pt["Intermediação imobiliária"], datas)})
    assert partes(r)["GRUPOCAP"] == [mes(1, 10), mes(2, 10), mes(3, 10)] == partes(r)["Intermediação imobiliária"]
    assert r["data_financiamento"] == mes(4, 10) and serie(r, "60", "Mensais")["inicio"] == mes(4, 10)
    assert serie(r, "anual", "Anuais")["inicio"] == mes(15, 10)
    assert valores(r)[3] == valores(base)[3] and valores(r)[0] == valores(base)[0] and not r["erros"]


def test_unique_entrada2_pf():
    p = {"entrada_parcelas": 2, "plano_facil": True}
    r = validar(U, p)
    ent = partes(r)["Parcelas de entrada"]
    pf = serie(r, "156", "Plano Fácil")
    dia = int(ent[-1][:2])
    assert pf["inicio"] == mes(int(ent[-1][3:5]) - HOJE.month + 12 * (int(ent[-1][6:]) - HOJE.year) + 1, dia)
    assert r["data_financiamento"] == serie(r, "156", "Mensais")["inicio"]
    d0 = [int(x) for x in pf["inicio"].split("/")]
    t = d0[1] - 1 + 24
    assert r["data_financiamento"] == date(d0[2] + t // 12, t % 12 + 1, dia).strftime("%d/%m/%Y")


def test_sem_entrada_parcelada():
    r = validar(BOT, {"dia_vencimento": 18})
    assert partes(r)["GRUPOCAP"] == [HOJE.strftime("%d/%m/%Y")] and r["data_financiamento"] == mes(1, 18)


def test_dia18_e_qtd5():
    base = validar(BOT, {})
    v = base["entrada"]["partes"][0]["valor"]
    r = validar(BOT, {"dia_vencimento": 18, "parcelas_lot": lista(v, [mes(k, 18, True) for k in range(1, 6)])})
    assert r["data_financiamento"] == mes(6, 18) and valores(r)[3] == valores(base)[3]


def test_editar_data_financiamento():
    base = validar(BOT, {})
    v = base["entrada"]["partes"][0]["valor"]
    pl = lista(v, [mes(1, 10, True), mes(2, 10, True)])
    r = validar(BOT, {"dia_vencimento": 10, "parcelas_lot": pl, "data_financiamento": mes(5, 10, True)})
    assert not r["erros"] and serie(r, "60", "Mensais")["inicio"] == mes(5, 10) and serie(r, "anual", "Anuais")["inicio"] == mes(16, 10)
    r2 = validar(BOT, {"dia_vencimento": 10, "parcelas_lot": pl, "data_financiamento": mes(2, 10, True)})
    assert any("posterior à última parcela" in e for e in r2["erros"])
    r3 = validar(BOT, {"dia_vencimento": 10, "parcelas_lot": pl, "data_financiamento": mes(5, 11, True)})
    assert any("Dia não permitido" in e for e in r3["erros"])


def test_unique_dia20_e_rv_dia31():
    assert any("não permitido" in e for e in validar(U, {"dia_vencimento": 20})["erros"])
    r = validar(S["rv"], {"dia_vencimento": 31})
    assert r["data_financiamento"][:2] in ("28", "29", "30", "31") and not any("não permitido" in e for e in r["erros"])


def test_simulacao_traz_data_financiamento():
    r = S["s"].post(f"{B}/calc", json={"loteamento_id": BOT[0], "lote_id": BOT[1], "params": {}}).json()
    assert r["data_financiamento"] == r["data_financiamento_sugerida"]
