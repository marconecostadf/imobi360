# Iteration 100: Diagnóstico da geração (POST /api/escala/diagnostico), aviso qtd_menor, motivos de vaga aberta (Personalizado/limite)
# Run serially: pytest tests/test_iter100_diag_botanico_2vagas.py -n 0 -v
import os, sys, uuid, requests, pytest
from pymongo import MongoClient
from dotenv import load_dotenv
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, H

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
BOT = "398792b0-083b-4d77-b382-a468b0df4b34"
INI, FIM = "2026-12-01", "2026-12-31"
S = {"locais": [], "escalas": [], "users": [], "exc": []}
PWD = "Teste@1234"


def login(email, pwd):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pwd, "forcar": True})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def body(lids, **kw):
    return {"inicio": INI, "fim": FIM, "local_ids": lids, **kw}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["ha"] = H(login(ADMIN["email"], ADMIN["password"]))
    S["bot_before"] = DB.plantao_locais.find_one({"id": BOT}, {"_id": 0})
    S["counts"] = {c: DB[c].count_documents({}) for c in ("escalas", "plantoes", "escala_log", "escala_snapshots", "escalas_lixeira")}
    yield
    ha = S["ha"]
    for eid in S["escalas"]:
        requests.delete(f"{API}/escalas/{eid}", headers=ha)
        for t in DB.escalas_lixeira.find({"escala_id": eid}, {"_id": 0, "id": 1}):
            requests.delete(f"{API}/escalas-lixeira/{t['id']}", headers=ha)
        DB.escalas_lixeira.delete_many({"escala_id": eid})
        DB.plantoes.delete_many({"escala_id": eid})
        DB.escala_log.delete_many({"escala_id": eid})
        DB.escala_snapshots.delete_many({"escala_id": eid})
        DB.escalas.delete_many({"id": eid})
    for x in S["exc"]:
        requests.delete(f"{API}/escala/qtd-excecoes/{x}", headers=ha)
    for lid in S["locais"]:
        requests.delete(f"{API}/plantao-locais/{lid}", headers=ha)
        DB.plantao_locais.delete_many({"id": lid})
    ids = S["users"]
    for col in ("notifications", "sessions", "sessoes_hist", "push_subs", "expo_push_tokens", "webauthn_credentials"):
        DB[col].delete_many({"user_id": {"$in": ids}})
    DB.users.delete_many({"id": {"$in": ids}})


def _test_local(qtd=None):
    b = S["bot_before"]
    payload = {"nome": f"TEST_BOT_COPIA {uuid.uuid4().hex[:4]}", "tipo": "empreendimento", "empreendimento_id": b["empreendimento_id"], "dias": b["dias"],
               "periodos": b["periodos"], "ativo": True, "prioridade": 50, "qtd": qtd or {}, "um_plantao_por_dia": False}
    r = requests.post(f"{API}/plantao-locais", json=payload, headers=S["ha"])
    assert r.status_code == 200, r.text
    S["locais"].append(r.json()["id"])
    return r.json()


# Diagnóstico do Botânico real (somente leitura)
def test_diag_botanico_real_54_e_nada_gravado():
    r = requests.post(f"{API}/escala/diagnostico", json=body([BOT]), headers=S["ha"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["gravado"] is False
    assert d["resumo"]["vagas"] == 54 and d["resumo"]["preenchidas"] == 54 and d["resumo"]["abertas"] == 0, d["resumo"]
    assert d["resumo"]["dias_turno"] == 27
    ln = d["linhas"][0]
    for k in ("data", "local", "periodo", "vagas_periodo", "configuradas", "origem", "preenchidas", "motivo", "regras_quebradas", "descartados"):
        assert k in ln
    assert all(x["configuradas"] == 2 and x["origem"] == "vagas do período" for x in d["linhas"])
    assert not any(a["tipo"] == "qtd_menor" for a in d["avisos"])
    assert isinstance(d["corretores"], list) and len(d["corretores"]) >= 1
    now = {c: DB[c].count_documents({}) for c in S["counts"]}
    assert now == S["counts"], (now, S["counts"])
    assert DB.plantao_locais.find_one({"id": BOT}, {"_id": 0}) == S["bot_before"]


# Cópia TEST com grade = 1 → origem grade + aviso qtd_menor; gerar também retorna o aviso
def test_test_local_grade_1_diag_e_gerar():
    b = S["bot_before"]
    pid = b["periodos"][0]["id"]
    lc = _test_local({str(d): {pid: 1} for d in b["dias"]})
    lid = lc["id"]
    assert lc["periodos"][0]["id"] == pid
    r = requests.post(f"{API}/escala/diagnostico", json=body([lid]), headers=S["ha"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert all(x["configuradas"] == 1 and x["vagas_periodo"] == 2 and x["origem"].startswith("grade do local") for x in d["linhas"])
    assert d["resumo"]["vagas"] == 27 and d["resumo"]["preenchidas"] == 27
    qm = [a for a in d["avisos"] if a["tipo"] == "qtd_menor"]
    assert len(qm) == 1 and "grade (1) menor que as vagas do período (2)" in qm[0]["mensagem"], qm
    r = requests.post(f"{API}/escalas/gerar", json=body([lid], nome="TEST_ESCALA grade1"), headers=S["ha"])
    assert r.status_code == 200, r.text
    e = r.json()
    S["escalas"].append(e["id"])
    assert any(a["tipo"] == "qtd_menor" and "(1) menor que as vagas do período (2)" in a["mensagem"] for a in e["avisos"])
    assert len(e["plantoes"]) == 27


# Exceção de quantidade = 1 numa cópia sem grade → origem exceção + aviso qtd_menor (exceção)
def test_test_local_excecao_1():
    lc = _test_local()
    r = requests.post(f"{API}/escala/qtd-excecoes", json={"local_id": lc["id"], "inicio": "2026-12-07", "fim": "2026-12-12", "qtd": 1, "motivo": "TEST reforma"}, headers=S["ha"])
    assert r.status_code == 200, r.text
    S["exc"].append(r.json()["id"])
    d = requests.post(f"{API}/escala/diagnostico", json=body([lc["id"]]), headers=S["ha"]).json()
    ex = [x for x in d["linhas"] if "2026-12-07" <= x["data"] <= "2026-12-12"]
    assert len(ex) == 6 and all(x["configuradas"] == 1 and x["origem"].startswith("exceção de quantidade") for x in ex), ex[:2]
    assert all(x["configuradas"] == 2 for x in d["linhas"] if x not in ex)
    qm = [a for a in d["avisos"] if a["tipo"] == "qtd_menor"]
    assert qm and "exceção (1)" in qm[0]["mensagem"] and "6 dia(s)" in qm[0]["mensagem"], qm


# Regressão: cópia TEST sem grade gera 2/2 (54 plantões preenchidos)
def test_regressao_gerar_2_de_2():
    lc = _test_local()
    r = requests.post(f"{API}/escalas/gerar", json=body([lc["id"]], nome="TEST_ESCALA 2vagas"), headers=S["ha"])
    assert r.status_code == 200, r.text
    e = r.json()
    S["escalas"].append(e["id"])
    assert len(e["plantoes"]) == 54 and e["vagas_abertas"] == 0
    assert not any(a["tipo"] == "qtd_menor" for a in e["avisos"])
    # diagnóstico com escala_id (modo edição) → coluna "na_escala" com o que está gravado; nada muda
    n0 = DB.plantoes.count_documents({"escala_id": e["id"]})
    d = requests.post(f"{API}/escala/diagnostico", json=body([lc["id"]], escala_id=e["id"]), headers=S["ha"]).json()
    assert all(x["na_escala"] == {"vagas": 2, "preenchidas": 2} for x in d["linhas"]), d["linhas"][:1]
    assert DB.plantoes.count_documents({"escala_id": e["id"]}) == n0


# Personalizado com cota pequena → motivo "cota do Personalizado atingida"
def test_personalizado_cota_motivo():
    todos = requests.get(f"{API}/escala/corretores", headers=S["ha"]).json()
    ids = [c["id"] for c in todos]
    r = requests.post(f"{API}/escala/diagnostico", json=body([BOT], modo="personalizado", quantidades={c: 2 for c in ids}), headers=S["ha"])
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["resumo"]["preenchidas"] <= 2 * len(ids) and d["resumo"]["abertas"] > 0
    va = [a for a in d["avisos"] if a["tipo"] == "vaga_aberta"]
    assert va and any("cota do Personalizado atingida (2)" in a["motivo"] for a in va), va[:1]


# Limite max_semana 1 → motivo "limite de plantões"
def test_limite_semana_motivo():
    todos = requests.get(f"{API}/escala/corretores", headers=S["ha"]).json()
    regras = [{"corretor_id": c["id"], "tipo": "limite", "max_semana": 1} for c in todos]
    d = requests.post(f"{API}/escala/diagnostico", json=body([BOT], regras=regras), headers=S["ha"]).json()
    va = [a for a in d["avisos"] if a["tipo"] == "vaga_aberta"]
    assert va and any("limite de plantões" in a["motivo"] for a in va), va[:1]


# Permissão: corretor recebe 403; sem token 401
def test_diag_corretor_403():
    assert requests.post(f"{API}/escala/diagnostico", json=body([BOT])).status_code in (401, 403)
    from test_iter40_primeiro_acesso_versoes import _cadastro
    suf = uuid.uuid4().hex[:4]
    u = {"name": f"TEST_I100 Cor Silva {suf}", "cpf": gen_cpf(), "phone": f"619{uuid.uuid4().int % 10**8:08d}", "email": f"test_i100cor_{suf}@x.com", "role": "CORRETOR"}
    r = requests.post(f"{API}/users", json=u, headers=S["ha"])
    assert r.status_code == 200, r.text
    r = r.json()
    S["users"].append(r["id"])
    tk = login(u["email"], r["temp_password"])
    requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": PWD}, headers=H(tk))
    hk = H(login(u["email"], PWD))
    requests.post(f"{API}/me/completar-cadastro", json={**_cadastro(u), "phone": u["phone"]}, headers=hk)
    requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": "CORRETOR"}, headers=S["ha"])
    hk = H(login(u["email"], PWD))
    assert requests.post(f"{API}/escala/diagnostico", json=body([BOT]), headers=hk).status_code == 403


# Real data unchanged at the end
def test_zz_real_locais_unchanged():
    assert DB.plantao_locais.find_one({"id": BOT}, {"_id": 0}) == S["bot_before"]
