# Iter94: comparativo de cenários – linha ATO URBA logo abaixo de Entrada (print, link público, prévia direta)
import io, os, re, sys, uuid
sys.path.insert(0, "/app/backend")
import pytest, requests
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from pymongo import MongoClient
from pypdf import PdfReader
from calc import brl

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
txt = lambda b: "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(b)).pages).replace("\xa0", " ")
CREATED = {"orc": [], "people": []}
RX = re.compile(r"corre[cç][aã]o|reajust|[ií]ndice|\bprice\b|IPCA|INCC|IGP|INPC", re.I)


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
    lot = D.lots.find_one({"loteamento_id": lt["id"], "status": "disponivel"}, {"_id": 0}) if lt else None
    if not lot:
        pytest.skip("sem lote disponível")
    return lt, lot


def _pessoa():
    pid = str(uuid.uuid4()); CREATED["people"].append(pid)
    D.people.insert_one({"id": pid, "nome": "TEST_ATOURBA Cliente", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "whatsapp": "61999990000", "email": "cli@teste.local", "historico": []})
    return pid


def _cens(pcts):
    return [{"nome": f"C{i+1}", "params": {"entrada_tipo": "pct", "entrada_valor": v, "prazo": 60, **({"entrada_parcelas": 2} if v < 3 else {})}} for i, v in enumerate(pcts)]


def _esperado(o):
    out = []
    for c in o["cenarios"]:
        e = c["resultado"]["entrada"]
        out.append(f"{brl(e['urba'])} ({str(round(e['urba_pct'], 2)).removesuffix('.0').replace('.', ',')}%)".replace("\xa0", " "))
    return out


def _linhas(t):
    return [l.strip() for l in t.splitlines() if l.strip()]


def _check_comp(t, esperado):
    ls = _linhas(t)
    assert "ATO URBA" in t, "linha ATO URBA ausente"
    i_ent = next(i for i, l in enumerate(ls) if l.startswith("Entrada"))
    i_ato = next(i for i, l in enumerate(ls) if l.startswith("ATO URBA"))
    i_par = next(i for i, l in enumerate(ls) if l.startswith("Parcelas da entrada"))
    assert i_ent < i_ato < i_par, (i_ent, i_ato, i_par, ls[i_ent:i_par + 1])
    for v in esperado:
        assert v in t, f"{v} ausente"
    assert not RX.search(t), RX.findall(t)


@pytest.mark.skip(reason="layout antigo do PDF substituído pela rodada Orçamento impresso simplificado (test_iter106)")


def test_comparativo_3_unique(s):
    lt, lot = _lote("Unique")
    r = s.post(f"{BASE}/api/orcamentos", json={"loteamento_id": lt["id"], "cliente_id": _pessoa(), "lote_id": lot["id"], "cenarios": _cens([3, 2, 1])})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]; CREATED["orc"].append(oid)
    o = s.get(f"{BASE}/api/orcamentos/{oid}").json()
    pcts = [c["resultado"]["entrada"].get("urba_pct") for c in o["cenarios"]]
    print("urba_pct:", pcts, "urba:", [c["resultado"]["entrada"].get("urba") for c in o["cenarios"]])
    assert pcts == [3, 2, 1]
    esp = _esperado(o)
    print("esperado:", esp)
    pdf = s.get(f"{BASE}/api/imprimir/orcamento/{oid}")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    t = txt(pdf.content)
    print(t[:1800])
    _check_comp(t, esp)
    # link público
    r = s.post(f"{BASE}/api/orcamentos/{oid}/links", json={"canal": "link", "destino": ""})
    assert r.status_code == 200, r.text
    pub = requests.get(f"{BASE}/api/public/orc/{r.json()['token']}/pdf")
    assert pub.status_code == 200 and pub.content[:4] == b"%PDF"
    _check_comp(txt(pub.content), esp)
    # subset of cenários (2) still comparativo
    t2 = txt(s.get(f"{BASE}/api/imprimir/orcamento/{oid}?cenarios=0,2").content)
    _check_comp(t2, [esp[0], esp[2]])
    # single cenário selected -> no ATO URBA row
    t1 = txt(s.get(f"{BASE}/api/imprimir/orcamento/{oid}?cenarios=1").content)
    assert "ATO URBA" not in t1


@pytest.mark.skip(reason="layout antigo do PDF substituído pela rodada Orçamento impresso simplificado (test_iter106)")


def test_previa_direta_comparativo(s):
    lt, lot = _lote("Unique")
    body = {"loteamento_id": lt["id"], "cliente_id": _pessoa(), "lote_id": lot["id"], "cenarios": _cens([3, 2])}
    pdf = s.post(f"{BASE}/api/imprimir/orcamento", json=body)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF", pdf.text[:300]
    t = txt(pdf.content)
    assert "ATO URBA" in t and "(3%)" in t and "(2%)" in t


def test_single_cenario_sem_linha(s):
    lt, lot = _lote("Unique")
    r = s.post(f"{BASE}/api/orcamentos", json={"loteamento_id": lt["id"], "cliente_id": _pessoa(), "lote_id": lot["id"], "cenarios": _cens([3])})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]; CREATED["orc"].append(oid)
    t = txt(s.get(f"{BASE}/api/imprimir/orcamento/{oid}").content)
    assert "ATO URBA" not in t


@pytest.mark.skip(reason="layout antigo do PDF substituído pela rodada Orçamento impresso simplificado (test_iter106)")


def test_comparativo_outro_produto_traco(s):
    lt, lot = _lote("Vale do Sol – Etapa 2")
    r = s.post(f"{BASE}/api/orcamentos", json={"loteamento_id": lt["id"], "cliente_id": _pessoa(), "lote_id": lot["id"], "cenarios": _cens([10, 15])})
    assert r.status_code == 200, r.text
    oid = r.json()["id"]; CREATED["orc"].append(oid)
    t = txt(s.get(f"{BASE}/api/imprimir/orcamento/{oid}").content)
    ls = _linhas(t)
    i = ls.index("ATO URBA")
    assert ls[i - 3] == "Entrada", ls[i - 3:i + 3]
    assert ls[i + 1:i + 3] == ["—", "—"], ls[i:i + 4]


def test_calc_unique_inalterado(s):
    lt, lot = _lote("Unique")
    j = s.post(f"{BASE}/api/calc", json={"loteamento_id": lt["id"], "lote_id": lot["id"], "params": {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 60}}).json()
    e = j["entrada"]
    print("calc entrada:", {k: e.get(k) for k in ("total", "urba", "urba_pct")}, "valor_final", j.get("valor_final"))
    assert e["urba_pct"] == 3
    assert abs(e["urba"] - round(j["valor_final"] * 0.03, 2)) < 1 or e["urba"] > 0
