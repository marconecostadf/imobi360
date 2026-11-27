# ETAPA 8 – LGPD + Backup: live API checks (admin + non-admin 403), masked CPF list, access log on GET person, aceite required
import os, re, sys, uuid, asyncio
import pytest, requests

sys.path.insert(0, "/app/backend")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
BASE_URL = BASE_URL.rstrip("/")
API = f"{BASE_URL}/api"


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True}, timeout=30)
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


@pytest.fixture(scope="module")
def adm():
    return _login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module", params=["CORRETOR", "DIRETOR", "GERENTE_ADM"])
def corretor(request):
    # TEST corretor inserted directly (teste=True), removed afterwards by id
    from motor.motor_asyncio import AsyncIOMotorClient
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
    import bcrypt
    uid = "TEST_E8API_" + uuid.uuid4().hex[:6]
    email = f"{uid.lower()}@example.invalid"
    doc = {"id": uid, "email": email, "name": "TEST_E8 " + request.param, "role": request.param, "cpf": "52998224725", "birth_date": "1990-01-01", "phone": "+5562999990000",
           "endereco": {"cep": "74000000", "logradouro": "Rua T", "numero": "1", "bairro": "B", "cidade": "Goiania", "uf": "GO"}, "creci": "123", "produto": {"modo": "todos", "itens": []},
           "perfil_atendimento": "ambos", "pix": {"chave": "x@example.invalid"}, "termos_aceitos_em": "2026-01-01T00:00:00+00:00", "active": True, "pending": False, "cadastro_completo": True,
           "must_change_password": False, "teste": True, "password_hash": bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode(), "permissions_override": None}

    async def ins():
        import server  # noqa: F401
        from termos_padrao import versao_atual
        doc["termos_versao_aceita"] = await versao_atual()
        c = AsyncIOMotorClient(os.environ["MONGO_URL"]); await c[os.environ["DB_NAME"]].users.insert_one(doc)

    async def rm():
        c = AsyncIOMotorClient(os.environ["MONGO_URL"]); d = c[os.environ["DB_NAME"]]
        await d.users.delete_one({"id": uid}); await d.sessions.delete_many({"user_id": uid}); await d.acessos_sensiveis.delete_many({"user_id": uid}); await d.notifications.delete_many({"user_id": uid}); await d.push_fila.delete_many({"user_id": uid})
    asyncio.run(ins())
    try:
        yield _login(email, "Teste@123"), request.param
    finally:
        asyncio.run(rm())


class TestBackupLgpdAdmin:
    def test_backup_list(self, adm):
        r = adm.get(f"{API}/backup"); assert r.status_code == 200
        d = r.json(); assert isinstance(d["backups"], list) and "config" in d and "-backups/" in d["local"]
        assert d["config"]["retencao_dias"] == 30
        if d["backups"]:
            b = d["backups"][0]; assert "status" in b and "em" in b

    def test_lgpd_acessos(self, adm):
        r = adm.get(f"{API}/lgpd/acessos"); assert r.status_code == 200
        assert isinstance(r.json()["items"], list) and isinstance(r.json()["total"], int)

    def test_lgpd_csv(self, adm):
        r = adm.get(f"{API}/lgpd/acessos.csv"); assert r.status_code == 200
        assert "text/csv" in r.headers["content-type"] and "Data/hora;Usuário" in r.text

    def test_lgpd_texto(self, adm):
        r = adm.get(f"{API}/lgpd/texto"); assert r.status_code == 200
        assert "LGPD" in r.json()["texto"] and "[nome da imobiliária]" not in r.json()["texto"]

    def test_people_masked_and_get_logs(self, adm):
        r = adm.get(f"{API}/people"); assert r.status_code == 200
        items = r.json()
        with_doc = [p for p in items if p.get("doc_numero")]
        assert all(re.match(r"^(\*\*\*\.\d{3}\.\d{3}-\*\*|\*\*\.\*\*\*\.\d{3}/\d{4}-\*\*)$", p["doc_numero"]) for p in with_doc), [p["doc_numero"] for p in with_doc][:5]
        assert all("rg" not in p for p in items)
        if not with_doc:
            pytest.skip("no people with doc")
        pid = with_doc[0]["id"]
        g = adm.get(f"{API}/people/{pid}"); assert g.status_code == 200
        assert re.fullmatch(r"\d{11}|\d{14}", g.json()["doc_numero"])
        a = adm.get(f"{API}/lgpd/acessos", params={"registro_id": pid, "acao": "visualizou"}).json()
        assert a["total"] >= 1 and a["items"][0]["user_nome"] and a["items"][0]["registro_tipo"] == "pessoa"

    def test_create_person_without_aceite_400(self, adm):
        r = adm.post(f"{API}/people", json={"nome": "TEST_E8 SEM ACEITE", "tipos": ["cliente"], "doc_numero": "52998224725"})
        assert r.status_code == 400 and "LGPD" in r.text

    def test_backup_config_validation(self, adm):
        r = adm.put(f"{API}/backup/config", json={"hora": "25:00", "retencao_dias": 30}); assert r.status_code == 400


class TestNonAdmin403:
    # CORRETOR/DIRETOR -> 403. GERENTE_ADM is mapped to role ADMIN in get_current_user ("pode tudo" by spec) -> allowed (GET only, nothing written)
    @pytest.mark.parametrize("path", ["/backup", "/lgpd/acessos", "/lgpd/acessos.csv", "/lgpd/pedidos"])
    def test_get_403(self, corretor, path):
        s, role = corretor
        assert s.get(f"{API}{path}").status_code == (200 if role == "GERENTE_ADM" else 403)

    @pytest.mark.parametrize("path", ["/backup/agora", "/backup/restaurar-teste"])
    def test_post_403(self, corretor, path):
        s, role = corretor
        if role == "GERENTE_ADM":
            pytest.skip("GERENTE_ADM allowed by design; avoid extra real backup")
        assert s.post(f"{API}{path}").status_code == 403

    def test_put_texto_403(self, corretor):
        s, role = corretor
        r = s.put(f"{API}/lgpd/texto", json={"texto_aceite": "x"})  # short text: never saved even if allowed
        assert r.status_code == (400 if role in ("GERENTE_ADM", "DIRETOR") else 403)  # Etapa 8: Diretor = Gerente Adm. nos parâmetros

    def test_texto_readable(self, corretor):
        assert corretor[0].get(f"{API}/lgpd/texto").status_code == 200
