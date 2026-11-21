# Iter95: parcelas da entrada com total (loteadora + imob) na tela – dados de /api/calc usados pelo CalcResult.linhasEntrada
import os, re, sys
sys.path.insert(0, "/app/backend")
import pytest, requests
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
load_dotenv("/app/frontend/.env")
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200, r.text
    ss.headers["Authorization"] = "Bearer " + r.json()["token"]
    return ss


def _lote(nome_like):
    lt = D.loteamentos.find_one({"nome": {"$regex": nome_like, "$options": "i"}}, {"_id": 0})
    lot = D.lots.find_one({"loteamento_id": lt["id"], "status": "disponivel"}, {"_id": 0}) if lt else None
    if not lot:
        pytest.skip("sem lote disponível")
    return lt, lot


def _calc(s, lt, lot, params):
    r = s.post(f"{BASE}/api/calc", json={"loteamento_id": lt["id"], "lote_id": lot["id"], "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def _nome_lot(q):
    m = re.search(r"\(([^)]+)\)\s*$", q["loteadora"]["rotulo"] or "")
    m = m.group(1) if m else None
    return "Urba" if m == "URBA" else (m or "Loteadora")


def _check_soma(p):
    lin = ([p["ato"]] if p.get("ato") else []) + p["lista"]
    for d in lin:
        assert abs(d["loteadora"] + d["imobiliaria"] - d["total"]) < 0.011, d
    assert abs(sum(d["total"] for d in lin) - p["total_entrada"]) < 0.011
    assert [d["n"] for d in p["lista"]] == list(range(1, len(p["lista"]) + 1))
    return lin


def test_unique_ato2_imob2_3parc(s):
    lt, lot = _lote("unique")
    r = _calc(s, lt, lot, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "ato_imob_valor": 2, "ato_imob_tipo": "pct", "prazo": 60})
    q = r["entrada"]["quadro"]
    assert _nome_lot(q) == "Urba", q["loteadora"]["rotulo"]
    p = q["parcelas"]
    assert p and p["ato"] and len(p["lista"]) == 3, p
    _check_soma(p)
    assert p["ato"]["loteadora"] > 0 and p["ato"]["imobiliaria"] > 0
    # entrada.total da quadro == total_entrada
    assert abs(q["total"]["valor"] - p["total_entrada"]) < 0.011


def test_unique_ato_imob_zero(s):
    lt, lot = _lote("unique")
    r = _calc(s, lt, lot, {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 3, "ato_imob_valor": 0, "ato_imob_tipo": "pct", "prazo": 60})
    p = r["entrada"]["quadro"]["parcelas"]
    _check_soma(p)
    assert p["ato"]["imobiliaria"] == 0, p["ato"]
    assert all(d["imobiliaria"] > 0 for d in p["lista"]), p["lista"]
    assert r["entrada"]["comissao_parcelada"] is True


def test_unique_avista_sem_parcelas(s):
    lt, lot = _lote("unique")
    r = _calc(s, lt, lot, {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 60})
    p = (r["entrada"].get("quadro") or {}).get("parcelas")
    assert not (p and p.get("lista")), p


def test_botanico_inter_3parc(s):
    lt, lot = _lote("bot[aâ]nico")
    r = _calc(s, lt, lot, {"parc_inter_qtd": 3, "prazo": 60})
    assert not r.get("erros"), r.get("erros")
    q = r["entrada"]["quadro"]
    assert _nome_lot(q) == "GRUPOCAP", q["loteadora"]["rotulo"]
    p = q["parcelas"]
    assert p and p["lista"], p
    lin = _check_soma(p)
    assert any(d["loteadora"] == 0 and d["imobiliaria"] > 0 for d in lin), lin
