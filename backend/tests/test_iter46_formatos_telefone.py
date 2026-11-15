# Iter46 (PRÓXIMA RODADA): telefone com país, maiúsculas, sexo/gênero N, data dd/mm/aaaa (autocadastro), parcelas intermediação Botânico até 8x
import os
import sys
import time
import uuid
import random
from datetime import datetime, timezone
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import only_digits, wa_num, cargo_usuario  # noqa: E402

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
PW = "Teste@123"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
C = {"users": [], "autos": [], "leads": [], "people": [], "orcs": []}


def gen_cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def _mk_user(key, name, role, genero=None):
    import bcrypt
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_i46{key}_{SUF}@x.com", "name": name, "role": role, "active": True, "pending": False, "cadastro_completo": True,
                          "must_change_password": False, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "superior_id": None,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "genero": genero, "phone": "11999990000", "cpf": gen_cpf(),
                          "created_at": datetime.now(timezone.utc).isoformat()})
    C["users"].append(uid)
    return uid


def _login(email, pw=PW):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['token']}"})
    return s


@pytest.fixture(scope="module")
def ctx():
    cor = _mk_user("cor", f"TEST_COR46 {SUF}", "CORRETOR", "F")
    adm = _login("admin@luhimoveis.com.br", "Admin@123")
    c = _login(f"test_i46cor_{SUF}@x.com")
    yield {"cor": cor, "adm": adm, "c": c}
    ids = C["users"]
    autos = list(mdb.autocadastros.find({"$or": [{"id": {"$in": C["autos"]}}, {"corretor_id": {"$in": ids}}]}, {"_id": 0, "id": 1, "pessoa_id": 1, "lead_id": 1}))
    aids = [a["id"] for a in autos]
    pids = C["people"] + [a["pessoa_id"] for a in autos if a.get("pessoa_id")]
    lids = C["leads"] + [a["lead_id"] for a in autos if a.get("lead_id")]
    mdb.autocadastros.delete_many({"id": {"$in": aids}})
    mdb.people.delete_many({"id": {"$in": pids}})
    mdb.leads.delete_many({"id": {"$in": lids}})
    for col in ("notifications", "push_fila", "sessions", "push_subs"):
        mdb[col].delete_many({"user_id": {"$in": ids}})
    keys = "|".join(lids + aids + pids) or "^$NONE"
    mdb.notifications.delete_many({"$or": [{"title": {"$regex": SUF, "$options": "i"}}, {"message": {"$regex": SUF, "$options": "i"}}, {"link": {"$regex": keys}}]})
    mdb.push_fila.delete_many({"$or": [{"title": {"$regex": SUF, "$options": "i"}}, {"message": {"$regex": SUF, "$options": "i"}}]})
    mdb.activities.delete_many({"$or": [{"actor_id": {"$in": ids}}, {"message": {"$regex": SUF, "$options": "i"}}, {"link": {"$regex": keys}}]})
    mdb.audit_logs.delete_many({"$or": [{"user_id": {"$in": ids}}, {"entity_id": {"$in": pids + lids}}]})
    mdb.users.delete_many({"id": {"$in": ids}})


# ---------- core helpers ----------
class TestCoreHelpers:
    def test_only_digits(self):
        assert only_digits("+351 912 345 678") == "+351912345678"
        assert only_digits("+55 (71) 98888-7777") == "71988887777"
        assert only_digits("(71) 98888-7777") == "71988887777"
        assert only_digits("") == "" and only_digits(None) == ""

    def test_wa_num(self):
        assert wa_num("+351912345678") == "351912345678"
        assert wa_num("71988887777") == "5571988887777"
        assert wa_num("5571988887777") == "5571988887777"
        assert wa_num("(71) 3333-4444") == "557133334444"
        assert wa_num("+1 415 555 2671") == "14155552671"

    def test_cargo_neutral(self):
        assert cargo_usuario({"role": "CORRETOR", "genero": "N"}) == "Corretor(a)"
        assert cargo_usuario({"role": "CORRETOR", "genero": "F"}) == "Corretora"
        assert cargo_usuario({"role": "CORRETOR", "genero": "M"}) == "Corretor"


# ---------- people uppercase + foreign phone ----------
class TestPeople:
    def test_create_update_uppercase_phone(self, ctx):
        adm = ctx["adm"]
        body = {"nome": f"  test_maria joaquina {SUF} ", "doc_numero": gen_cpf(), "tipos": ["cliente"], "estado_civil": "Casado(a)", "sexo": "N",
                "whatsapp": "+351912345678", "telefone_fixo": "7133334444", "data_nascimento": "1990-05-20",
                "conjuge": {"nome": "test_joao conjuge", "cpf": gen_cpf(), "regime_casamento": "Comunhão parcial de bens", "whatsapp": "+1 4155552671"}}
        r = adm.post(f"{API}/people", json=body)
        assert r.status_code == 200, r.text
        pid = r.json()["id"]
        C["people"].append(pid)
        p = adm.get(f"{API}/people/{pid}").json()
        assert p["nome"] == f"TEST_MARIA JOAQUINA {SUF.upper()}"
        assert p["conjuge"]["nome"] == "TEST_JOAO CONJUGE"
        assert p["whatsapp"] == "+351912345678" and p["telefone_fixo"] == "7133334444" and p["sexo"] == "N"
        body.update(nome="test_maria atualizada", whatsapp="71988887777")
        r = adm.put(f"{API}/people/{pid}", json=body)
        assert r.status_code == 200, r.text
        p = adm.get(f"{API}/people/{pid}").json()
        assert p["nome"] == "TEST_MARIA ATUALIZADA" and p["whatsapp"] == "71988887777"


# ---------- leads uppercase ----------
class TestLeads:
    def test_lead_create_update_upper(self, ctx):
        c, adm = ctx["c"], ctx["adm"]
        prod = c.get(f"{API}/produtos").json()[0]["id"]
        r = c.post(f"{API}/leads", json={"nome": f"test_lead minusculo {SUF}", "telefone": "+351 913 222 111", "produto_id": prod, "origem": "Indicação"})
        assert r.status_code == 200, r.text
        lid = r.json()["id"]
        C["leads"].append(lid)
        ld = c.get(f"{API}/leads/{lid}").json()
        assert ld["nome"] == f"TEST_LEAD MINUSCULO {SUF.upper()}"
        assert ld["telefone"] == "+351913222111", ld["telefone"]
        r = adm.put(f"{API}/leads/{lid}", json={"nome": "test_lead editado", "telefone": "+55 (71) 97777-6666", "produto_id": prod, "origem": ld.get("origem") or ""})
        assert r.status_code == 200, r.text
        ld = adm.get(f"{API}/leads/{lid}").json()
        assert ld["nome"] == "TEST_LEAD EDITADO" and ld["telefone"] == "71977776666"

    def test_br_lead_with_plus55(self, ctx):
        c = ctx["c"]
        prod = c.get(f"{API}/produtos").json()[0]["id"]
        tel = "+55 (71) 9" + "".join(random.choice("0123456789") for _ in range(8))
        r = c.post(f"{API}/leads", json={"nome": f"test_br {SUF}", "telefone": tel, "produto_id": prod})
        assert r.status_code == 200, r.text
        C["leads"].append(r.json()["id"])
        ld = c.get(f"{API}/leads/{r.json()['id']}").json()
        assert len(ld["telefone"]) == 11 and ld["telefone"].startswith("719")


# ---------- autocadastro ----------
def _submit(tok, dados):
    g = requests.get(f"{API}/public/autocadastro/{tok}")
    assert g.status_code == 200, g.text
    time.sleep(6)
    return requests.post(f"{API}/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True, "aberto_em": g.json()["aberto_em"]})


class TestAutocadastro:
    def test_link_foreign_whatsapp_url(self, ctx):
        r = ctx["c"].post(f"{API}/autocadastros", json={"nome": f"TEST_PT {SUF}", "telefone": "+351 912 345 678"})
        assert r.status_code == 200, r.text
        C["autos"].append(r.json()["id"])
        assert r.json()["whatsapp_url"].startswith("https://wa.me/351912345678?"), r.json()["whatsapp_url"]
        a = mdb.autocadastros.find_one({"id": r.json()["id"]})
        assert a["prefill"]["whatsapp"] == "+351912345678"
        r = ctx["c"].post(f"{API}/autocadastros", json={"nome": f"TEST_BR {SUF}", "telefone": "(71) 98888-7777"})
        assert r.status_code == 200
        C["autos"].append(r.json()["id"])
        assert r.json()["whatsapp_url"].startswith("https://wa.me/5571988887777?")

    def test_public_submit_portugal_and_brasil(self, ctx):
        for tel, esperado in (("+351 912 345 678", "+351912345678"), ("+55 (71) 98888-7777", "71988887777")):
            r = ctx["c"].post(f"{API}/autocadastros", json={"nome": f"TEST_AUTO {SUF}", "telefone": "71988887777"})
            assert r.status_code == 200, r.text
            aid = r.json()["id"]
            C["autos"].append(aid)
            tok = mdb.autocadastros.find_one({"id": aid})["token"]
            dados = {"nome": f"test_cliente auto {SUF}", "doc_numero": gen_cpf(), "data_nascimento": "1985-12-31", "sexo": "N", "whatsapp": tel,
                     "estado_civil": "Casado(a)", "regime_casamento": "Comunhão parcial de bens", "recado1_numero": "+34 600 111 222",
                     "conjuge": {"nome": "test_conj auto", "cpf": gen_cpf(), "data_nascimento": "1987-01-02"}}
            r = _submit(tok, dados)
            assert r.status_code == 200, r.text
            a = mdb.autocadastros.find_one({"id": aid})
            d = a["dados"]
            assert d["nome"] == f"TEST_CLIENTE AUTO {SUF.upper()}"
            assert d["whatsapp"] == esperado, d["whatsapp"]
            assert d["conjuge"]["nome"] == "TEST_CONJ AUTO"
            assert d["data_nascimento"] == "1985-12-31" and d["sexo"] == "N"
            print("recado1_numero stored:", d.get("recado1_numero"))


# ---------- genero N ----------
class TestGenero:
    def test_profile_and_users_genero_n(self, ctx):
        c, adm = ctx["c"], ctx["adm"]
        assert c.put(f"{API}/me/profile", json={"phone": "+351912345678", "genero": "N"}).status_code == 200
        me = c.get(f"{API}/auth/me").json()
        assert me["cargo"] == "Corretor(a)"
        print("profile phone stored:", mdb.users.find_one({"id": ctx["cor"]})["phone"])
        u = mdb.users.find_one({"id": ctx["cor"]}, {"_id": 0})
        body = {"name": u["name"], "cpf": u["cpf"], "phone": "11999990000", "email": u["email"], "role": "CORRETOR", "active": True, "genero": "F"}
        r = adm.put(f"{API}/users/{ctx['cor']}", json=body)
        assert r.status_code == 200, r.text
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretora"
        body["genero"] = "N"
        assert adm.put(f"{API}/users/{ctx['cor']}", json=body).status_code == 200
        assert mdb.users.find_one({"id": ctx["cor"]})["genero"] == "N"
        assert c.get(f"{API}/auth/me").json()["cargo"] == "Corretor(a)"


# ---------- botânico parcelas intermediação ----------
class TestBotanico:
    def _calc(self, adm, q):
        lot = mdb.lots.find_one({"loteamento_id": BOT, "status": "disponivel"}, {"_id": 0, "id": 1})
        if not lot:
            pytest.skip("no available botânico lot")
        r = adm.post(f"{API}/calc", json={"loteamento_id": BOT, "lote_id": lot["id"], "params": {"parc_inter_qtd": q}})
        assert r.status_code == 200, r.text
        partes = r.json()["entrada"]["partes"]
        inter = next(p for p in partes if p["nome"] == "Intermediação imobiliária")
        return inter

    @pytest.mark.parametrize("q,exp", [(12, 8), (8, 8), (3, 3), (1, 1), (0, 1)])
    def test_clamp(self, ctx, q, exp):
        inter = self._calc(ctx["adm"], q)
        assert len(inter["parcelas"]) == exp, (q, len(inter["parcelas"]))
        assert abs(sum(p["valor"] for p in inter["parcelas"]) - inter["valor"]) < 0.05
