# Iter45: Remetente (primeiro nome + cargo), aviso crítico de autocadastro recebido, lembrete 24h + gerente
import os
import sys
import time
import uuid
import random
import asyncio
from datetime import datetime, timezone, timedelta
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
PW = "Teste@123"
C = {"users": [], "autos": [], "leads": [], "people": []}


def gen_cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def _hash(p):
    import bcrypt
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def _mk_user(key, name, role, sup=None, genero=None):
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_i45{key}_{SUF}@x.com", "name": name, "role": role, "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": _hash(PW), "superior_id": sup, "produto": {"modo": "todos", "itens": []},
                          "permissions_override": None, "genero": genero, "phone": "11999990000", "cpf": gen_cpf(),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    C["users"].append(uid)
    return uid


def _login(email, pw=PW):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return s, r.json()


@pytest.fixture(scope="module")
def ctx():
    ger = _mk_user("ger", f"TEST_GERALDO GER{SUF}", "GERENTE")
    cor = _mk_user("cor", "TEST_DIONELIA SILVA", "CORRETOR", ger, "F")
    gadm = _mk_user("gadm", f"TEST_GADM ADM{SUF}", "GERENTE_ADM")
    adm, _ = _login("admin@luhimoveis.com.br", "Admin@123")
    g, gl = _login(f"test_i45ger_{SUF}@x.com")
    c, cl = _login(f"test_i45cor_{SUF}@x.com")
    ga, gal = _login(f"test_i45gadm_{SUF}@x.com")
    cfg0 = mdb.settings.find_one({"id": "autocadastro"}, {"_id": 0})
    yield {"ger": ger, "cor": cor, "gadm": gadm, "adm": adm, "g": g, "c": c, "ga": ga, "logins": {"g": gl, "c": cl, "ga": gal}}
    # restore config
    if cfg0 is None:
        mdb.settings.delete_one({"id": "autocadastro"})
    else:
        mdb.settings.replace_one({"id": "autocadastro"}, cfg0)
    ids = C["users"]
    autos = list(mdb.autocadastros.find({"$or": [{"id": {"$in": C["autos"]}}, {"corretor_id": {"$in": ids}}]}, {"_id": 0, "id": 1, "pessoa_id": 1, "lead_id": 1}))
    aids = [a["id"] for a in autos]
    pids = C["people"] + [a["pessoa_id"] for a in autos if a.get("pessoa_id")]
    lids = C["leads"] + [a["lead_id"] for a in autos if a.get("lead_id")]
    mdb.files.delete_many({"$or": [{"owner_id": {"$in": ids}}, {"uploaded_by": {"$in": ids}}]})
    mdb.autocadastros.delete_many({"id": {"$in": aids}})
    mdb.people.delete_many({"id": {"$in": pids}})
    mdb.leads.delete_many({"id": {"$in": lids}})
    for col in ("notifications", "push_fila", "sessions", "push_subs", "push_relay_devices"):
        mdb[col].delete_many({"user_id": {"$in": ids}})
    mdb.activities.delete_many({"$or": [{"actor_id": {"$in": ids}}, {"link": {"$in": [f"/autocadastro/{a}" for a in aids]}}]})
    mdb.notifications.delete_many({"$or": [{"title": {"$regex": SUF}}, {"message": {"$regex": SUF}}, {"link": {"$regex": "|".join(lids + aids) or "^$NONE"}}]})
    mdb.push_fila.delete_many({"$or": [{"title": {"$regex": SUF}}, {"message": {"$regex": SUF}}]})
    mdb.activities.delete_many({"$or": [{"title": {"$regex": SUF}}, {"message": {"$regex": SUF}}]})
    mdb.audit_logs.delete_many({"user_id": {"$in": ids}}) if "audit_logs" in mdb.list_collection_names() else None
    mdb.users.delete_many({"id": {"$in": ids}})


# ---------- perfil / cargo ----------
class TestCargo:
    def test_login_and_me_have_primeiro_nome_cargo(self, ctx):
        u = ctx["logins"]["c"]["user"]
        assert u["primeiro_nome"] == "Test_dionelia"
        assert u["cargo"] == "Corretora"
        me = ctx["c"].get(f"{API}/auth/me").json()
        assert me["primeiro_nome"] == "Test_dionelia" and me["cargo"] == "Corretora"
        assert ctx["g"].get(f"{API}/auth/me").json()["cargo"] == "Gerente"
        assert ctx["ga"].get(f"{API}/auth/me").json()["cargo"] == "Gerente Administrativo(a)"

    def test_profile_genero_changes_cargo(self, ctx):
        c = ctx["c"]
        assert c.put(f"{API}/me/profile", json={"phone": "11999990000", "genero": "X"}).status_code == 400
        assert c.put(f"{API}/me/profile", json={"phone": "11999990000", "genero": "M"}).status_code == 200
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretor"
        assert c.put(f"{API}/me/profile", json={"phone": "11999990000", "genero": ""}).status_code == 200
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretor(a)"
        assert c.put(f"{API}/me/profile", json={"phone": "11999990000", "genero": "F"}).status_code == 200
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretora"
        # phone only keeps genero
        assert c.put(f"{API}/me/profile", json={"phone": "11999990000"}).status_code == 200
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretora"

    def test_put_users_accepts_genero(self, ctx):
        u = mdb.users.find_one({"id": ctx["ger"]}, {"_id": 0})
        body = {"name": u["name"], "cpf": u["cpf"], "phone": "11999990000", "email": u["email"], "role": "GERENTE", "active": True, "genero": "Z"}
        assert ctx["adm"].put(f"{API}/users/{ctx['ger']}", json=body).status_code == 400
        body["genero"] = "F"
        r = ctx["adm"].put(f"{API}/users/{ctx['ger']}", json=body)
        assert r.status_code == 200, r.text
        assert mdb.users.find_one({"id": ctx["ger"]})["genero"] == "F"
        assert ctx["g"].get(f"{API}/auth/me").json()["cargo"] == "Gerente"
        body["genero"] = ""
        assert ctx["adm"].put(f"{API}/users/{ctx['ger']}", json=body).status_code == 200
        assert mdb.users.find_one({"id": ctx["ger"]})["genero"] is None


# ---------- link de autocadastro ----------
class TestLink:
    def test_cfg_lembrete_horas(self, ctx):
        cfg = ctx["adm"].get(f"{API}/config/autocadastro").json()
        assert cfg["lembrete_horas"] == 24 or isinstance(cfg["lembrete_horas"], int)
        assert "{PRIMEIRO_NOME_USUARIO}" in cfg["mensagem"] and "{CARGO_USUARIO}" in cfg["mensagem"]
        for bad in (0, 241):
            assert ctx["adm"].put(f"{API}/config/autocadastro", json={**cfg, "lembrete_horas": bad}).status_code == 400
        r = ctx["adm"].put(f"{API}/config/autocadastro", json={**cfg, "lembrete_horas": 12})
        assert r.status_code == 200
        assert ctx["adm"].get(f"{API}/config/autocadastro").json()["lembrete_horas"] == 12
        ctx["adm"].put(f"{API}/config/autocadastro", json=cfg)

    def test_msg_corretora(self, ctx):
        r = ctx["c"].post(f"{API}/autocadastros", json={"nome": "TEST_CARLOS CLIENTE", "telefone": "11988887777"})
        assert r.status_code == 200, r.text
        C["autos"].append(r.json()["id"])
        m = r.json()["mensagem"]
        assert m.startswith("Olá, Test_carlos! Sou Test_dionelia, Corretora da LUH Imóveis. Para agilizar"), m
        assert "{" not in m

    def test_msg_gerente_e_gadm(self, ctx):
        r = ctx["g"].post(f"{API}/autocadastros", json={"nome": "TEST_ANA", "telefone": "11988887777"})
        assert r.status_code == 200, r.text
        C["autos"].append(r.json()["id"])
        assert f"Sou Test_geraldo, Gerente da LUH Imóveis" in r.json()["mensagem"]
        r = ctx["ga"].post(f"{API}/autocadastros", json={"nome": "TEST_BIA", "telefone": "11988887777"})
        assert r.status_code == 200, r.text
        C["autos"].append(r.json()["id"])
        assert "Sou Test_gadm, Gerente Administrativo(a) da LUH Imóveis" in r.json()["mensagem"]


def _pub_submit(tok, nome, cpf):
    g = requests.get(f"{API}/public/autocadastro/{tok}")
    assert g.status_code == 200, g.text
    time.sleep(6)
    dados = {"nome": nome, "doc_numero": cpf, "data_nascimento": "1990-01-01", "whatsapp": "11988887777", "estado_civil": "Solteiro(a)"}
    r = requests.post(f"{API}/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True, "aberto_em": g.json()["aberto_em"]})
    assert r.status_code == 200, r.text
    return dados


class TestAvisoRecebido:
    def test_fluxo_completo(self, ctx):
        c = ctx["c"]
        # push_off 'leads' must not silence a critical notification
        assert c.put(f"{API}/me/notif-prefs", json={"push_off": ["leads"], "silencio": {}}).status_code == 200
        lr = c.post(f"{API}/leads", json={"nome": f"TEST_LEAD I45 {SUF}", "telefone": "11977776666", "origem": "Outros", "produto_id": (mdb.loteamentos.find_one({}, {"_id": 0, "id": 1}) or {}).get("id", "")})
        lead_id = lr.json().get("id") if lr.status_code in (200, 201) else None
        if lead_id:
            C["leads"].append(lead_id)
            r = c.post(f"{API}/autocadastros", json={"lead_id": lead_id})
        else:
            print("lead create failed:", lr.status_code, lr.text[:200])
            r = c.post(f"{API}/autocadastros", json={"nome": "TEST_LEAD", "telefone": "11977776666"})
        assert r.status_code == 200, r.text
        aid = r.json()["id"]
        C["autos"].append(aid)
        tok = mdb.autocadastros.find_one({"id": aid})["token"]
        nome = f"TEST_JOAO CLIENTE {SUF}"
        dados = _pub_submit(tok, nome, gen_cpf())
        time.sleep(4)
        n = mdb.notifications.find_one({"user_id": ctx["cor"], "event": "autocadastro.recebido"}, {"_id": 0}, sort=[("created_at", -1)])
        assert n, "no notification"
        assert n["title"] == f"{nome.upper()} finalizou o cadastro – confira e valide"
        assert n["critico"] is True and n["link"] == f"/autocadastro/{aid}"
        assert n.get("push_status") != "desativado_pelo_usuario", n.get("push_status")
        print("push_status:", n.get("push_status"))
        # bell feed
        feed = c.get(f"{API}/notifications").json()
        items = feed if isinstance(feed, list) else feed.get("items", [])
        assert any(x.get("link") == f"/autocadastro/{aid}" for x in items)
        # avisos importantes
        av = c.get(f"{API}/avisos-importantes").json()
        av = av if isinstance(av, list) else av.get("itens") or av.get("items") or []
        mine = [x for x in av if x["id"] == f"autocadastro_{aid}"]
        assert mine and "finalizou o cadastro" in mine[0]["titulo" if "titulo" in mine[0] else "title"]
        # historico
        a = mdb.autocadastros.find_one({"id": aid})
        assert any("finalizou o cadastro" in h["descricao"] for h in a["historico"])
        assert any("avisado" in h["descricao"] for h in a["historico"])
        if lead_id:
            ld = mdb.leads.find_one({"id": lead_id})
            assert any("finalizou o cadastro" in (h.get("descricao") or "") for h in ld.get("historico", []))
        # devolver -> aviso disappears
        d = c.post(f"{API}/autocadastros/{aid}/devolver", json={"motivo": "Foto ilegível"})
        assert d.status_code == 200, d.text
        assert "Sou Test_dionelia, Corretora" in requests.utils.unquote(d.json()["whatsapp_url"])
        av = c.get(f"{API}/avisos-importantes").json()
        av = av if isinstance(av, list) else av.get("itens") or av.get("items") or []
        assert not [x for x in av if x["id"] == f"autocadastro_{aid}"]
        # resubmit -> reenviou
        _pub_submit(tok, nome, dados["doc_numero"])
        time.sleep(3)
        ns = list(mdb.notifications.find({"user_id": ctx["cor"], "event": "autocadastro.recebido", "link": f"/autocadastro/{aid}"}, {"_id": 0}))
        assert any(x["title"] == f"{nome.upper()} reenviou o cadastro – confira e valide" for x in ns), [x["title"] for x in ns]
        av = c.get(f"{API}/avisos-importantes").json()
        av = av if isinstance(av, list) else av.get("itens") or av.get("items") or []
        mine = [x for x in av if x["id"] == f"autocadastro_{aid}"]
        assert mine and "reenviou" in str(mine[0])
        ctx["aid_lembrete"] = aid
        ctx["dados"] = dados

    def test_lembrete_job(self, ctx):
        aid = ctx.get("aid_lembrete")
        if not aid:
            pytest.skip("depends on previous")
        old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
        mdb.autocadastros.update_one({"id": aid}, {"$set": {"recebido_em": old}})
        import core
        import routes_rodada2
        import motor.motor_asyncio

        class Stop(BaseException):
            pass

        async def run():
            ndb = motor.motor_asyncio.AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            core.db = ndb
            routes_rodada2.db = ndb
            calls = {"n": 0}
            real = asyncio.sleep

            async def fake(s):
                calls["n"] += 1
                if calls["n"] > 1 and s == 600:
                    raise Stop()
                await real(0)
            routes_rodada2.asyncio.sleep = fake
            try:
                await routes_rodada2.lembrete_auto_job()
            except Stop:
                pass
            finally:
                routes_rodada2.asyncio.sleep = real
            await real(2)
        asyncio.run(run())
        a = mdb.autocadastros.find_one({"id": aid})
        assert a.get("lembrete_em"), "lembrete_em not set"
        assert mdb.notifications.count_documents({"user_id": ctx["cor"], "event": "autocadastro.lembrete", "link": f"/autocadastro/{aid}"}) == 1
        assert mdb.notifications.count_documents({"user_id": ctx["ger"], "event": "autocadastro.nao_validado", "link": f"/autocadastro/{aid}"}) == 1
        assert any("Lembrete enviado" in h["descricao"] for h in a["historico"])

    def test_validar_remove_aviso(self, ctx):
        aid = ctx.get("aid_lembrete")
        if not aid:
            pytest.skip("depends on previous")
        r = ctx["c"].post(f"{API}/autocadastros/{aid}/validar", json={"dados": ctx["dados"]})
        assert r.status_code == 200, r.text
        C["people"].append(r.json()["pessoa_id"])
        av = ctx["c"].get(f"{API}/avisos-importantes").json()
        av = av if isinstance(av, list) else av.get("itens") or av.get("items") or []
        assert not [x for x in av if x["id"] == f"autocadastro_{aid}"]


# ---------- outros modelos ----------
class TestModelos:
    def test_orcamento_default(self, ctx):
        r = ctx["adm"].get(f"{API}/config/mensagens")
        assert r.status_code == 200
        t = r.json()["orcamento_whatsapp"]
        print("orcamento:", t)
        assert "{PRIMEIRO_NOME_USUARIO}" in t and "{CARGO_USUARIO}" in t

    def test_preview(self, ctx):
        body = {"msg": {"publico": "clientes", "titulo": "Oi {PRIMEIRO_NOME_USUARIO}", "texto": "Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO}"}}
        r = ctx["c"].post(f"{API}/mensagens/preview", json=body)
        assert r.status_code == 200, r.text
        assert r.json()["texto"] == "Sou Test_dionelia, Corretora"

    def test_card(self, ctx):
        lot = mdb.loteamentos.find_one({}, {"_id": 0, "id": 1})
        if not lot:
            pytest.skip("no loteamento")
        r = ctx["c"].get(f"{API}/loteamentos/{lot['id']}/card")
        if r.status_code == 403:
            r = ctx["ga"].get(f"{API}/loteamentos/{lot['id']}/card")
        assert r.status_code == 200, r.text
        m = r.json()["mensagem"]
        print("card:", m[:200])
        assert "{PRIMEIRO_NOME_USUARIO}" not in m and "{CARGO_USUARIO}" not in m
