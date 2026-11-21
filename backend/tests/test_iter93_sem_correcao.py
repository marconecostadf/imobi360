# Iter93: proposta/orçamento impresso sem palavras de correção/índice e "Price" (só rótulos; valores iguais)
import io, os, re, sys, uuid
sys.path.insert(0, "/app/backend")
import pytest, requests
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from pymongo import MongoClient
from pypdf import PdfReader
from texto_cliente import sem_correcao
from calc import brl

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
RX = re.compile(r"corre[cç][aã]o|reajust|[ií]ndice|\bprice\b|IPCA|INCC|IGP|INPC", re.I)
txt = lambda b: "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(b)).pages)
CREATED = {"orc": [], "people": []}


# ---- unit: texto_cliente.sem_correcao
@pytest.mark.parametrize("a,b", [("Mensais (Price)", "Mensais"), ("Anuais (Price)", "Anuais"), ("Mensais (1% a.m. + IPCA)", "Mensais (1% a.m.)"),
                                 ("Entrada (INCC)", "Entrada"), ("Intermediárias (anual)", "Intermediárias (anual)"), ("12x mensais (1,00% a.m.)", "12x mensais (1,00% a.m.)"),
                                 ("Tabela Price", "Tabela"), (None, None)])
def test_sem_correcao(a, b):
    assert sem_correcao(a) == b


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    ss.headers["Authorization"] = "Bearer " + r.json()["token"]
    yield ss
    for oid in CREATED["orc"]:
        D.orc_links.delete_many({"orcamento_id": oid})
        D.orcamentos.delete_one({"id": oid})
        D.audit.delete_many({"entity_id": oid})
    for pid in CREATED["people"]:
        D.people.delete_one({"id": pid})


def _lote(nome_like):
    lt = D.loteamentos.find_one({"nome": {"$regex": nome_like}}, {"_id": 0})
    lot = D.lots.find_one({"loteamento_id": lt["id"], "status": "disponivel"}, {"_id": 0})
    return lt, lot


# ---- internal calc API unchanged (still has Price / índice)
@pytest.mark.parametrize("nome", ["Unique", "Mirante"])
def test_calc_interno_mantem_texto(s, nome):
    lt, lot = _lote(re.escape(nome))
    if not lot:
        pytest.skip("sem lote disponível")
    r = s.post(f"{BASE}/api/calc", json={"loteamento_id": lt["id"], "lote_id": lot["id"], "params": {"prazo": 60}})
    assert r.status_code == 200, r.text
    j = r.json()
    alltxt = " ".join(x["descricao"] for p in j.get("planos", []) for x in p["series"]) + " " + " ".join(p["nome"] for p in j.get("planos", []))
    print(nome, "->", alltxt[:300], "| projecao:", [p.get("projecao", {}).get("indice") for p in j.get("planos", []) if p.get("projecao")])
    assert j.get("planos")
    assert RX.search(alltxt) or any(p.get("projecao") for p in j["planos"]), "calc interno perdeu os rótulos"


def _criar(s, nome, n_cen=1):
    lt, lot = _lote(re.escape(nome))
    if not lot:
        pytest.skip("sem lote disponível")
    pid = str(uuid.uuid4()); CREATED["people"].append(pid)
    D.people.insert_one({"id": pid, "nome": "TESTE_SEMCORR Cliente", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "whatsapp": "61999990000", "email": "cli@teste.local", "historico": []})
    cen = [{"nome": f"C{i+1}", "params": {"entrada_tipo": "pct", "entrada_valor": 10 + i * 5, "prazo": 60 + i * 60}} for i in range(n_cen)]
    r = s.post(f"{BASE}/api/orcamentos", json={"loteamento_id": lt["id"], "cliente_id": pid, "lote_id": lot["id"], "cenarios": cen})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]; CREATED["orc"].append(oid)
    return oid


def _valores(o):
    vs = set()
    for c in o["cenarios"]:
        pl = next(p for p in c["resultado"]["planos"] if p["id"] == c["plano_id"]) if c.get("plano_id") else c["resultado"]["planos"][0]
        for x in pl["series"]:
            vs.add(brl(x["valor"]))
    return vs


@pytest.mark.parametrize("nome", ["Vale do Sol – Etapa 2", "Unique"])
def test_orc_impresso_e_publico(s, nome):
    oid = _criar(s, nome)
    o = s.get(f"{BASE}/api/orcamentos/{oid}").json()
    pdf = s.get(f"{BASE}/api/imprimir/orcamento/{oid}")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    t = txt(pdf.content)
    hits = sorted(set(m.group(0) for m in RX.finditer(t)))
    assert not hits, f"impressão contém {hits}"
    for v in _valores(o):
        assert v.replace("\xa0", " ") in t.replace("\xa0", " "), f"valor {v} ausente no PDF"
    r = s.post(f"{BASE}/api/orcamentos/{oid}/links", json={"canal": "link", "destino": ""})
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    pub = requests.get(f"{BASE}/api/public/orc/{tok}/pdf")
    assert pub.status_code == 200 and pub.content[:4] == b"%PDF"
    tp = txt(pub.content)
    hits = sorted(set(m.group(0) for m in RX.finditer(tp)))
    assert not hits, f"PDF público contém {hits}"
    for v in _valores(o):
        assert v.replace("\xa0", " ") in tp.replace("\xa0", " ")
    # internal JSON remains with original labels (calc untouched)
    raw = " ".join(x["descricao"] for c in o["cenarios"] for p in c["resultado"]["planos"] for x in p["series"])
    print(nome, "raw internal:", raw[:200])


def test_orc_comparativo(s):
    oid = _criar(s, "Vale do Sol – Etapa 2", n_cen=2)
    o = s.get(f"{BASE}/api/orcamentos/{oid}").json()
    assert len(o["cenarios"]) == 2
    t = txt(s.get(f"{BASE}/api/imprimir/orcamento/{oid}").content)
    print(t[:1500])
    assert "Índice de correção" not in t
    hits = sorted(set(m.group(0) for m in RX.finditer(t)))
    assert not hits, f"comparativo contém {hits}"
    for v in _valores(o):
        assert v.replace("\xa0", " ") in t.replace("\xa0", " ")
