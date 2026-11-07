# Iter13: motor de cálculo v2 (Botânico, Reserva do Vale, Unique) via /api/calc, regras v2 migration, regras PUT/historico, orçamento snapshot
import os
import random
import uuid
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
VISTA = "3456a73e-1aae-42a2-bc46-6cb8d71db67f"
UNQ = "8ccbd960-8fcf-470c-a704-a48252529b7e"
SOL = "8b1ca920-c88d-4754-8f81-d201c2734f2b"


def _env(k):
    for line in open("/app/backend/.env"):
        if line.startswith(k + "="):
            return line.split("=", 1)[1].strip().strip('"')


mdb = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def price(s, i, n):
    return s / n if i == 0 else s * i / (1 - (1 + i) ** -n)


def r2(x):
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(round(x, 6))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    if r.status_code != 200:
        pytest.skip("login failed")
    ss.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return ss


def lot_of(s, lid):
    lots = s.get(f"{API}/lots", params={"loteamento_id": lid}).json()
    d = [x for x in lots if x["status"] == "disponivel"]
    assert d, "no available lot"
    return d[0]


def calc(s, lid, lote, **p):
    r = s.post(f"{API}/calc", json={"loteamento_id": lid, "lote_id": lote["id"], "params": p})
    assert r.status_code == 200, r.text
    return r.json()


def plan(res, pid):
    return next(p for p in res["planos"] if p["id"] == pid)


@pytest.fixture(scope="module")
def cleanup():
    c = {"users": [], "people": [], "orcs": []}
    yield c
    for u in c["users"]:
        mdb.users.delete_one({"id": u})
        mdb.sessions.delete_many({"user_id": u})
    for p in c["people"]:
        mdb.people.delete_one({"id": p})
    for o in c["orcs"]:
        mdb.orcamentos.delete_one({"id": o})


# ---------- Botânico ----------
class TestBotanico:
    def test_default_and_memoria(self, s):
        lot = lot_of(s, BOT)
        r = calc(s, BOT, lot)
        assert not r["erros"], r["erros"]
        v = float(lot.get("valor_final") or lot["valor_tabela"])
        ap = r2(v - 35000)
        assert r["valor_final"] == ap
        ent = r2(ap * 0.08)
        assert r["entrada"]["total"] == ent
        fin = r2(ap - ent)
        assert r["saldo"] == fin
        mem = "\n".join(r["memoria"])
        for k in ("VALOR APURADO", "ENTRADA", "VALOR A FINANCIAR", "Price", "VALOR DAS ANUAIS"):
            assert k in mem, k
        assert {p["id"] for p in r["planos"]} >= {"60", "190", "228", "anual"}
        for n in (60, 190, 228):
            assert plan(r, str(n))["series"][0]["valor"] == r2(price(fin, 0.006, n))
        an = r2(ap * 0.2)
        sr = plan(r, "anual")["series"]
        assert sr[0]["qtd"] == 216 and sr[0]["valor"] == r2(price(r2(fin - an), 0.006, 216))
        assert sr[1]["qtd"] == 18 and sr[1]["valor"] == r2(price(an, 0.072, 18))
        inter = r2(ap * 0.045)
        partes = {p["nome"]: p["valor"] for p in r["entrada"]["partes"]}
        assert partes["Intermediação imobiliária"] == inter
        assert partes["GRUPOCAP"] == r2(ent - inter)

    def test_entrada_min_and_prazo(self, s):
        lot = lot_of(s, BOT)
        r = calc(s, BOT, lot, entrada_valor=5)
        assert any("Entrada mínima" in e for e in r["erros"])
        r = calc(s, BOT, lot, prazo_direto=120)
        assert not r["erros"] and "120" in {p["id"] for p in r["planos"]}
        r = calc(s, BOT, lot, prazo_direto=240)
        assert any("Prazo máximo" in e for e in r["erros"])


# ---------- Reserva do Vale (Vista do Vale, 10% pré-venda) ----------
class TestReserva:
    def test_vista(self, s):
        lot = lot_of(s, VISTA)
        r = calc(s, VISTA, lot)
        assert not r["erros"], r["erros"]
        v = float(lot.get("valor_final") or lot["valor_tabela"])
        ap = r2(v - r2(v * 0.10))
        assert r["valor_final"] == ap
        ent = r2(ap * 0.10)
        assert r["entrada"]["total"] == ent
        partes = {p["nome"]: p["valor"] for p in r["entrada"]["partes"]}
        assert partes["IDEAL"] == r2(ent * 0.5) and r2(partes["IDEAL"] + partes["LUH IMÓVEIS"]) == ent
        fin = r2(ap - ent)
        assert plan(r, "12")["series"][0]["valor"] == r2(fin / 12)
        for n in (24, 36, 48, 60, 84, 120, 180, 240):
            assert plan(r, str(n))["series"][0]["valor"] == r2(price(fin, 0.005, n))
        an = r2(fin * 0.28)
        b = plan(r, "baloes")["series"]
        assert (b[0]["qtd"], b[0]["valor"]) == (220, r2(price(r2(fin - an), 0.005, 220)))
        assert (b[1]["qtd"], b[1]["valor"]) == (20, r2(price(an, 0.0616778, 20)))

    def test_entrada_min(self, s):
        lot = lot_of(s, VISTA)
        r = calc(s, VISTA, lot, entrada_valor=9)
        assert any("Entrada mínima" in e for e in r["erros"])


# ---------- Unique ----------
class TestUnique:
    def test_default_180(self, s):
        lot = lot_of(s, UNQ)
        T = float(lot.get("valor_final") or lot["valor_tabela"])
        r = calc(s, UNQ, lot, prazo=180)
        assert not r["erros"], r["erros"]
        urba, com = r2(T * 0.03), r2(T * 0.05)
        assert r["entrada"]["urba"] == urba and r["entrada"]["comissao"] == com and r["entrada"]["ato"] == r2(urba + com)
        saldo = r2(T - urba - com)
        assert r["saldo"] == saldo
        p = plan(r, "180")
        assert p["capitalizacao"]["meses"] == 0 and p["capitalizacao"]["saldo_capitalizado"] == saldo
        assert p["series"][-1]["valor"] == r2(price(saldo, 0.006, 180))

    def test_pf_parcelada_capitalizacao(self, s):
        lot = lot_of(s, UNQ)
        T = float(lot.get("valor_final") or lot["valor_tabela"])
        r = calc(s, UNQ, lot, plano_facil=True, entrada_parcelas=3, desconto_tipo="pct", desconto_valor=3)
        assert not r["erros"], r["erros"]
        d = r2(T * 0.03)
        V = r2(T - d)
        com = r2(V * 0.05)
        pe = r2(T * 0.005 / 3)
        saldo = r2(T - d - r2(T * 0.03) - com - r2(pe * 3) - 31176)
        assert r["saldo"] == saldo
        p = plan(r, "plano_facil")
        assert p["capitalizacao"]["meses"] == 27
        cap = r2(saldo + r2(saldo * (1.0065 ** 27 - 1)))
        assert p["capitalizacao"]["saldo_capitalizado"] == cap
        fin = [x for x in p["series"] if x["descricao"].startswith("Mensais")][0]
        assert fin["qtd"] == 156 and fin["valor"] == r2(price(cap, 0.0065, 156))

    def test_desconto_valor_and_errors(self, s):
        lot = lot_of(s, UNQ)
        T = float(lot.get("valor_final") or lot["valor_tabela"])
        r = calc(s, UNQ, lot, prazo=180, desconto_tipo="valor", desconto_valor=r2(T * 0.03))
        assert not r["erros"], r["erros"]
        r = calc(s, UNQ, lot, prazo=180, desconto_tipo="pct", desconto_valor=3.5)
        assert any("Desconto máximo" in e for e in r["erros"])
        r = calc(s, UNQ, lot, prazo=180, entrada_valor=5, desconto_tipo="pct", desconto_valor=5)
        assert not r["erros"], r["erros"]
        r = calc(s, UNQ, lot, prazo=180, entrada_valor=2)
        assert any("Entrada mínima" in e for e in r["erros"])
        r = calc(s, UNQ, lot, prazo=180, entrada_valor=0.5)
        assert any("Ato mínimo" in e for e in r["erros"])
        r = calc(s, UNQ, lot, prazo=180, entrada_parcelas=2, urba_avista=False, desconto_tipo="pct", desconto_valor=1)
        assert any("à vista" in e for e in r["erros"])

    def test_intermediarias(self, s):
        lot = lot_of(s, UNQ)
        base = calc(s, UNQ, lot, prazo=180)
        r = calc(s, UNQ, lot, prazo=180, intermediarias=[{"qtd": 4, "periodicidade": "anual", "total": 20000}])
        assert not r["erros"], r["erros"]
        assert r["saldo"] == r2(base["saldo"] - 20000)
        it = [x for x in plan(r, "180")["series"] if x["descricao"].startswith("Intermedi")][0]
        assert it["qtd"] == 4 and it["valor"] == r2(price(20000, 1.005 ** 12 - 1, 4))
        r = calc(s, UNQ, lot, prazo=180, intermediarias=[{"qtd": 4, "periodicidade": "semestral", "total": 10000}])
        it = [x for x in plan(r, "180")["series"] if x["descricao"].startswith("Intermedi")][0]
        assert it["valor"] == r2(price(10000, 1.005 ** 6 - 1, 4))


# ---------- Regras v2 migration ----------
class TestRegras:
    def test_v2_params(self, s):
        g = lambda lid: s.get(f"{API}/loteamentos/{lid}").json()["regras"]
        u, b, v, sol = g(UNQ), g(BOT), g(VISTA), g(SOL)
        for x in (u, b, v, sol):
            assert x["regras_versao"] == 2
        assert (u["entrada_urba_pct"], u["ato_min_pct"], u["dias_vencimento"], u["ipca_estimado_am_pct"]) == (3, 1, [6, 9, 15, 25], 0.3634623)
        assert (b["anual_pct"], b["anual_base"], b["taxa_anual_pct"]) == (20, "valor_apurado", 7.2)
        assert (v["anual_pct"], v["anual_base"], v["taxa_anual_pct"], v["entrada_min_pct"]) == (28, "saldo_apos_entrada", 6.16778, 10)
        assert (sol["entrada_padrao_pct"], sol["prazo_max"], sol["taxa_mensal_pct"]) == (5, 300, 0)

    def test_historico_migration(self, s):
        h = s.get(f"{API}/loteamentos/{UNQ}/regras/historico")
        assert h.status_code == 200
        assert any(x["usuario"] == "Sistema (correção do motor de cálculo)" for x in h.json())
        assert all({"campo", "de", "para", "usuario", "em"} <= set(x) for x in h.json())

    def test_put_and_history_and_restore(self, s):
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        r = s.put(f"{API}/loteamentos/{BOT}/regras", json={**orig, "anual_base": "xx"})
        assert r.status_code == 400
        try:
            r = s.put(f"{API}/loteamentos/{BOT}/regras", json={**orig, "taxa_anual_pct": 7.3})
            assert r.status_code == 200, r.text
            assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"]["taxa_anual_pct"] == 7.3
            h = s.get(f"{API}/loteamentos/{BOT}/regras/historico").json()
            e = h[0]
            assert e["campo"] == "taxa_anual_pct" and e["de"] == 7.2 and e["para"] == 7.3 and e["usuario"]
        finally:
            s.put(f"{API}/loteamentos/{BOT}/regras", json=orig)
        assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"] == orig

    def test_non_admin_403(self, s, cleanup):
        suf = uuid.uuid4().hex[:5]
        g = s.post(f"{API}/users", json={"name": f"TEST_It13 Ger {suf}", "cpf": cpf(), "phone": "61988887777", "email": f"test_it13g_{suf}@x.com", "role": "GERENTE"}).json()
        cleanup["users"].append(g["id"])
        c = s.post(f"{API}/users", json={"name": f"TEST_It13 Cor {suf}", "cpf": cpf(), "phone": "61988887776", "email": f"test_it13c_{suf}@x.com", "role": "CORRETOR", "superior_id": g["id"]}).json()
        cleanup["users"].append(c["id"])
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        for em, u in ((f"test_it13g_{suf}@x.com", g), (f"test_it13c_{suf}@x.com", c)):
            tk = requests.post(f"{API}/auth/login", json={"email": em, "password": u["temp_password"]}).json()["token"]
            h = {"Authorization": f"Bearer {tk}"}
            requests.post(f"{API}/auth/change-password", json={"current_password": u["temp_password"], "new_password": "Teste@1234"}, headers=h)
            tk = requests.post(f"{API}/auth/login", json={"email": em, "password": "Teste@1234"}).json()["token"]
            h = {"Authorization": f"Bearer {tk}"}
            assert requests.put(f"{API}/loteamentos/{BOT}/regras", json=orig, headers=h).status_code == 403
            assert requests.get(f"{API}/loteamentos/{BOT}/regras/historico", headers=h).status_code == 403
            # non-admin can still calc
            lot = lot_of(s, BOT)
            assert requests.post(f"{API}/calc", json={"loteamento_id": BOT, "lote_id": lot["id"], "params": {}}, headers=h).status_code == 200


# ---------- Orçamento snapshot ----------
class TestSnapshot:
    def test_snapshot_used_in_proposta(self, s, cleanup):
        p = s.post(f"{API}/people", json={"nome": "TEST_It13 Cliente", "doc_numero": cpf(), "tipos": ["cliente"], "estado_civil": "Solteiro(a)"})
        assert p.status_code == 200, p.text
        pid = p.json()["id"]
        cleanup["people"].append(pid)
        lot = lot_of(s, BOT)
        o = s.post(f"{API}/orcamentos", json={"cliente_id": pid, "loteamento_id": BOT, "lote_id": lot["id"], "cenarios": [{"nome": "A", "params": {}, "plano_id": "228"}]})
        assert o.status_code == 200, o.text
        oid = o.json()["id"]
        cleanup["orcs"].append(oid)
        raw = mdb.orcamentos.find_one({"id": oid})
        assert raw["regras"]["taxa_mensal_pct"] == 0.6
        lst = s.get(f"{API}/orcamentos").json()
        mine = [x for x in lst if x["id"] == oid]
        assert mine and "regras" not in mine[0]
        orig = s.get(f"{API}/loteamentos/{BOT}").json()["regras"]
        before = s.post(f"{API}/propostas/validar", json={"orcamento_id": oid}).json()
        pm0 = plan(before["resultado"], "228")["series"][0]["valor"]
        try:
            assert s.put(f"{API}/loteamentos/{BOT}/regras", json={**orig, "taxa_mensal_pct": 0.9}).status_code == 200
            now = calc(s, BOT, lot)
            assert plan(now, "228")["series"][0]["valor"] != pm0
            after = s.post(f"{API}/propostas/validar", json={"orcamento_id": oid}).json()
            assert plan(after["resultado"], "228")["series"][0]["valor"] == pm0
        finally:
            s.put(f"{API}/loteamentos/{BOT}/regras", json=orig)
        assert s.get(f"{API}/loteamentos/{BOT}").json()["regras"] == orig
