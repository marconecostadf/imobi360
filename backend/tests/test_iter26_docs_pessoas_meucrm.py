# Iteration 26: checklist documental por produto, cadastro único pessoas (papel/CPF existente), Meu CRM kanban, perfil de atendimento
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
BOT, BOT_LOTE = "99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
VV = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"
TZ = ZoneInfo("America/Sao_Paulo")
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
TAG = uuid.uuid4().hex[:6]
PEOPLE, LEADS = [], []


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.text}")
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    s.uid = r.json()["user"]["id"]
    return s


@pytest.fixture(scope="module")
def adm():
    s = _login("admin@luhimoveis.com.br", "Admin@123")
    yield s
    names = [p for p in DB.leads.find({"id": {"$in": LEADS}}, {"_id": 0, "nome": 1})]
    DB.agenda.delete_many({"lead_id": {"$in": LEADS}})
    for n in names:
        DB.notifications.delete_many({"message": {"$regex": n["nome"]}})
        DB.activities.delete_many({"message": {"$regex": n["nome"]}})
    DB.leads.delete_many({"id": {"$in": LEADS}})
    DB.people.delete_many({"id": {"$in": PEOPLE}})


@pytest.fixture(scope="module")
def ana():
    return _login("teste.ana@luhimoveis.com.br", "Teste@123")


@pytest.fixture(scope="module")
def ger():
    return _login("teste.gerente@luhimoveis.com.br", "Teste@123")


def ck(s, ec, prods):
    r = s.get(f"{BASE_URL}/api/documentos/checklist", params={"estado_civil": ec, "produtos": prods})
    assert r.status_code == 200, r.text
    return r.json()["itens"]


# ---- Item 7: checklist ----
def test_checklist_botanico_solteiro(adm):
    it = ck(adm, "Solteiro(a)", BOT)
    ids = {i["id"]: i for i in it}
    assert "estado_civil" not in ids
    for k in ("identidade", "cpf", "endereco"):
        assert ids[k]["obrigatorio"] is True
    assert "renda" not in ids


def test_checklist_vista_vale_solteiro(adm):
    it = ck(adm, "Solteiro(a)", VV)
    ec = [i for i in it if i["id"] == "estado_civil"]
    assert ec and "Certidão de nascimento" in ec[0]["descricao"] and ec[0]["obrigatorio"]


def test_checklist_casado(adm):
    it = ck(adm, "Casado(a)", BOT)
    ec = [i for i in it if i["id"] == "estado_civil"]
    assert ec and ec[0]["descricao"] == "Certidão de casamento"
    conj = [i for i in it if "cônjuge/2º proponente" in i["item"]]
    assert {i["id"] for i in conj} >= {"identidade_conjuge", "cpf_conjuge", "endereco_conjuge"}


def test_docs_exigidos_get_put_restore(adm, ana):
    r = adm.get(f"{BASE_URL}/api/loteamentos/{BOT}/documentos-exigidos")
    assert r.status_code == 200
    d = r.json()
    assert d["personalizado"] is False and len(d["itens"]) == 5
    orig = DB.loteamentos.find_one({"id": BOT}, {"_id": 0, "regras.documentos_exigidos": 1})
    try:
        itens = [{**i, **({"necessario": True, "obrigatorio": True} if i["id"] == "renda" else {})} for i in d["itens"]]
        assert ana.put(f"{BASE_URL}/api/loteamentos/{BOT}/documentos-exigidos", json={"itens": itens}).status_code == 403
        r = adm.put(f"{BASE_URL}/api/loteamentos/{BOT}/documentos-exigidos", json={"itens": itens})
        assert r.status_code == 200, r.text
        assert adm.get(f"{BASE_URL}/api/loteamentos/{BOT}/documentos-exigidos").json()["personalizado"] is True
        rd = [i for i in ck(adm, "Solteiro(a)", BOT) if i["id"] == "renda"]
        assert rd and rd[0]["obrigatorio"] is True
    finally:
        if not (orig.get("regras") or {}).get("documentos_exigidos"):
            DB.loteamentos.update_one({"id": BOT}, {"$unset": {"regras.documentos_exigidos": ""}})
    assert adm.get(f"{BASE_URL}/api/loteamentos/{BOT}/documentos-exigidos").json()["personalizado"] is False


def test_cpf_dispensado_com_rg(adm):
    cpf = _cpf()
    r = adm.post(f"{BASE_URL}/api/people", json={"nome": f"TEST_iter26 Doc {TAG}", "doc_numero": cpf, "tipos": ["cliente"], "estado_civil": "Solteiro(a)", "produtos_interesse": [BOT]})
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    PEOPLE.append(pid)
    DB.people.update_one({"id": pid}, {"$push": {"documentos": {"id": "TEST_f1", "tipo": "RG/CNH", "filename": "x.pdf"}}})
    p = adm.get(f"{BASE_URL}/api/people/{pid}").json()
    st = {i["id"]: i["status"] for i in p["checklist_documentos"]}
    assert st["identidade"] == "Anexado" and st["cpf"] == "Dispensado" and st["endereco"] == "Pendente"


# ---- Item 7: proposta bloqueia ----
def test_proposta_validar_docs(adm):
    pid = PEOPLE[0]
    r = adm.post(f"{BASE_URL}/api/propostas/validar", json={"cliente_id": pid, "loteamento_id": BOT, "lote_id": BOT_LOTE, "params": {}})
    assert r.status_code == 200, r.text
    e = [x for x in r.json()["erros"] if x.startswith("Documentos obrigatórios não anexados")]
    assert e and "Comprovante de endereço" in e[0], r.json()["erros"]


# ---- Item 8: people ----
def test_people_cpf_existente_e_papel(adm):
    cpf = _cpf()
    r = adm.post(f"{BASE_URL}/api/people", json={"nome": f"TEST_iter26 Pessoa {TAG}", "doc_numero": cpf, "tipos": ["cliente"]})
    assert r.status_code == 200
    pid = r.json()["id"]
    PEOPLE.append(pid)
    r = adm.post(f"{BASE_URL}/api/people", json={"nome": "TEST_dup", "doc_numero": cpf, "tipos": ["proprietario"]})
    assert r.status_code == 409
    det = r.json()["detail"]
    assert det["code"] == "cpf_existente" and det["id"] == pid
    r = adm.get(f"{BASE_URL}/api/people-por-doc/{cpf}")
    assert r.json()["existe"] is True and r.json()["id"] == pid and r.json()["tipos"] == ["cliente"]
    assert adm.get(f"{BASE_URL}/api/people-por-doc/{_cpf()}").json()["existe"] is False
    r = adm.post(f"{BASE_URL}/api/people/{pid}/papel", json={"papel": "proprietario", "ativo": True})
    assert r.status_code == 200 and set(r.json()["tipos"]) == {"cliente", "proprietario"}
    amb = adm.get(f"{BASE_URL}/api/people", params={"tipo": "ambos"}).json()
    assert pid in [x["id"] for x in amb] and all({"cliente", "proprietario"} <= set(x["tipos"]) for x in amb)
    srch = adm.get(f"{BASE_URL}/api/people", params={"q": cpf[:6]}).json()
    assert pid in [x["id"] for x in srch]
    r = adm.post(f"{BASE_URL}/api/people/{pid}/papel", json={"papel": "cliente", "ativo": False})
    assert r.status_code == 200 and r.json()["tipos"] == ["proprietario"]
    assert pid not in [x["id"] for x in adm.get(f"{BASE_URL}/api/people", params={"tipo": "cliente"}).json()]
    r = adm.post(f"{BASE_URL}/api/people/{pid}/papel", json={"papel": "proprietario", "ativo": False})
    assert r.status_code == 400


# ---- Item 9: perfil de atendimento + CRM ----
@pytest.fixture(scope="module")
def lead(adm, ana):
    r = adm.post(f"{BASE_URL}/api/leads", json={"nome": f"TEST_iter26 Lead {TAG}", "telefone": "11988887777", "produto_id": BOT, "tipo_imovel": "Chácara"})
    assert r.status_code == 200, r.text
    LEADS.append(r.json()["id"])
    return r.json()["id"]


def test_perfil_atribuir_conflito(adm, ana, lead):
    try:
        r = adm.put(f"{BASE_URL}/api/equipe/{ana.uid}/perfil-atendimento", json={"perfil": ["Loteamento"]})
        assert r.status_code == 200 and r.json()["perfil_atendimento"] == ["Loteamento"]
        r = adm.post(f"{BASE_URL}/api/leads/atribuir", json={"lead_ids": [lead], "corretor_id": ana.uid})
        assert r.status_code == 409, r.text
        assert "fora do perfil" in r.json()["detail"]["message"]
        r = adm.post(f"{BASE_URL}/api/leads/atribuir", json={"lead_ids": [lead], "corretor_id": ana.uid, "confirmar_excecao": True})
        assert r.status_code == 200, r.text
    finally:
        r = adm.put(f"{BASE_URL}/api/equipe/{ana.uid}/perfil-atendimento", json={"perfil": ["Todos"]})
    assert r.json()["perfil_atendimento"] == ["Todos"]
    assert DB.leads.find_one({"id": lead})["corretor_id"] == ana.uid


def test_crm_etapa_contato(adm, lead):
    d = adm.get(f"{BASE_URL}/api/crm").json()
    assert [c["nome"] for c in d["config"]["colunas"]] == ["Novo", "Em contato", "Visita agendada", "Visitou", "Em negociação", "Proposta", "Vendido"]
    assert lead in [x["id"] for x in d["leads"]]
    r = adm.post(f"{BASE_URL}/api/crm/leads/{lead}/etapa", json={"etapa": "em_contato"})
    assert r.status_code == 200
    fu = datetime.fromisoformat(r.json()["proximo_followup"])
    assert abs((fu - datetime.now(timezone.utc)) - timedelta(days=2)) < timedelta(minutes=5)
    assert adm.post(f"{BASE_URL}/api/crm/leads/{lead}/etapa", json={"etapa": "xx"}).status_code == 400
    r = adm.post(f"{BASE_URL}/api/crm/leads/{lead}/contato", json={"canal": "whatsapp", "resultado": "conversou", "texto": "TEST contato"})
    assert r.status_code == 200 and r.json()["proximo_followup"]
    ld = adm.get(f"{BASE_URL}/api/leads/{lead}").json()
    assert any("CRM: Novo → Em contato" in h.get("descricao", h.get("texto", "")) for h in ld["historico"]) or "Em contato" in str(ld["historico"])
    assert ld["contatos"][-1]["canal"] == "whatsapp" and ld["ultimo_contato"]
    assert adm.post(f"{BASE_URL}/api/crm/leads/{lead}/anotacao", json={"texto": "TEST nota", "perfil": {"renda": "5000"}, "tipo_imovel": "Casa"}).status_code == 200
    assert adm.post(f"{BASE_URL}/api/crm/leads/{lead}/anotacao", json={"tipo_imovel": "Nave"}).status_code == 400


def test_crm_visita(adm, ger, lead):
    ini = (datetime.now(TZ) + timedelta(days=3)).replace(hour=15, minute=0, second=0, microsecond=0)
    r = adm.post(f"{BASE_URL}/api/crm/leads/{lead}/visita", json={"inicio": ini.isoformat(), "local": "TEST local"})
    assert r.status_code == 200, r.text
    a = r.json()
    lb = {x["id"]: x["em"] for x in a["lembretes"]}
    v = datetime.fromisoformat(lb["vespera"]).astimezone(TZ)
    assert v.date() == (ini - timedelta(days=1)).date() and v.strftime("%H:%M") == "18:00"
    assert datetime.fromisoformat(lb["horas"]) == ini - timedelta(hours=2)
    assert lb["horas"].endswith("+00:00")
    assert DB.leads.find_one({"id": lead})["crm_etapa"] == "visita_agendada"
    n = DB.notifications.find_one({"user_id": ger.uid, "title": "Visita agendada", "message": {"$regex": f"TEST_iter26 Lead {TAG}"}})
    assert n, "gerente not notified"
    assert DB.notifications.find_one({"user_id": adm.uid, "title": "Visita agendada", "message": {"$regex": TAG}})
    r = adm.post(f"{BASE_URL}/api/agenda/{a['id']}/status", json={"status": "cancelado", "observacao": "TEST"})
    assert r.status_code == 200, r.text
    assert DB.notifications.find_one({"user_id": ger.uid, "title": "Visita cancelada", "message": {"$regex": TAG}})


def test_ana_scope_and_forbidden(ana, lead):
    d = ana.get(f"{BASE_URL}/api/crm")
    assert d.status_code == 200
    assert all(x["corretor_id"] == ana.uid for x in d.json()["leads"]) and lead in [x["id"] for x in d.json()["leads"]]
    assert ana.get(f"{BASE_URL}/api/crm/encerrados").status_code == 403
    cfg = d.json()["config"]
    assert ana.put(f"{BASE_URL}/api/crm/config", json={"colunas": cfg["colunas"], "motivos": cfg["motivos"]}).status_code == 403


def test_crm_encerrar_reativar(adm, ger, ana, lead):
    assert adm.post(f"{BASE_URL}/api/crm/leads/{lead}/encerrar", json={"motivo": "Outro"}).status_code == 400
    assert adm.post(f"{BASE_URL}/api/crm/leads/{lead}/encerrar", json={"motivo": "Xyz"}).status_code == 400
    r = adm.post(f"{BASE_URL}/api/crm/leads/{lead}/encerrar", json={"motivo": "Minha Casa Minha Vida"})
    assert r.status_code == 200
    assert lead not in [x["id"] for x in adm.get(f"{BASE_URL}/api/crm").json()["leads"]]
    e = adm.get(f"{BASE_URL}/api/crm/encerrados", params={"motivo": "Minha Casa Minha Vida"}).json()
    assert lead in [x["id"] for x in e["leads"]] and any(p["motivos"].get("Minha Casa Minha Vida") for p in e["painel"])
    assert ger.get(f"{BASE_URL}/api/crm/encerrados").status_code == 200
    r = adm.post(f"{BASE_URL}/api/crm/leads/{lead}/reativar", json={"corretor_id": ana.uid})
    assert r.status_code == 200, r.text
    ld = DB.leads.find_one({"id": lead})
    assert ld["encerrado"] is None and ld["corretor_id"] == ana.uid and ld["crm_etapa"] == "novo"
    assert lead in [x["id"] for x in ana.get(f"{BASE_URL}/api/crm").json()["leads"]]
