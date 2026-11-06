# Iteration 4: forgot password, manager reset-senha, Urba rounding, Casas do Vale engine/docs, PDF table import (ia) diff
# Run serially: pytest tests/test_iter4_forgot_reset_casas_pdf.py -n 0
import os
import sys
import uuid

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx  # noqa: E402
from test_propostas_imoveis_push import cliente_completo  # noqa: E402

S = {}
SUF = uuid.uuid4().hex[:5]
PDFS = "/app/backend/templates/tabelas_reais"


def _db():
    from pymongo import MongoClient
    env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
    return MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


def _mk_user(admin, key, role, superior=None, birth=""):
    u = {"name": f"TEST_I4 {key} {SUF}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_i4{key}_{SUF}@x.com", "role": role, "birth_date": birth}
    if superior:
        u["superior_id"] = superior
    r = requests.post(f"{API}/users", json=u, headers=admin)
    assert r.status_code == 200, r.text
    tp = r.json()["temp_password"]
    tok = login(u["email"], tp).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@1234"}, headers=H(tok))
    S.setdefault("uids", []).append(r.json()["id"])
    S[key] = {**u, "id": r.json()["id"], "h": H(login(u["email"], "Teste@1234").json()["token"])}


class TestASetup:
    def test_setup(self, admin):
        _mk_user(admin, "gerA", "GERENTE")
        _mk_user(admin, "corA", "CORRETOR", S["gerA"]["id"], birth="1990-05-15")
        _mk_user(admin, "gerB", "GERENTE")
        _mk_user(admin, "corB", "CORRETOR", S["gerB"]["id"])
        _mk_user(admin, "fg", "CORRETOR", S["gerA"]["id"], birth="1985-12-01")


# Forgot password
class TestBForgot:
    def test_wrong_date(self):
        r = requests.post(f"{API}/auth/forgot", json={"email": S["corA"]["email"], "birth_date": "1990-05-16"})
        assert r.status_code == 400 and "não conferem" in r.json()["detail"]

    def test_unknown_email(self):
        r = requests.post(f"{API}/auth/forgot", json={"email": f"nobody_{SUF}@x.com", "birth_date": "1990-05-15"})
        assert r.status_code == 400

    def test_correct_and_forced_change(self):
        r = requests.post(f"{API}/auth/forgot", json={"email": S["corA"]["email"].upper(), "birth_date": "15/05/1990"})
        assert r.status_code == 200, r.text
        tp = r.json()["temp_password"]
        assert isinstance(tp, str) and len(tp) >= 8
        assert login(S["corA"]["email"], "Teste@1234").status_code == 200
        lr = login(S["corA"]["email"], tp)
        assert lr.status_code == 200
        assert login(S["corA"]["email"], "Teste@1234").status_code == 401
        assert lr.json()["user"].get("must_change_password") is True
        h = H(lr.json()["token"])
        c = requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@5678"}, headers=h)
        assert c.status_code == 200, c.text
        l2 = login(S["corA"]["email"], "Teste@5678")
        assert l2.status_code == 200 and not l2.json()["user"].get("must_change_password")
        S["corA"]["h"] = H(l2.json()["token"])

    def test_lockout_after_5(self):
        em = S["fg"]["email"]
        codes = [requests.post(f"{API}/auth/forgot", json={"email": em, "birth_date": "2000-01-01"}).status_code for _ in range(5)]
        assert codes == [400] * 5, codes
        r = requests.post(f"{API}/auth/forgot", json={"email": em, "birth_date": "1985-12-01"})
        assert r.status_code == 429, r.status_code
        assert login(em, "Teste@1234").status_code == 200  # password untouched


# Manager reset-senha
class TestCReset:
    def test_gerente_own_team(self):
        r = requests.post(f"{API}/users/{S['corA']['id']}/reset-senha", headers=S["gerA"]["h"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["email"] == S["corA"]["email"].lower() and d["phone"] == "61999990000" and d["temp_password"]
        lr = login(S["corA"]["email"], d["temp_password"])
        assert lr.status_code == 200 and lr.json()["user"]["must_change_password"] is True

    def test_gerente_other_team_403(self):
        assert requests.post(f"{API}/users/{S['corB']['id']}/reset-senha", headers=S["gerA"]["h"]).status_code == 403

    def test_gerente_self_403(self):
        assert requests.post(f"{API}/users/{S['gerA']['id']}/reset-senha", headers=S["gerA"]["h"]).status_code == 403

    def test_gerente_admin_403(self, admin):
        me = requests.get(f"{API}/auth/me", headers=admin).json()
        assert requests.post(f"{API}/users/{me['id']}/reset-senha", headers=S["gerA"]["h"]).status_code == 403

    def test_corretor_forbidden(self):
        assert requests.post(f"{API}/users/{S['fg']['id']}/reset-senha", headers=S["corB"]["h"]).status_code == 403

    def test_admin_any(self, admin):
        r = requests.post(f"{API}/users/{S['corB']['id']}/reset-senha", headers=admin)
        assert r.status_code == 200 and r.json()["temp_password"]

    def test_404(self, admin):
        assert requests.post(f"{API}/users/nope-{SUF}/reset-senha", headers=admin).status_code == 404

    def test_gerente_users_list_scoped(self):
        ids = {u["id"] for u in requests.get(f"{API}/users", headers=S["gerA"]["h"]).json()}
        assert S["corA"]["id"] in ids and S["corB"]["id"] not in ids


def _mk_lot(admin, key, motor, rows):
    r = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_I4 {key} {SUF}", "motor": motor, "organizacao": "Quadra"}, headers=admin)
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    S.setdefault("lotids", []).append(lid)
    t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"},
                      files={"file": ("t.xlsx", xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=admin)
    assert t.status_code == 200, t.text
    assert requests.post(f"{API}/tabelas/{t.json()['id']}/publicar", headers=admin).status_code == 200
    lots = requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=admin).json()
    S[key] = {"id": lid, "lots": {l["lote"]: l["id"] for l in lots}}


def _calc(key, lote, p, h):
    r = requests.post(f"{API}/calc", json={"loteamento_id": S[key]["id"], "lote_id": S[key]["lots"][lote], "params": p}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


# Urba rounding
class TestDUrba:
    def test_setup(self, admin):
        _mk_lot(admin, "un", "unique", [["01", "01", 300, 210390, 0, 210390], ["01", "02", 300, 199990, 0, 199990]])

    def test_210390(self, admin):
        d = _calc("un", "01", {"entrada_tipo": "pct", "entrada_valor": 15, "entrada_parcelas": 2, "plano_facil": True}, admin)
        assert d["erros"] == []
        pe = next(p for p in d["entrada"]["partes"] if p["nome"] == "Parcelas de entrada")
        assert [x["valor"] for x in pe["parcelas"]] == [525.98, 525.98]
        assert d["valor_final"] == 189351.0
        pf = next(x for x in d["planos"] if x["id"] == "plano_facil")
        assert pf["series"][1]["qtd"] == 156 and abs(pf["series"][1]["valor"] - 1531.35) < 0.011, pf["series"]

    def test_199990(self, admin):
        d = _calc("un", "02", {"entrada_tipo": "pct", "entrada_valor": 8, "entrada_parcelas": 2, "plano_facil": True, "dia_vencimento": 25, "data_base": "2026-11-06"}, admin)
        pe = next(p for p in d["entrada"]["partes"] if p["nome"] == "Parcelas de entrada")
        assert [x["valor"] for x in pe["parcelas"]] == [499.98, 499.98]
        assert d["saldo"] == 151814.84, d["saldo"]
        pf = next(x for x in d["planos"] if x["id"] == "plano_facil")
        assert (pf["series"][1]["qtd"], pf["series"][1]["valor"]) == (156, 1836.11)


# Casas do Vale
class TestECasas:
    def test_real_loteamento(self, admin):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        cv = next((l for l in ls if l["nome"] == "Casas do Vale"), None)
        assert cv, "Casas do Vale missing"
        rv = next(l for l in ls if l["nome"] == "Reserva do Vale")
        d = requests.get(f"{API}/loteamentos/{cv['id']}", headers=admin).json()
        assert d["parent_id"] == rv["id"] and d["motor"] == "casas_vale"
        assert d["proprietaria"] == "PLANO URBANO INCORPORACAO E CONSTRUCAO LTDA"
        assert any(m["nome"] == "Buriti (térrea)" for m in d["regras"]["modelos"])
        assert set(d["regras"]["condicoes"]) >= {"normal", "especial"}

    def test_setup(self, admin):
        _mk_lot(admin, "cv", "casas_vale", [["01", "01", 240, 925010, 0, 925010], ["01", "02", 240, 925010, 0, 925010]])

    def test_buriti_normal(self, admin):
        d = _calc("cv", "01", {"modelo": "Buriti (térrea)"}, admin)
        assert d["erros"] == []
        assert d["valor_final"] == 925010 and d["entrada"]["total"] == 92501
        pl = {p["id"]: p for p in d["planos"]}
        et = [(s["qtd"], s["valor"]) for s in pl["entrada_total"]["series"]]
        assert et == [(24, 3854.21), (215, 3441.90)], et
        em = [(s["qtd"], s["valor"]) for s in pl["entrada_minima"]["series"]]
        assert em == [(24, 1927.10), (2, 23125.25), (215, 3441.90)], em
        assert "Entrada total em 24x" in pl["entrada_total"]["nome"] and "Entrada mínima 24x + chaves" in pl["entrada_minima"]["nome"]

    def test_desconto_promo(self, admin):
        d = _calc("cv", "01", {"modelo": "Buriti (térrea)", "desconto_promocional": True}, admin)
        assert d["valor_final"] == 905010
        for p in d["planos"]:
            assert p["series"][-1]["qtd"] == 220

    def test_entrada_maior(self, admin):
        d = _calc("cv", "01", {"modelo": "Buriti (térrea)", "entrada_maior": True}, admin)
        assert d["erros"] == [] and len(d["planos"]) == 1
        s = d["planos"][0]["series"]
        assert any("Chaves adicional" in x["descricao"] for x in s)
        ch = next(x for x in s if "Chaves" in x["descricao"])
        assert abs(ch["valor"] - (300000 - 92501 - 92501)) < 0.01

    def test_especial(self, admin):
        d = _calc("cv", "01", {"modelo": "Buriti (térrea)", "condicao": "especial"}, admin)
        assert abs(d["entrada"]["total"] - 925010 * 0.065) < 0.01

    def test_proposta_docs(self, admin):
        _mk_user(admin, "corCV", "CORRETOR", S["gerA"]["id"])
        r = requests.post(f"{API}/people", json=cliente_completo(f"TEST_I4 Fulano Casas {SUF}", f"i4{SUF}"), headers=S["corCV"]["h"])
        assert r.status_code == 200, r.text
        S["cli"] = r.json()["id"]
        body = {"cliente_id": S["cli"], "loteamento_id": S["cv"]["id"], "lote_id": S["cv"]["lots"]["02"], "params": {"modelo": "Buriti (térrea)"}}
        r = requests.post(f"{API}/propostas", json=body, headers=S["corCV"]["h"], timeout=240)
        assert r.status_code == 200, r.text
        S["pcv"] = r.json()["id"]
        d = requests.get(f"{API}/propostas/{S['pcv']}", headers=S["corCV"]["h"]).json()
        assert [x["nome"] for x in d["documentos"]] == ["proposta_de_compra.pdf", "intermediacao_luh_imoveis.pdf"]
        b = requests.get(f"{API}/propostas/{S['pcv']}/doc/0", headers=S["corCV"]["h"], timeout=120).content
        assert b[:4] == b"%PDF"
        from pypdf import PdfReader
        import io
        t = " ".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(b)).pages).upper()
        print("CASAS PDF:", t[:1500])
        assert "FULANO CASAS" in t and "BURITI" in t, t[:600]


# PDF price-table import (deterministic reader) — drafts are deleted, never published
class TestFPdfImport:
    @pytest.mark.parametrize("fn,nome,count", [("unique.pdf", "Condomínio Unique Club Residence One", 130),
                                               ("botanico.pdf", "Residencial Horizontal Botânico", 70),
                                               ("mirante.pdf", "Mirante do Vale", 3), ("vista.pdf", "Vista do Vale", 61)])
    def test_import(self, admin, fn, nome, count):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        lid = next(l["id"] for l in ls if l["nome"] == nome)
        with open(f"{PDFS}/{fn}", "rb") as f:
            r = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "ia"},
                              files={"file": (fn, f.read(), "application/pdf")}, headers=admin, timeout=240)
        assert r.status_code == 200, r.text
        t = r.json()
        S.setdefault("fids", []).append(t["arquivo_id"])
        dr = requests.delete(f"{API}/tabelas/{t['id']}", headers=admin)
        assert dr.status_code == 200
        assert requests.get(f"{API}/tabelas/{t['id']}", headers=admin).status_code == 404
        print(fn, len(t["items"]), "diverg:", t["diff"]["divergencias"][:5], len(t["diff"]["divergencias"]), "cri:", bool(t.get("cri")))
        assert len(t["items"]) == count
        com_desc = {f'{i["quadra"]}|{i["lote"]}' for i in t["items"] if i.get("desconto_tabela")}
        # Unique: regra do usuário (entrada Urba sobre o valor de tabela) diverge só nos lotes com desconto impresso
        assert t["diff"]["divergencias"] == [], t["diff"]["divergencias"][:5]


class TestZCleanup:
    def test_cleanup(self, admin):
        db = _db()
        if S.get("pcv"):
            db.propostas.delete_many({"id": S["pcv"]})
        lids = S.get("lotids", [])
        db.reservas.delete_many({"loteamento_id": {"$in": lids}})
        db.lots.delete_many({"loteamento_id": {"$in": lids}})
        db.price_tables.delete_many({"loteamento_id": {"$in": lids}})
        db.loteamentos.delete_many({"id": {"$in": lids}})
        if S.get("cli"):
            db.people.delete_many({"id": S["cli"]})
        db.users.update_many({"id": {"$in": S.get("uids", [])}}, {"$set": {"active": False}})
        db.login_attempts.delete_many({"identifier": {"$regex": f"_{SUF}@x.com$"}})
