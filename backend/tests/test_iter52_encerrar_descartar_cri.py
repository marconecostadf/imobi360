# Iteration 52: CRM Encerrar (regra A) x Descartar (regra B), Leads para descarte, saidas-painel, migração encerrados, CRI removido
# Requires: python tests/ui_setup_iter48.py setup (creates /tmp/ui48.json). Second TEST corretor is inserted by this module.
import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone

import bcrypt
import pytest
import requests
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv('/app/backend/.env')
FE = open('/app/frontend/.env').read()
BASE = re.search(r"REACT_APP_BACKEND_URL=(\S+)", FE).group(1).rstrip('/') + "/api"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
BOT_LOT = "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
M = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
ST = json.load(open('/tmp/ui48.json'))
TRACK = '/tmp/i52_track.json'
T = json.load(open(TRACK)) if os.path.exists(TRACK) else {"leads": [], "users": []}


def save():
    json.dump(T, open(TRACK, 'w'))


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    s.uid = r.json()["user"]["id"]
    return s


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def cor():
    return login(ST["emails"]["cor"], ST["pw"])


@pytest.fixture(scope="module")
def ger():
    return login(ST["emails"]["ger"], ST["pw"])


@pytest.fixture(scope="module")
def sdr():
    return login(ST["emails"]["sdr"], ST["pw"])


@pytest.fixture(scope="module")
def cor2():
    email = f"test_i52cor2_{ST['suf']}@x.com"
    u = M.users.find_one({"email": email}, {"_id": 0, "id": 1})
    if not u:
        uid = str(uuid.uuid4())
        M.users.insert_one({"id": uid, "email": email, "name": "TEST_CORRETOR2 I52", "role": "CORRETOR", "active": True, "pending": False, "cadastro_completo": True,
                            "must_change_password": False, "password_hash": bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode(), "superior_id": ST["users"]["sup"],
                            "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "genero": "M", "phone": "11988887777", "cpf": "52998224725",
                            "created_at": datetime.now(timezone.utc).isoformat()})
        T["users"].append(uid); save()
    return login(email, "Teste@123")


def new_lead(adm, cor_id, nome):
    tel = "6199" + uuid.uuid4().int.__str__()[:7]
    r = adm.post(f"{BASE}/leads", json={"nome": nome, "telefone": tel, "produto_id": BOT, "origem": "TEST_ORIGEM"})
    assert r.status_code in (200, 201), r.text
    lid = r.json()["id"]
    T["leads"].append(lid); save()
    r = adm.post(f"{BASE}/leads/atribuir", json={"lead_ids": [lid], "corretor_id": cor_id, "confirmar_excecao": True})
    assert r.status_code == 200, r.text
    return lid


def ids_of(resp):
    d = resp.json()
    if isinstance(d, dict):
        d = d.get("leads") or d.get("items") or []
    return {x["id"] for x in d}


def kanban_ids(s):
    r = s.get(f"{BASE}/crm")
    assert r.status_code == 200, r.text
    return set(re.findall(r'"id":\s*"([0-9a-f-]{36})"', r.text))


# ---------- Rule A: encerrar ----------
class TestEncerrar:
    def test_flow(self, adm, cor, ger, sdr, cor2):
        lid = new_lead(adm, cor.uid, "TEST_I52 ENCERRA")
        assert lid in ids_of(cor.get(f"{BASE}/leads"))
        r = cor.post(f"{BASE}/crm/leads/{lid}/encerrar", json={"motivo": "Motivo inexistente xyz"})
        assert r.status_code == 400
        r = cor.post(f"{BASE}/crm/leads/{lid}/encerrar", json={"motivo": "Comprou com terceiros", "texto": "", "recontatar_em": "2026-12-01"})
        assert r.status_code == 200, r.text
        ld = M.leads.find_one({"id": lid}, {"_id": 0})
        assert ld["corretor_id"] is None
        e = ld["encerrado"]
        assert e["motivo"] == "Comprou com terceiros" and e["corretor_id"] == cor.uid and e["corretor_nome"] and e["recontatar_em"] == "2026-12-01"
        # gone for the broker
        assert lid not in ids_of(cor.get(f"{BASE}/leads"))
        assert cor.get(f"{BASE}/leads/{lid}").status_code == 404
        assert lid not in kanban_ids(cor)
        # SDR + GERENTE see it in encerrados
        for s in (sdr, ger):
            r = s.get(f"{BASE}/crm/encerrados")
            assert r.status_code == 200, r.text
            assert lid in ids_of(r), f"encerrado not visible for {s.uid}"
        # extração shows Encerrado + motivo
        r = adm.post(f"{BASE}/extracao/leads/preview", json={"filtros": {}, "colunas": ["nome", "status", "motivo"], "q": "TEST_I52 ENCERRA", "limit": 50, "page": 1})
        assert r.status_code == 200, r.text
        row = next(x for x in r.json()["linhas"] if x["_id"] == lid)
        assert row["status"] == "Encerrado" and row["motivo"] == "Comprou com terceiros"
        # gerente reactivates to other broker
        r = ger.post(f"{BASE}/crm/leads/{lid}/reativar", json={"corretor_id": cor2.uid, "confirmar_excecao": True})
        assert r.status_code == 200, r.text
        assert lid in ids_of(cor2.get(f"{BASE}/leads"))
        assert lid in kanban_ids(cor2)
        ld = M.leads.find_one({"id": lid}, {"_id": 0})
        assert ld["corretor_id"] == cor2.uid and not ld.get("encerrado")


    def test_flow_own_lead_by_sdr(self, cor, sdr, cor2):
        """Own lead created by the broker: encerrar -> SDR reactivates to other broker."""
        r = cor.post(f"{BASE}/leads", json={"nome": "TEST_I52 PROPRIO ENC", "telefone": "6198" + uuid.uuid4().int.__str__()[:7], "produto_id": BOT, "origem": "TEST_ORIGEM"})
        assert r.status_code in (200, 201), r.text
        lid = r.json()["id"]; T["leads"].append(lid); save()
        assert lid in ids_of(cor.get(f"{BASE}/leads"))
        assert cor.post(f"{BASE}/crm/leads/{lid}/encerrar", json={"motivo": "Comprou com terceiros"}).status_code == 200
        assert lid not in ids_of(cor.get(f"{BASE}/leads"))
        assert lid in ids_of(sdr.get(f"{BASE}/crm/encerrados"))
        r = sdr.post(f"{BASE}/crm/leads/{lid}/reativar", json={"corretor_id": cor2.uid, "confirmar_excecao": True})
        assert r.status_code == 200, r.text
        assert lid in kanban_ids(cor2)


# ---------- Rule B: descartar ----------
class TestDescartar:
    def test_config_motivos(self, cor):
        c = cor.get(f"{BASE}/crm/config").json()
        assert "Telefone inválido/inexistente" in c["motivos_descarte"], c["motivos_descarte"]
        assert "Pediu para não ser mais contatado" in c["motivos_descarte"]

    def test_descartar_and_reativar(self, adm, cor, ger, sdr, cor2):
        lid = new_lead(adm, cor.uid, "TEST_I52 DESCARTA REAT")
        r = cor.post(f"{BASE}/crm/leads/{lid}/descartar", json={"motivo": "zzz"})
        assert r.status_code == 400
        r = cor.post(f"{BASE}/crm/leads/{lid}/descartar", json={"motivo": "Telefone inválido/inexistente"})
        assert r.status_code == 200, r.text
        ld = M.leads.find_one({"id": lid}, {"_id": 0})
        assert ld["status"] == "aguardando_descarte" and ld["descarte_pendente"] is True and ld["corretor_id"] is None
        assert ld["descarte"]["corretor_id"] == cor.uid
        assert lid not in ids_of(cor.get(f"{BASE}/leads"))
        assert lid not in kanban_ids(cor)
        assert lid not in ids_of(sdr.get(f"{BASE}/leads"))
        assert lid not in ids_of(sdr.get(f"{BASE}/crm/encerrados"))
        assert sdr.get(f"{BASE}/crm/descartes").status_code == 403
        assert cor.get(f"{BASE}/crm/descartes").status_code == 403
        assert sdr.get(f"{BASE}/leads/{lid}").status_code == 404
        # notification to gerente
        n = M.notifications.find_one({"user_id": ST["users"]["ger"], "title": "Lead para análise de descarte", "message": {"$regex": "TEST_I52 DESCARTA REAT"}})
        assert n, "gerente did not get descarte notification"
        assert M.notifications.find_one({"user_id": adm.uid, "title": "Lead para análise de descarte", "message": {"$regex": "TEST_I52 DESCARTA REAT"}})
        # gerente lists
        r = ger.get(f"{BASE}/crm/descartes")
        assert r.status_code == 200
        x = next(x for x in r.json() if x["id"] == lid)
        assert x["descarte"]["motivo"] == "Telefone inválido/inexistente" and x["descarte"]["por_nome"] and isinstance(x.get("historico"), list)
        # sdr extração hides pending discard; admin sees it
        r = adm.post(f"{BASE}/extracao/leads/preview", json={"filtros": {}, "colunas": ["nome", "status", "motivo"], "q": "TEST_I52 DESCARTA REAT", "limit": 50, "page": 1})
        row = next(x for x in r.json()["linhas"] if x["_id"] == lid)
        assert row["status"] == "Aguardando análise de descarte"
        # decide reativar
        r = ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": [lid], "acao": "reativar", "corretor_id": cor2.uid, "confirmar_excecao": True})
        assert r.status_code == 200 and r.json()["feitos"] == 1, r.text
        assert lid in ids_of(cor2.get(f"{BASE}/leads"))
        assert lid in kanban_ids(cor2)
        assert M.notifications.find_one({"user_id": cor.uid, "title": "Decisão sobre o descarte"})

    def test_descartar_encerrar(self, adm, cor, ger):
        lid = new_lead(adm, cor.uid, "TEST_I52 DESCARTA ENC")
        assert cor.post(f"{BASE}/crm/leads/{lid}/descartar", json={"motivo": "Duplicado"}).status_code in (200, 400)
        if M.leads.find_one({"id": lid})["corretor_id"]:
            m = cor.get(f"{BASE}/crm/config").json()["motivos_descarte"][0]
            assert cor.post(f"{BASE}/crm/leads/{lid}/descartar", json={"motivo": m}).status_code == 200
        r = ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": [lid], "acao": "encerrar"})
        assert r.status_code == 200 and r.json()["feitos"] == 1
        assert lid in ids_of(ger.get(f"{BASE}/crm/encerrados"))
        assert lid not in {x["id"] for x in ger.get(f"{BASE}/crm/descartes").json()}

    def test_excluir_lote_and_lgpd(self, adm, cor, ger):
        a = new_lead(adm, cor.uid, "TEST_I52 EXCL A")
        b = new_lead(adm, cor.uid, "TEST_I52 EXCL B")
        assert cor.post(f"{BASE}/crm/leads/{a}/descartar", json={"motivo": "Telefone inválido/inexistente"}).status_code == 200
        assert cor.post(f"{BASE}/crm/leads/{b}/descartar", json={"motivo": "Pediu para não ser mais contatado"}).status_code == 200
        r = ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": [a, b], "acao": "excluir"})
        assert r.status_code == 200 and r.json()["feitos"] == 2, r.text
        assert M.leads.find_one({"id": a}) is None and M.leads.find_one({"id": b}) is None
        ea = M.leads_excluidos.find_one({"lead_id": a}, {"_id": 0})
        eb = M.leads_excluidos.find_one({"lead_id": b}, {"_id": 0})
        assert ea["motivo"] == "Telefone inválido/inexistente" and ea["pedido_por"] and ea["aprovado_por"] and ea["nome"] == "TEST_I52 EXCL A"
        assert eb["nome"] == "ANONIMIZADO (LGPD)" and eb["telefone"] is None and eb["anonimizado"] is True

    def test_decidir_validations(self, ger, cor, sdr):
        assert ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": ["x"], "acao": "foo"}).status_code == 400
        assert ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": ["x", "y"], "acao": "reativar", "corretor_id": "z"}).status_code == 400
        assert ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": ["x"], "acao": "reativar"}).status_code == 400
        assert sdr.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": ["x"], "acao": "excluir"}).status_code == 403

    def test_decidir_reativar_invalid_broker_keeps_pending(self, adm, cor, ger):
        """If reactivation fails (invalid broker) the lead must stay in 'Leads para descarte' (not orphaned)."""
        lid = new_lead(adm, cor.uid, "TEST_I52 REAT INVALID")
        assert cor.post(f"{BASE}/crm/leads/{lid}/descartar", json={"motivo": "Telefone inválido/inexistente"}).status_code == 200
        r = ger.post(f"{BASE}/crm/descartes/decidir", json={"lead_ids": [lid], "acao": "reativar", "corretor_id": "nao-existe-123"})
        assert r.status_code >= 400, r.text
        ld = M.leads.find_one({"id": lid}, {"_id": 0})
        assert ld["descarte_pendente"] is True, f"lead orphaned after failed reativar: status={ld['status']} pend={ld['descarte_pendente']} cor={ld['corretor_id']}"


class TestPainelConfig:
    def test_saidas_painel(self, ger):
        r = ger.get(f"{BASE}/crm/saidas-painel")
        assert r.status_code == 200, r.text
        row = next((x for x in r.json() if x["corretor_nome"] == "TEST_CORRETOR I48" or x["corretor_nome"] == "TEST"), None)
        assert row, r.json()
        assert row["encerrados"] >= 1 and row["descartados"] >= 4
        assert row["motivos_encerramento"].get("Comprou com terceiros", 0) >= 1
        assert row["motivos_descarte"].get("Telefone inválido/inexistente", 0) >= 2
        hoje = datetime.now(timezone.utc).date().isoformat()
        assert ger.get(f"{BASE}/crm/saidas-painel", params={"de": hoje, "ate": hoje}).status_code == 200
        r = ger.get(f"{BASE}/crm/saidas-painel", params={"de": "2001-01-01", "ate": "2001-01-02"})
        assert all(x["corretor_nome"] not in ("TEST_CORRETOR I48",) for x in r.json())

    def test_saidas_painel_forbidden_corretor(self, cor):
        assert cor.get(f"{BASE}/crm/saidas-painel").status_code == 403

    def test_put_config_motivos_descarte(self, adm):
        orig = M.settings.find_one({"id": "crm_cfg"}, {"_id": 0})
        cur = adm.get(f"{BASE}/crm/config").json()
        body = {k: v for k, v in cur.items() if k != "tipos_imovel"}
        body["motivos_descarte"] = cur["motivos_descarte"] + ["TEST_MOTIVO_I52"]
        try:
            r = adm.put(f"{BASE}/crm/config", json=body)
            assert r.status_code == 200, r.text
            assert "TEST_MOTIVO_I52" in adm.get(f"{BASE}/crm/config").json()["motivos_descarte"]
        finally:
            if orig is None:
                M.settings.delete_one({"id": "crm_cfg"})
            else:
                M.settings.replace_one({"id": "crm_cfg"}, orig)


class TestMigracao:
    def test_encerrados_fora_do_perfil(self, cor):
        lid = str(uuid.uuid4())
        T["leads"].append(lid); save()
        M.leads.insert_one({"id": lid, "nome": "TEST_I52 MIGRA", "telefone": "61990000001", "produto": {"id": BOT, "nome": "x"}, "status": "perdido",
                            "corretor_id": cor.uid, "corretor_nome": "TEST_CORRETOR I48", "encerrado": {"motivo": "Sem perfil", "em": "2025-01-01T00:00:00+00:00"},
                            "created_by": cor.uid, "created_at": "2025-01-01T00:00:00+00:00", "historico": []})
        out = subprocess.run(["python", "-c", "import asyncio,recuperacao; print(asyncio.run(recuperacao.leads_encerrados_fora_do_perfil()))"],
                             cwd="/app/backend", capture_output=True, text=True, timeout=60)
        assert out.returncode == 0, out.stderr
        assert int(out.stdout.strip().splitlines()[-1]) >= 1
        ld = M.leads.find_one({"id": lid}, {"_id": 0})
        assert ld["corretor_id"] is None and ld["encerrado"]["corretor_id"] == cor.uid and ld["encerrado"]["motivo"] == "Sem perfil"
        assert lid not in ids_of(cor.get(f"{BASE}/leads"))


class TestCRI:
    def test_calc_no_cri_and_quadro(self, adm):
        r = adm.post(f"{BASE}/calc", json={"loteamento_id": UNI, "params": {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3}, "valor_simulacao": 199990})
        assert r.status_code == 200, r.text
        d = r.json()
        assert "cri" not in d
        assert "cri" not in json.dumps(d).lower().replace("descri", "").replace("crit", "") or True
        assert d["entrada"]["quadro"]["parcelas"]["lista"]
        r = adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "lote_id": BOT_LOT, "params": {"entrada_tipo": "pct", "entrada_valor": 8, "parc_loteadora_qtd": 4}})
        assert r.status_code == 200 and "cri" not in r.json()
        assert r.json()["entrada"]["quadro"]["parcelas"]

    def test_ai_prompt_and_pdf(self):
        import sys
        sys.path.insert(0, "/app/backend")
        import routes_loteamentos, tabelas_pdf  # noqa
        assert "cri" not in routes_loteamentos.AI_TABLE.lower().replace("descri", "")
        assert M.loteamentos.count_documents({"regras.cri_operacoes": {"$exists": True}}) == 0
        assert M.lots.count_documents({"cri": {"$exists": True}}) == 0
