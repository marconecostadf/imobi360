"""Iteração 105: follow-up com canal + resultado obrigatórios e relatório Efetividade do follow-up (só leads/corretores TEST; nenhum aviso para corretores reais)."""
import os, sys, uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = {}
REAIS_ANTES = {}


def login(email, pw="Teste@1234"):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def novo_lead(cid, nome, fu_padrao=False):
    lid = str(uuid.uuid4())
    now = datetime.now(timezone.utc)
    d = {"id": lid, "nome": nome, "telefone": "61999990000", "corretor_id": cid, "corretor_nome": "TEST", "status": "em_atendimento", "crm_etapa": "novo", "imobiliaria_id": "luh",
         "created_at": now.isoformat(), "historico": [], "origem": "TEST_ORIGEM", "produto": {"id": "TEST_PROD", "nome": "TEST Produto"}, "termometro": {"valor": "morno"}}
    if fu_padrao:
        prev = (now - timedelta(hours=2)).isoformat()
        d.update({"fu_padrao": {"ativo": True, "etapa_n": 1, "seq_id": "TEST_SEQ", "etapa_id": "TEST_ET", "canal": "whatsapp", "previsto": prev, "idx": 0}, "proximo_followup": prev, "fu_origem": "padrao"})
    DB.leads.insert_one(d)
    S["leads"].append(lid)
    return lid


def contato(h, lid, canal, resultado, **kw):
    return requests.post(f"{BASE}/crm/leads/{lid}/contato", headers=h, json={"canal": canal, "resultado": resultado, "texto": "TEST", **kw})


@pytest.fixture(scope="module", autouse=True)
def setup():
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    S["hADM"] = login("admin@luhimoveis.com.br", "Admin@123")
    S["users"], S["leads"] = [], []
    for key, role, sup in (("G", "GERENTE", None), ("A", "CORRETOR", "G"), ("B", "CORRETOR", "G")):
        uid = str(uuid.uuid4()); n = f"TEST_FU105_{key}"
        DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": role, "active": True, "pending": False, "cadastro_completo": True, "must_change_password": False,
                             "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "termos_versao_aceita": adm.get("termos_versao_aceita"), "imobiliaria_id": "luh",
                             "produto": {"modo": "todos", "itens": []}, "permissions_extra": [], "perfil_atendimento": ["Todos"], "superior_id": S.get(sup) if sup else None})
        S[key] = uid; S["users"].append(uid)
    for key in ("G", "A", "B"):
        S["h" + key] = login(f"test_fu105_{key.lower()}@x.com")
    reais = [u["id"] for u in DB.users.find({"id": {"$nin": S["users"]}}, {"id": 1})]
    S["reais"] = reais
    S["t0"] = datetime.now(timezone.utc).isoformat()
    yield
    DB.fu_contatos.delete_many({"lead_id": {"$in": S["leads"]}})
    DB.fu_eventos.delete_many({"lead_id": {"$in": S["leads"]}})
    DB.crm_followups.delete_many({"lead_id": {"$in": S["leads"]}})
    DB.agenda.delete_many({"lead_id": {"$in": S["leads"]}})
    DB.orcamentos.delete_many({"lead_id": {"$in": S["leads"]}})
    DB.leads.delete_many({"id": {"$in": S["leads"]}})
    for c in ("notifications", "push_fila", "activities"):
        DB[c].delete_many({"$or": [{"user_id": {"$in": S["users"]}}, {"lead_id": {"$in": S["leads"]}}]})
    DB.audit.delete_many({"$or": [{"actor_id": {"$in": S["users"]}}, {"entity_id": {"$in": S["leads"]}}]})
    DB.sessions.delete_many({"user_id": {"$in": S["users"]}}); DB.users.delete_many({"id": {"$in": S["users"]}})


def test_01_contato_exige_canal_e_resultado():
    lid = novo_lead(S["A"], "TEST_FU105 Lead 1")
    assert contato(S["hA"], lid, "", "conversou").status_code == 400
    r = contato(S["hA"], lid, "ligacao", "")
    assert r.status_code == 400 and "RESULTADO" in r.text
    assert contato(S["hA"], lid, "fax", "conversou").status_code == 400
    assert contato(S["hA"], lid, "ligacao", "conversou").status_code == 200
    h = DB.leads.find_one({"id": lid})["historico"][-1]["descricao"] if "descricao" in DB.leads.find_one({"id": lid})["historico"][-1] else str(DB.leads.find_one({"id": lid})["historico"][-1])
    assert "Ligação" in h and "Conversou/respondeu" in h


def test_02_fu_padrao_botoes_whatsapp_ligar_e_nao_atendeu():
    lid = novo_lead(S["A"], "TEST_FU105 Lead FU", fu_padrao=True)
    u = f"{BASE}/crm/leads/{lid}/fu-padrao"
    assert requests.post(u, headers=S["hA"], json={"acao": "concluido", "canal": "", "resultado": "conversou"}).status_code == 400
    assert requests.post(u, headers=S["hA"], json={"acao": "concluido", "canal": "whatsapp", "resultado": ""}).status_code == 400
    r = requests.post(u, headers=S["hA"], json={"acao": "sem_contato", "canal": "ligacao"})
    assert r.status_code == 200, r.text
    c = DB.fu_contatos.find_one({"id": r.json()["contato_id"]})
    assert c["canal"] == "ligacao" and c["resultado"] == "nao_atendeu" and c["atrasado"] is True
    prox = datetime.fromisoformat(r.json()["proximo"])
    assert prox.astimezone().weekday() < 5 and prox > datetime.now(timezone.utc)
    DB.leads.update_one({"id": lid}, {"$set": {"fu_padrao.previsto": (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()}})
    r = requests.post(u, headers=S["hA"], json={"acao": "concluido", "canal": "whatsapp", "resultado": "nao_atendeu"})
    assert r.status_code == 200
    c = DB.fu_contatos.find_one({"id": r.json()["contato_id"]})
    assert c["canal"] == "whatsapp" and c["resultado"] == "nao_atendeu" and c["atrasado"] is False
    assert DB.leads.find_one({"id": lid})["fu_padrao"]["ativo"] is True
    up = requests.put(f"{BASE}/fu-contatos/{c['id']}/resultado", headers=S["hA"], json={"resultado": "conversou", "texto": "respondeu à tarde"})
    assert up.status_code == 200 and up.json()["resultado"] == "conversou" and up.json()["efetivo"] and up.json()["atualizacoes"][0]["de"] == "Não atendeu / sem resposta"
    lig = DB.fu_contatos.find_one({"lead_id": lid, "canal": "ligacao"})
    assert requests.put(f"{BASE}/fu-contatos/{lig['id']}/resultado", headers=S["hA"], json={"resultado": "conversou"}).status_code == 400
    assert requests.put(f"{BASE}/fu-contatos/{c['id']}/resultado", headers=S["hB"], json={"resultado": "retorno"}).status_code == 404


def test_03_termometro_e_conversao():
    lid = novo_lead(S["B"], "TEST_FU105 Lead B1")
    assert contato(S["hB"], lid, "whatsapp", "conversou").status_code == 200
    assert requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["hB"], json={"valor": "quente"}).status_code == 200
    c = DB.fu_contatos.find_one({"lead_id": lid})
    assert c["termometro_antes"] == "morno" and c["termometro_depois"] == "quente"
    DB.orcamentos.insert_one({"id": "TEST_ORC_" + lid, "lead_id": lid, "created_at": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(), "imobiliaria_id": "luh"})
    DB.agenda.insert_one({"id": "TEST_AG_" + lid, "lead_id": lid, "tipo": "visita", "status": "agendado", "created_at": (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(), "imobiliaria_id": "luh"})
    lid2 = novo_lead(S["B"], "TEST_FU105 Lead B2")
    for r in ("nao_atendeu", "nao_atendeu", "conversou"):
        assert contato(S["hB"], lid2, "ligacao", r).status_code == 200


def test_04_relatorio_equipe_proprio_e_exportacao():
    d = requests.get(f"{BASE}/followups/efetividade", headers=S["hG"]).json()
    assert d["escopo"] == "equipe"
    pc = {r["corretor_nome"]: r["canais"] for r in d["por_corretor"]}
    assert set(pc) == {"TEST_FU105_A", "TEST_FU105_B"}
    a, b = pc["TEST_FU105_A"], pc["TEST_FU105_B"]
    assert a["ligacao"]["total"] == 2 and a["ligacao"]["efetivos"] == 1 and a["ligacao"]["taxa_efetivo"] == 50.0
    assert a["whatsapp"]["total"] == 1 and a["whatsapp"]["efetivos"] == 1
    assert b["whatsapp"]["total"] == 1 and b["whatsapp"]["visitas"] == 1 and b["whatsapp"]["orcamentos"] == 1 and b["whatsapp"]["termo_subiu"] == 1 and b["whatsapp"]["taxa_conversao"] == 200.0
    assert b["ligacao"]["total"] == 3 and round(b["ligacao"]["taxa_efetivo"], 1) == 33.3
    assert d["por_canal"]["ligacao"]["total"] == 5 and d["por_canal"]["ligacao"]["pct_uso"] == round(100 * 5 / 7, 1)
    assert d["ranking"]["ligacao"]["efetivo"][0]["corretor_nome"] == "TEST_FU105_A"
    assert d["ranking"]["whatsapp"]["conversao"][0]["corretor_nome"] == "TEST_FU105_B"
    da = requests.get(f"{BASE}/followups/efetividade", headers=S["hA"]).json()
    assert da["escopo"] == "proprio" and [r["corretor_nome"] for r in da["por_corretor"]] == ["TEST_FU105_A"]
    assert requests.get(f"{BASE}/followups/efetividade", headers=S["hA"], params={"corretor_id": S["B"]}).json()["por_corretor"][0]["corretor_nome"] == "TEST_FU105_A"
    w = requests.get(f"{BASE}/followups/efetividade", headers=S["hG"], params={"canal": "whatsapp"}).json()
    assert list(w["por_canal"]) == ["whatsapp"]
    for fmt, ct in (("xlsx", "spreadsheetml"), ("pdf", "pdf")):
        r = requests.get(f"{BASE}/followups/efetividade/exportar", headers=S["hG"], params={"formato": fmt})
        assert r.status_code == 200 and ct in r.headers["content-type"]


def test_05_config_listas():
    c = requests.get(f"{BASE}/config/fu-canais", headers=S["hA"]).json()
    assert [x["id"] for x in c["canais"]] == ["ligacao", "whatsapp"] and len(c["resultados"]) == 6
    assert requests.put(f"{BASE}/config/fu-canais", headers=S["hA"], json=c).status_code == 403
    sem = {**c, "canais": [x for x in c["canais"] if x["id"] != "whatsapp"]}
    assert requests.put(f"{BASE}/config/fu-canais", headers=S["hG"], json=sem).status_code == 400
    novo = {**c, "canais": c["canais"] + [{"nome": "TEST Presencial"}]}
    r = requests.put(f"{BASE}/config/fu-canais", headers=S["hG"], json=novo)
    assert r.status_code == 200 and r.json()["canais"][-1]["id"] == "test_presencial"
    assert requests.put(f"{BASE}/config/fu-canais", headers=S["hG"], json=c).status_code == 200
    DB.settings.delete_one({"id": "fu_canal_cfg"})
    DB.audit.delete_many({"entity_id": "fu_canal_cfg"})


def test_06_nenhum_aviso_para_reais():
    for col in ("notifications", "push_fila", "activities"):
        q = {"created_at": {"$gte": S["t0"]}, "$or": [{"lead_id": {"$in": S["leads"]}}, {"message": {"$regex": "TEST_FU105"}}, {"title": {"$regex": "TEST_FU105"}}]}
        for n in DB[col].find(q, {"_id": 0, "user_id": 1, "user_ids": 1}):
            alvo = [n.get("user_id")] + (n.get("user_ids") or [])
            assert not any(x in S["reais"] for x in alvo if x), (col, n)
