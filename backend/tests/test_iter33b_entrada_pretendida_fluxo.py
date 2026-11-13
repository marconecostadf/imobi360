# Iter33b: Unique entrada pretendida — orçamento save → detail/PDF → proposta carry values; Botânico unaffected. Cleans up by id.
import io
import os
import sys

import pytest
import requests
from pymongo import MongoClient
from pypdf import PdfReader

sys.path.insert(0, "/app/backend/tests")
from test_propostas_imoveis_push import cliente_completo  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = {}


@pytest.fixture(scope="module")
def h():
    t = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    return {"Authorization": "Bearer " + t}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    lot0 = DB.lots.find_one({"id": LOT}, {"_id": 0, "status": 1, "reserva_id": 1, "reserva_tipo": 1, "reserva_corretor_id": 1})
    yield
    if S.get("prop"):
        p = DB.propostas.find_one({"id": S["prop"]}) or {}
        for d in p.get("documentos", []):
            DB.files.delete_one({"id": d.get("file_id")})
        if p.get("reserva_id"):
            DB.reservas.delete_one({"id": p["reserva_id"]})
        DB.propostas.delete_one({"id": S["prop"]})
    DB.lots.update_one({"id": LOT}, {"$set": lot0})
    for oid in S.get("orcs", []):
        DB.orcamentos.delete_one({"id": oid})
    if S.get("cli"):
        DB.files.delete_many({"folder": f"pessoas/{S['cli']}"})
        DB.people.delete_one({"id": S["cli"]})
    DB.notifications.delete_many({"link": f"/propostas/{S.get('prop')}"}) if S.get("prop") else None


def pdf_text(content):
    return "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(content)).pages).replace("\xa0", " ")


def test_a_cliente(h):
    r = requests.post(f"{API}/people", json=cliente_completo("TEST_iter33 Cliente", "iter33"), headers=h)
    assert r.status_code == 200, r.text
    S["cli"] = r.json()["id"]
    for tipo in ("RG/CNH", "CPF", "Comprovante de residência", "Comprovante de renda", "Certidão de nascimento"):
        requests.post(f"{API}/people/{S['cli']}/documentos", data={"tipo": tipo}, files={"file": ("a.pdf", b"%PDF-1.4 x", "application/pdf")}, headers=h)


def test_b_orcamento_salvo_com_pretendida(h):
    params = {"urba_avista": True, "prazo": 180, "entrada_tipo": "valor", "entrada_valor": 19999, "abater_comissao": True}
    r = requests.post(f"{API}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": UNI, "lote_id": LOT,
                                                 "cenarios": [{"nome": "TEST_abatida", "params": params},
                                                              {"nome": "TEST_somente", "params": {**params, "abater_comissao": False}}]}, headers=h)
    assert r.status_code == 200, r.text
    S["orcs"] = [r.json()["id"]]
    d = requests.get(f"{API}/orcamentos/{S['orcs'][0]}", headers=h).json()
    c0, c1 = d["cenarios"][0], d["cenarios"][1]
    assert c0["params"]["abater_comissao"] is True and float(c0["params"]["entrada_valor"]) == 19999
    e0 = c0["resultado"]["entrada"]
    assert e0["urba"] == 10499.47 and e0["ato"] == 19999.0 and e0["comissao"] == 9499.53
    assert "(comissão abatida deste valor)" in e0["quadro"]["itens"][0]["rotulo"]
    e1 = c1["resultado"]["entrada"]
    assert e1["urba"] == 19999.0 and e1["ato"] == 28998.55
    assert any("0. ENTRADA PRETENDIDA PELO CLIENTE" in m for m in c0["resultado"]["memoria"])


def test_c_pdf(h):
    r = requests.get(f"{API}/orcamentos/{S['orcs'][0]}/pdf", headers=h)
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf")
    t = pdf_text(r.content)
    S["pdf_text"] = t
    print(t[:3000])
    assert "Entrada pretendida" in t
    assert "comissão abatida deste valor" in t and "somente Urba" in t
    assert "ENTRADA PRETENDIDA PELO CLIENTE" in t


def test_d_proposta(h):
    v = requests.post(f"{API}/propostas/validar", json={"orcamento_id": S["orcs"][0], "cenario": 0}, headers=h).json()
    print("validar", v.get("erros"), v.get("faltantes"))
    assert not v["erros"] and not v["faltantes"], v
    r = requests.post(f"{API}/propostas", json={"orcamento_id": S["orcs"][0], "cenario": 0, "observacoes": "TEST_iter33"}, headers=h)
    assert r.status_code == 200, r.text
    S["prop"] = r.json()["id"]
    p = requests.get(f"{API}/propostas/{S['prop']}", headers=h).json()
    e = p["resultado"]["entrada"]
    assert e["urba"] == 10499.47 and e["ato"] == 19999.0 and e["comissao"] == 9499.53
    assert p["params"]["abater_comissao"] is True
    assert "(comissão abatida deste valor)" in e["quadro"]["itens"][0]["rotulo"]
    print("docs", [x["nome"] for x in p.get("documentos", [])])


def test_e_proposta_pdf(h):
    p = DB.propostas.find_one({"id": S["prop"]})
    # ficha_fluxo_pagamento_urba.pdf needs soffice (missing in preview) -> fallback proposta.pdf
    d = next((x for x in p["documentos"] if "urba" in x["nome"]), p["documentos"][0])
    r = requests.get(f"{API}/propostas/{S['prop']}/doc/{p['documentos'].index(d)}", headers=h)
    assert r.status_code == 200
    t = pdf_text(r.content)
    print(t[:2500])
    assert "10.499,47" in t


def test_f_botanico_sem_campo(h):
    bot = DB.loteamentos.find_one({"motor": "botanico"}, {"_id": 0, "id": 1})
    lot = DB.lots.find_one({"loteamento_id": bot["id"], "status": "disponivel"}, {"_id": 0, "id": 1})
    r = requests.post(f"{API}/calc", json={"loteamento_id": bot["id"], "lote_id": lot["id"], "params": {"entrada_tipo": "valor", "entrada_valor": 19999, "abater_comissao": True}}, headers=h)
    assert r.status_code == 200
    d = r.json()
    assert not any("PRETENDIDA" in m for m in d.get("memoria", []))
