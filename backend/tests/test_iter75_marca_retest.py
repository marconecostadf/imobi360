# Iter75: retest of iter74 fixes - name consistency (/auth/me, convite, public convite), /assinar brand by token,
# signup invalid convite before rate-limit counter, approval e-mail subject (nome_marca), LUH unchanged.
# Pre-req: multi_imob_setup_iter73.py + test_iter74 (ALFA has company nome_fantasia 'TESTE ALFA MARCA' + logo).
import os
import sys
import uuid
import asyncio
import base64
import zlib
import struct
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
LUH_ADMIN = {"email": "admin@luhimoveis.com.br", "password": "Admin@123"}
ALFA_ADMIN = {"email": "resp@alfa-teste.com", "password": "Senha1234"}
ALFA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB ALFA"})["id"]
FAKE = {"alfa_prop": "TEST_prop_alfa_iter75", "luh_prop": "TEST_prop_luh_iter75"}
TOK = {"alfa": "TESTtokalfa" + uuid.uuid4().hex[:8], "luh": "TESTtokluh" + uuid.uuid4().hex[:8]}


def client(cred):
    r = requests.post(f"{API}/auth/login", json={**cred, "forcar": True}, timeout=30)
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def luh():
    return client(LUH_ADMIN)


@pytest.fixture(scope="module")
def alfa():
    return client(ALFA_ADMIN)


def png(w=60, h=40):
    raw = b"".join(b"\x00" + bytes((x * 7 + y * 13) % 256 for x in range(w * 3)) for y in range(h))
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 0)) + ch(b"IEND", b"")


def fake_prop(pid, tid, tok, numero):
    return {"id": pid, "imobiliaria_id": tid, "numero": numero, "status": "emitida", "corretor_id": "TEST_none",
            "loteamento": {"id": "TEST_lot_none", "nome": "TEST Loteamento", "organizacao": "Quadra", "motor": ""},
            "lote": {"quadra": "1", "lote": "2"}, "cliente": {"nome": "TEST Cliente"},
            "resultado": {"valor_final": 1000, "entrada": {"total": 100}},
            "assinaturas": [{"papel": "cliente", "rotulo": "Cliente", "nome": "TEST Cliente", "token": tok},
                            {"papel": "corretor", "rotulo": "Corretor", "nome": "TEST Corretor", "token": tok + "b"}]}


def setup_module(module):
    mdb.propostas.insert_one(fake_prop(FAKE["alfa_prop"], ALFA, TOK["alfa"], 777))
    mdb.propostas.insert_one(fake_prop(FAKE["luh_prop"], "luh", TOK["luh"], 888888))
    with open("/tmp/iter75_tokens.txt", "w") as f:
        f.write(f"{TOK['alfa']} {TOK['luh']} {ALFA}")


def teardown_module(module):
    if os.environ.get("KEEP_FAKE"):
        return
    for pid in FAKE.values():
        mdb.propostas.delete_one({"id": pid})
        mdb.audit.delete_many({"entity_id": pid})
        mdb.files.delete_many({"folder": f"propostas/{pid}"})
        mdb.notifications.delete_many({"link": f"/propostas/{pid}"})


# ---------- Name consistency ----------
class TestNomes:
    def test_alfa_names_equal(self, alfa):
        me = alfa.get(f"{API}/auth/me").json()
        cv = alfa.get(f"{API}/imobiliaria/convite").json()
        pc = requests.get(f"{API}/public/convite/{cv['codigo']}").json()
        ident = requests.get(f"{API}/public/identidade", params={"imob": ALFA}).json()
        print(me["imobiliaria_nome"], cv["nome"], pc, ident["nome"])
        assert me["imobiliaria_nome"] == cv["nome"] == pc["nome"] == ident["nome"] == "TESTE ALFA MARCA"
        assert pc["id"] == ALFA and pc["imobiliaria_id"] == ALFA

    def test_luh_names(self, luh):
        me = luh.get(f"{API}/auth/me").json()
        im = mdb.imobiliarias.find_one({"id": "luh"})
        assert me["imobiliaria_nome"] == im["nome"]

    def test_approval_subject_uses_brand(self):
        sys.path.insert(0, "/app/backend")
        import tenant
        from core import nome_marca

        async def run():
            tenant.definir(ALFA)
            a = await nome_marca()
            tenant.definir("luh")
            return a, await nome_marca()
        a, l = asyncio.run(run())
        assert a == "TESTE ALFA MARCA" and l == "LUH Imóveis"
        src = open("/app/backend/routes_users.py").read()
        assert 'subject=f"Acesso aprovado - Imobi360 {await nome_marca()}"' in src


# ---------- Signup invalid convite does not touch rate limit ----------
class TestSignupRate:
    def test_invalid_convite_no_counter(self):
        mdb.login_attempts.delete_many({"identifier": {"$regex": "^signup:"}})
        for _ in range(3):
            r = requests.post(f"{API}/auth/signup", json={"name": "TEST X", "email": f"test_x_{uuid.uuid4().hex[:5]}@example.com", "password": "Teste1234",
                                                         "confirm": "Teste1234", "cpf": "", "phone": "", "birth_date": "", "perfil": "CORRETOR",
                                                         "aceite_termos": True, "convite": "invalido_zz"})
            assert r.status_code == 400, r.text
            assert "convite" in r.text.lower()
        assert mdb.login_attempts.count_documents({"identifier": {"$regex": "^signup:"}}) == 0


# ---------- /public/assinatura per agency ----------
class TestAssinatura:
    def test_alfa_get_header(self):
        r = requests.get(f"{API}/public/assinatura/{TOK['alfa']}")
        assert r.status_code == 200, r.text
        assert r.headers.get("X-Imobiliaria") == ALFA
        assert r.json()["numero"] == 777

    def test_luh_get_header(self):
        r = requests.get(f"{API}/public/assinatura/{TOK['luh']}")
        assert r.status_code == 200, r.text
        assert r.headers.get("X-Imobiliaria") in (None, "luh")

    def test_sign_alfa_and_luh(self):
        img = "data:image/png;base64," + base64.b64encode(png()).decode()
        for k in ("alfa", "luh"):
            r = requests.post(f"{API}/public/assinatura/{TOK[k]}b", json={"imagem": img, "aceite": True})
            assert r.status_code == 200, (k, r.text)
            d = requests.get(f"{API}/public/assinatura/{TOK[k]}b").json()
            assert d["eu"]["signed_at"]
        assert mdb.propostas.find_one({"id": FAKE["alfa_prop"]})["imobiliaria_id"] == ALFA
