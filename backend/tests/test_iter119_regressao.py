# ETAPA 1 – Testes de regressão (roleta/escala): API admin, 403 non-admin, isolamento de dados reais, bloqueio da publicação
import os
import sys
import asyncio
import pytest
import requests
from pymongo import MongoClient
from dotenv import dotenv_values

sys.path.insert(0, "/app/backend")
ENVF = dotenv_values("/app/backend/.env")
BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]).rstrip("/")
API = f"{BASE_URL}/api"
MC = MongoClient(ENVF["MONGO_URL"])
MDB = MC[ENVF["DB_NAME"]]
COLS = ["users", "leads", "roletas", "escalas", "plantoes", "plantao_locais"]
FLAG = "/tmp/regressao_forcar_falha"


def login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


class TestRegressaoAdmin:
    def test_rodar_and_isolation(self, adm):
        before = {c: MDB[c].count_documents({}) for c in COLS}
        r = requests.post(f"{API}/regressao/rodar", headers=adm, timeout=280)
        assert r.status_code == 200, r.text
        d = r.json()
        print("total", d["total"], "falhas", d["falhas"], "seg", d.get("segundos"))
        fails = [(g["grupo"], t) for g in d["grupos"] for t in g["testes"] if not t["ok"]]
        assert d["ok"] is True, fails
        assert d["total"] == 136 and d["falhas"] == 0
        assert len(d["grupos"]) == 5
        for g in d["grupos"]:
            assert "log" not in g
            for t in g["testes"]:
                assert set(["nome", "ok"]) <= set(t)
        assert d["origem"] == "manual" and isinstance(d["id"], str)
        after = {c: MDB[c].count_documents({}) for c in COLS}
        assert before == after, (before, after)
        assert not [n for n in MC.list_database_names() if n.endswith("_regressao")]
        # history newest first + detail
        h = requests.get(f"{API}/regressao/execucoes", headers=adm, timeout=30).json()
        assert h[0]["id"] == d["id"]
        assert all(h[i]["data"] >= h[i + 1]["data"] for i in range(len(h) - 1))
        assert all("log" not in g for x in h for g in x["grupos"])
        det = requests.get(f"{API}/regressao/execucoes/{d['id']}", headers=adm, timeout=30)
        assert det.status_code == 200 and det.json()["id"] == d["id"] and det.json()["total"] == 136
        assert requests.get(f"{API}/regressao/execucoes/nao-existe", headers=adm, timeout=30).status_code == 404


class TestRegressaoNonAdmin:
    ROLES = ["CORRETOR", "GERENTE", "GERENTE_ADM", "DIRETOR"]

    @pytest.fixture(scope="class")
    def users(self):
        from core import db, hash_password, new_id, iso
        ids = []

        async def mk():
            for role in self.ROLES:
                uid = "TEST_REG119_" + role
                doc = {"id": uid, "email": f"test_reg119_{role.lower()}@x.com", "name": f"TEST_REG119 {role}", "role": role, "active": True, "pending": False,
                       "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password("Teste@123"),
                       "produto": {"modo": "todos", "itens": []}, "created_at": iso(), "imobiliaria_id": "luh"}
                if role == "GERENTE_ADM":
                    doc["perfil"] = "GERENTE_ADM"
                await db.users.insert_one(doc)
                ids.append(uid)
        loop = asyncio.new_event_loop()
        loop.run_until_complete(mk())
        yield ids
        MDB.users.delete_many({"id": {"$in": ids}})
        MDB.sessions.delete_many({"user_id": {"$in": ids}}) if "sessions" in MDB.list_collection_names() else None

    def test_403(self, users):
        for role in self.ROLES:
            h = login(f"test_reg119_{role.lower()}@x.com", "Teste@123")
            me = requests.get(f"{API}/auth/me", headers=h, timeout=30).json()
            assert "regressao.rodar" not in (me.get("permissions") or []), role
            for m, p in (("post", "/regressao/rodar"), ("get", "/regressao/execucoes"), ("get", "/regressao/execucoes/x")):
                r = getattr(requests, m)(f"{API}{p}", headers=h, timeout=30)
                assert r.status_code == 403, (role, p, r.status_code)


class TestPublicacaoBloqueio:
    def test_block(self, adm):
        numero = requests.get(f"{API}/version", timeout=30).json()
        numero = numero["versao"]
        vid = "TEST_REG_VER2"
        MDB.app_versoes.delete_many({"id": vid})
        MDB.app_versoes.insert_one({"id": vid, "numero": numero, "plataformas": ["web"], "status": "rascunho", "teste": {"status": "ativo"}, "imobiliaria_id": "luh", "avisos": []})
        open(FLAG, "w").close()
        try:
            r = requests.post(f"{API}/app-versoes/{vid}/publicar", headers=adm, timeout=280)
            print(r.status_code, r.text[:400])
            assert r.status_code == 400
            det = r.json()["detail"]
            assert det["code"] == "regressao_falhou" and det["falhas"] and det["execucao_id"]
            assert any("Falha simulada" in f for f in det["falhas"])
            assert MDB.app_versoes.find_one({"id": vid})["status"] == "rascunho"
            h = requests.get(f"{API}/regressao/execucoes", headers=adm, timeout=30).json()
            assert h[0]["id"] == det["execucao_id"] and h[0]["origem"] == "publicacao" and h[0]["ok"] is False
        finally:
            if os.path.exists(FLAG):
                os.remove(FLAG)
            MDB.app_versoes.delete_many({"id": vid})
        assert not [n for n in MC.list_database_names() if n.endswith("_regressao")]
