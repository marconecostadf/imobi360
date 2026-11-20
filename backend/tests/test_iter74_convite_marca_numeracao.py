# Iter74: invite link per agency, brand per agency on public pages/links, own numbering per agency, regression LUH.
# Pre-req: python3 backend/tests/multi_imob_setup_iter73.py (ALFA/BETA). Cleanup: multi_imob_cleanup.py + FAKE ids below.
import os
import uuid
import asyncio
import zlib
import struct
import sys
import pytest
import requests
from urllib.parse import urlparse, parse_qs, unquote
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ.get("MONGO_URL"))[os.environ.get("DB_NAME")]
LUH_ADMIN = {"email": "admin@luhimoveis.com.br", "password": "Admin@123"}
ALFA_ADMIN = {"email": "resp@alfa-teste.com", "password": "Senha1234"}
BETA_ADMIN = {"email": "resp@beta-teste.com", "password": "Senha1234"}
ALFA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB ALFA"})["id"]
BETA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB BETA"})["id"]
S = {}
LUH_CREATED = {"people": [], "orcamentos": [], "orc_links": [], "users": []}


def login(cred):
    r = requests.post(f"{API}/auth/login", json={**cred, "forcar": True}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def client(cred):
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + login(cred)["token"]
    return s


@pytest.fixture(scope="module")
def luh():
    return client(LUH_ADMIN)


@pytest.fixture(scope="module")
def alfa():
    return client(ALFA_ADMIN)


@pytest.fixture(scope="module")
def beta():
    return client(BETA_ADMIN)


def png(w=32, h=32):
    raw = b"".join(b"\x00" + bytes((x * 7 + y * 13) % 256 for x in range(w * 3)) for y in range(h))
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 0)) + ch(b"IEND", b"")


def gen_cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


def signup_body(suf, convite=None):
    b = {"name": f"TEST Convite {suf}", "email": f"test_conv_{suf}@example.com", "password": "Teste1234", "confirm": "Teste1234",
         "cpf": gen_cpf(), "phone": "61987" + str(uuid.uuid4().int)[:6], "birth_date": "1990-01-01", "perfil": "CORRETOR", "aceite_termos": True}
    if convite is not None:
        b["convite"] = convite
    return b


def clear_signup_lock():
    mdb.login_attempts.delete_many({"identifier": {"$regex": "^signup:"}})


# ---------- Invite ----------
class TestConvite:
    def test_get_convite_alfa(self, alfa):
        r = alfa.get(f"{API}/imobiliaria/convite")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["nome"] == "TESTE IMOB ALFA"
        assert isinstance(d["codigo"], str) and len(d["codigo"]) >= 8
        assert d["link"] == f"{os.environ.get('APP_PUBLIC_URL', BASE_URL).rstrip('/')}/criar-conta?convite={d['codigo']}" or d["link"].endswith(f"/criar-conta?convite={d['codigo']}")
        # stable on second GET
        assert alfa.get(f"{API}/imobiliaria/convite").json()["codigo"] == d["codigo"]
        S["alfa_code"] = d["codigo"]

    def test_get_convite_requires_auth(self):
        assert requests.get(f"{API}/imobiliaria/convite").status_code in (401, 403)

    def test_public_convite_ok(self):
        r = requests.get(f"{API}/public/convite/{S['alfa_code']}")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("nome") == "TESTE IMOB ALFA" and (d.get("id") or d.get("imobiliaria_id")) == ALFA
        assert set(d.keys()) <= {"id", "imobiliaria_id", "nome"}, d

    def test_public_convite_invalid(self):
        assert requests.get(f"{API}/public/convite/naoexiste123").status_code == 404

    def test_regenerate(self, alfa):
        old = S["alfa_code"]
        r = alfa.post(f"{API}/imobiliaria/convite/novo")
        assert r.status_code == 200, r.text
        new = r.json()["codigo"]
        assert new != old
        assert requests.get(f"{API}/public/convite/{old}").status_code == 404
        assert requests.get(f"{API}/public/convite/{new}").status_code == 200
        S["alfa_code"] = new

    def test_inactive_agency_convite_404(self, beta, luh):
        code = beta.get(f"{API}/imobiliaria/convite").json()["codigo"]
        S["beta_code"] = code
        assert requests.get(f"{API}/public/convite/{code}").status_code == 200
        r = luh.post(f"{API}/imobiliarias/{BETA}/status", json={"status": "suspensa", "motivo": "TEST teste convite"})
        if r.status_code != 200:
            pytest.skip(f"cannot suspend: {r.status_code} {r.text[:150]}")
        try:
            assert requests.get(f"{API}/public/convite/{code}").status_code == 404
        finally:
            assert luh.post(f"{API}/imobiliarias/{BETA}/status", json={"status": "ativa"}).status_code == 200


# ---------- Signup via invite ----------
class TestSignupConvite:
    def test_signup_with_alfa_convite(self, alfa, luh):
        clear_signup_lock()
        suf = uuid.uuid4().hex[:6]
        r = requests.post(f"{API}/auth/signup", json=signup_body(suf, S["alfa_code"]))
        assert r.status_code == 200, r.text
        u = mdb.users.find_one({"email": f"test_conv_{suf}@example.com"})
        assert u and u["imobiliaria_id"] == ALFA and u.get("pending") is True
        S["alfa_signup_uid"] = u["id"]
        ap = alfa.get(f"{API}/usuarios/aprovacoes")
        assert ap.status_code == 200, ap.text
        assert u["id"] in str(ap.json())
        lp = luh.get(f"{API}/usuarios/aprovacoes")
        assert lp.status_code == 200 and u["id"] not in str(lp.json())

    def test_signup_invalid_convite(self):
        clear_signup_lock()
        suf = uuid.uuid4().hex[:6]
        r = requests.post(f"{API}/auth/signup", json=signup_body(suf, "codigo_invalido_x"))
        assert r.status_code == 400, r.text
        assert not mdb.users.find_one({"email": f"test_conv_{suf}@example.com"})

    def test_signup_without_convite_goes_luh(self):
        clear_signup_lock()
        suf = uuid.uuid4().hex[:6]
        r = requests.post(f"{API}/auth/signup", json=signup_body(suf))
        assert r.status_code == 200, r.text
        u = mdb.users.find_one({"email": f"test_conv_{suf}@example.com"})
        assert u and u["imobiliaria_id"] == "luh"
        LUH_CREATED["users"].append(u["id"])
        clear_signup_lock()


# ---------- Brand ----------
class TestMarca:
    def test_set_alfa_brand(self, alfa):
        r = alfa.put(f"{API}/settings/company", json={"nome_fantasia": "TESTE ALFA MARCA", "whatsapp": "61988880001"})
        assert r.status_code == 200, r.text
        f = {"file": ("l.png", png(), "image/png")}
        r = alfa.post(f"{API}/settings/company/logo", files=f)
        assert r.status_code == 200, r.text
        S["alfa_logo"] = r.json()["logo_id"]

    def test_identidade_alfa(self):
        r = requests.get(f"{API}/public/identidade", params={"imob": ALFA})
        assert r.status_code == 200
        d = r.json()
        assert d["nome"] == "TESTE ALFA MARCA", d
        assert d["logo_id"] == S["alfa_logo"]
        assert r.headers.get("X-Imobiliaria") == ALFA

    def test_identidade_default_luh(self):
        d = requests.get(f"{API}/public/identidade").json()
        assert d["nome"] == "LUH Imóveis" and d.get("logo_id") != S["alfa_logo"]

    def test_identidade_inactive_or_unknown_falls_back(self):
        d = requests.get(f"{API}/public/identidade", params={"imob": "naoexiste"}).json()
        assert d["nome"] == "LUH Imóveis"

    def test_contato_alfa(self):
        d = requests.get(f"{API}/public/contato", params={"imob": ALFA}).json()
        assert d["nome"] == "TESTE ALFA MARCA" and d.get("whatsapp") == "61988880001", d
        dl = requests.get(f"{API}/public/contato").json()
        assert dl["nome"] != "TESTE ALFA MARCA"

    def test_logo_alfa_differs(self):
        a = requests.get(f"{API}/public/logo", params={"imob": ALFA}, allow_redirects=False)
        l = requests.get(f"{API}/public/logo", allow_redirects=False)
        assert a.status_code == 200 and a.headers.get("content-type", "").startswith("image/")
        assert a.content != l.content

    def test_beta_without_company_uses_agency_name(self):
        d = requests.get(f"{API}/public/identidade", params={"imob": BETA}).json()
        print("BETA identidade nome:", d["nome"])
        assert d["nome"] in ("TESTE IMOB BETA",) or "BETA" in d["nome"].upper(), d


# ---------- Autocadastro link / message ----------
class TestAutocadastro:
    def test_alfa_autocadastro_link_and_message(self, alfa):
        r = alfa.post(f"{API}/autocadastros", json={"nome": "TEST Cliente Alfa", "telefone": "61999990001"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert "LUH" not in d["mensagem"], d["mensagem"]
        assert "TESTE ALFA MARCA" in d["mensagem"], d["mensagem"]
        assert f"imob={ALFA}" in d["link"], d["link"]
        S["alfa_auto_link"] = d["link"]
        q = parse_qs(urlparse(d["link"]).query)
        S["alfa_auto_tok"] = unquote(q["to"][0]).rsplit("/", 1)[-1]

    def test_og_link_page(self):
        r = requests.get(S["alfa_auto_link"], allow_redirects=False)
        assert r.status_code == 200
        assert "TESTE ALFA MARCA" in r.text
        assert f"imob={ALFA}" in r.text  # target and og:image carry imob
        assert "LUH" not in r.text, r.text[:400]

    def test_og_link_without_title_uses_agency_name(self):
        r = requests.get(f"{API}/public/link", params={"to": "/cadastro/x", "imob": ALFA})
        assert "<title>TESTE ALFA MARCA</title>" in r.text, r.text[:300]

    def test_public_autocadastro_header(self):
        r = requests.get(f"{API}/public/autocadastro/{S['alfa_auto_tok']}")
        assert r.status_code == 200, r.text
        assert r.headers.get("X-Imobiliaria") == ALFA


# ---------- Own numbering ----------
def _botanico_lot(sess):
    r = sess.post(f"{API}/loteamentos", json={"nome": "TEST_LOT_NUM " + uuid.uuid4().hex[:4], "motor": "botanico", "organizacao": "Quadra"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _person(tid, owner):
    pid = "TEST_pes_" + uuid.uuid4().hex[:8]
    mdb.people.insert_one({"id": pid, "imobiliaria_id": tid, "nome": "TEST Cliente Num", "doc_numero": gen_cpf(), "tipos": ["cliente"], "owner_id": owner,
                           "created_by": owner, "created_at": "2026-01-01T00:00:00+00:00", "historico": [], "documentos": []})
    return pid


def _orc(sess, lid, pid):
    return sess.post(f"{API}/orcamentos", json={"cliente_id": pid, "loteamento_id": lid, "valor_simulacao": 150000,
                                                "cenarios": [{"nome": "A", "params": {"entrada_tipo": "pct", "entrada_valor": 10}}]})


class TestNumeracao:
    def test_alfa_first_orcamento_is_1(self, alfa):
        me = alfa.get(f"{API}/auth/me").json()
        lid = _botanico_lot(alfa)
        pid = _person(ALFA, me["id"])
        r = _orc(alfa, lid, pid)
        assert r.status_code == 200, r.text
        o = mdb.orcamentos.find_one({"id": r.json()["id"]})
        assert o["numero"] == 1 and o["imobiliaria_id"] == ALFA
        assert mdb.counters.find_one({"id": f"orcamentos:{ALFA}"})["seq"] == 1
        r2 = _orc(alfa, lid, pid)
        assert r2.status_code == 200, r2.text
        assert mdb.orcamentos.find_one({"id": r2.json()["id"]})["numero"] == 2
        S["alfa_orc"] = r.json()["id"]

    def test_alfa_orc_link_has_imob_and_header(self, alfa):
        o = mdb.orcamentos.find_one({"id": S["alfa_orc"]})
        if o["status"] != "valido":
            pytest.skip("orcamento not valido: " + o["status"])
        r = alfa.post(f"{API}/orcamentos/{S['alfa_orc']}/links", json={"canal": "link"})
        assert r.status_code == 200, r.text
        d = r.json()
        url = d.get("url") or d.get("link") or str(d)
        print("orc link resp:", d)
        assert f"/o/" in url and f"imob={ALFA}" in url, d
        tok = url.split("/o/")[1].split("?")[0].split("'")[0].split('"')[0]
        S["alfa_orc_tok"] = tok
        p = requests.get(f"{API}/public/orc/{tok}")
        assert p.status_code == 200, p.text
        assert p.headers.get("X-Imobiliaria") == ALFA
        assert p.json()["numero"] == 1

    def test_beta_first_orcamento_also_1(self):
        beta = client(BETA_ADMIN)  # sessions were revoked by the suspension test
        me = beta.get(f"{API}/auth/me").json()
        lid = _botanico_lot(beta)
        pid = _person(BETA, me["id"])
        r = _orc(beta, lid, pid)
        assert r.status_code == 200, r.text
        assert mdb.orcamentos.find_one({"id": r.json()["id"]})["numero"] == 1

    def test_alfa_proposta_counter_inprocess(self):
        sys.path.insert(0, "/app/backend")
        import tenant
        from core import proximo_numero

        async def run():
            tenant.definir(ALFA)
            return await proximo_numero("propostas")
        n = asyncio.run(run())
        assert n == 1, n
        assert mdb.counters.find_one({"id": f"propostas:{ALFA}"})["seq"] == 1

    def test_luh_orcamento_continues_counter(self, luh):
        before = mdb.counters.find_one({"id": "orcamentos"})["seq"]
        me = luh.get(f"{API}/auth/me").json()
        lot = mdb.loteamentos.find_one({"imobiliaria_id": "luh", "motor": "botanico"}) or mdb.loteamentos.find_one({"imobiliaria_id": "luh", "motor": {"$nin": [None, ""]}})
        assert lot, "no LUH loteamento with motor"
        pid = _person("luh", me["id"])
        LUH_CREATED["people"].append(pid)
        r = _orc(luh, lot["id"], pid)
        assert r.status_code == 200, r.text
        LUH_CREATED["orcamentos"].append(r.json()["id"])
        o = mdb.orcamentos.find_one({"id": r.json()["id"]})
        assert o["numero"] == before + 1 and o["imobiliaria_id"] == "luh"
        assert mdb.counters.find_one({"id": "orcamentos"})["seq"] == before + 1
        if o["status"] == "valido":
            lr = luh.post(f"{API}/orcamentos/{o['id']}/links", json={"canal": "link"})
            assert lr.status_code == 200, lr.text
            txt = str(lr.json())
            assert "imob=" not in txt, txt
            tok = txt.split("/o/")[1].split("'")[0].split('"')[0].split("?")[0]
            LUH_CREATED["orc_links"].append(tok)
            p = requests.get(f"{API}/public/orc/{tok}")
            assert p.status_code == 200 and p.headers.get("X-Imobiliaria") == "luh"

    def test_index(self):
        for c in ("orcamentos", "propostas"):
            idx = mdb[c].index_information()
            assert "numero_1" not in idx
            assert any(v.get("unique") and v["key"] == [("imobiliaria_id", 1), ("numero", 1)] for v in idx.values())


# ---------- Isolation ----------
class TestIsolamento:
    def test_luh_does_not_see_alfa_orcamentos(self, luh, alfa):
        lo = luh.get(f"{API}/orcamentos").json()
        assert S["alfa_orc"] not in str(lo)
        ao = alfa.get(f"{API}/orcamentos").json()
        assert S["alfa_orc"] in str(ao)
        for x in LUH_CREATED["orcamentos"]:
            assert x not in str(ao)

    def test_me_imobiliaria(self, alfa):
        me = alfa.get(f"{API}/auth/me").json()
        assert me.get("imobiliaria_id") == ALFA, {k: me.get(k) for k in ("imobiliaria_id", "imobiliaria")}


def teardown_module(module):
    for pid in LUH_CREATED["people"]:
        mdb.people.delete_one({"id": pid, "imobiliaria_id": "luh"})
    for oid in LUH_CREATED["orcamentos"]:
        mdb.orcamentos.delete_one({"id": oid, "imobiliaria_id": "luh"})
        mdb.audit.delete_many({"entity_id": oid})
        mdb.activities.delete_many({"entity_id": oid})
    for tok in LUH_CREATED["orc_links"]:
        mdb.orc_links.delete_one({"token": tok})
    for uid in LUH_CREATED["users"]:
        mdb.users.delete_one({"id": uid, "imobiliaria_id": "luh"})
        mdb.audit.delete_many({"entity_id": uid})
        mdb.notifications.delete_many({"event": "usuario.autocadastro", "message": {"$regex": "TEST Convite"}})
    with open("/tmp/iter74_luh_created.txt", "w") as f:
        f.write(repr(LUH_CREATED))
