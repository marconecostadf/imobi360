# Iter98: Agenda status on follow-up padrão auto item (origem fu_padrao): remarcado=reagendar, visitou=concluido, cancelado/no_show=sem_contato, confirmado=normal
import os, sys, subprocess, uuid
from datetime import datetime, timedelta, date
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
C = {"users": [], "leads": []}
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
def cor():
    uid = str(uuid.uuid4())
    tv = (D.settings.find_one({"id": "sobre", "imobiliaria_id": IMOB}, {"_id": 0, "termos_versao": 1}) or D.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")
    doc = {"id": uid, "email": f"test_i98c_{SUF}@x.com", "name": f"TEST_I98 COR {SUF}", "role": "CORRETOR", "superior_id": None, "active": True, "pending": False,
           "cadastro_completo": True, "must_change_password": False, "produto": {"modo": "todos", "itens": []}, "termos_versao_aceita": tv,
           "password_hash": bcrypt.hashpw(SENHA.encode(), bcrypt.gensalt()).decode(), "created_at": now_iso(), "imobiliaria_id": IMOB}
    D.users.insert_one(doc)
    C["users"].append(uid)
    return doc


@pytest.fixture(scope="module")
def c(cor):
    return _login(cor["email"], SENHA)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    L = C["leads"]
    for col, f in (("leads", {"id": {"$in": L}}), ("fu_eventos", {"lead_id": {"$in": L}}), ("crm_followups", {"lead_id": {"$in": L}}), ("agenda", {"lead_id": {"$in": L}}),
                   ("notifications", {"user_id": {"$in": C["users"]}}), ("users", {"id": {"$in": C["users"]}})):
        D[col].delete_many(f)


def _mk_lead(nome, corretor):
    lid = str(uuid.uuid4())
    D.leads.insert_one({"id": lid, "nome": f"TEST_{nome} {SUF}", "telefone": "61900000000", "email": None,
                        "produto": {"id": UNIQUE, "nome": "Condomínio Unique Club Residence One", "imovel_id": None, "imovel_nome": None},
                        "produtos_interesse": [], "origem": "Teste", "status": "atribuido", "corretor_id": corretor["id"], "corretor_nome": corretor["name"], "crm_etapa": "novo",
                        "encerrado": None, "created_at": now_iso(), "observacoes": [], "historico": [], "proprio": False, "imobiliaria_id": IMOB, "created_by": None})
    C["leads"].append(lid)
    return lid


def _auto(lid):
    return list(D.agenda.find({"lead_id": lid, "origem": "fu_padrao", "status": {"$in": ["agendado", "confirmado"]}}, {"_id": 0}))


def _setup(nome, cor):
    lid = _mk_lead(nome, cor)
    _tick()
    ag = _auto(lid)
    assert len(ag) == 1, ag
    return lid, ag[0]


def _util_seguinte(d):
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def test_remarcar_auto_item(c, cor):
    lid, a = _setup("R98", cor)
    fut = (datetime.now(TZ) + timedelta(days=5)).replace(hour=14, minute=30, second=0, microsecond=0)
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "remarcado", "nova_data": fut.isoformat()})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["fu_padrao"] == "reagendar" and j["novo"], j
    old = D.agenda.find_one({"id": a["id"]}, {"_id": 0})
    assert old["status"] == "remarcado" and old["remarcado_para"] == j["novo"]["id"], old
    ag = _auto(lid)
    assert len(ag) == 1 and ag[0]["id"] == j["novo"]["id"] and ag[0]["origem"] == "fu_padrao"
    assert datetime.fromisoformat(ag[0]["inicio"]) == fut
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert datetime.fromisoformat(ld["fu_padrao"]["previsto"]) == fut and ld["fu_origem"] == "padrao" and ld["fu_padrao"]["etapa_n"] == 1
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is False and ld["fu_padrao"]["ativo"] is True
    assert len(_auto(lid)) == 1


def test_remarcar_auto_sem_data(c, cor):
    lid, a = _setup("R98N", cor)
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "remarcado"})
    assert r.status_code == 400
    assert D.agenda.find_one({"id": a["id"]})["status"] == "agendado"


def test_remarcar_auto_data_passada(c, cor):
    """Past nova_data must be rejected AND leave the auto item untouched."""
    lid, a = _setup("R98P", cor)
    past = (datetime.now(TZ) - timedelta(days=1)).isoformat()
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "remarcado", "nova_data": past})
    assert r.status_code == 400, r.text
    st = D.agenda.find_one({"id": a["id"]})["status"]
    assert st == "agendado", f"auto item left as '{st}' after rejected remarcar; active auto items={len(_auto(lid))}"


def test_visitou_auto_item(c, cor):
    lid, a = _setup("V98", cor)
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "visitou", "observacao": "TEST falei com cliente"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["fu_padrao"] == "concluido", j
    old = D.agenda.find_one({"id": a["id"]}, {"_id": 0})
    assert old and old["status"] == "visitou" and old["observacao"] == "TEST falei com cliente"
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["etapa_n"] == 2, ld["fu_padrao"]
    assert ld["status"] == "atribuido", ld["status"]
    ag = _auto(lid)
    assert len(ag) == 1 and "etapa 2" in ag[0]["descricao"] and ag[0]["inicio"] == ld["fu_padrao"]["previsto"] == j["proximo"]
    assert D.crm_followups.count_documents({"lead_id": lid, "origem": "padrao"}) == 1
    _tick()
    assert D.leads.find_one({"id": lid})["fu_padrao"]["suspenso"] is False


def test_visitou_sem_obs(c, cor):
    lid, a = _setup("V98N", cor)
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "visitou"})
    assert r.status_code == 400


@pytest.mark.parametrize("st,obs", [("cancelado", ""), ("no_show", "TEST nao atendeu")])
def test_cancel_noshow_auto_item(c, cor, st, obs):
    lid, a = _setup(f"X98{st}", cor)
    hora_orig = datetime.fromisoformat(a["inicio"]).astimezone(TZ).strftime("%H:%M")
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": st, "observacao": obs})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["fu_padrao"] == "sem_contato", j
    assert D.agenda.find_one({"id": a["id"]})["status"] == st
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["etapa_n"] == 1 and ld["status"] == "atribuido"
    ag = _auto(lid)
    assert len(ag) == 1 and ag[0]["id"] != a["id"] and "etapa 1" in ag[0]["descricao"]
    dt = datetime.fromisoformat(ag[0]["inicio"]).astimezone(TZ)
    assert dt.date() == _util_seguinte(datetime.now(TZ).date()), dt
    assert dt.strftime("%H:%M") == hora_orig, (dt, hora_orig)
    assert ag[0]["inicio"] == ld["fu_padrao"]["previsto"] == j["proximo"]


def test_confirmado_auto_item(c, cor):
    lid, a = _setup("C98", cor)
    before = D.leads.find_one({"id": lid}, {"_id": 0})["fu_padrao"]
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "confirmado"})
    assert r.status_code == 200, r.text
    assert "fu_padrao" not in r.json()
    assert D.agenda.find_one({"id": a["id"]})["status"] == "confirmado"
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"] == before
    ag = _auto(lid)
    assert len(ag) == 1 and ag[0]["id"] == a["id"]
    _tick()
    assert D.leads.find_one({"id": lid})["fu_padrao"]["suspenso"] is False
    assert len(_auto(lid)) == 1
    # confirmed auto item → visitou still follows fu path
    r = c.post(f"{BASE}/api/agenda/{a['id']}/status", json={"status": "visitou", "observacao": "TEST ok"})
    assert r.status_code == 200 and r.json().get("fu_padrao") == "concluido", r.text
    assert D.leads.find_one({"id": lid})["fu_padrao"]["etapa_n"] == 2


def test_normal_item_remarcar_unchanged(c, cor):
    lid, a = _setup("N98", cor)
    own = (datetime.now(TZ) + timedelta(days=2)).replace(microsecond=0).isoformat()
    r = c.post(f"{BASE}/api/agenda", json={"lead_id": lid, "inicio": own, "tipo": "ligacao", "descricao": "TEST own"})
    assert r.status_code == 200, r.text
    own_id = r.json()["id"]
    fut = (datetime.now(TZ) + timedelta(days=4)).replace(microsecond=0).isoformat()
    r = c.post(f"{BASE}/api/agenda/{own_id}/status", json={"status": "remarcado", "nova_data": fut})
    assert r.status_code == 200, r.text
    j = r.json()
    assert "fu_padrao" not in j and j["novo"] and j["novo"].get("origem") != "fu_padrao"
    assert D.agenda.find_one({"id": own_id})["remarcado_para"] == j["novo"]["id"]
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is True and _auto(lid) == []
