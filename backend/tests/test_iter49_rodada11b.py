# Iter49 — Rodada 11 PARTE B: sessão única (7), divisão comissão (2), proprietário rápido (1), regional (4), cobrança versão (6)
import os, json, subprocess, uuid, random
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ADMIN = {"email": "admin@luhimoveis.com.br", "password": "Admin@123"}
ST = "/tmp/ui48.json"
MSG = "Sua sessão foi encerrada porque sua conta foi acessada em outro aparelho"
UA2 = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) okhttp/4.9"}


@pytest.fixture(scope="module")
def st():
    created = False
    if not os.path.exists(ST):
        subprocess.run(["python", "/app/backend/tests/ui_setup_iter48.py", "setup"], check=True, capture_output=True)
        created = True
    s = json.load(open(ST))
    s["people"] = []
    s["imoveis"] = []
    yield s
    mdb.imoveis.delete_many({"id": {"$in": s["imoveis"]}})
    mdb.people.delete_many({"id": {"$in": s["people"]}})
    mdb.versao_eventos.delete_many({"user_id": {"$in": list(s["users"].values())}})
    if created:
        subprocess.run(["python", "/app/backend/tests/ui_setup_iter48.py", "cleanup"], capture_output=True)


def login(email, pw="Teste@123", forcar=True, headers=None):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": forcar}, headers=headers or {})


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin():
    r = login(ADMIN["email"], ADMIN["password"])
    assert r.status_code == 200, r.text
    return H(r.json()["token"])


def tel():
    return "619" + "".join(str(random.randint(0, 9)) for _ in range(8))


# ---------- Item 7: sessão única ----------
class TestSessaoUnica:
    def test_409_then_forcar_revokes_old(self, st, admin):
        em = st["emails"]["cor"]
        r1 = login(em)
        assert r1.status_code == 200
        old, old_rt = r1.json()["token"], r1.json()["refresh_token"]
        r2 = login(em, forcar=False, headers=UA2)
        assert r2.status_code == 409, r2.text
        d = r2.json()["detail"]
        assert d["code"] == "sessao_ativa" and "aparelho" in d and "ultimo_acesso" in d
        # old still valid after a 409
        assert requests.get(f"{API}/auth/me", headers=H(old)).status_code == 200
        r3 = login(em, forcar=True, headers=UA2)
        assert r3.status_code == 200
        me = requests.get(f"{API}/auth/me", headers=H(old))
        assert me.status_code == 401 and MSG in me.text, me.text
        rf = requests.post(f"{API}/auth/refresh", json={"refresh_token": old_rt})
        assert rf.status_code == 401 and MSG in rf.text, rf.text
        new = r3.json()["token"]
        ms = requests.get(f"{API}/me/sessoes", headers=H(new)).json()
        assert len(ms["ativas"]) == 1 and ms["ativas"][0]["atual"] is True
        evs = {h["evento"] for h in ms["historico"]}
        assert "login" in evs and "encerrada_novo_acesso" in evs

    def test_excecao_role(self, st, admin):
        cfg0 = requests.get(f"{API}/settings/sessao-unica", headers=admin).json()
        assert cfg0["ativo"] is True and isinstance(cfg0["excecoes"], list) and cfg0["perfis"]
        try:
            r = requests.put(f"{API}/settings/sessao-unica", json={"ativo": True, "excecoes": ["SDR", "FOO"]}, headers=admin)
            assert r.status_code == 200 and r.json()["excecoes"] == ["SDR"]
            em = st["emails"]["sdr"]
            a = login(em); b = login(em, forcar=False)
            assert a.status_code == 200 and b.status_code == 200, b.text
            assert requests.get(f"{API}/auth/me", headers=H(a.json()["token"])).status_code == 200
            assert requests.get(f"{API}/auth/me", headers=H(b.json()["token"])).status_code == 200
        finally:
            requests.put(f"{API}/settings/sessao-unica", json={"ativo": True, "excecoes": []}, headers=admin)
        assert requests.get(f"{API}/settings/sessao-unica", headers=admin).json()["excecoes"] == []

    def test_sessoes_ativas_and_encerrar(self, st, admin):
        g = login(st["emails"]["ger"]).json()
        lst = requests.get(f"{API}/sessoes-ativas", headers=admin)
        assert lst.status_code == 200
        mine = [s for s in lst.json() if s["user_id"] == st["users"]["ger"]]
        assert mine and mine[0]["usuario"] == "TEST_GERENTE I48"
        r = requests.post(f"{API}/sessoes/{mine[0]['id']}/encerrar", headers=admin)
        assert r.status_code == 200
        assert requests.get(f"{API}/auth/me", headers=H(g["token"])).status_code == 401
        assert requests.post(f"{API}/sessoes/{mine[0]['id']}/encerrar", headers=admin).status_code == 404
        # non-admin forbidden
        c = login(st["emails"]["cor"]).json()
        assert requests.get(f"{API}/sessoes-ativas", headers=H(c["token"])).status_code == 403


# ---------- Item 2: divisão da comissão ----------
class TestDivisao:
    def test_cfg_put_validation(self, admin):
        cur = requests.get(f"{API}/config/divisao-comissao", headers=admin).json()
        assert "padrao" in cur and len(cur["partes"]) >= 3
        r = requests.put(f"{API}/config/divisao-comissao", json={"padrao": {"captador": 25, "vendedor": 40, "imobiliaria": 25}}, headers=admin)
        assert r.status_code == 400
        r = requests.put(f"{API}/config/divisao-comissao", json={"padrao": {"captador": 25, "vendedor": 50, "imobiliaria": 25}}, headers=admin)
        assert r.status_code == 200
        assert requests.get(f"{API}/config/divisao-comissao", headers=admin).json()["padrao"] == {"captador": 25, "vendedor": 50, "imobiliaria": 25}

    def test_imovel_calc_and_personaliza(self, st, admin):
        g = H(login(st["emails"]["ger"]).json()["token"])
        r = requests.post(f"{API}/imoveis", json={"titulo": "TEST_IMOVEL DIV I49", "tipo": "casa", "situacao": {"tipo": "quitado", "valor_venda": 400000},
                                                  "comissao": {"modo": "pct", "valor": 5}}, headers=g)
        assert r.status_code == 200, r.text
        iid = r.json()["id"]; st["imoveis"].append(iid)
        i = requests.get(f"{API}/imoveis/{iid}", headers=g).json()
        p = {x["key"]: x for x in i["comissao_calc"]["partes"]}
        assert i["comissao_calc"]["total"] == 20000
        assert p["captador"]["pct_venda"] == 1.25 and p["captador"]["valor"] == 5000
        assert p["vendedor"]["pct_venda"] == 2.5 and p["vendedor"]["valor"] == 10000
        assert p["imobiliaria"]["pct_venda"] == 1.25 and p["imobiliaria"]["valor"] == 5000
        # corretor 403
        c = H(login(st["emails"]["cor"]).json()["token"])
        rc = requests.put(f"{API}/imoveis/{iid}/divisao", json={"partes": {"captador": 30, "vendedor": 45, "imobiliaria": 25}}, headers=c)
        assert rc.status_code in (403, 404), rc.text
        assert requests.put(f"{API}/imoveis/{iid}/divisao", json={"partes": {"captador": 30, "vendedor": 45, "imobiliaria": 20}}, headers=g).status_code == 400
        assert requests.put(f"{API}/imoveis/{iid}/divisao", json={"modo": "valor", "partes": {"captador": 5000, "vendedor": 5000}}, headers=g).status_code == 400
        ok = requests.put(f"{API}/imoveis/{iid}/divisao", json={"partes": {"captador": 30, "vendedor": 45, "imobiliaria": 25}}, headers=g)
        assert ok.status_code == 200, ok.text
        i = requests.get(f"{API}/imoveis/{iid}", headers=g).json()
        assert i["comissao_calc"]["personalizada"] is True
        p = {x["key"]: x for x in i["comissao_calc"]["partes"]}
        assert p["captador"]["valor"] == 6000 and p["vendedor"]["valor"] == 9000
        assert any("personalizada" in (h.get("descricao") or "") for h in i.get("historico", []))
        assert mdb.notifications.count_documents({"user_id": st["users"]["ger"], "link": f"/imoveis/{iid}", "title": "Divisão da comissão alterada"}) >= 1 \
            or mdb.notifications.count_documents({"link": f"/imoveis/{iid}"}) >= 1
        # valor mode sums to total
        okv = requests.put(f"{API}/imoveis/{iid}/divisao", json={"modo": "valor", "partes": {"captador": 4000, "vendedor": 12000, "imobiliaria": 4000}}, headers=admin)
        assert okv.status_code == 200, okv.text
        i = requests.get(f"{API}/imoveis/{iid}", headers=admin).json()
        assert {x["key"]: x["valor"] for x in i["comissao_calc"]["partes"]}["vendedor"] == 12000
        d = requests.delete(f"{API}/imoveis/{iid}/divisao", headers=g)
        assert d.status_code == 200
        i = requests.get(f"{API}/imoveis/{iid}", headers=g).json()
        assert i["comissao_calc"]["personalizada"] is False and i["comissao_calc"]["captador"] == 5000


# ---------- Item 1: proprietário rápido ----------
class TestPropRapido:
    def test_rapido_dup_usar(self, st, admin):
        t = tel()
        r = requests.post(f"{API}/proprietarios/rapido", json={"nome": "TEST Prop Rapido", "telefone": t}, headers=admin)
        assert r.status_code == 200, r.text
        pid = r.json()["id"]; st["people"].append(pid)
        p = mdb.people.find_one({"id": pid})
        assert p["tipos"] == ["proprietario"] and p["cadastro_incompleto"] is True and p["nome"] == "TEST PROP RAPIDO"
        assert requests.post(f"{API}/proprietarios/rapido", json={"nome": "TEST", "telefone": tel()}, headers=admin).status_code == 400
        d = requests.post(f"{API}/proprietarios/rapido", json={"nome": "TEST Outro Nome", "telefone": t}, headers=admin)
        assert d.status_code == 409 and d.json()["detail"]["code"] == "pessoa_existente" and d.json()["detail"]["id"] == pid
        # usar_id on a cliente adds proprietario
        cid = str(uuid.uuid4())
        mdb.people.insert_one({"id": cid, "nome": "TEST CLIENTE I49", "tipos": ["cliente"], "whatsapp": tel(), "created_at": "2026-01-01"})
        st["people"].append(cid)
        u = requests.post(f"{API}/proprietarios/rapido", json={"nome": "x", "telefone": "", "usar_id": cid}, headers=admin)
        assert u.status_code == 200 and u.json()["existente"] is True
        assert "proprietario" in mdb.people.find_one({"id": cid})["tipos"]

    def test_autocadastro_proprietario_msg(self, st, admin):
        r = requests.post(f"{API}/autocadastros", json={"nome": "TEST AUTO PROP", "telefone": tel(), "tipo": "proprietario"}, headers=admin)
        assert r.status_code == 200, r.text
        mdb.autocadastros.delete_one({"id": r.json()["id"]})
        assert "Para concluirmos a captação do seu imóvel" in r.json()["mensagem"]


# ---------- Item 4: regional ----------
class TestRegional:
    def test_get_public_and_put_validation(self, admin):
        r = requests.get(f"{API}/config/regional")
        assert r.status_code == 200
        d = r.json()
        assert d["pais_padrao"] == "55"
        pt = next(p for p in d["paises"] if p["ddi"] == "351")
        assert pt["mascara_cel"] == "000 000 000"
        bad = requests.put(f"{API}/config/regional", json={"pais_padrao": "999", "paises": d["paises"]}, headers=admin)
        assert bad.status_code == 400
        dup = requests.put(f"{API}/config/regional", json={"pais_padrao": "55", "paises": d["paises"] + [d["paises"][0]]}, headers=admin)
        assert dup.status_code == 400
        nomask = requests.put(f"{API}/config/regional", json={"pais_padrao": "55", "paises": [{"ddi": "55", "nome": "Brasil", "mascara_cel": "xx"}]}, headers=admin)
        assert nomask.status_code == 400
        assert requests.put(f"{API}/config/regional", json={"pais_padrao": "55", "paises": d["paises"]}, headers={}).status_code in (401, 403)


# ---------- Item 6: cobrança da versão ----------
class TestVersao:
    def test_real_105_is_mandatory(self, st):
        # real 1.0.5 is 'obrigatoria' with versao_minima 1.0.5 -> always blocked for 1.0.1
        c = H(login(st["emails"]["cor"]).json()["token"])
        d = requests.get(f"{API}/app/versao", params={"versao": "1.0.1", "plataforma": "android"}, headers=c).json()
        assert d["nova"]["numero"] == "1.0.5" and d["bloqueado"] is True and d["adiamentos_max"] >= 1

    def test_adiamentos_limit(self, st, admin):
        # TEST-only recommended version visible only to SDR (only TEST_SDR exists with that role)
        vid = str(uuid.uuid4())
        mdb.app_versoes.insert_one({"id": vid, "numero": "9.9.9", "tipo": "recomendada", "versao_minima": "", "perfis": ["SDR"], "plataformas": ["android"],
                                    "status": "publicada", "notas": "TEST", "created_at": "2026-01-01"})
        try:
            self._run(st, admin, "sdr", "9.9.9")
        finally:
            mdb.app_versoes.delete_one({"id": vid})

    def _run(self, st, admin, who, num):
        mdb.users.update_one({"id": st["users"][who]}, {"$unset": {"versao_aviso": ""}})
        c = H(login(st["emails"][who]).json()["token"])
        r = requests.get(f"{API}/app/versao", params={"versao": "1.0.5", "plataforma": "android"}, headers=c)
        assert r.status_code == 200
        d = r.json()
        assert d["nova"] and d["nova"]["numero"] == num and d["adiamentos_max"] >= 1 and d["bloqueado"] is False, d
        mx = d["adiamentos_max"]
        for _ in range(mx):
            assert requests.post(f"{API}/app/versao-evento", json={"tipo": "adiado", "numero": num}, headers=c).status_code == 200
        d = requests.get(f"{API}/app/versao", params={"versao": "1.0.5", "plataforma": "android"}, headers=c).json()
        assert d["bloqueado"] is True and "Limite de adiamentos" in d.get("motivo_bloqueio", "")
        assert requests.post(f"{API}/app/versao-evento", json={"tipo": "xx"}, headers=c).status_code == 400
        rel = requests.get(f"{API}/app-versoes/relatorio-usuarios", headers=admin)
        assert rel.status_code == 200
        row = next(x for x in rel.json() if x["id"] == st["users"][who])
        assert row["adiamentos"] == mx and row["versao"] == "1.0.5" and row["atualizado"] is False
        assert requests.get(f"{API}/app-versoes/relatorio-usuarios", headers=c).status_code == 403

    def test_versoes_config(self, admin):
        cur = requests.get(f"{API}/app-versoes-config", headers=admin).json()
        assert {"intervalo_min", "adiamentos_max", "adiamentos_dias"} <= set(cur)
        assert requests.put(f"{API}/app-versoes-config", json={**cur, "adiamentos_max": 0}, headers=admin).status_code == 400
        assert requests.put(f"{API}/app-versoes-config", json={**cur, "intervalo_min": 1}, headers=admin).status_code == 400
        assert requests.put(f"{API}/app-versoes-config", json=cur, headers=admin).status_code == 200
