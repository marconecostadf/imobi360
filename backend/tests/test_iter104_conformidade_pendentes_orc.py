# Iteration 104: conformidade on /escalas/gerar, GET /escalas-pendentes, /crm orc_n/orc_id
# Run serially: pytest tests/test_iter104_conformidade_pendentes_orc.py -n 0 -v
import os, sys, uuid, requests, pytest
from datetime import datetime, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, H

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
BOT = "398792b0-083b-4d77-b382-a468b0df4b34"
S = {"locais": [], "escalas": [], "leads": [], "orcs": []}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{API}/auth/login", json={**ADMIN, "forcar": True})
    assert r.status_code == 200, r.text
    S["ha"] = H(r.json()["token"])
    S["bot_before"] = DB.plantao_locais.find_one({"id": BOT}, {"_id": 0})
    yield
    ha = S["ha"]
    for eid in S["escalas"]:
        requests.delete(f"{API}/escalas/{eid}", headers=ha)
        DB.escalas_lixeira.delete_many({"escala_id": eid})
        DB.plantoes.delete_many({"escala_id": eid})
        DB.escala_log.delete_many({"escala_id": eid})
        DB.escala_snapshots.delete_many({"escala_id": eid})
        DB.escalas.delete_many({"id": eid})
    for lid in S["locais"]:
        requests.delete(f"{API}/plantao-locais/{lid}", headers=ha)
        DB.plantao_locais.delete_many({"id": lid})
    DB.orcamentos.delete_many({"id": {"$in": S["orcs"]}})
    DB.leads.delete_many({"id": {"$in": S["leads"]}})


# Escala: conformidade report in generation response (TEST local copy, rascunho only)
def test_gerar_conformidade():
    b = S["bot_before"]
    payload = {"nome": f"TEST_BOT_IT104 {uuid.uuid4().hex[:4]}", "tipo": "empreendimento", "empreendimento_id": b["empreendimento_id"], "dias": b["dias"],
               "periodos": b["periodos"], "ativo": True, "prioridade": 50, "qtd": {}, "um_plantao_por_dia": False}
    r = requests.post(f"{API}/plantao-locais", json=payload, headers=S["ha"])
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    S["locais"].append(lid)
    r = requests.post(f"{API}/escalas/gerar", json={"nome": "TEST_IT104", "inicio": "2026-12-01", "fim": "2026-12-14", "local_ids": [lid]}, headers=S["ha"])
    assert r.status_code == 200, r.text
    e = r.json()
    S["escalas"].append(e["id"])
    assert e["status"] in ("rascunho", "draft"), e["status"]
    conf = e.get("conformidade")
    assert isinstance(conf, list) and len(conf) >= 5, conf
    for it in conf:
        assert set(("regra", "tipo", "status", "ocorrencias")) <= set(it), it
        assert it["status"] in ("CUMPRIDA", "QUEBRADA", "NÃO SE APLICA")
        assert isinstance(it["ocorrencias"], list)
        if it["status"] != "QUEBRADA":
            assert it["ocorrencias"] == []
    regras = [c["regra"] for c in conf]
    assert "Quantidade de vagas configurada preenchida" in regras
    # persisted on GET
    g = requests.get(f"{API}/escalas/{e['id']}", headers=S["ha"])
    assert g.status_code == 200 and isinstance(g.json().get("conformidade"), list)
    assert DB.plantao_locais.find_one({"id": BOT}, {"_id": 0}) == S["bot_before"]


# Escala: pending-copies list
def test_escalas_pendentes_shape():
    r = requests.get(f"{API}/escalas-pendentes", headers=S["ha"])
    assert r.status_code == 200, r.text
    lst = r.json()
    assert isinstance(lst, list)
    for c in lst:
        for k in ("vagas_preenchidas", "celulas", "pode_aplicar", "copia_id", "origem_id"):
            assert k in c, c
        assert c["pode_aplicar"] is True  # admin
    print("pendentes:", [(c.get("nome"), c["vagas_preenchidas"]) for c in lst])


def test_escalas_pendentes_requires_auth():
    assert requests.get(f"{API}/escalas-pendentes").status_code in (401, 403)


# Meu CRM: orc_n / orc_id on leads
def test_crm_orc_n():
    cor = DB.users.find_one({"role": "CORRETOR", "ativo": {"$ne": False}}, {"_id": 0, "id": 1, "name": 1, "nome": 1})
    assert cor
    lid = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    DB.leads.insert_one({"id": lid, "nome": "TEST_IT104 Lead", "telefone": "5500000000000", "corretor_id": cor["id"], "corretor_nome": cor.get("nome") or cor.get("name"),
                         "status": "novo", "crm_etapa": "novo", "encerrado": None, "imobiliaria_id": "luh", "created_at": now, "updated_at": now, "historico": []})
    S["leads"].append(lid)

    def get():
        r = requests.get(f"{API}/crm", headers=S["ha"])
        assert r.status_code == 200, r.text
        return next(x for x in r.json()["leads"] if x["id"] == lid)
    x = get()
    assert x["orc_n"] == 0 and x["orc_id"] is None
    o1, o2 = str(uuid.uuid4()), str(uuid.uuid4())
    S["orcs"] += [o1, o2]
    DB.orcamentos.insert_one({"id": o1, "lead_id": lid, "imobiliaria_id": "luh", "nome": "TEST_IT104 orc1", "numero": 990000 + int(uuid.uuid4().int % 9000), "created_at": "2026-01-01T10:00:00+00:00"})
    x = get()
    assert x["orc_n"] == 1 and x["orc_id"] == o1
    DB.orcamentos.insert_one({"id": o2, "lead_id": lid, "imobiliaria_id": "luh", "nome": "TEST_IT104 orc2", "numero": 999100 + int(uuid.uuid4().int % 800), "created_at": "2026-01-02T10:00:00+00:00"})
    x = get()
    assert x["orc_n"] == 2 and x["orc_id"] == o2  # most recent first
    DB.orcamentos.delete_many({"id": {"$in": [o1, o2]}})
    x = get()
    assert x["orc_n"] == 0
