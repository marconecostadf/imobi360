"""Iter78 – Roleta revertida a f348cce: sem exige_presenca; distribuição (qtd 2 a 2, aleatória por rodada, notificações desligadas);
Roleta do Plantão segue a escala (só entra quem marcou 'Estou no plantão'; confirmação do gerente; atribuição direta);
smoke da escala manual (criar, colocar, sem plantão, validar) sem bloco de presença. Run: pytest tests/test_iter78_roleta_regras_plantao.py -n 0 -v
Todos os dados são TEST_ e removidos por id no fim (loteamento, local, escala, plantões, roletas, leads, usuários, notificações)."""
import os
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
T0 = datetime.now(timezone.utc).isoformat()
HOJE = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
PW = "Teste@123"
REAL_RID = "ea6386a1-6b84-4c51-b87c-15656660d7c7"
ST = {"users": [], "roletas": [], "leads": [], "escalas": [], "locais": [], "lotes": []}
# primeiro acesso completo: aceita a versão vigente dos termos (gate cadastro_pendente)
TERMOS = (mdb.settings.find_one({"id": "sobre", "imobiliaria_id": {"$in": ["luh", None]}}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")
PROD = mdb.loteamentos.find_one({"nome": {"$regex": "Vale do Sol"}}, {"_id": 0, "id": 1, "nome": 1}) or mdb.loteamentos.find_one({}, {"_id": 0, "id": 1, "nome": 1})


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def mk_user(key, role="CORRETOR", **kw):
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_r78b_{key}_{SUF}@x.com", "name": f"TEST_R78B {key.upper()} {SUF}", "role": role, "imobiliaria_id": "luh",
                          "active": True, "pending": False, "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW),
                          "superior_id": None, "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "termos_versao_aceita": TERMOS, "created_at": T0, **kw})
    ST["users"].append(uid)
    return uid


def body(nome, membros, produto_id=None, **kw):
    return {"nome": nome, "produto_id": produto_id or PROD["id"], "membros": [{"user_id": u} for u in membros], "qtd_padrao": 1, "dias": [0, 1, 2, 3, 4, 5, 6],
            "hora_ini": "00:00", "hora_fim": "23:59", "status": "ativa", "confirmar_excecao": True, **kw}


def mk_roleta(adm, nome, membros, **kw):
    r = adm.post(f"{BASE}/roletas", json=body(nome, membros, **kw))
    assert r.status_code == 200, r.text
    ST["roletas"].append(r.json()["id"])
    return r.json()["id"]


def new_lead(prod=None):
    lid = str(uuid.uuid4())
    mdb.leads.insert_one({"id": lid, "nome": f"TEST_R78B LEAD {SUF} {len(ST['leads'])}", "telefone": "119" + uuid.uuid4().hex[:8].translate(str.maketrans("abcdef", "123456")),
                          "email": "", "produto": prod or PROD, "imobiliaria_id": "luh", "status": "novo", "corretor_id": None, "oferta": None, "historico": [], "passagens": [], "created_at": T0})
    ST["leads"].append(lid)
    return lid


def send(adm, rid, prod=None):
    lid = new_lead(prod)
    r = adm.post(f"{BASE}/leads/{lid}/roleta", json={"roleta_id": rid})
    assert r.status_code == 200, r.text
    ld = mdb.leads.find_one({"id": lid}, {"_id": 0})
    return (ld.get("oferta") or {}).get("corretor_id") or ld.get("corretor_id"), ld


def kb(s, rid):
    r = s.get(f"{BASE}/roletas/{rid}/kanban")
    assert r.status_code == 200, r.text
    return r.json()


def ids(k, col):
    return [c["user_id"] for c in k["colunas"][col]]


@pytest.fixture(scope="module", autouse=True)
def setup():
    ST["c"] = [mk_user(f"c{i}") for i in range(1, 5)]
    ST["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    real = mdb.roletas.find_one({"id": REAL_RID}, {"_id": 0, "historico": 0, "turno": 0})
    ST["real_before"] = {k: real.get(k) for k in ("nome", "forma", "locais", "status", "produto_id", "manter_ordem", "qtd_padrao")} if real else None
    yield
    mdb.roletas.delete_many({"id": {"$in": ST["roletas"]}})
    mdb.leads.delete_many({"id": {"$in": ST["leads"]}})
    mdb.plantoes.delete_many({"escala_id": {"$in": ST["escalas"]}})
    mdb.escalas.delete_many({"id": {"$in": ST["escalas"]}})
    mdb.escala_log.delete_many({"escala_id": {"$in": ST["escalas"]}})
    mdb.plantao_locais.delete_many({"id": {"$in": ST["locais"]}})
    mdb.loteamentos.delete_many({"id": {"$in": ST["lotes"]}})
    for c in ("sessions", "push_fila", "sessoes_hist", "notifications"):
        mdb[c].delete_many({"user_id": {"$in": ST["users"]}})
    mdb.notifications.delete_many({"created_at": {"$gte": T0}, "$or": [{"message": {"$regex": f"TEST_R78B.*{SUF}|{SUF}"}}, {"title": {"$regex": SUF}}]})
    mdb.users.delete_many({"id": {"$in": ST["users"]}})


# ---------- exige_presenca removido ----------
class TestSemExigePresenca:
    def test_api_ignora_exige_presenca(self):
        rid = mk_roleta(ST["adm"], f"TEST_R78B Exige {SUF}", ST["c"][:2], exige_presenca=True)
        doc = mdb.roletas.find_one({"id": rid}, {"_id": 0})
        assert "exige_presenca" not in doc
        lst = ST["adm"].get(f"{BASE}/roletas").json()
        assert not any("exige_presenca" in r for r in lst)
        assert ST["adm"].get(f"{BASE}/roletas/{rid}").json().get("exige_presenca") is None

    def test_nenhum_perfil_ou_roleta_com_presenca(self):
        assert mdb.roletas.count_documents({"exige_presenca": {"$exists": True}}) == 0
        assert mdb.escalas.count_documents({"presenca": {"$exists": True}}) == 0
        r = ST["adm"].get(f"{BASE}/plantoes/x/presenca-gestor")
        assert r.status_code in (404, 405)


# ---------- regras de distribuição ----------
class TestDistribuicao:
    def test_qtd_2_a_2(self):
        a, b = ST["c"][:2]
        rid = mk_roleta(ST["adm"], f"TEST_R78B Qtd2 {SUF}", [a, b], qtd_padrao=2)
        got = [send(ST["adm"], rid)[0] for _ in range(5)]
        assert got == [a, a, b, b, a], got
        assert kb(ST["adm"], rid)["rodada"] == 2

    def test_aleatoria_rodada_sem_repetir(self):
        cs = ST["c"][:3]
        rid = mk_roleta(ST["adm"], f"TEST_R78B Aleat {SUF}", cs, forma="aleatoria")
        r1 = [send(ST["adm"], rid)[0] for _ in range(3)]
        assert sorted(r1) == sorted(cs), r1  # ninguém recebe de novo antes de todos
        r2 = [send(ST["adm"], rid)[0] for _ in range(3)]
        assert sorted(r2) == sorted(cs), r2
        assert kb(ST["adm"], rid)["rodada"] == 2

    def test_notificacoes_desligadas_bloqueia(self):
        a, b = ST["c"][2:4]
        rid = mk_roleta(ST["adm"], f"TEST_R78B Notif {SUF}", [a, b])
        mdb.users.update_one({"id": a}, {"$set": {"notif_bloqueio": {"desde": T0, "motivo": "TEST"}}})
        try:
            k = kb(ST["adm"], rid)
            fora = {c["user_id"]: c for c in k["colunas"]["fora"]}
            assert a in fora and fora[a]["motivo"] == "Notificações desligadas" and fora[a]["notificacoes"] is False
            assert ids(k, "proximo") == [b]
            assert send(ST["adm"], rid)[0] == b
            assert send(ST["adm"], rid)[0] == b  # a continua fora
            r = ST["adm"].post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": a, "acao": "incluir"})
            assert r.status_code == 400 and "notificações desligadas" in r.text
        finally:
            mdb.users.update_one({"id": a}, {"$unset": {"notif_bloqueio": ""}})
        assert send(ST["adm"], rid)[0] == a


# ---------- Roleta do Plantão (TEST empreendimento + TEST escala publicada hoje) ----------
@pytest.fixture(scope="class")
def plantao():
    lot = {"id": str(uuid.uuid4()), "nome": f"TEST_R78B Emp {SUF}", "parent_id": None, "status": "ativo", "imobiliaria_id": "luh", "regras": {}}
    mdb.loteamentos.insert_one(dict(lot))
    ST["lotes"].append(lot["id"])
    loc, per = str(uuid.uuid4()), str(uuid.uuid4())
    mdb.plantao_locais.insert_one({"id": loc, "nome": f"TEST_R78B Local {SUF}", "tipo": "empreendimento", "empreendimento_id": lot["id"], "dias": [0, 1, 2, 3, 4, 5, 6],
                                   "periodos": [{"id": per, "nome": "dia", "inicio": "00:00", "fim": "23:59", "vagas": 3}], "ativo": True, "prioridade": 99, "imobiliaria_id": "luh", "created_at": T0})
    ST["locais"].append(loc)
    eid = str(uuid.uuid4())
    mdb.escalas.insert_one({"id": eid, "nome": f"TEST_R78B Esc {SUF}", "inicio": HOJE, "fim": HOJE, "local_ids": [loc], "status": "publicada", "imobiliaria_id": "luh", "created_at": T0})
    ST["escalas"].append(eid)
    c1, c2, c3 = ST["c"][:3]
    pids = {}
    for i, u in enumerate((c1, c2, c3)):
        pid = str(uuid.uuid4())
        pids[u] = pid
        mdb.plantoes.insert_one({"id": pid, "data": HOJE, "local_id": loc, "local_nome": f"TEST_R78B Local {SUF}", "periodo_id": per, "periodo_nome": "dia", "inicio": "00:00", "fim": "23:59",
                                 "vaga": i, "corretor_id": u, "corretor_nome": mdb.users.find_one({"id": u})["name"], "escala_id": eid, "status": "escalado", "historico": [], "imobiliaria_id": "luh"})
    rid = mk_roleta(ST["adm"], f"TEST_R78B Plantao {SUF}", [], produto_id=lot["id"], tipo="plantao")
    return {"rid": rid, "lot": {"id": lot["id"], "nome": lot["nome"]}, "pids": pids}


class TestPlantao:
    def test_01_ninguem_sem_presenca(self, plantao):
        k = kb(ST["adm"], plantao["rid"])
        assert k["tipo"] == "plantao" and k["em_turno"] is True and k["turno"]
        assert not ids(k, "proximo") and not ids(k, "fila")
        motivos = {c["user_id"]: c["motivo"] for c in k["colunas"]["fora"]}
        assert set(motivos) == set(ST["c"][:3])
        assert all("não confirmou \"Estou no plantão\"" in m for m in motivos.values()), motivos
        assert not any("Presença não confirmada" in (m or "") for m in motivos.values())

    def test_02_presenca_entra_e_atribuicao_direta(self, plantao):
        c1 = ST["c"][0]
        s = login(f"test_r78b_c1_{SUF}@x.com")
        r = s.post(f"{BASE}/plantoes/{plantao['pids'][c1]}/presenca")
        assert r.status_code == 200, r.text
        k = kb(ST["adm"], plantao["rid"])
        assert ids(k, "proximo") == [c1]
        assert k["colunas"]["proximo"][0]["origem"] == "Escala"
        uid, ld = send(ST["adm"], plantao["rid"], plantao["lot"])
        assert ld["corretor_id"] == c1 and ld["status"] == "atribuido", ld  # único no plantão → direto
        assert any("Atribuição direta" in h["descricao"] for h in ld["historico"])

    def test_03_segunda_presenca_roleta(self, plantao):
        c2 = ST["c"][1]
        s = login(f"test_r78b_c2_{SUF}@x.com")
        assert s.post(f"{BASE}/plantoes/{plantao['pids'][c2]}/presenca").status_code == 200
        k = kb(ST["adm"], plantao["rid"])
        assert set(ids(k, "proximo") + ids(k, "fila")) == set(ST["c"][:2])
        p = ST["adm"].get(f"{BASE}/roletas/{plantao['rid']}/plantao").json()
        assert p["modo"] == "roleta" and len(p["participantes"]) == 2
        a, _ = send(ST["adm"], plantao["rid"], plantao["lot"])
        b, _ = send(ST["adm"], plantao["rid"], plantao["lot"])
        assert {a, b} == set(ST["c"][:2])

    def test_04_confirmacao_gerente_inclui_sem_presenca(self, plantao):
        c1, c2, c3 = ST["c"][:3]
        r = ST["adm"].post(f"{BASE}/roletas/{plantao['rid']}/plantao/confirmar", json={"participando": [c1, c3]})
        assert r.status_code == 200, r.text
        k = kb(ST["adm"], plantao["rid"])
        part = set(ids(k, "proximo") + ids(k, "fila") + ids(k, "recebeu"))
        assert part == {c1, c3}, part
        fora = {c["user_id"]: c["motivo"] for c in k["colunas"]["fora"]}
        assert c2 in fora and "Retirado" in fora[c2]
        c3card = next(c for c in k["colunas"]["proximo"] + k["colunas"]["fila"] if c["user_id"] == c3)
        assert c3card["origem"] == "Incluído manualmente"

    def test_05_real_roleta_intacta(self):
        real = mdb.roletas.find_one({"id": REAL_RID}, {"_id": 0})
        assert real and "exige_presenca" not in real
        assert {k: real.get(k) for k in ST["real_before"]} == ST["real_before"]
        k = kb(ST["adm"], REAL_RID)
        assert set(k["colunas"]) == {"proximo", "fila", "recebeu", "fora"}
        allc = [c for col in k["colunas"].values() for c in col]
        assert not any("Presença não confirmada" in (c.get("motivo") or "") for c in allc)


# ---------- smoke escala manual ----------
class TestEscalaManualSmoke:
    def test_manual_colocar_sem_plantao_validar(self):
        adm = ST["adm"]
        lc = adm.post(f"{BASE}/plantao-locais", json={"nome": f"TEST_R78B LocM {SUF}", "tipo": "empreendimento", "empreendimento_id": PROD["id"], "dias": [1, 2, 3, 4, 5],
                                                    "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1, "turno": "manha"}], "prioridade": 97})
        assert lc.status_code == 200, lc.text
        lc = lc.json()
        ST["locais"].append(lc["id"])
        r = adm.post(f"{BASE}/escalas/manual", json={"nome": f"TEST_R78B EscM {SUF}", "inicio": "2028-02-07", "fim": "2028-02-11", "local_ids": [lc["id"]],
                                                     "participantes": [ST["c"][0]], "presenca": {"exigir": True}})
        assert r.status_code == 200, r.text
        e = r.json()
        ST["escalas"].append(e["id"])
        assert e["montagem"] == "manual" and "presenca" not in e and len(e["plantoes"]) == 5
        per = lc["periodos"][0]["id"]
        r = adm.post(f"{BASE}/escalas/{e['id']}/colocar", json={"corretor_id": ST["c"][0], "celulas": [{"data": "2028-02-07", "local_id": lc["id"], "periodo_id": per}]})
        assert r.status_code == 200, r.text
        assert r.json()["resultados"][0].get("plantao_id")
        r = adm.post(f"{BASE}/escalas/{e['id']}/sem-plantao", json={"celulas": [{"data": "2028-02-09", "local_id": lc["id"]}], "motivo": "TEST Feriado", "remover": True})
        assert r.status_code == 200, r.text
        v = adm.get(f"{BASE}/escalas/{e['id']}/validar")
        assert v.status_code == 200, v.text
        assert {"erros", "alertas"} <= set(v.json())
