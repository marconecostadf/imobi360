"""Iteração 106: orçamento impresso/PDF/enviado simplificado (1 cenário e comparativo). Cálculo e tela intactos; só o PDF."""
import io, os, random, re
import pytest
import requests
from pypdf import PdfReader
from pymongo import MongoClient

B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
U = ("8ccbd960-8fcf-470c-a704-a48252529b7e", "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2")
BOT = ("99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e")
S = {}
PROIBIDO = ["Composição dos pagamentos", "ATO URBA", "Ato Urba", "Intermediação", "Comissão", "URBA", "GRUPOCAP", "Price", "Saldo", "Quadro de entrada", "memória", "Total geral"]
brl = lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")  # noqa: E731


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


def txt(b):
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(b)).pages)


@pytest.fixture(scope="module", autouse=True)
def setup():
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    S["s"] = s
    S["cli"] = s.post(f"{B}/people", json={"nome": "TEST_ORC106 Cliente", "doc_numero": cpf(), "tipos": ["cliente"]}).json()["id"]
    S["orcs"] = []
    yield
    DB.orc_links.delete_many({"orcamento_id": {"$in": S["orcs"]}})
    DB.orcamentos.delete_many({"id": {"$in": S["orcs"]}})
    DB.people.delete_one({"id": S["cli"]})
    DB.audit.delete_many({"entity_id": {"$in": S["orcs"] + [S["cli"]]}})
    DB.impressoes.delete_many({"ref_id": {"$in": S["orcs"]}}) if "impressoes" in DB.list_collection_names() else None


def salvar(lot, cens):
    r = S["s"].post(f"{B}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": lot[0], "lote_id": lot[1], "cenarios": cens})
    assert r.status_code == 200, r.text
    S["orcs"].append(r.json()["id"])
    return DB.orcamentos.find_one({"id": r.json()["id"]}, {"_id": 0})


def pdfs(o):
    s = S["s"]
    a = s.get(f"{B}/orcamentos/{o['id']}/pdf")
    b = s.get(f"{B}/imprimir/orcamento/{o['id']}")
    tok = DB.orcamentos.find_one({"id": o["id"]}).get("public_token")
    out = [txt(a.content), txt(b.content)]
    if tok:
        out.append(txt(requests.get(f"{B}/public/orcamentos/{tok}/pdf").content))
    return out


def test_unique_ato_entrada_3x_plano_facil():
    o = salvar(U, [{"nome": "TEST_U", "params": {"entrada_parcelas": 3, "plano_facil": True}}])
    r = o["cenarios"][0]["resultado"]
    ps = r["entrada"]["quadro"]["parcelas"]
    for t in pdfs(o):
        for k in ("VALOR DO LOTE", "VALOR DO DESCONTO", "VALOR DO LOTE COM DESCONTO", "PLANO DE PARCELAMENTO (ENTRADA)", "PLANO DE FINANCIAMENTO", "Plano Fácil", "Índice de correção", "IPCA mensal", "TEST_ORC106", "Válido até"):
            assert k in t, k
        assert brl(ps["ato"]["total"]) in t and brl(ps["total_entrada"]) in t and "Vencimentos:" in t
        assert all(brl(d["total"]) in t for d in ps["lista"])
        assert not any(brl(d["loteadora"]) in t for d in ps["lista"] if d["loteadora"] != d["total"])
        assert not [p for p in PROIBIDO if p in t], [p for p in PROIBIDO if p in t]
        assert brl(r["valor_final"]) in t


def test_botanico_sem_desconto_mensais_anuais():
    s = S["s"]
    c = s.post(f"{B}/calc", json={"loteamento_id": BOT[0], "lote_id": BOT[1], "params": {"desconto_promocional": False}}).json()
    an = next(p["id"] for p in c["planos"] if any("Anua" in x["descricao"] for x in p["series"]))
    o = salvar(BOT, [{"nome": "TEST_B", "params": {}, "plano_id": an}])
    r = o["cenarios"][0]["resultado"]
    t = pdfs(o)[0]
    lin = t.split("\n")
    assert lin[lin.index("VALOR DO DESCONTO") + 1] == (brl(r["desconto_total"]) if r.get("desconto_total") else "—")
    assert "Parcelas mensais" in t and "Anuais / intermediárias" in t and "INCC anual" in t
    assert not [p for p in PROIBIDO if p in t]


def test_comparativo_3_cenarios():
    o = salvar(U, [{"nome": "TEST_A", "params": {"entrada_parcelas": 3, "plano_facil": True}}, {"nome": "TEST_B", "params": {}}, {"nome": "TEST_C", "params": {"entrada_valor": 10}}])
    t = pdfs(o)[0]
    assert "3 cenários" in t and t.count("VALOR DO LOTE COM DESCONTO") == 1 and "Em negrito" in t
    i = t.index("Plano Fácil")
    assert t[i:].split("\n")[1:4][1:] == ["—", "—"]
    assert not [p for p in PROIBIDO if p in t]


def test_tela_e_calculo_iguais():
    o = salvar(U, [{"nome": "TEST_T", "params": {"entrada_parcelas": 3}}])
    c = S["s"].post(f"{B}/calc", json={"loteamento_id": U[0], "lote_id": U[1], "params": {"entrada_parcelas": 3}}).json()
    assert c["valor_final"] == o["cenarios"][0]["resultado"]["valor_final"] and "composicoes" in c
    assert re.search(r"Ato/sinal\n" + re.escape(brl(c["entrada"]["quadro"]["parcelas"]["ato"]["total"])), pdfs(o)[0])
