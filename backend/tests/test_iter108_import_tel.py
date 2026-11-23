"""Iteração 108: importação – complemento/correção do telefone (E.164), crítica editável, rejeitadas e correção de importações anteriores."""
import io
import os
import pytest
import requests
from pymongo import MongoClient

B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = {}
CSV = """Nome;Telefone;Data;Termometro
TEST_IMP108 Um;99998888;10/11/2026;quente
TEST_IMP108 Dois;999998888;10/11/2026;
TEST_IMP108 Tres;(61) 9999-8888;10/11/2026;
TEST_IMP108 Quatro;61 99999-8888;10/11/2026;
TEST_IMP108 Fixo;061 3333-4444;10/11/2026;morno
TEST_IMP108 Cinco;+55 61 99999-8888;10/11/2026;
TEST_IMP108 Seis;5561999998888;10/11/2026;
TEST_IMP108 Invalido;12345;10/11/2026;
;61 98888-7777;10/11/2026;
TEST_IMP108 Data;61 97777-6666;32/13/2026;
"""


@pytest.fixture(scope="module", autouse=True)
def setup():
    s = requests.Session()
    r = s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
    s.headers["Authorization"] = "Bearer " + r["token"]
    S["s"], S["uid"] = s, r["user"]["id"]
    S["prod"] = s.get(f"{B}/importacao/produtos").json()[0]["id"]
    yield
    ids = [x["id"] for x in DB.leads.find({"nome": {"$regex": "^TEST_IMP108"}}, {"id": 1})]
    DB.agenda.delete_many({"lead_id": {"$in": ids}})
    DB.fu_eventos.delete_many({"lead_id": {"$in": ids}})
    DB.leads.delete_many({"id": {"$in": ids}})
    DB.importacoes.delete_many({"arquivo": {"$regex": "^test_imp108"}})
    DB.import_tmp.delete_many({"arquivo": {"$regex": "^test_imp108"}})
    DB.audit.delete_many({"entity_id": {"$in": ids + S.get("imps", [])}})


def ler(nome="test_imp108.csv", txt=CSV):
    r = S["s"].post(f"{B}/importacao/ler", files={"arquivo": (nome, io.BytesIO(txt.encode()), "text/csv")})
    assert r.status_code == 200, r.text
    return r.json()


def body(t, **kw):
    return {"tmp_id": t["tmp_id"], "aba": t["abas"][0]["nome"], "mapa": {"nome": 0, "telefone": 1, "data": 2, "termometro": 3}, "produto_id": S["prod"],
            "pais": "55", "ddd": "61", "nove": True, **kw}


def test_correcao_e_critica():
    t = ler()
    v = S["s"].post(f"{B}/importacao/validar", json=body(t)).json()
    L = {x["linha"]: x for x in v["linhas"]}
    for n in (2, 3, 4, 5, 7, 8):
        assert L[n]["telefone_e164"] == "+5561999998888", (n, L[n])
    assert L[6]["telefone_e164"] == "+556133334444" and L[6]["telefone_exibir"] == "+55 (61) 3333-4444"
    assert "DDD incluído" in L[2]["ajustes"] and "9 incluído" in L[2]["ajustes"]
    assert L[2]["telefone_original"] == "99998888"
    assert L[2]["status"] == "novo" and all(L[n]["status"] == "rejeitada" for n in (3, 4, 5, 7, 8))  # repetidos na planilha
    assert L[9]["erros"][0]["msg"] == "Telefone inválido" and L[10]["erros"][0]["msg"] == "Nome em branco" and L[11]["erros"][0]["msg"] == "Data inválida"
    assert v["resumo"]["prontas"] == 2 and v["resumo"]["com_erro"] == 8
    v2 = S["s"].post(f"{B}/importacao/validar", json=body(t, edicoes={"9": {"telefone": "61 96666-5555"}, "10": {"nome": "TEST_IMP108 Sem nome"}}, ignoradas=[11])).json()
    L2 = {x["linha"]: x for x in v2["linhas"]}
    assert L2[9]["status"] == "novo" and L2[9]["telefone_e164"] == "+5561966665555" and L2[10]["status"] == "novo" and L2[11]["status"] == "ignorada"
    assert v2["resumo"]["prontas"] == 4 and v2["resumo"]["ignoradas"] == 1
    sem9 = S["s"].post(f"{B}/importacao/validar", json=body(t, nove=False)).json()
    assert {x["linha"]: x for x in sem9["linhas"]}[2]["telefone_e164"] == "+556199998888"


def test_importar_e_rejeitadas():
    csv2 = "Nome;Telefone;Data;Termometro\nTEST_IMP108 A;61 95555-4444;10/11/2026;\nTEST_IMP108 B;123;10/11/2026;\nTEST_IMP108 C;61 94444-3333;10/11/2026;\n"
    t = ler("test_imp108_b.csv", csv2)
    f = S["s"].post(f"{B}/importacao/confirmar", json=body(t, edicoes={"4": {"nome": "TEST_IMP108 C corrigido"}})).json()
    S.setdefault("imps", []).append(f["id"])
    assert f["resumo"]["novos"] == 2 and f["resumo"]["rejeitadas"] == 1 and f["resumo"]["editados"] == 1 and f["resumo"]["tel_corrigidos"] == 0
    assert f["edicoes_log"][0]["original"] == "TEST_IMP108 C" and f["edicoes_log"][0]["corrigido"] == "TEST_IMP108 C corrigido"
    ld = DB.leads.find_one({"telefone_e164": "+5561955554444"})
    assert ld["telefone"] == "61955554444"
    p = S["s"].post(f"{B}/importacoes/{f['id']}/rejeitadas", json={"edicoes": {"3": {"telefone": "61 93333-2222"}}}).json()
    assert p["resumo"]["novos"] == 1
    d = S["s"].post(f"{B}/importacoes/{f['id']}/rejeitadas", json={"edicoes": {"3": {"telefone": "61 93333-2222"}}, "confirmar": True}).json()
    assert d["resumo"]["novos"] == 3 and len(d["leads"]) == 3 and DB.leads.find_one({"telefone_e164": "+5561933332222"})
    # duplicidade pelo telefone corrigido
    t3 = ler("test_imp108_c.csv", "Nome;Telefone\nTEST_IMP108 Dup;95555-4444\n")
    v = S["s"].post(f"{B}/importacao/validar", json={**body(t3), "mapa": {"nome": 0, "telefone": 1}}).json()
    assert v["linhas"][0]["status"] == "existente"


def test_corrigir_anteriores():
    base = {"importacao_id": "test-imp108", "corretor_id": S["uid"], "corretor_nome": "Admin", "status": "atribuido", "historico": [], "created_at": "2026-11-01T12:00:00+00:00", "imobiliaria_id": "luh"}
    DB.leads.insert_many([{**base, "id": "t108-a", "nome": "TEST_IMP108 Ant A", "telefone": "6191112222"},
                          {**base, "id": "t108-b", "nome": "TEST_IMP108 Ant B", "telefone": "6192223333"},
                          {**base, "id": "t108-c", "nome": "TEST_IMP108 Ant C", "telefone": "12"},
                          {**base, "id": "t108-x", "nome": "TEST_IMP108 Outro", "telefone": "61992223333", "importacao_id": None}])
    p = S["s"].post(f"{B}/importacao/telefones-anteriores/previa", json={"ddd": "61"}).json()
    st = {x["lead_id"]: x for x in p["linhas"]}
    assert st["t108-a"]["status"] == "corrigir" and st["t108-a"]["corrigido"] == "+5561991112222"
    assert st["t108-b"]["status"] == "conflito" and st["t108-c"]["status"] == "invalido"
    a = S["s"].post(f"{B}/importacao/telefones-anteriores/aplicar", json={"ddd": "61", "edicoes": {"t108-c": "61 97777-1111"}}).json()
    assert a["corrigidos"] >= 2 and any(x["lead_id"] == "t108-b" for x in a["conflitos"])
    la, lb = DB.leads.find_one({"id": "t108-a"}), DB.leads.find_one({"id": "t108-b"})
    assert la["telefone"] == "61991112222" and la["telefone_e164"] == "+5561991112222" and "corrigido" in la["historico"][-1]["descricao"]
    assert lb["telefone"] == "6192223333" and DB.leads.find_one({"id": "t108-c"})["telefone_e164"] == "+5561977771111"
