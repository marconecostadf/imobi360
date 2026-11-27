# Iter118: ENVIAR LINK DO AUTOCADASTRO (canal whatsapp|copiar, enviado_para, aberto_em, public form, expired link)
import os
import time
import asyncio
from urllib.parse import unquote
import pytest
import requests
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
CREATED = []


def mongo(fn):
    async def run():
        c = AsyncIOMotorClient(os.environ["MONGO_URL"])
        try:
            return await fn(c[os.environ["DB_NAME"]])
        finally:
            c.close()
    return asyncio.get_event_loop().run_until_complete(run()) if False else asyncio.run(run())


@pytest.fixture(scope="module")
def s():
    r = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    ss = requests.Session()
    ss.headers["Authorization"] = f"Bearer {r.json()['token']}"
    yield ss
    if CREATED:
        mongo(lambda db: db.autocadastros.delete_many({"id": {"$in": CREATED}}))
        mongo(lambda db: db.notifications.delete_many({"link": {"$in": [f"/autocadastro/{i}" for i in CREATED]}}))


def token_of(aid):
    return mongo(lambda db: db.autocadastros.find_one({"id": aid}, {"_id": 0}))


class TestValidation:
    def test_nome_vazio_copiar(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "", "canal": "copiar"})
        assert r.status_code == 400

    def test_whatsapp_sem_telefone(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_X", "canal": "whatsapp", "telefone": ""})
        assert r.status_code == 400

    def test_canal_invalido(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_X", "canal": "sms", "telefone": "61999998888"})
        assert r.status_code == 400
        assert "Canal" in r.json()["detail"]

    def test_copiar_com_tel_invalido(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_X", "canal": "copiar", "telefone": "123"})
        assert r.status_code == 400

    def test_default_canal_whatsapp(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 Default", "telefone": "61999998888"})
        assert r.status_code == 200, r.text
        CREATED.append(r.json()["id"])
        assert token_of(r.json()["id"])["canal"] == "whatsapp"

    def test_no_auth(self):
        r = requests.post(f"{API}/autocadastros", json={"nome": "TEST_X", "canal": "copiar"})
        assert r.status_code in (401, 403)


class TestFlow:
    def test_copiar_sem_telefone(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 Copiar", "canal": "copiar"})
        assert r.status_code == 200, r.text
        d = r.json()
        CREATED.append(d["id"])
        assert d["whatsapp_url"] is None
        assert "/cadastro/" in d["link"] or "cadastro" in d["link"]
        rec = token_of(d["id"])
        assert rec["canal"] == "copiar" and rec["enviado_para"] == "" and rec["status"] == "enviado"
        assert rec["corretor_nome"] and rec["created_at"]
        lst = s.get(f"{API}/autocadastros", params={"status": "enviado"}).json()
        it = next(x for x in lst if x["id"] == d["id"])
        assert "token" not in it and it["canal"] == "copiar"

    def test_whatsapp_url(self, s):
        cfg = s.get(f"{API}/config/autocadastro")
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 Whats", "canal": "whatsapp", "telefone": "(61) 99999-8888"})
        assert r.status_code == 200, r.text
        d = r.json()
        CREATED.append(d["id"])
        assert d["whatsapp_url"].startswith("https://wa.me/5561999998888?text=")
        txt = unquote(d["whatsapp_url"].split("text=")[1])
        assert d["link"] in txt
        assert txt == d["mensagem"]
        rec = token_of(d["id"])
        assert rec["enviado_para"] == "61999998888" and rec["canal"] == "whatsapp"
        if cfg.status_code == 200:
            dias = cfg.json().get("validade_dias")
            print("validade_dias", dias, "expires", d["expires_at"])

    def test_whatsapp_internacional(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 PT", "canal": "whatsapp", "telefone": "+351 912 345 678"})
        assert r.status_code == 200, r.text
        CREATED.append(r.json()["id"])
        assert r.json()["whatsapp_url"].startswith("https://wa.me/351912345678?text=")

    def test_public_open_and_submit(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 Publico", "canal": "copiar"})
        aid = r.json()["id"]
        CREATED.append(aid)
        tok = token_of(aid)["token"]
        g = requests.get(f"{API}/public/autocadastro/{tok}")
        assert g.status_code == 200, g.text
        assert g.json()["prefill"]["nome"] == "TEST_118 Publico"
        it = next(x for x in s.get(f"{API}/autocadastros", params={"status": "enviado"}).json() if x["id"] == aid)
        assert it.get("aberto_em")
        body = {"dados": {"nome": "TEST_118 Publico", "doc_numero": "529.982.247-25", "data_nascimento": "1990-01-01", "whatsapp": "61988887777", "estado_civil": "Solteiro(a)"}, "aceite_lgpd": True}
        # too fast -> anti-bot
        p = requests.post(f"{API}/public/autocadastro/{tok}", json=body)
        assert p.status_code == 400
        # honeypot
        time.sleep(6)
        p = requests.post(f"{API}/public/autocadastro/{tok}", json={**body, "site": "x"})
        assert p.status_code == 400
        p = requests.post(f"{API}/public/autocadastro/{tok}", json=body)
        assert p.status_code == 200, p.text
        it = next(x for x in s.get(f"{API}/autocadastros", params={"status": "recebido"}).json() if x["id"] == aid)
        assert it["status"] == "recebido" and it.get("recebido_em")
        # link now consumed
        assert requests.get(f"{API}/public/autocadastro/{tok}").status_code == 410

    def test_expirado(self, s):
        r = s.post(f"{API}/autocadastros", json={"nome": "TEST_118 Expirado", "canal": "copiar"})
        aid = r.json()["id"]
        CREATED.append(aid)
        tok = token_of(aid)["token"]
        mongo(lambda db: db.autocadastros.update_one({"id": aid}, {"$set": {"expires_at": "2020-01-01T00:00:00+00:00"}}))
        g = requests.get(f"{API}/public/autocadastro/{tok}")
        assert g.status_code == 410
        assert g.json()["detail"] == "Link expirado – fale com seu corretor"
        it = next(x for x in s.get(f"{API}/autocadastros").json() if x["id"] == aid)
        assert it["status"] == "expirado"

    def test_invalid_token(self):
        assert requests.get(f"{API}/public/autocadastro/naoexiste123").status_code == 410
