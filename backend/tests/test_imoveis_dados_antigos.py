# Regressão: imóveis em formato antigo/incompleto não podem derrubar a lista nem a ficha (erro 500 em produção)
import asyncio
import os

import pytest
import requests
from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
ADM = "673fbd3e-eb8b-4a34-b3ba-bad4cccaa75a"
IDS = [f"test-old-{n}" for n in range(1, 5)]


def _db():
    return AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


async def _seed(sem_divisao):
    db = _db()
    bk = await db.settings.find_one({"id": "divisao_comissao"}, {"_id": 0})
    if sem_divisao:
        await db.settings.delete_one({"id": "divisao_comissao"})
    base = {"captador_id": ADM, "captador_nome": "Administrador LUH", "publicacao": "aprovado", "status": "disponivel", "created_at": "2026-10-01T10:00:00+00:00", "tipo": "Casa"}
    await db.imoveis.delete_many({"id": {"$in": IDS}})
    await db.imoveis.insert_many([
        {**base, "id": IDS[0], "titulo": "TEST OLD 1", "comissao": {"captador_pct": 30, "vendedor_pct": 40, "imobiliaria_pct": 30, "modo": "pct", "valor": 5},
         "situacao": {"tipo": "quitado", "valor_venda": 350000}, "proprietarios": [{"pessoa_id": "x", "nome": "FULANO"}], "endereco": {"cidade": "Brasília"}},
        {**base, "id": IDS[1], "titulo": "TEST OLD 2", "comissao": None, "situacao": None, "proprietarios": [{"nome": "SEM ID"}], "endereco": None, "tipo": None},
        {**base, "id": IDS[2], "titulo": "TEST OLD 3", "comissao": {"valor": "5,5", "personalizada": True, "divisao": None}, "situacao": {"tipo": "agio", "valor_agio": "R$ 50.000,00", "saldo_devedor": ""}, "proprietarios": None},
        {**base, "id": IDS[3], "titulo": "TEST OLD 4", "comissao": {"captador_pct": "30", "valor": ""}, "situacao": {"valor_venda": "300000.00"}, "proprietarios": [{"pessoa_id": None, "pct": None}]},
    ])
    return bk


async def _clean(bk):
    db = _db()
    await db.imoveis.delete_many({"id": {"$in": IDS}})
    if bk:
        await db.settings.replace_one({"id": "divisao_comissao"}, bk, upsert=True)


@pytest.fixture(params=[True, False], ids=["sem_divisao_cfg", "com_divisao_cfg"])
def dados(request):
    bk = asyncio.run(_seed(request.param))
    yield
    asyncio.run(_clean(bk))


@pytest.fixture(scope="module")
def adm():
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def test_lista_e_ficha(adm, dados):
    for esc in ("carteira", "meus", "aprovar"):
        assert adm.get(f"{BASE}/imoveis", params={"escopo": esc}).status_code == 200
    for i in IDS:
        r = adm.get(f"{BASE}/imoveis/{i}")
        assert r.status_code == 200, r.text
        assert isinstance(r.json()["comissao_calc"]["partes"], list)
