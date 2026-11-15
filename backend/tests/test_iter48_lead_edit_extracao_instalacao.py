# Iter48 PARTE A: lead edit (corretor trava/pedido telefone, demais perfis, lote, config), extração (preview/ordem/busca/ids/403), instalação do app
# Requires: python tests/ui_setup_iter48.py setup  (state in /tmp/ui48.json); cleanup afterwards
import os, json
import requests
import pytest
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
if not os.path.exists("/tmp/ui48.json"):
    import subprocess, sys
    subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "ui_setup_iter48.py"), "setup"], check=True, capture_output=True)
ST = json.load(open("/tmp/ui48.json"))
L = ST["leads"]
U = ST["users"]


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s = requests.Session(); s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


@pytest.fixture(scope="module")
def S():
    return {k: login(ST["emails"][k], ST["pw"]) for k in ("ger", "sup", "cor", "sdr")} | {"adm": login("admin@luhimoveis.com.br", "Admin@123")}


def ld(k):
    return mdb.leads.find_one({"id": L[k]}, {"_id": 0})


class TestIter48:
    # --- Corretor: edição própria
    def test_cor_info_new_lead_unlocked(self, S):
        r = S["cor"].get(f"{BASE}/leads/{L['own_new']}/edicao"); assert r.status_code == 200, r.text
        d = r.json(); assert d["telefone_bloqueado"] is False and d["pode_status"] is False and d["trava_horas"] == 12

    def test_cor_info_old_and_etapa_locked(self, S):
        for k in ("own_old", "own_etapa"):
            d = S["cor"].get(f"{BASE}/leads/{L[k]}/edicao").json()
            assert d["telefone_bloqueado"] is True and "bloqueado" in d["motivo_trava"], (k, d)

    def test_cor_cannot_edit_assigned_lead(self, S):
        assert S["cor"].get(f"{BASE}/leads/{L['assigned']}/edicao").status_code == 403
        assert S["cor"].put(f"{BASE}/leads/{L['assigned']}/editar", json={"nome": "X"}).status_code == 403

    def test_cor_edit_new_lead_phone_and_fields(self, S):
        r = S["cor"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"nome": "TEST_LEAD PROPRIO NOVO ED", "telefone": "(11) 98111-2233", "observacoes": "obs"})
        assert r.status_code == 200, r.text
        assert set(r.json()["alterados"]) >= {"nome", "telefone"}
        x = ld("own_new"); assert x["telefone"] == "11981112233" and x["nome"] == "TEST_LEAD PROPRIO NOVO ED"
        h = [e["descricao"] for e in x["historico"]]
        assert any("Telefone:" in t and "→ 11981112233" in t and "CORRETOR" in t for t in h), h

    def test_cor_old_phone_403_other_fields_ok(self, S):
        r = S["cor"].put(f"{BASE}/leads/{L['own_old']}/editar", json={"telefone": "11981112244"}); assert r.status_code == 403
        r = S["cor"].put(f"{BASE}/leads/{L['own_etapa']}/editar", json={"telefone": "11981112255"}); assert r.status_code == 403
        r = S["cor"].put(f"{BASE}/leads/{L['own_old']}/editar", json={"nome": "TEST_LEAD VELHO ED", "origem": "TEST_O2"}); assert r.status_code == 200
        assert ld("own_old")["nome"] == "TEST_LEAD VELHO ED"

    def test_cor_status_400(self, S):
        assert S["cor"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"status": "perdido"}).status_code == 400

    def test_cor_duplicate_409_notifies_gerente(self, S):
        dup_tel = ld("assigned")["telefone"]
        r = S["cor"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"telefone": dup_tel, "confirmar_duplicado": True})
        assert r.status_code == 409, r.text
        assert mdb.notifications.find_one({"user_id": U["ger"], "event": "lead.duplicidade"}), "gerente not notified"

    # --- Pedido de telefone
    def test_pedido_telefone_and_decision(self, S):
        r = S["cor"].post(f"{BASE}/leads/{L['own_old']}/solicitar-telefone", json={"telefone": "11981119999", "motivo": "TEST cliente trocou"})
        assert r.status_code == 200, r.text
        assert ld("own_old")["pedido_telefone"]["status"] == "pendente"
        n = mdb.notifications.find_one({"user_id": U["ger"], "event": "lead.pedido_telefone"}); assert n and n["critico"] is True
        assert S["cor"].post(f"{BASE}/leads/{L['own_old']}/pedido-telefone/decidir", json={"aprovar": True}).status_code == 403
        assert S["sup"].post(f"{BASE}/leads/{L['own_old']}/pedido-telefone/decidir", json={"aprovar": True}).status_code == 403
        r = S["ger"].post(f"{BASE}/leads/{L['own_old']}/pedido-telefone/decidir", json={"aprovar": True}); assert r.status_code == 200, r.text
        x = ld("own_old"); assert x["telefone"] == "11981119999" and x["pedido_telefone"]["status"] == "aprovado"
        assert any("aprovado por TEST_GERENTE I48" in e["descricao"] for e in x["historico"])
        assert S["ger"].post(f"{BASE}/leads/{L['own_old']}/pedido-telefone/decidir", json={"aprovar": True}).status_code == 400

    def test_pedido_refuse(self, S):
        S["cor"].post(f"{BASE}/leads/{L['own_etapa']}/solicitar-telefone", json={"telefone": "11981118888", "motivo": "TEST"})
        tel0 = ld("own_etapa")["telefone"]
        r = S["ger"].post(f"{BASE}/leads/{L['own_etapa']}/pedido-telefone/decidir", json={"aprovar": False, "motivo": "não"}); assert r.status_code == 200
        x = ld("own_etapa"); assert x["telefone"] == tel0 and x["pedido_telefone"]["status"] == "recusado"

    # --- Outros perfis
    def test_sdr_scope(self, S):
        assert S["sdr"].put(f"{BASE}/leads/{L['sdr_lead']}/editar", json={"origem": "TEST_SDR"}).status_code == 200
        assert S["sdr"].get(f"{BASE}/leads/{L['assigned']}/edicao").status_code == 200
        assert S["sdr"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"origem": "X"}).status_code == 403

    def test_sdr_no_phone_lock_and_status(self, S):
        d = S["sdr"].get(f"{BASE}/leads/{L['assigned']}/edicao").json()
        assert d["telefone_bloqueado"] is False and d["pode_status"] is True

    def test_gerente_edits_broker_lead_notifies(self, S):
        prods = S["ger"].get(f"{BASE}/produtos").json()
        cur = ld("own_new")["produto"]["id"]
        novo = next(p for p in prods if p["id"] != cur)
        r = S["ger"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"produto_id": novo["id"]}); assert r.status_code == 200, r.text
        assert ld("own_new")["produto"]["id"] == novo["id"]
        assert mdb.notifications.find_one({"user_id": U["cor"], "event": "lead.alterado"}), "broker not notified"

    def test_gerente_duplicate_confirm(self, S):
        dup_tel = ld("assigned")["telefone"]
        r = S["ger"].put(f"{BASE}/leads/{L['sdr_lead']}/editar", json={"telefone": dup_tel}); assert r.status_code == 409
        assert "Confirme" in r.json()["detail"]
        r = S["ger"].put(f"{BASE}/leads/{L['sdr_lead']}/editar", json={"telefone": dup_tel, "confirmar_duplicado": True}); assert r.status_code == 200
        assert ld("sdr_lead")["telefone"] == dup_tel

    def test_supervisor_edit_team_lead(self, S):
        assert S["sup"].put(f"{BASE}/leads/{L['own_new']}/editar", json={"tipo_imovel": "Casa"}).status_code == 200

    def test_lote(self, S):
        ids = [L["own_new"], L["assigned"]]
        assert S["sup"].post(f"{BASE}/leads/editar-lote", json={"lead_ids": ids, "origem": "TEST_LOTE"}).status_code == 403
        assert S["cor"].post(f"{BASE}/leads/editar-lote", json={"lead_ids": ids, "origem": "TEST_LOTE"}).status_code == 403
        assert S["ger"].post(f"{BASE}/leads/editar-lote", json={"lead_ids": ids}).status_code == 400
        r = S["ger"].post(f"{BASE}/leads/editar-lote", json={"lead_ids": ids, "origem": "TEST_LOTE", "status": "em_atendimento"}); assert r.status_code == 200
        assert r.json()["alterados"] == 2
        assert ld("own_new")["origem"] == "TEST_LOTE" and ld("assigned")["status"] == "em_atendimento"

    def test_config(self, S):
        assert S["adm"].get(f"{BASE}/config/leads-edicao").json()["trava_horas"] == 12
        assert S["ger"].put(f"{BASE}/config/leads-edicao", json={"trava_horas": 24}).status_code in (400, 403)
        assert S["adm"].put(f"{BASE}/config/leads-edicao", json={"trava_horas": 0}).status_code == 400
        assert S["adm"].put(f"{BASE}/config/leads-edicao", json={"trava_horas": 721}).status_code == 400
        assert S["adm"].put(f"{BASE}/config/leads-edicao", json={"trava_horas": 24}).status_code == 200
        assert S["cor"].get(f"{BASE}/leads/{L['own_old']}/edicao").json()["telefone_bloqueado"] is False  # 13h < 24h, but crm novo
        assert S["adm"].put(f"{BASE}/config/leads-edicao", json={"trava_horas": 12}).status_code == 200
        assert S["adm"].get(f"{BASE}/config/leads-edicao").json()["trava_horas"] == 12

    # --- Extração
    def test_extracao_corretor_clientes_403(self, S):
        assert S["cor"].post(f"{BASE}/extracao/clientes/preview", json={}).status_code == 403
        assert S["cor"].post(f"{BASE}/extracao/clientes/exportar", json={"formato": "csv"}).status_code == 403

    def test_extracao_preview_features(self, S):
        r = S["adm"].post(f"{BASE}/extracao/leads/preview", json={"q": "TEST_LEAD", "ordem": "nome", "limit": 2, "page": 1}); assert r.status_code == 200, r.text
        d = r.json(); assert d["total"] >= 5 and len(d["linhas"]) == 2 and all("_id" in x for x in d["linhas"])
        r2 = S["adm"].post(f"{BASE}/extracao/leads/preview", json={"q": "TEST_LEAD", "ordem": "-nome", "limit": 50}).json()
        names = [x["nome"] for x in r2["linhas"]]; assert names == sorted(names, reverse=True)
        p2 = S["adm"].post(f"{BASE}/extracao/leads/preview", json={"q": "TEST_LEAD", "ordem": "nome", "limit": 2, "page": 2}).json()
        assert p2["linhas"][0]["_id"] not in [x["_id"] for x in d["linhas"]]
        tel = ld("assigned")["telefone"]
        r3 = S["adm"].post(f"{BASE}/extracao/leads/preview", json={"q": tel[-8:]}).json()
        assert any(x["_id"] == L["assigned"] for x in r3["linhas"])
        r4 = S["adm"].post(f"{BASE}/extracao/leads/preview", json={"ids": [L["assigned"], L["sdr_lead"]]}).json()
        assert r4["total"] == 2

    def test_extracao_export_ids(self, S):
        r = S["cor"].post(f"{BASE}/extracao/leads/exportar", json={"formato": "csv", "ids": [L["own_new"]], "colunas": ["nome", "telefone"]})
        assert r.status_code == 200, r.text
        lines = [x for x in r.content.decode("utf-8-sig").splitlines() if x.strip()]
        assert len(lines) == 2 and "TEST_LEAD" in lines[1], lines
        # corretor preview scope: only own leads
        d = S["cor"].post(f"{BASE}/extracao/leads/preview", json={}).json()
        assert {x["_id"] for x in d["linhas"]} <= {L["own_new"], L["own_old"], L["own_etapa"], L["assigned"]}

    # --- Instalação do app
    def test_install(self, S):
        r = S["cor"].get(f"{BASE}/app/apk-atual"); assert r.status_code == 200
        assert r.json().get("numero") == "1.0.5" and r.json().get("link_download")
        assert S["cor"].post(f"{BASE}/app/instalacao-evento", json={"evento": "xx"}).status_code == 400
        for ev in ("oferta_exibida", "agora_nao", "clicou_instalar"):
            assert S["cor"].post(f"{BASE}/app/instalacao-evento", json={"evento": ev, "plataforma": "android"}).status_code == 200
        u = mdb.users.find_one({"id": U["cor"]}, {"_id": 0, "instalacao": 1})["instalacao"]
        assert u["ofertas"] == 1 and u["agora_nao"] == 1 and u["cliques"] == 1
        assert S["cor"].get(f"{BASE}/app/instalacao-relatorio").status_code == 403
        rep = S["adm"].get(f"{BASE}/app/instalacao-relatorio"); assert rep.status_code == 200
        assert rep.json()["ofertas_exibidas"] >= 1 and rep.json()["cliques_instalar"] >= 1
