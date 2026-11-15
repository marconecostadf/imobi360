# Iteration 47: Orçamento PDF file name (nome_pdf_orc), no totals in PDF, quadro de entrada só com total, aplicar_desconto_tabela
import io
import os
import random
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
import requests
from pymongo import MongoClient
from pypdf import PdfReader

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_L45 = "536548f2-6907-45b1-9c8f-ed38fae9011f"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
UNI_L14 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
VISTA = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"
VISTA_L = "4e411d1b-ddec-41a3-836b-720d5a47fc3d"
HOJE = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d-%m-%Y")
CREATED = {"orc": [], "people": []}
T0 = datetime.utcnow().isoformat()


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def _fname(r):
    m = re.search(r'filename="([^"]+)"', r.headers.get("content-disposition", ""))
    return m and m.group(1)


def _text(content):
    rd = PdfReader(io.BytesIO(content))
    return "\n".join(p.extract_text() for p in rd.pages), rd.metadata


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    yield s
    nums = [o["numero"] for o in DB.orcamentos.find({"id": {"$in": CREATED["orc"]}}, {"numero": 1})]
    DB.orc_links.delete_many({"orcamento_id": {"$in": CREATED["orc"]}})
    DB.orcamentos.delete_many({"id": {"$in": CREATED["orc"]}})
    DB.people.delete_many({"id": {"$in": CREATED["people"]}})
    for n in nums:
        DB.notifications.delete_many({"message": {"$regex": f"#{n}\\b"}, "created_at": {"$gte": T0}})
    DB.notifications.delete_many({"message": {"$regex": "cadastrou CARLOS TEST_ITER47"}})


@pytest.fixture(scope="module")
def cli(adm):
    r = adm.post(f"{BASE_URL}/api/people", json={"nome": "CARLOS TEST_ITER47 SILVA", "doc_numero": _cpf(), "tipos": ["cliente"]})
    assert r.status_code == 200, r.text
    CREATED["people"].append(r.json()["id"])
    return r.json()["id"]


def _body(cli, lt, lot, params, plano=None):
    return {"cliente_id": cli, "loteamento_id": lt, "lote_id": lot, "cenarios": [{"nome": "TEST_C1", "params": params, "plano_id": plano}]}


P_BOT = {"entrada_tipo": "pct", "entrada_valor": 8, "prazo": 228}


@pytest.fixture(scope="module")
def orc_bot(adm, cli):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=_body(cli, BOT, BOT_L45, P_BOT, "228"))
    assert r.status_code == 200, r.text
    CREATED["orc"].append(r.json()["id"])
    return r.json()["id"]


# --- nome do PDF ---
def test_get_orc_pdf_nome(adm, orc_bot):
    o = adm.get(f"{BASE_URL}/api/orcamentos/{orc_bot}").json()
    assert o["pdf_nome"] == f"Orcamento_Botanico_Q10_L45_Carlos_{HOJE}.pdf", o["pdf_nome"]


def test_auth_pdf_header_and_metadata(adm, orc_bot):
    r = adm.get(f"{BASE_URL}/api/orcamentos/{orc_bot}/pdf")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf")
    assert _fname(r) == f"Orcamento_Botanico_Q10_L45_Carlos_{HOJE}.pdf"
    assert "content-disposition" in r.headers.get("access-control-expose-headers", "").lower()
    _, meta = _text(r.content)
    assert meta.title == f"Orcamento_Botanico_Q10_L45_Carlos_{HOJE}", meta.title


def test_preview_pdf_name(adm, cli):
    r = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=_body(cli, BOT, BOT_L45, P_BOT, "228"))
    assert r.status_code == 200, r.text
    assert _fname(r) == f"Orcamento_Botanico_Q10_L45_Carlos_{HOJE}.pdf"


def test_public_link_pdf_names(adm, orc_bot):
    r = adm.post(f"{BASE_URL}/api/orcamentos/{orc_bot}/links", json={"canal": "link", "para": "cliente", "destino": ""})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    info = requests.get(f"{BASE_URL}/api/public/orc/{tok}").json()
    nome = f"Orcamento_Botanico_Q10_L45_Carlos_{HOJE}.pdf"
    assert info["pdf_nome"] == nome
    rp = requests.get(f"{BASE_URL}/api/public/orc/{tok}/pdf")
    assert rp.status_code == 200 and _fname(rp) == nome
    # legacy public_token route
    DB.orcamentos.update_one({"id": orc_bot}, {"$set": {"public_token": "TEST_ptok_" + orc_bot}})
    rq = requests.get(f"{BASE_URL}/api/public/orcamentos/TEST_ptok_{orc_bot}/pdf")
    assert rq.status_code == 200 and _fname(rq) == nome


def test_unique_name(adm, cli):
    params = {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 180}
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=_body(cli, UNI, UNI_L14, params, "156"))
    assert r.status_code == 200, r.text
    CREATED["orc"].append(r.json()["id"])
    o = adm.get(f"{BASE_URL}/api/orcamentos/{r.json()['id']}").json()
    assert o["pdf_nome"] == f"Orcamento_Unique_C01_L14_Carlos_{HOJE}.pdf", o["pdf_nome"]


def test_vista_do_vale_name(adm, cli):
    r = adm.post(f"{BASE_URL}/api/orcamentos/preview/pdf", json=_body(cli, VISTA, VISTA_L, {}))
    assert r.status_code == 200, r.text
    assert _fname(r).startswith("Orcamento_VistaDoVale_Q102A_L20_Carlos_"), _fname(r)


# --- conteúdo do PDF ---
def test_pdf_no_totals(adm, orc_bot):
    txt, _ = _text(adm.get(f"{BASE_URL}/api/orcamentos/{orc_bot}/pdf").content)
    up = txt.upper()
    assert "TOTAL GERAL" not in up
    assert "ENTRADA DA LOTEADORA" not in up and "ENTRADA DA IMOBILI" not in up
    assert "SUBTOTAL" not in up
    assert "ENTRADA TOTAL" in up, txt[:1500]
    assert "228 ×" in txt or "228 x" in txt
    assert "Composição dos pagamentos" in txt
    # no "Total" column/header besides ENTRADA TOTAL
    other = [ln for ln in txt.splitlines() if re.search(r"\bTotal\b", ln, re.I) and "ENTRADA TOTAL" not in ln.upper()]
    assert not other, other


# --- aplicar_desconto_tabela ---
def _plano(res, pid="228"):
    return next(p for p in res["planos"] if p["id"] == pid)


def test_calc_toggle_desconto(adm):
    on = adm.post(f"{BASE_URL}/api/calc", json={"loteamento_id": BOT, "lote_id": BOT_L45, "params": P_BOT}).json()
    off = adm.post(f"{BASE_URL}/api/calc", json={"loteamento_id": BOT, "lote_id": BOT_L45, "params": {**P_BOT, "aplicar_desconto_tabela": False}}).json()
    s_on, s_off = _plano(on)["series"][0], _plano(off)["series"][0]
    print("ON", s_on, "OFF", s_off)
    assert s_on["qtd"] == 228 and abs(s_on["valor"] - 852.56) < 0.01
    assert abs(s_off["valor"] - 1112.12) < 0.01
    assert off["desconto_tabela_aplicado"] is False and off["descontos_tabela"][0]["aplicado"] is False


def test_saved_off_persists_and_pdf(adm, cli):
    r = adm.post(f"{BASE_URL}/api/orcamentos", json=_body(cli, BOT, BOT_L45, {**P_BOT, "aplicar_desconto_tabela": False}, "228"))
    assert r.status_code == 200, r.text
    CREATED["orc"].append(r.json()["id"])
    o = adm.get(f"{BASE_URL}/api/orcamentos/{r.json()['id']}").json()
    assert o["cenarios"][0]["params"]["aplicar_desconto_tabela"] is False
    txt, _ = _text(adm.get(f"{BASE_URL}/api/orcamentos/{r.json()['id']}/pdf").content)
    assert "1.112,12" in txt
    assert "852,56" not in txt
    assert "Black Friday" not in txt  # desconto não aplicado é omitido do quadro do PDF
