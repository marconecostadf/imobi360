# PWA Etapa 3: WhatsApp preference (PUT /api/me/whatsapp-pref) + corretor session rule (computador + celular) with a TEST corretor
import os, asyncio, sys
import pytest, requests
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/") + "/api"
UID, EMAIL, PWD = "TEST_ITER134_PYCOR", "test_iter134_pycor@x.com", "Teste@1234"
WIN = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
AND1 = "Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
AND2 = "Mozilla/5.0 (Linux; Android 13; moto g84) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"


async def _db(acao):
    from motor.motor_asyncio import AsyncIOMotorClient
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    if acao == "create":
        from core import hash_password
        s = await db.settings.find_one({"id": "sobre", "imobiliaria_id": "luh"}, {"_id": 0, "termos_versao": 1}) or await db.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}
        await db.users.update_one({"id": UID}, {"$set": {"id": UID, "email": EMAIL, "name": "TEST PyCorretor Iter134", "role": "CORRETOR", "active": True, "pending": False,
                                                         "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PWD), "teste": True,
                                                         "imobiliaria_id": "luh", "termos_versao_aceita": s.get("termos_versao"), "produto": {"modo": "todos", "itens": []},
                                                         "whatsapp_pref": {"celular": "auto", "computador": "web"}}}, upsert=True)
    else:
        for c, f in (("users", {"id": UID, "teste": True}), ("sessions", {"user_id": UID}), ("sessoes_hist", {"user_id": UID}), ("notifications", {"user_id": UID}), ("push_fila", {"user_id": UID})):
            await db[c].delete_many(f)


@pytest.fixture(scope="module", autouse=True)
def corretor():
    asyncio.run(_db("create"))
    yield
    asyncio.run(_db("delete"))


def login(ua, forcar=False):
    return requests.post(f"{BASE_URL}/auth/login", json={"email": EMAIL, "password": PWD, "forcar": forcar}, headers={"User-Agent": ua})


def me(tok):
    return requests.get(f"{BASE_URL}/auth/me", headers={"Authorization": f"Bearer {tok}"})


class TestSessaoEPref:
    def test_session_rule_and_pref(self):
        w = login(WIN); assert w.status_code == 200, w.text
        a = login(AND1); assert a.status_code == 200, a.text
        tw, ta = w.json()["token"], a.json()["token"]
        assert me(tw).status_code == 200 and me(ta).status_code == 200
        b = login(AND2)
        assert b.status_code == 409 and b.json()["detail"]["code"] == "sessao_ativa"
        assert me(tw).status_code == 200 and me(ta).status_code == 200
        h = {"Authorization": f"Bearer {ta}"}
        assert requests.put(f"{BASE_URL}/me/whatsapp-pref", json={"celular": "xyz"}, headers=h).status_code == 400
        r = requests.put(f"{BASE_URL}/me/whatsapp-pref", json={"celular": "business", "computador": "web"}, headers=h)
        assert r.status_code == 200 and r.json()["celular"] == "business" and r.json()["computador"] == "web"
        assert me(ta).json().get("whatsapp_pref", {}).get("celular") == "business"
        c = login(AND2, forcar=True); assert c.status_code == 200
        assert me(ta).status_code == 401  # old celular dropped
        assert me(tw).status_code == 200  # computador kept
