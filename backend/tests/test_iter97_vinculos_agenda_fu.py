# Iter97: product delete keeps multi-product roletas/escalas; follow-up padrão creates Agenda item (origem fu_padrao); CRM TODOS → etapa
import os, sys, subprocess, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
import pytest, requests
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from pymongo import MongoClient
import bcrypt

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UNIQUE = "8ccbd960-8fcf-470c-a704-a48252529b7e"
TZ = ZoneInfo("America/Sao_Paulo")
SENHA = "Teste@1234"
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "leads": [], "loteamentos": [], "roletas": [], "escalas": [], "plantoes": [], "locais": []}
IMOB = (D.roletas.find_one({}, {"_id": 0, "imobiliaria_id": 1}) or {}).get("imobiliaria_id") or "luh"


def now_iso():
    return datetime.utcnow().isoformat() + "+00:00"


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def _tick():
    code = "import asyncio, tenant, rodada_crm; tenant.definir('luh'); asyncio.run(rodada_crm.fu_padrao_tick(forcar=True))"
    r = subprocess.run([sys.executable, "-c", code], cwd="/app/backend", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]


@pytest.fixture(scope="module")
def adm():
    return _login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def cor():
    uid = str(uuid.uuid4())
    tv = (D.settings.find_one({"id": "sobre", "imobiliaria_id": IMOB}, {"_id": 0, "termos_versao": 1}) or D.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")
    doc = {"id": uid, "email": f"test_i97c_{SUF}@x.com", "name": f"TEST_I97 COR {SUF}", "role": "CORRETOR", "superior_id": None, "active": True, "pending": False,
           "cadastro_completo": True, "must_change_password": False, "produto": {"modo": "todos", "itens": []}, "termos_versao_aceita": tv,
           "password_hash": bcrypt.hashpw(SENHA.encode(), bcrypt.gensalt()).decode(), "created_at": now_iso(), "imobiliaria_id": IMOB}
    D.users.insert_one(doc)
    C["users"].append(uid)
    return doc


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    L = C["leads"]
    for col, f in (("leads", {"id": {"$in": L}}), ("fu_eventos", {"lead_id": {"$in": L}}), ("crm_followups", {"lead_id": {"$in": L}}), ("fu_contatos", {"lead_id": {"$in": L}}), ("agenda", {"lead_id": {"$in": L}}),
                   ("roletas", {"id": {"$in": C["roletas"]}}), ("escalas", {"id": {"$in": C["escalas"]}}), ("plantoes", {"id": {"$in": C["plantoes"]}}),
                   ("plantao_locais", {"id": {"$in": C["locais"]}}), ("loteamentos", {"id": {"$in": C["loteamentos"]}}),
                   ("produtos_excluidos", {"produto_id": {"$in": C["loteamentos"]}}), ("notifications", {"user_id": {"$in": C["users"]}}),
                   ("notifications", {"message": {"$regex": f"TESTE PROD97 {SUF}"}}), ("users", {"id": {"$in": C["users"]}})):
        D[col].delete_many(f)


def _mk_lead(nome, corretor):
    lid = str(uuid.uuid4())
    D.leads.insert_one({"id": lid, "nome": f"TEST_{nome} {SUF}", "telefone": "61900000000", "email": None,
                        "produto": {"id": UNIQUE, "nome": "Condomínio Unique Club Residence One", "imovel_id": None, "imovel_nome": None},
                        "produtos_interesse": [], "origem": "Teste", "status": "atribuido", "corretor_id": corretor["id"], "corretor_nome": corretor["name"], "crm_etapa": "novo",
                        "encerrado": None, "created_at": now_iso(), "observacoes": [], "historico": [], "proprio": False, "imobiliaria_id": IMOB, "created_by": None})
    C["leads"].append(lid)
    return lid


# ---------- Item 7: product delete with roletas/escalas ----------
def _prod(adm, nome):
    r = adm.post(f"{BASE}/api/loteamentos", json={"nome": f"TESTE PROD97 {SUF} {nome}", "motor": "padrao"})
    assert r.status_code in (200, 201), r.text
    C["loteamentos"].append(r.json()["id"])
    return r.json()["id"]


def _ins(col, key, doc):
    doc = {"id": str(uuid.uuid4()), "imobiliaria_id": IMOB, "created_at": now_iso(), **doc}
    D[col].insert_one(dict(doc))
    C[key].append(doc["id"])
    return doc["id"]


@pytest.fixture(scope="module")
def cenario(adm):
    P, Q = _prod(adm, "P"), _prod(adm, "Q")
    L1 = _ins("plantao_locais", "locais", {"nome": f"TEST_L1 {SUF}", "tipo": "empreendimento", "empreendimento_id": P, "ativo": True})
    L2 = _ins("plantao_locais", "locais", {"nome": f"TEST_L2 {SUF}", "tipo": "empreendimento", "empreendimento_id": Q, "ativo": True})
    base = {"qtd_padrao": 1, "status": "pausada", "tipo": "plantao", "forma": "aleatoria", "membros": [], "pos": 0, "rodada": 1, "historico": [], "hora_ini": "08:00"}
    R1 = _ins("roletas", "roletas", {**base, "nome": f"TEST_R1 {SUF}", "produto_id": P, "produto_nome": "P", "locais": []})
    R2 = _ins("roletas", "roletas", {**base, "nome": f"TEST_R2 {SUF}", "produto_id": "todos", "produto_nome": "Todos", "locais": [L1, L2]})
    R3 = _ins("roletas", "roletas", {**base, "nome": f"TEST_R3 {SUF}", "produto_id": P, "produto_nome": "P", "locais": [L1, L2]})
    E1 = _ins("escalas", "escalas", {"nome": f"TEST_E1 {SUF}", "local_ids": [L1]})
    E2 = _ins("escalas", "escalas", {"nome": f"TEST_E2 {SUF}", "local_ids": [L1, L2]})
    p = {"data": "2030-01-01", "corretor_id": None}
    PE1 = _ins("plantoes", "plantoes", {**p, "escala_id": E1, "local_id": L1})
    PE2a = _ins("plantoes", "plantoes", {**p, "escala_id": E2, "local_id": L1})
    PE2b = _ins("plantoes", "plantoes", {**p, "escala_id": E2, "local_id": L2})
    return dict(P=P, Q=Q, L1=L1, L2=L2, R1=R1, R2=R2, R3=R3, E1=E1, E2=E2, PE1=PE1, PE2a=PE2a, PE2b=PE2b)


def test_impacto_contagens(adm, cenario):
    r = adm.get(f"{BASE}/api/loteamentos/{cenario['P']}/impacto")
    assert r.status_code == 200, r.text
    c = r.json()["contagem"]
    assert c["roletas"] == 1 and c["roletas_mantidas"] == 2, c
    assert c["escalas"] == 1 and c["escalas_mantidas"] == 1, c
    assert c["locais_plantao"] == 1, c


def test_excluir_produto_vinculos(adm, cenario):
    x = cenario
    before = {r["id"]: r for r in D.roletas.find({"id": {"$in": [x["R2"], x["R3"]]}}, {"_id": 0})}
    r = adm.post(f"{BASE}/api/loteamentos/{x['P']}/excluir", json={"motivo": "teste97", "confirmacao": "EXCLUIR"})
    assert r.status_code == 200, r.text
    assert D.roletas.count_documents({"id": x["R1"]}) == 0
    r2 = D.roletas.find_one({"id": x["R2"]}, {"_id": 0})
    assert r2 and r2["locais"] == [x["L2"]] and r2["produto_id"] == "todos", r2
    r3 = D.roletas.find_one({"id": x["R3"]}, {"_id": 0})
    assert r3 and r3["locais"] == [x["L2"]] and r3["produto_id"] == x["Q"], r3
    for rid, now_ in ((x["R2"], r2), (x["R3"], r3)):  # other rule fields unchanged
        b = before[rid]
        for k in ("qtd_padrao", "status", "tipo", "forma", "membros", "pos", "rodada", "hora_ini", "nome"):
            assert now_[k] == b[k], (k, now_[k], b[k])
    assert D.escalas.count_documents({"id": x["E1"]}) == 0
    assert D.plantoes.count_documents({"id": x["PE1"]}) == 0
    e2 = D.escalas.find_one({"id": x["E2"]}, {"_id": 0})
    assert e2 and e2["local_ids"] == [x["L2"]], e2
    assert D.plantoes.count_documents({"id": x["PE2a"]}) == 0
    assert D.plantoes.count_documents({"id": x["PE2b"]}) == 1
    assert D.plantao_locais.count_documents({"id": x["L1"]}) == 0 and D.plantao_locais.count_documents({"id": x["L2"]}) == 1


# ---------- Item 3: follow-up padrão → Agenda ----------
def _auto(lid):
    return list(D.agenda.find({"lead_id": lid, "origem": "fu_padrao", "status": {"$in": ["agendado", "confirmado"]}}, {"_id": 0}))


def test_fu_agenda_fluxo(adm, cor):
    lid = _mk_lead("FU97", cor)
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    ag = _auto(lid)
    assert len(ag) == 1, ag
    a = ag[0]
    assert a["tipo"] == "retorno" and a["inicio"] == ld["fu_padrao"]["previsto"] and a["corretor_id"] == cor["id"], a
    assert a["descricao"] == "Follow-up padrão – etapa 1 (WhatsApp)", a["descricao"]
    # second tick must NOT suspend
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is False and ld["fu_padrao"]["ativo"] is True, ld["fu_padrao"]
    assert len(_auto(lid)) == 1
    c = _login(cor["email"], SENHA)
    lst = c.get(f"{BASE}/api/agenda")
    assert lst.status_code == 200 and any(x["id"] == a["id"] or (x["lead_id"] == lid and x.get("origem") == "fu_padrao") for x in lst.json())
    # sem_contato → moved
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "sem_contato", "canal": "ligacao"})
    assert r.status_code == 200, r.text
    ag = _auto(lid)
    assert len(ag) == 1 and ag[0]["inicio"] == r.json()["proximo"], (ag, r.json())
    # reagendar → moved
    fut = (datetime.now(TZ) + timedelta(days=6)).replace(hour=11, minute=0, second=0, microsecond=0)
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "reagendar", "data": fut.isoformat()})
    assert r.status_code == 200, r.text
    ag = _auto(lid)
    assert len(ag) == 1 and datetime.fromisoformat(ag[0]["inicio"]) == fut, ag
    old = ag[0]["id"]
    # concluido → old removed, etapa 2 created
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "concluido", "texto": "ok", "canal": "whatsapp", "resultado": "conversou"})
    assert r.status_code == 200, r.text
    ag = _auto(lid)
    assert D.agenda.count_documents({"id": old}) == 0
    assert len(ag) == 1 and "etapa 2" in ag[0]["descricao"] and ag[0]["inicio"] == r.json()["proximo"], ag
    # tick still not suspended
    _tick()
    assert D.leads.find_one({"id": lid})["fu_padrao"]["suspenso"] is False
    # corretor own agenda → suspend + auto removed
    own = (datetime.now(TZ) + timedelta(days=2)).replace(microsecond=0).isoformat()
    r = c.post(f"{BASE}/api/agenda", json={"lead_id": lid, "inicio": own, "tipo": "ligacao", "descricao": "TEST own"})
    assert r.status_code == 200, r.text
    own_id = r.json()["id"]
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is True, ld["fu_padrao"]
    assert _auto(lid) == []
    assert D.agenda.count_documents({"id": own_id}) == 1
    # cancel own → resume → new auto item
    D.agenda.update_one({"id": own_id}, {"$set": {"status": "cancelado"}})
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["ativo"] and not ld["fu_padrao"]["suspenso"], ld["fu_padrao"]
    assert len(_auto(lid)) == 1
    # perdido → stop + removed
    D.leads.update_one({"id": lid}, {"$set": {"status": "perdido"}})
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["ativo"] is False and _auto(lid) == []


def test_fu_own_followup_suspends_and_removes(cor):
    lid = _mk_lead("FU97B", cor)
    _tick()
    assert len(_auto(lid)) == 1
    c = _login(cor["email"], SENHA)
    own = (datetime.now(TZ) + timedelta(days=2)).isoformat()
    assert c.post(f"{BASE}/api/crm/leads/{lid}/followup", json={"data": own}).status_code == 200
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is True and _auto(lid) == []


# ---------- Item 5: CRM TODOS → status (admin on other corretor's lead) ----------
def test_admin_muda_etapa_lead_de_outro(adm, cor):
    lid = _mk_lead("TODOS97", cor)
    assert any(x["id"] == lid for x in adm.get(f"{BASE}/api/crm/todos").json())
    r = adm.post(f"{BASE}/api/crm/leads/{lid}/etapa", json={"etapa": "em_atendimento"})
    if r.status_code == 400:
        cols = adm.get(f"{BASE}/api/crm/config").json()["colunas"]
        r = adm.post(f"{BASE}/api/crm/leads/{lid}/etapa", json={"etapa": cols[1]["id"]})
    assert r.status_code == 200, r.text
    assert D.leads.find_one({"id": lid})["crm_etapa"] != "novo"
