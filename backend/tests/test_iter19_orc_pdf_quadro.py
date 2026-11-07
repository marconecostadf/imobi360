# Iteration 19: Orçamento PDF (private + public) contains 'Quadro de entrada' with 3 lines and no internal commission split
import os
import io
import random
import asyncio
import pytest
import requests
from pypdf import PdfReader

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_LOT = "536548f2-6907-45b1-9c8f-ed38fae9011f"
VISTA = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"
VISTA_LOT = "3ed8563c-8a08-4ed4-9282-b93441db9142"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


@pytest.fixture(scope="module")
def ctx():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    created = {"people": [], "orcamentos": []}
    yield s, created
    # cleanup by ids (no DELETE endpoints exist for people/orcamentos)
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
    from motor.motor_asyncio import AsyncIOMotorClient

    async def clean():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        if created["orcamentos"]:
            await db.orc_links.delete_many({"orcamento_id": {"$in": created["orcamentos"]}})
            await db.orcamentos.delete_many({"id": {"$in": created["orcamentos"]}})
        if created["people"]:
            await db.people.delete_many({"id": {"$in": created["people"]}})
    asyncio.run(clean())


def _text(pdf):
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)


def test_orc_pdf_quadro(ctx):
    s, created = ctx
    r = s.post(f"{BASE_URL}/api/people", json={"nome": "TEST_Cliente Quadro", "doc_numero": cpf(), "tipos": ["cliente"]})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    created["people"].append(pid)
    r = s.post(f"{BASE_URL}/api/orcamentos", json={"cliente_id": pid, "loteamento_id": BOT, "lote_id": BOT_LOT,
                                                  "cenarios": [{"nome": "TEST_A", "params": {"entrada_valor": 8}, "plano_id": None}]})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    created["orcamentos"].append(oid)
    o = s.get(f"{BASE_URL}/api/orcamentos/{oid}").json()
    q = o["cenarios"][0]["resultado"]["entrada"]["quadro"]
    assert q["total"]["valor"] == 9197.08 and q["loteadora"]["valor"] == 4023.72 and q["imobiliaria"]["valor"] == 5173.36
    pdf = s.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    t = _text(pdf.content)
    print(t[:1500])
    assert "Quadro de entrada" in t
    i_tot, i_lot, i_imo = t.find("ENTRADA TOTAL"), t.find("ENTRADA DA LOTEADORA"), t.find("ENTRADA DA IMOBILIÁRIA")
    assert -1 < i_tot < i_lot < i_imo
    for v in ("9.197,08", "4.023,72", "5.173,36"):
        assert v in t
    assert "Divisão interna" not in t and "2.874,09" not in t  # corretor split not printed
    # public pdf
    lk = s.post(f"{BASE_URL}/api/orcamentos/{oid}/links", json={"canal": "link"})
    assert lk.status_code == 200, lk.text
    tok = lk.json()["token"]
    pub = requests.get(f"{BASE_URL}/api/public/orc/{tok}/pdf")
    assert pub.status_code == 200
    tp = _text(pub.content)
    assert "Quadro de entrada" in tp and "ENTRADA DA LOTEADORA" in tp and "2.874,09" not in tp


def test_orc_pdf_vista_15(ctx):
    s, created = ctx
    pid = created["people"][0] if created["people"] else pytest.skip("no person")
    r = s.post(f"{BASE_URL}/api/orcamentos", json={"cliente_id": pid, "loteamento_id": VISTA, "lote_id": VISTA_LOT,
                                                  "cenarios": [{"nome": "TEST_15", "params": {"entrada_valor": 15}, "plano_id": None}]})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]
    created["orcamentos"].append(oid)
    t = _text(s.get(f"{BASE_URL}/api/orcamentos/{oid}/pdf").content)
    print(t[:1200])
    assert "ENTRADA DA LOTEADORA (PROPRIETÁRIA)" in t or "ENTRADA DA LOTEADORA" in t
    assert "IDEAL" in t and "LUH" in t
