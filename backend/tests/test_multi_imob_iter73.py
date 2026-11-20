# Multi-imobiliária iter73: re-test fixes of iteration_72 (cross-tenant uid endpoints, public routes adopt record tenant,
# origens seed on approval, signup rate-limit by X-Forwarded-For, links_tick, login response fields)
import os
import re
import uuid
import base64
import asyncio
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
BETA_ADMIN = {"email": "resp@beta-teste.com", "password": "Senha1234"}
ALFA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB ALFA"})["id"]
BETA = mdb.imobiliarias.find_one({"nome": "TESTE IMOB BETA"})["id"]
FAKE = {"users": [], "sessions": [], "creds": [], "push": [], "propostas": [], "orc_links": [], "orcamentos": [], "autocad": []}


def login(cred):
    r = requests.post(f"{API}/auth/login", json={**cred, "forcar": True}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def client(cred):
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + login(cred)["token"]
    return s


@pytest.fixture
def luh():
    return client(LUH_ADMIN)


@pytest.fixture
def alfa():
    return client(ALFA_ADMIN)


def png(w=64, h=64):
    raw = b"".join(b"\x00" + bytes((x * 7 + y * 13) % 256 for x in range(w * 3)) for y in range(h))
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 0)) + ch(b"IEND", b"")


@pytest.fixture(scope="module")
def fake_luh_user():
    uid = "TEST_luhfake_" + uuid.uuid4().hex[:6]
    mdb.users.insert_one({"id": uid, "imobiliaria_id": "luh", "name": "TEST FAKE LUH", "email": f"{uid}@example.com", "role": "CORRETOR", "active": True})
    sid = "TEST_sess_" + uuid.uuid4().hex[:6]
    mdb.sessions.insert_one({"id": sid, "user_id": uid, "revoked": False, "expires_at": "2099-01-01T00:00:00+00:00"})
    mdb.webauthn_credentials.insert_one({"id": "TEST_cred_" + uid, "user_id": uid, "credential_id": "TEST_cred_" + uid, "device_name": "TEST"})
    mdb.push_subs.insert_one({"id": "TEST_ps_" + uid, "user_id": uid, "nome": "TEST", "endpoint": "https://example.com/x"})
    FAKE["users"].append(uid); FAKE["sessions"].append(sid)
    return uid, sid


# --- FIX CRITICAL: uid endpoints are tenant-checked
class TestUidEndpoints:
    def test_dispositivos_404(self, alfa, fake_luh_user):
        r = alfa.get(f"{API}/users/{fake_luh_user[0]}/dispositivos")
        assert r.status_code == 404, r.text

    def test_encerrar_acessos_404_and_no_effect(self, alfa, fake_luh_user):
        uid, sid = fake_luh_user
        r = alfa.post(f"{API}/users/{uid}/encerrar-acessos")
        assert r.status_code == 404, r.text
        assert mdb.sessions.find_one({"id": sid})["revoked"] is False
        assert mdb.webauthn_credentials.count_documents({"user_id": uid}) == 1

    def test_luh_can_still_see_own_user(self, luh, fake_luh_user):
        r = luh.get(f"{API}/users/{fake_luh_user[0]}/dispositivos")
        assert r.status_code == 200, r.text
        assert r.json()["sessoes_ativas"] == 1 and len(r.json()["biometrias"]) == 1

    def test_push_device_endpoints_other_uid(self, alfa, fake_luh_user):
        # any admin endpoint that takes a uid and lists push devices must 404 for another agency's user
        hits = {}
        for ep in (f"users/{fake_luh_user[0]}/aparelhos", f"users/{fake_luh_user[0]}/push", f"notif/usuarios/{fake_luh_user[0]}/aparelhos"):
            r = alfa.get(f"{API}/{ep}")
            hits[ep] = r.status_code
            assert "TEST_ps_" not in r.text, (ep, r.text[:200])
        print(hits)


# --- FIX: login response fields
class TestLoginFields:
    def test_owner_login_has_fields(self):
        u = login(LUH_ADMIN)["user"]
        assert u["dono_imobi360"] is True
        assert u["imobiliaria_nome"] == "LUH IMÓVEIS"

    def test_alfa_login_has_fields(self):
        u = login(ALFA_ADMIN)["user"]
        assert u["dono_imobi360"] is False
        assert u["imobiliaria_nome"] == "TESTE IMOB ALFA"


# --- FIX: approval seeds origens -> new agency creates lead directly
class TestOrigensSeed:
    def test_beta_has_origens_and_creates_lead(self):
        b = client(BETA_ADMIN)
        o = b.get(f"{API}/origens").json()
        assert len(o) >= 5
        assert all(mdb.lead_origens.find_one({"id": x["id"]})["imobiliaria_id"] == BETA for x in o)
        lot = b.post(f"{API}/loteamentos", json={"nome": "TEST_LOT_BETA"}).json()["id"]
        r = b.post(f"{API}/leads", json={"nome": "TEST LEAD BETA", "telefone": "61999994444", "produto_id": lot, "origem": o[0]["descricao"]})
        assert r.status_code == 200, r.text[:300]
        assert mdb.leads.find_one({"id": r.json()["id"]})["imobiliaria_id"] == BETA

    def test_luh_origens_unchanged(self, luh):
        assert mdb.lead_origens.count_documents({"imobiliaria_id": "luh"}) == 6


# --- FIX HIGH: public routes adopt tenant of the record
class TestPublicTenant:
    def test_alfa_autocadastro_upload(self, alfa):
        r = alfa.post(f"{API}/autocadastros", json={"nome": "TEST AUTO ALFA", "telefone": "61999995555"})
        assert r.status_code == 200, r.text
        FAKE["autocad"].append(r.json()["id"])
        ptok = re.search(r"cadastro%2F([A-Za-z0-9_\-]{16,})", r.json()["link"]).group(1)
        assert requests.get(f"{API}/public/autocadastro/{ptok}").status_code == 200
        up = requests.post(f"{API}/public/autocadastro/{ptok}/documentos", files=[("files", ("TEST_doc.png", png(), "image/png"))])
        assert up.status_code == 200, up.text
        fid = up.json()[0]["id"]
        assert mdb.files.find_one({"id": fid})["imobiliaria_id"] == ALFA
        g = alfa.get(f"{API}/files/{fid}")
        assert g.status_code == 200, g.status_code
        assert mdb.autocadastros.find_one({"token": ptok})["imobiliaria_id"] == ALFA

    def test_luh_cannot_get_alfa_file(self, luh):
        f = mdb.files.find_one({"imobiliaria_id": ALFA, "filename": "TEST_doc.png"})
        assert luh.get(f"{API}/files/{f['id']}").status_code == 404

    def test_public_assinatura_notifies_only_alfa(self, alfa):
        alfa_uid = mdb.users.find_one({"email": ALFA_ADMIN["email"]})["id"]
        pid, tok = "TEST_prop_" + uuid.uuid4().hex[:6], "TESTtok" + uuid.uuid4().hex
        mdb.propostas.insert_one({"id": pid, "imobiliaria_id": ALFA, "numero": 99901, "status": "emitida", "corretor_id": alfa_uid, "lote": "1",
                                  "loteamento": {"id": "TEST_nolot", "nome": "TEST LOT", "organizacao": "TEST"}, "cliente": {"nome": "TEST CLI"},
                                  "resultado": {"valor_final": 1, "entrada": {"total": 0}}, "documentos": [], "created_at": "2026-01-01T00:00:00+00:00",
                                  "assinaturas": [{"papel": "cliente", "rotulo": "Cliente", "nome": "TEST CLI", "token": tok}]})
        FAKE["propostas"].append(pid)
        assert requests.get(f"{API}/public/assinatura/{tok}").status_code == 200
        img = "data:image/png;base64," + base64.b64encode(png()).decode()
        r = requests.post(f"{API}/public/assinatura/{tok}", json={"imagem": img, "aceite": True})
        assert r.status_code == 200, r.text
        ns = list(mdb.notifications.find({"event": "contrato.assinado", "link": f"/propostas/{pid}"}, {"_id": 0, "user_id": 1}))
        assert ns, "no notification"
        tenants = {mdb.users.find_one({"id": n["user_id"]})["imobiliaria_id"] for n in ns}
        assert tenants == {ALFA}, tenants
        p = mdb.propostas.find_one({"id": pid})
        assert p["status"] == "assinada"
        assert mdb.files.find_one({"id": p["assinaturas"][0]["file_id"]})["imobiliaria_id"] == ALFA
        assert mdb.audit.find_one({"entity_id": pid})["imobiliaria_id"] == ALFA
        assert mdb.activities.find_one({"event": "contrato.assinado", "link": f"/propostas/{pid}"})["imobiliaria_id"] == ALFA

    def test_luh_public_pages(self):
        assert requests.get(f"{API}/public/identidade").status_code == 200
        c = requests.get(f"{API}/public/contato").json()
        assert "LUH" in str(c).upper()
        lg = requests.get(f"{API}/public/logo")
        assert lg.status_code in (200, 404)
        print("logo", lg.status_code, lg.headers.get("content-type"))

    def test_luh_autocadastro_flow(self, luh):
        r = luh.post(f"{API}/autocadastros", json={"nome": "TEST AUTO LUH", "telefone": "61999993333"})
        assert r.status_code == 200, r.text
        FAKE["autocad"].append(r.json()["id"])
        ptok = re.search(r"cadastro%2F([A-Za-z0-9_\-]{16,})", r.json()["link"]).group(1)
        assert requests.get(f"{API}/public/autocadastro/{ptok}").status_code == 200
        up = requests.post(f"{API}/public/autocadastro/{ptok}/documentos", files=[("files", ("TEST_doc.png", png(), "image/png"))])
        assert up.status_code == 200, up.text
        fid = up.json()[0]["id"]
        assert mdb.files.find_one({"id": fid})["imobiliaria_id"] == "luh"
        assert luh.get(f"{API}/files/{fid}").status_code == 200

    def test_luh_public_assinatura(self):
        luh_admin = mdb.users.find_one({"email": LUH_ADMIN["email"]})["id"]
        pid, tok = "TEST_prop_" + uuid.uuid4().hex[:6], "TESTtok" + uuid.uuid4().hex
        mdb.propostas.insert_one({"id": pid, "imobiliaria_id": "luh", "numero": 99902, "status": "emitida", "corretor_id": luh_admin, "lote": "1",
                                  "loteamento": {"id": "TEST_nolot", "nome": "TEST LOT", "organizacao": "TEST"}, "cliente": {"nome": "TEST CLI"},
                                  "resultado": {"valor_final": 1, "entrada": {"total": 0}}, "documentos": [], "created_at": "2026-01-01T00:00:00+00:00",
                                  "assinaturas": [{"papel": "cliente", "rotulo": "Cliente", "nome": "TEST CLI", "token": tok}]})
        FAKE["propostas"].append(pid)
        img = "data:image/png;base64," + base64.b64encode(png()).decode()
        r = requests.post(f"{API}/public/assinatura/{tok}", json={"imagem": img, "aceite": True})
        assert r.status_code == 200, r.text
        ns = list(mdb.notifications.find({"event": "contrato.assinado", "link": f"/propostas/{pid}"}, {"_id": 0, "user_id": 1}))
        assert ns and {mdb.users.find_one({"id": n["user_id"]})["imobiliaria_id"] for n in ns} == {"luh"}

    def test_public_orc_aberto_alfa(self):
        alfa_uid = mdb.users.find_one({"email": ALFA_ADMIN["email"]})["id"]
        oid, lid, tok = "TEST_orc_" + uuid.uuid4().hex[:6], "TEST_ol_" + uuid.uuid4().hex[:6], "TESTot" + uuid.uuid4().hex
        mdb.orcamentos.insert_one({"id": oid, "imobiliaria_id": ALFA, "cliente_nome": "TEST CLI", "numero": 999001, "validade": "2099-01-01", "status": "valido",
                                   "corretor_id": alfa_uid, "loteamento_nome": "TEST LOT", "quadra": "1", "lote": "1"})
        mdb.orc_links.insert_one({"id": lid, "token": tok, "orcamento_id": oid, "qtd": 0, "alerta_nao_aberto": False, "created_at": "2026-01-01T00:00:00+00:00",
                                  "canal": "whatsapp", "corretor_id": alfa_uid, "enviado_por_id": alfa_uid, "enviado_por_role": "ADMIN", "primeira": None})
        FAKE["orcamentos"].append(oid); FAKE["orc_links"].append(lid)
        assert requests.get(f"{API}/public/orc/{tok}").status_code == 200
        r = requests.post(f"{API}/public/orc/{tok}/aberto", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/120"})
        assert r.status_code == 200 and r.json().get("contado") is True, r.text
        n = mdb.notifications.find_one({"event": "orcamento.aberto", "link": f"/orcamentos/{oid}"})
        assert n and n["user_id"] == alfa_uid
        assert mdb.activities.find_one({"event": "orcamento.aberto", "link": f"/orcamentos/{oid}"})["imobiliaria_id"] == ALFA
        assert mdb.orcamentos.find_one({"id": oid})["envio"]["status"] == "aberto"

    def test_public_loteamento_alfa(self, alfa):
        lot = alfa.post(f"{API}/loteamentos", json={"nome": "TEST_LOT_PUB"}).json()["id"]
        pl = requests.get(f"{API}/public/loteamentos/{lot}")
        assert pl.status_code == 200, pl.text[:200]
        print("public lot alfa", str(pl.json())[:200])

    def test_public_context_not_leaking(self):
        # after a public request of ALFA, a fresh public request without record must use LUH
        c = requests.get(f"{API}/public/contato").json()
        assert "ALFA" not in str(c).upper()


# --- FIX: signup rate limit by X-Forwarded-For with window
class TestRateLimit:
    def test_xff_identifier(self):
        ip = f"203.0.113.{uuid.uuid4().int % 250}"
        bad = {"nome": "TEST X", "email": "x@x.com", "resp_nome": "A", "resp_email": "bad", "resp_whatsapp": "1", "senha": "Senha1234"}
        codes = [requests.post(f"{API}/public/imobiliarias/cadastro", json=bad, headers={"X-Forwarded-For": ip}).status_code for _ in range(6)]
        print("codes", codes, [a["identifier"] for a in mdb.login_attempts.find({"identifier": {"$regex": "^cad_imob:"}})])
        assert codes[:5] == [400] * 5 and codes[5] == 429
        # another IP not blocked
        ip2 = f"198.51.100.{uuid.uuid4().int % 250}"
        assert requests.post(f"{API}/public/imobiliarias/cadastro", json=bad, headers={"X-Forwarded-For": ip2}).status_code == 400

    def test_window_resets(self):
        ip = f"192.0.2.{uuid.uuid4().int % 250}"
        mdb.login_attempts.insert_one({"identifier": f"cad_imob:{ip}", "count": 5, "locked_until": "2020-01-01T00:00:00+00:00"})
        bad = {"nome": "TEST X", "email": "x@x.com", "resp_nome": "A", "resp_email": "bad", "resp_whatsapp": "1", "senha": "Senha1234"}
        assert requests.post(f"{API}/public/imobiliarias/cadastro", json=bad, headers={"X-Forwarded-For": ip}).status_code == 400
        a = mdb.login_attempts.find_one({"identifier": f"cad_imob:{ip}"})
        assert a["count"] == 1 and a["locked_until"] > "2026"


# --- FIX: links_tick skips orc_links of other agencies
class TestLinksTick:
    def test_links_tick_other_agency(self):
        oid, lid = "TEST_orc_" + uuid.uuid4().hex[:6], "TEST_ol_" + uuid.uuid4().hex[:6]
        mdb.orcamentos.insert_one({"id": oid, "imobiliaria_id": BETA, "cliente_nome": "TEST", "numero": 999002, "validade": "2099-01-01", "status": "valido"})
        mdb.orc_links.insert_one({"id": lid, "orcamento_id": oid, "qtd": 0, "alerta_nao_aberto": False, "created_at": "2020-01-01T00:00:00+00:00", "canal": "whatsapp",
                                  "corretor_id": "TEST_nobody"})
        FAKE["orcamentos"].append(oid); FAKE["orc_links"].append(lid)
        import sys
        sys.path.insert(0, "/app/backend")
        import tenant
        import routes_crm

        async def run():
            tok = tenant.definir(ALFA)
            try:
                await routes_crm.links_tick()
            finally:
                tenant._atual.reset(tok)
        asyncio.run(run())
        assert mdb.orc_links.find_one({"id": lid})["alerta_nao_aberto"] is False


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for uid in FAKE["users"]:
        mdb.users.delete_one({"id": uid, "email": {"$regex": "^TEST_"}})
        mdb.sessions.delete_many({"user_id": uid}); mdb.webauthn_credentials.delete_many({"user_id": uid}); mdb.push_subs.delete_many({"user_id": uid})
        mdb.audit.delete_many({"entity_id": uid})
    for pid in FAKE["propostas"]:
        p = mdb.propostas.find_one({"id": pid}) or {}
        for a in p.get("assinaturas", []):
            if a.get("file_id"):
                mdb.files.delete_one({"id": a["file_id"]})
        mdb.propostas.delete_one({"id": pid})
        mdb.audit.delete_many({"entity_id": pid})
        ns = [n["id"] for n in mdb.notifications.find({"link": f"/propostas/{pid}"})]
        mdb.notifications.delete_many({"id": {"$in": ns}}); mdb.push_fila.delete_many({"notif_id": {"$in": ns}})
        mdb.activities.delete_many({"link": f"/propostas/{pid}"})
    for aid in FAKE["autocad"]:
        a = mdb.autocadastros.find_one({"id": aid}) or {}
        for d in a.get("documentos", []):
            mdb.files.delete_one({"id": d["id"]})
        mdb.autocadastros.delete_one({"id": aid})
        mdb.audit.delete_many({"entity_id": aid})
    for oid in FAKE["orcamentos"]:
        ns = [n["id"] for n in mdb.notifications.find({"link": f"/orcamentos/{oid}"})]
        mdb.notifications.delete_many({"id": {"$in": ns}}); mdb.push_fila.delete_many({"notif_id": {"$in": ns}})
        mdb.activities.delete_many({"link": f"/orcamentos/{oid}"})
    mdb.orc_links.delete_many({"id": {"$in": FAKE["orc_links"]}})
    mdb.orcamentos.delete_many({"id": {"$in": FAKE["orcamentos"]}})
    mdb.login_attempts.delete_many({"identifier": {"$regex": "^cad_imob:"}})
