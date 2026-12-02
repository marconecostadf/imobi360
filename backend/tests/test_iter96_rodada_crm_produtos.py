# Iter96: Unique parcelar_imob, follow-up padrão, transferir lead, CRM TODOS, desativar/excluir produto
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
CREATED = {"users": [], "leads": [], "loteamentos": [], "orcamentos": [], "propostas": [], "produtos_excluidos": []}
SUF = uuid.uuid4().hex[:6]


def now_iso():
    return datetime.utcnow().isoformat() + "+00:00"


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s


def _mk_user(key, role, sup=None, perfil=None):
    uid = str(uuid.uuid4())
    doc = {"id": uid, "email": f"test_i96{key}_{SUF}@x.com", "name": f"TEST_I96 {key.upper()} {SUF}", "role": role, "superior_id": sup, "active": True,
           "pending": False, "cadastro_completo": True, "must_change_password": False, "produto": {"modo": "todos", "itens": []},
           "password_hash": bcrypt.hashpw(SENHA.encode(), bcrypt.gensalt()).decode(), "created_at": now_iso(), "imobiliaria_id": "luh",
           "termos_versao_aceita": (D.settings.find_one({"id": "sobre", "imobiliaria_id": "luh"}, {"_id": 0, "termos_versao": 1}) or D.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}).get("termos_versao")}
    if perfil:
        doc["perfil"] = perfil
    D.users.insert_one(doc)
    CREATED["users"].append(uid)
    return doc


def _mk_lead(nome, corretor=None, produto=None, interesse=None):
    lid = str(uuid.uuid4())
    p = produto or {"id": UNIQUE, "nome": "Condomínio Unique Club Residence One"}
    D.leads.insert_one({"id": lid, "nome": f"TEST_{nome} {SUF}", "telefone": "61900000000", "email": None, "produto": {**p, "imovel_id": None, "imovel_nome": None},
                        "produtos_interesse": interesse or [], "origem": "Teste", "status": "atribuido" if corretor else "novo",
                        "corretor_id": corretor["id"] if corretor else None, "corretor_nome": corretor["name"] if corretor else None, "crm_etapa": "novo",
                        "encerrado": None, "created_at": now_iso(), "observacoes": [], "historico": [], "proprio": False, "imobiliaria_id": "luh", "created_by": None})
    CREATED["leads"].append(lid)
    return lid


def _tick():
    code = "import asyncio, tenant, rodada_crm; tenant.definir('luh'); asyncio.run(rodada_crm.fu_padrao_tick(forcar=True))"
    r = subprocess.run([sys.executable, "-c", code], cwd="/app/backend", capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]


@pytest.fixture(scope="module")
def adm():
    return _login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def team():
    g1 = _mk_user("g1", "GERENTE")
    c1 = _mk_user("c1", "CORRETOR", g1["id"])
    c2 = _mk_user("c2", "CORRETOR", g1["id"])
    g2 = _mk_user("g2", "GERENTE")
    c3 = _mk_user("c3", "CORRETOR", g2["id"])
    sdr = _mk_user("sdr", "SDR", g1["id"])
    return {"g1": g1, "c1": c1, "c2": c2, "g2": g2, "c3": c3, "sdr": sdr}


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    L = CREATED["leads"]
    D.leads.delete_many({"id": {"$in": L}})
    D.fu_eventos.delete_many({"lead_id": {"$in": L}})
    D.crm_followups.delete_many({"lead_id": {"$in": L}})
    D.fu_contatos.delete_many({"lead_id": {"$in": L}})
    D.agenda.delete_many({"lead_id": {"$in": L}})
    D.leads_excluidos.delete_many({"$or": [{"id": {"$in": L}}, {"lead_id": {"$in": L}}]}) if "leads_excluidos" in D.list_collection_names() else None
    D.notifications.delete_many({"user_id": {"$in": CREATED["users"]}})
    D.notifications.delete_many({"message": {"$regex": f"TEST_.*{SUF}|TESTE PROD {SUF}"}})
    D.notifications.delete_many({"title": {"$regex": f"TEST_.*{SUF}|TESTE PROD {SUF}"}})
    D.loteamentos.delete_many({"id": {"$in": CREATED["loteamentos"]}})
    D.orcamentos.delete_many({"id": {"$in": CREATED["orcamentos"]}})
    D.propostas.delete_many({"id": {"$in": CREATED["propostas"]}})
    D.produtos_excluidos.delete_many({"produto_id": {"$in": CREATED["loteamentos"]}})
    D.sessions.delete_many({"user_id": {"$in": CREATED["users"]}}) if "sessions" in D.list_collection_names() else None
    D.users.delete_many({"id": {"$in": CREATED["users"]}})


# ---------- Item 1: calc Unique parcelar_imob ----------
def _calc(s, params):
    lot = D.lots.find_one({"loteamento_id": UNIQUE, "status": "disponivel"}, {"_id": 0, "id": 1})
    r = s.post(f"{BASE}/api/calc", json={"loteamento_id": UNIQUE, "lote_id": lot["id"], "params": params})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("pctv", [3, 2])
def test_calc_parcelar_imob(adm, pctv):
    base = {"entrada_tipo": "pct", "entrada_valor": pctv, "entrada_parcelas": 3, "prazo": 60}
    sim = _calc(adm, base)
    nao = _calc(adm, {**base, "parcelar_imob": False})
    es, en = sim["entrada"], nao["entrada"]
    assert es["parcelar_imob_disponivel"] is True and es["parcelar_imob"] is True
    assert len(es["comissao_parcelas"]) == 3
    assert en["parcelar_imob_disponivel"] is True and en["parcelar_imob"] is False
    assert en["comissao_parcelas"] == []
    assert abs(en["ato"] - (en["urba"] + en["comissao"])) < 0.011
    assert sim["saldo"] == nao["saldo"]
    if pctv == 3:
        assert abs(es["ato_imob"] - 5999.7) < 0.011, es["ato_imob"]
        assert abs(en["ato"] - 15999.2) < 0.011, en["ato"]


def test_calc_sem_parcelas_nao_disponivel(adm):
    r = _calc(adm, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 60})
    assert r["entrada"]["parcelar_imob_disponivel"] is False


# ---------- Item 3: follow-up padrão ----------
def test_fu_cfg_get_put(adm):
    r = adm.get(f"{BASE}/api/config/followup-padrao")
    assert r.status_code == 200
    seqs = r.json()["sequencias"]
    geral = [s for s in seqs if not s["produto_id"] and not s["etapa"]]
    assert geral and [e["dias"] for e in geral[0]["etapas"]][:5] == [1, 3, 7, 15, 30]
    assert all(e["canal"] == "whatsapp" for e in geral[0]["etapas"])
    # PUT same config (no change) ok; invalid hora → 400; without geral → 400
    assert adm.put(f"{BASE}/api/config/followup-padrao", json={"sequencias": seqs}).status_code == 200
    bad = [{**geral[0], "etapas": [{**geral[0]["etapas"][0], "hora": "25:00"}]}]
    assert adm.put(f"{BASE}/api/config/followup-padrao", json={"sequencias": bad}).status_code == 400
    sem_geral = [{**geral[0], "produto_id": UNIQUE}]
    assert adm.put(f"{BASE}/api/config/followup-padrao", json={"sequencias": sem_geral}).status_code == 400


def test_fu_put_forbidden_corretor(team):
    c = _login(team["c1"]["email"], SENHA)
    r = c.get(f"{BASE}/api/config/followup-padrao")
    assert c.put(f"{BASE}/api/config/followup-padrao", json={"sequencias": r.json()["sequencias"]}).status_code == 403


def test_fu_padrao_fluxo(adm, team):
    lid = _mk_lead("FU", team["c1"])
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    fp = ld.get("fu_padrao")
    assert fp and fp["ativo"] and fp["etapa_n"] == 1 and ld["fu_origem"] == "padrao", fp
    hoje = datetime.now(TZ).date()
    esp = datetime(hoje.year, hoje.month, hoje.day, 9, 0, tzinfo=TZ) + timedelta(days=1)
    assert datetime.fromisoformat(ld["proximo_followup"]) == esp, ld["proximo_followup"]
    c = _login(team["c1"]["email"], SENHA)
    v = c.get(f"{BASE}/api/crm/leads/{lid}/fu-padrao").json()
    assert v["ativo"] and v["etapa_n"] == 1 and v["canal"] == "whatsapp" and "Test_Fu" in v["texto"], v
    assert "[" not in v["texto"].replace("[link da simulação]", "")
    # concluido → etapa 2 at inicio + 3 days
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "concluido", "texto": "ok", "canal": "whatsapp", "resultado": "conversou"})
    assert r.status_code == 200, r.text
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["etapa_n"] == 2
    assert datetime.fromisoformat(ld["proximo_followup"]) == esp + timedelta(days=2), ld["proximo_followup"]
    # sem_contato → next business day
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "sem_contato", "canal": "ligacao"})
    assert r.status_code == 200
    d = datetime.fromisoformat(r.json()["proximo"]).astimezone(TZ).date()
    assert d > hoje and d.weekday() < 5 and (d - hoje).days <= 3
    # reagendar
    fut = (datetime.now(TZ) + timedelta(days=5)).replace(hour=10, minute=0, second=0, microsecond=0)
    r = c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "reagendar", "data": fut.isoformat()})
    assert r.status_code == 200
    assert c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "reagendar", "data": "2020-01-01T10:00:00-03:00"}).status_code == 400
    assert c.post(f"{BASE}/api/crm/leads/{lid}/fu-padrao", json={"acao": "xx"}).status_code == 400
    # corretor own follow-up → suspend
    own = (datetime.now(TZ) + timedelta(days=2)).isoformat()
    assert c.post(f"{BASE}/api/crm/leads/{lid}/followup", json={"data": own}).status_code == 200
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["suspenso"] is True and ld["fu_origem"] == "corretor", ld["fu_padrao"]
    # clear → resume
    assert c.post(f"{BASE}/api/crm/leads/{lid}/followup", json={"data": None}).status_code == 200
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["ativo"] and not ld["fu_padrao"]["suspenso"] and ld["fu_origem"] == "padrao", ld["fu_padrao"]
    # relatorio / atrasados
    r = adm.get(f"{BASE}/api/followups/relatorio")
    assert r.status_code == 200
    row = [x for x in r.json()["linhas"] if x["corretor_id"] == team["c1"]["id"]]
    assert row and row[0]["realizados_padrao"] >= 1 and row[0]["sem_contato"] >= 1 and row[0]["reagendados"] >= 1, row
    assert adm.get(f"{BASE}/api/followups/atrasados").status_code == 200
    assert c.get(f"{BASE}/api/followups/relatorio").status_code == 403
    # perdido → stop
    D.leads.update_one({"id": lid}, {"$set": {"status": "perdido"}})
    _tick()
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["fu_padrao"]["ativo"] is False and ld.get("proximo_followup") is None


def test_fu_atrasados_lista(adm, team):
    lid = _mk_lead("ATRAS", team["c2"])
    D.leads.update_one({"id": lid}, {"$set": {"proximo_followup": "2020-01-01T12:00:00+00:00", "fu_origem": "corretor", "fu_padrao": {"ativo": False}}})
    r = adm.get(f"{BASE}/api/followups/atrasados").json()
    ids = [l["id"] for g in r for l in g["leads"]]
    assert lid in ids


# ---------- Item 4: transferir ----------
def test_transfer_permissoes(team):
    lid = _mk_lead("TR0", team["c1"])
    for k in ("c1", "sdr"):
        s = _login(team[k]["email"], SENHA)
        assert s.post(f"{BASE}/api/leads/transferir", json={"lead_ids": [lid], "corretor_id": team["c2"]["id"]}).status_code == 403


def test_transfer_mesma_equipe(adm, team):
    lid = _mk_lead("TR1", team["c1"])
    c1 = _login(team["c1"]["email"], SENHA)
    r = c1.post(f"{BASE}/api/leads/{lid}/observacoes", json={"texto": "nota do c1"})
    if r.status_code >= 400:
        D.leads.update_one({"id": lid}, {"$push": {"observacoes": {"id": "x", "texto": "nota do c1", "autor": team["c1"]["name"], "autor_id": team["c1"]["id"], "data": now_iso()}}})
    g1 = _login(team["g1"]["email"], SENHA)
    r = g1.post(f"{BASE}/api/leads/transferir", json={"lead_ids": [lid], "corretor_id": team["c2"]["id"], "motivo": "teste"})
    assert r.status_code == 200, r.text
    assert r.json()["mesma_equipe"] == 1
    n_dest = list(D.notifications.find({"user_id": team["c2"]["id"]}, {"_id": 0, "title": 1}))
    assert any(n["title"] == f"Novo lead recebido: TEST_TR1 {SUF}" for n in n_dest), n_dest
    assert D.notifications.count_documents({"user_id": team["c1"]["id"], "message": {"$regex": "TR1"}}) == 0
    c2 = _login(team["c2"]["email"], SENHA)
    d = c2.get(f"{BASE}/api/leads/{lid}").json()
    assert "historico_superior" not in d
    assert d["observacoes"] and all(o["autor"] == "Atendimento anterior" for o in d["observacoes"]), d["observacoes"]
    assert team["c1"]["name"] not in str(d), "nome do corretor anterior vazou"
    sup = g1.get(f"{BASE}/api/leads/{lid}").json()
    assert sup.get("historico_superior") and sup["historico_superior"][0]["de_id"] == team["c1"]["id"]


def test_transfer_outra_equipe(adm, team):
    lid = _mk_lead("TR2", team["c1"])
    r = adm.post(f"{BASE}/api/leads/transferir", json={"lead_ids": [lid], "corretor_id": team["c3"]["id"], "motivo": "x"})
    assert r.status_code == 200 and r.json()["outra_equipe"] == 1, r.text
    assert D.notifications.count_documents({"user_id": team["c3"]["id"], "message": {"$regex": "TR2"}}) >= 1
    ld = D.leads.find_one({"id": lid}, {"_id": 0})
    assert ld["corretor_id"] == team["c3"]["id"]


def test_transfer_lote_destinos(adm, team):
    a, b = _mk_lead("TRB1", team["c1"]), _mk_lead("TRB2", team["c1"])
    r = adm.post(f"{BASE}/api/leads/transferir", json={"lead_ids": [a, b], "corretor_id": team["c2"]["id"]})
    assert r.status_code == 200 and r.json()["transferidos"] == 2
    ds = adm.get(f"{BASE}/api/leads-transferir/destinos")
    assert ds.status_code == 200 and any(u["id"] == team["c2"]["id"] for u in ds.json())


# ---------- Item 5: CRM TODOS ----------
def test_crm_todos(adm, team):
    lid = _mk_lead("TODOS", team["c1"])
    r = adm.get(f"{BASE}/api/crm/todos")
    assert r.status_code == 200 and any(x["id"] == lid for x in r.json())
    assert _login(team["c1"]["email"], SENHA).get(f"{BASE}/api/crm/todos").status_code == 403
    assert _login(team["sdr"]["email"], SENHA).get(f"{BASE}/api/crm/todos").status_code == 200


# ---------- Item 7: produtos ----------
def _prod(adm, nome):
    r = adm.post(f"{BASE}/api/loteamentos", json={"nome": f"TESTE PROD {SUF} {nome}", "motor": "padrao"})
    assert r.status_code in (200, 201), r.text
    pid = r.json()["id"]
    CREATED["loteamentos"].append(pid)
    return pid


def test_produto_desativar_reativar_excluir(adm):
    pid = _prod(adm, "A")
    imp = adm.get(f"{BASE}/api/loteamentos/{pid}/impacto").json()
    assert imp["pode_excluir"] is True and imp["vendas"] == 0
    assert adm.post(f"{BASE}/api/loteamentos/{pid}/desativar", json={"motivo": "t"}).status_code == 200
    assert pid not in [x["id"] for x in adm.get(f"{BASE}/api/loteamentos").json()]
    pr = adm.get(f"{BASE}/api/produtos").json()
    assert pid not in str(pr)
    assert pid in [x["id"] for x in adm.get(f"{BASE}/api/loteamentos?desativados=true").json()]
    assert adm.post(f"{BASE}/api/loteamentos/{pid}/reativar", json={"motivo": "t"}).status_code == 200
    assert pid in [x["id"] for x in adm.get(f"{BASE}/api/loteamentos").json()]
    assert adm.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "", "confirmacao": "EXCLUIR"}).status_code == 400
    assert adm.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "x", "confirmacao": "excluir"}).status_code == 400
    r = adm.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "teste", "confirmacao": "EXCLUIR"})
    assert r.status_code == 200, r.text
    assert D.loteamentos.count_documents({"id": pid}) == 0


def test_produto_com_vinculos(adm, team):
    pid = _prod(adm, "B")
    pnome = f"TESTE PROD {SUF} B"
    so = _mk_lead("PSO", team["c1"], {"id": pid, "nome": pnome})
    mant = _mk_lead("PMANT", team["c1"], {"id": pid, "nome": pnome}, [{"id": UNIQUE, "nome": "Condomínio Unique Club Residence One"}])
    oid = str(uuid.uuid4())
    D.orcamentos.insert_one({"id": oid, "loteamento_id": pid, "lead_id": so, "imobiliaria_id": "luh", "created_at": now_iso(), "cliente_nome": "TEST_"})
    CREATED["orcamentos"].append(oid)
    g1 = _login(team["g1"]["email"], SENHA)
    imp = g1.get(f"{BASE}/api/loteamentos/{pid}/impacto")
    assert imp.status_code == 200, imp.text
    j = imp.json()
    assert j["pode_excluir"] is False and "Gerente Administrativo" in (j["bloqueio"] or "")
    assert j["contagem"]["leads_so_deste_produto"] == 1 and j["contagem"]["leads_mantidos"] == 1 and j["contagem"]["orcamentos"] == 1
    assert g1.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "x", "confirmacao": "EXCLUIR"}).status_code == 403
    r = adm.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "teste", "confirmacao": "EXCLUIR"})
    assert r.status_code == 200, r.text
    log = r.json()
    CREATED["produtos_excluidos"].append(log["id"])
    assert D.leads.count_documents({"id": so}) == 0
    m = D.leads.find_one({"id": mant}, {"_id": 0})
    assert m and m["produto"]["id"] == UNIQUE and m["produtos_interesse"] == []
    assert D.orcamentos.count_documents({"id": oid}) == 0
    lm = adm.get(f"{BASE}/api/produtos-excluidos/{log['id']}/leads")
    assert lm.status_code == 200 and [x["id"] for x in lm.json()["leads"]] == [mant]
    assert D.notifications.count_documents({"link": f"/loteamentos?mantidos={log['id']}"}) >= 1
    D.notifications.delete_many({"link": f"/loteamentos?mantidos={log['id']}"})
    D.notifications.delete_many({"message": {"$regex": f"TESTE PROD {SUF}"}})


def test_produto_com_proposta_bloqueado(adm):
    pid = _prod(adm, "C")
    prid = str(uuid.uuid4())
    D.propostas.insert_one({"id": prid, "loteamento": {"id": pid, "nome": "TEST"}, "imobiliaria_id": "luh", "cliente_nome": "TEST_", "created_at": now_iso()})
    CREATED["propostas"].append(prid)
    imp = adm.get(f"{BASE}/api/loteamentos/{pid}/impacto").json()
    assert imp["pode_excluir"] is False and imp["vendas"] == 1 and "vendas" in imp["bloqueio"]
    r = adm.post(f"{BASE}/api/loteamentos/{pid}/excluir", json={"motivo": "x", "confirmacao": "EXCLUIR"})
    assert r.status_code == 400 and "vendas" in r.json()["detail"]
