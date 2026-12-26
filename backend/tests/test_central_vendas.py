# Central de Vendas LUH - regression suite (auth, users, people, loteamentos, tabelas, calc, orcamento, reservas, notif)
import io
import os
import random
import uuid

import pytest
import requests
from openpyxl import Workbook

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
ADMIN = {"email": "admin@luhimoveis.com.br", "password": "Admin@123"}
S = {}  # shared state across ordered tests


def gen_cpf():
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) > 1:
            break
    for i in (9, 10):
        s = sum(n[k] * ((i + 1) - k) for k in range(i))
        n.append((s * 10) % 11 % 10)
    return "".join(map(str, n))


def login(email, password):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": password})


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip(f"admin login failed {r.status_code}")
    return H(r.json()["token"])


def xlsx(rows):
    wb = Workbook()
    ws = wb.active
    ws.append(["quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final"])
    for r in rows:
        ws.append(r)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


# ---------- Auth ----------
class TestAuth:
    def test_admin_login(self):
        r = login(**ADMIN)
        assert r.status_code == 200
        d = r.json()
        assert d["user"]["role"] == "ADMIN" and isinstance(d["token"], str)
        assert "password_hash" not in d["user"]

    def test_wrong_password(self):
        r = login("TEST_nobody_%s@x.com" % uuid.uuid4().hex[:6], "wrong")
        assert r.status_code == 401

    def test_bruteforce_lockout(self):
        em = "TEST_lock_%s@x.com" % uuid.uuid4().hex[:6]
        codes = [login(em, "bad").status_code for _ in range(6)]
        assert codes[:5] == [401] * 5 and codes[5] == 429, codes

    def test_me_requires_token(self):
        assert requests.get(f"{API}/auth/me").status_code == 401

    def test_dashboard(self, admin):
        r = requests.get(f"{API}/dashboard", headers=admin)
        assert r.status_code == 200 and "lotes" in r.json()


# ---------- Users ----------
class TestUsers:
    def test_create_gerente_corretor(self, admin):
        suf = uuid.uuid4().hex[:6]
        g = {"name": f"TEST_Gerente {suf}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_ger_{suf}@x.com", "role": "GERENTE"}
        r = requests.post(f"{API}/users", json=g, headers=admin)
        assert r.status_code == 200, r.text
        S["ger"] = {**g, **r.json()}
        assert len(r.json()["temp_password"]) >= 8
        c = {"name": f"TEST_Corretor {suf}", "cpf": gen_cpf(), "phone": "61999990001", "email": f"test_cor_{suf}@x.com",
             "role": "CORRETOR", "superior_id": S["ger"]["id"]}
        r = requests.post(f"{API}/users", json=c, headers=admin)
        assert r.status_code == 200, r.text
        S["cor"] = {**c, **r.json()}

    def test_duplicates_rejected(self, admin):
        c = S["cor"]
        base = {"name": "TEST_dup", "phone": "61999990002", "role": "CORRETOR"}
        r1 = requests.post(f"{API}/users", json={**base, "cpf": c["cpf"], "email": "test_dup_%s@x.com" % uuid.uuid4().hex[:5]}, headers=admin)
        r2 = requests.post(f"{API}/users", json={**base, "cpf": gen_cpf(), "email": c["email"].upper()}, headers=admin)
        r3 = requests.post(f"{API}/users", json={**base, "cpf": "12345678900", "email": "test_bad_%s@x.com" % uuid.uuid4().hex[:5]}, headers=admin)
        assert (r1.status_code, r2.status_code, r3.status_code) == (400, 400, 400)

    def test_first_login_force_change(self):
        for k in ("ger", "cor"):
            u = S[k]
            r = login(u["email"], u["temp_password"])
            assert r.status_code == 200 and r.json()["user"]["must_change_password"] is True
            tok = r.json()["token"]
            r = requests.post(f"{API}/auth/change-password", json={"current_password": u["temp_password"], "new_password": "Teste@1234"}, headers=H(tok))
            assert r.status_code == 200, r.text
            r = login(u["email"], "Teste@1234")
            assert r.status_code == 200 and r.json()["user"]["must_change_password"] is False
            u["h"] = H(r.json()["token"])
            u["perms"] = r.json()["user"]["permissions"]

    def test_corretor_perms(self):
        p = S["cor"]["perms"]
        assert "usuarios.gerenciar" not in p and "config.gerenciar" not in p and "tabelas.gerenciar" not in p
        assert requests.post(f"{API}/users", json={}, headers=S["cor"]["h"]).status_code in (403, 422)

    def test_inactive_cannot_login(self, admin):
        suf = uuid.uuid4().hex[:6]
        u = {"name": f"TEST_Inativo {suf}", "cpf": gen_cpf(), "phone": "61999990003", "email": f"test_ina_{suf}@x.com", "role": "CORRETOR"}
        r = requests.post(f"{API}/users", json=u, headers=admin)
        uid, tp = r.json()["id"], r.json()["temp_password"]
        r = requests.put(f"{API}/users/{uid}", json={**u, "active": False}, headers=admin)
        assert r.status_code == 200
        assert login(u["email"], tp).status_code == 403

    def test_permissions_matrix_roundtrip(self, admin):
        r = requests.get(f"{API}/settings/permissions", headers=admin)
        assert r.status_code == 200
        roles = r.json()["roles"]
        r = requests.put(f"{API}/settings/permissions", json={"roles": roles}, headers=admin)
        assert r.status_code == 200
        assert requests.get(f"{API}/settings/permissions", headers=S["cor"]["h"]).status_code == 403
        g = requests.get(f"{API}/settings/general", headers=admin).json()
        assert "limite_reservas_geral" in g


# ---------- People ----------
class TestPeople:
    def test_casado_requires_conjuge(self):
        r = requests.post(f"{API}/people", json={"nome": "TEST_Casado", "doc_numero": gen_cpf(), "estado_civil": "Casado(a)"}, headers=S["cor"]["h"])
        assert r.status_code == 400 and "cônjuge" in r.json()["detail"]

    def test_create_and_dup(self):
        cpf = gen_cpf()
        body = {"nome": "TEST_Cliente Corretor", "doc_numero": cpf, "estado_civil": "Casado(a)",
                "conjuge": {"nome": "TEST_Conj", "cpf": gen_cpf(), "regime_casamento": "Comunhão parcial"},
                "endereco": {"cep": "01001000"}, "data_nascimento": "1980-05-10"}
        r = requests.post(f"{API}/people", json=body, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        S["cli"] = r.json()["id"]
        g = requests.get(f"{API}/people/{S['cli']}", headers=S["cor"]["h"]).json()
        assert g["nome"] == "TEST_Cliente Corretor" and g["owner_id"] == S["cor"]["id"]
        assert requests.post(f"{API}/people", json=body, headers=S["cor"]["h"]).status_code == 400

    def test_corretor_scope(self, admin):
        r = requests.post(f"{API}/people", json={"nome": "TEST_Cliente Admin", "doc_numero": gen_cpf()}, headers=admin)
        assert r.status_code == 200
        S["cli_admin"] = r.json()["id"]
        ids = [p["id"] for p in requests.get(f"{API}/people", headers=S["cor"]["h"]).json()]
        assert S["cli"] in ids and S["cli_admin"] not in ids
        assert requests.get(f"{API}/people/{S['cli_admin']}", headers=S["cor"]["h"]).status_code == 404
        # gerente sees subordinate's client
        ids_g = [p["id"] for p in requests.get(f"{API}/people", headers=S["ger"]["h"]).json()]
        assert S["cli"] in ids_g


# ---------- Loteamentos / Tabelas ----------
class TestLoteamentos:
    def test_initial_structure(self, admin):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        names = " ".join(l["nome"] for l in ls)
        for n in ("Botânico", "Reserva do Vale", "Mirante", "Brisas", "Vista", "Unique", "Vale do Sol"):
            assert n in names
        S["unique"] = next(l for l in ls if l["motor"] == "unique")["id"]

    def test_create_test_loteamento_and_regras(self, admin):
        r = requests.post(f"{API}/loteamentos", json={"nome": "TEST_Loteamento " + uuid.uuid4().hex[:4], "motor": "botanico", "organizacao": "Quadra"}, headers=admin)
        assert r.status_code == 200
        S["tl"] = r.json()["id"]
        regras = requests.get(f"{API}/loteamentos/{S['tl']}", headers=admin).json()["regras"]
        regras["limite_reservas"] = 1
        assert requests.put(f"{API}/loteamentos/{S['tl']}/regras", json=regras, headers=admin).status_code == 200
        assert requests.get(f"{API}/loteamentos/{S['tl']}", headers=admin).json()["regras"]["limite_reservas"] == 1
        assert requests.put(f"{API}/loteamentos/{S['tl']}/regras", json=regras, headers=S["cor"]["h"]).status_code == 403

    def test_modelo(self, admin):
        r = requests.get(f"{API}/tabelas/modelo", headers=admin)
        assert r.status_code == 200 and r.content[:2] == b"PK"

    def test_import_publish(self, admin):
        rows = [["01", str(i), 250, 150000 + i * 1000, 0, 150000 + i * 1000] for i in range(1, 6)]
        f = {"file": ("t.xlsx", xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": S["tl"], "metodo": "planilha"}, files=f, headers=admin)
        assert r.status_code == 200, r.text
        t = r.json()
        assert t["diff"]["resumo"]["novos"] == 5
        # gerente can't publish
        assert requests.post(f"{API}/tabelas/{t['id']}/publicar", headers=S["ger"]["h"]).status_code == 403
        assert requests.post(f"{API}/tabelas/{t['id']}/publicar", headers=admin).status_code == 200
        lots = requests.get(f"{API}/lots", params={"loteamento_id": S["tl"]}, headers=admin).json()
        assert len(lots) == 5 and all(l["status"] == "disponivel" for l in lots)
        S["lots"] = {l["lote"]: l["id"] for l in lots}

    def test_reimport_removed_and_changed(self, admin):
        rows = [["01", str(i), 250, 160000 + i * 1000, 0, 160000 + i * 1000] for i in range(1, 5)]  # lote 05 removed, all changed
        f = {"file": ("t2.xlsx", xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
        r = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": S["tl"], "metodo": "planilha"}, files=f, headers=admin)
        d = r.json()["diff"]
        assert d["resumo"]["mudou"] == 4 and d["saiu"] == ["01|05"]
        assert requests.post(f"{API}/tabelas/{r.json()['id']}/publicar", headers=admin).status_code == 200
        lots = {l["lote"]: l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["tl"]}, headers=admin).json()}
        assert lots["05"]["status"] == "indisponivel" and lots["01"]["valor_final"] == 161000

    def test_parent_import_blocked(self, admin):
        ls = requests.get(f"{API}/loteamentos", headers=admin).json()
        rv = next(l for l in ls if l["nome"] == "Reserva do Vale")
        f = {"file": ("t.xlsx", xlsx([["01", "01", 1, 1, 0, 1]]), "application/octet-stream")}
        assert requests.post(f"{API}/tabelas/importar", data={"loteamento_id": rv["id"], "metodo": "planilha"}, files=f, headers=admin).status_code == 400


# ---------- Calc engine Unique ----------
class TestCalcUnique:
    def _calc(self, valor, params):
        import sys
        sys.path.insert(0, "/app/backend")
        from calc import calc_unique, DEFAULT_RULES
        return calc_unique({"valor_tabela": valor}, DEFAULT_RULES["unique"], params)

    def test_case1(self):
        d = self._calc(299990, {"entrada_valor": 8, "prazo": 180})
        assert d["entrada"]["urba"] == 8999.70 and d["entrada"]["comissao"] == 14999.50 and d["entrada"]["ato"] == 23999.20
        assert d["saldo"] == 275990.80
        p = next(x for x in d["planos"] if x["id"] == "180")
        assert p["series"][0]["qtd"] == 180 and p["series"][0]["valor"] == 2511.65

    def test_case2_plano_facil(self):
        d = self._calc(210390, {"entrada_valor": 15, "entrada_parcelas": 2, "plano_facil": True})
        assert d["valor_final"] == 189351 and d["entrada"]["comissao"] == 9467.55 and d["entrada"]["urba"] == 21039
        pe = next(p for p in d["entrada"]["partes"] if p["nome"] == "Parcelas de entrada")
        assert len(pe["parcelas"]) == 2 and pe["parcelas"][0]["valor"] == 525.98
        pf = next(x for x in d["planos"] if x["id"] == "plano_facil")
        assert pf["series"][0]["qtd"] == 24 and pf["series"][0]["valor"] == 1299
        assert pf["series"][1]["qtd"] == 156 and pf["series"][1]["valor"] == 1531.35, pf["series"][1]

    def test_case3_simulador_urba(self):
        import sys
        sys.path.insert(0, "/app/backend")
        from calc import calc_unique, DEFAULT_RULES
        d = calc_unique({"valor_tabela": 199990}, DEFAULT_RULES["unique"], {"entrada_valor": 8, "entrada_parcelas": 2, "plano_facil": True,
                        "dia_vencimento": 25, "data_base": "2026-11-06", "cliente_nascimento": "1963-05-17"})
        assert d["entrada"]["urba"] == 5999.70 and d["entrada"]["comissao"] == 9999.50 and d["saldo"] == 151814.84 and not d["erros"]
        pe = next(p for p in d["entrada"]["partes"] if p["nome"] == "Parcelas de entrada")
        assert [(x["valor"], x["vencimento"]) for x in pe["parcelas"]] == [(499.98, "25/12/2026"), (499.98, "25/01/2027")]
        pf = next(x for x in d["planos"] if x["id"] == "plano_facil")
        assert [(s["qtd"], s["valor"], s["inicio"]) for s in pf["series"]] == [(24, 1299.0, "25/02/2027"), (156, 1836.11, "25/02/2029")]


# ---------- Orçamento ----------
class TestOrcamento:
    def test_create_pdf_and_discount_flow(self, admin):
        lid = S["lots"]["01"]
        r = requests.post(f"{API}/calc", json={"loteamento_id": S["tl"], "lote_id": lid, "params": {}}, headers=S["cor"]["h"])
        assert r.status_code == 200 and r.json()["planos"], r.text
        cen = [{"nome": "A", "params": {}}, {"nome": "B", "params": {"desconto_tipo": "pct", "desconto_valor": 10}}]
        r = requests.post(f"{API}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": S["tl"], "lote_id": lid, "cenarios": cen}, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        S["orc"] = r.json()["id"]
        S["orc_status"] = r.json()["status"]
        pdf = requests.get(f"{API}/orcamentos/{S['orc']}/pdf", headers=S["cor"]["h"])
        assert pdf.status_code == 403, pdf.status_code  # desconto acima do limite: PDF só depois da aprovação
        too_many = requests.post(f"{API}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": S["tl"], "lote_id": lid, "cenarios": [{"params": {}}] * 4}, headers=S["cor"]["h"])
        assert too_many.status_code == 400

    def test_discount_pending_and_approve(self):
        assert S["orc_status"] == "aguardando_desconto", S["orc_status"]
        r = requests.post(f"{API}/orcamentos/{S['orc']}/desconto", json={"aprovar": True}, headers=S["ger"]["h"])
        assert r.status_code == 200
        assert requests.get(f"{API}/orcamentos/{S['orc']}", headers=S["cor"]["h"]).json()["status"] == "valido"
        pdf = requests.get(f"{API}/orcamentos/{S['orc']}/pdf", headers=S["cor"]["h"])
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


# ---------- Reservas ----------
class TestReservas:
    def test_reserve_and_extra(self):
        h = S["cor"]["h"]
        r = requests.post(f"{API}/reservas", json={"lote_id": S["lots"]["01"], "cliente_id": S["cli"]}, headers=h)
        assert r.status_code == 200 and r.json()["status"] == "ativa"
        S["r1"] = r.json()["id"]
        assert requests.post(f"{API}/reservas", json={"lote_id": S["lots"]["01"], "cliente_id": S["cli"]}, headers=h).status_code == 400
        r = requests.post(f"{API}/reservas", json={"lote_id": S["lots"]["02"], "cliente_id": S["cli"]}, headers=h)
        assert r.json()["tipo"] == "extra" and r.json()["status"] == "pendente"
        S["r2"] = r.json()["id"]
        r = requests.post(f"{API}/reservas", json={"lote_id": S["lots"]["03"], "cliente_id": S["cli"]}, headers=h)
        S["r3"] = r.json()["id"]

    def test_gerente_decides(self, admin):
        g = S["ger"]["h"]
        assert requests.post(f"{API}/reservas/{S['r2']}/decidir", json={"aprovar": True}, headers=g).status_code == 200
        assert requests.post(f"{API}/reservas/{S['r3']}/decidir", json={"aprovar": False, "motivo": "teste"}, headers=g).status_code == 200
        lots = {l["lote"]: l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["tl"]}, headers=admin).json()}
        assert lots["02"]["status"] == "reservado" and lots["03"]["status"] == "disponivel"
        assert requests.post(f"{API}/reservas/{S['r2']}/decidir", json={"aprovar": True}, headers=S["cor"]["h"]).status_code == 403

    def test_prorrogar_cancel(self, admin):
        r0 = next(r for r in requests.get(f"{API}/reservas", headers=S["cor"]["h"]).json() if r["id"] == S["r1"])
        r = requests.post(f"{API}/reservas/{S['r1']}/prorrogar", json={"horas": 24}, headers=S["ger"]["h"])
        assert r.status_code == 200 and r.json()["expires_at"] > r0["expires_at"]
        assert requests.post(f"{API}/reservas/{S['r2']}/cancelar", json={"motivo": ""}, headers=S["cor"]["h"]).status_code == 200
        lots = {l["lote"]: l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["tl"]}, headers=admin).json()}
        assert lots["02"]["status"] == "disponivel"

    def test_contrato_vendido(self, admin):
        assert requests.post(f"{API}/reservas/{S['r1']}/contrato", headers=S["cor"]["h"]).status_code == 200
        r = next(r for r in requests.get(f"{API}/reservas", headers=S["cor"]["h"]).json() if r["id"] == S["r1"])
        assert r["tipo"] == "contrato" and r["expires_at"] is None
        assert requests.post(f"{API}/reservas/{S['r1']}/cancelar", json={"motivo": ""}, headers=S["cor"]["h"]).status_code == 403
        assert requests.post(f"{API}/reservas/{S['r1']}/vender", headers=S["cor"]["h"]).status_code == 403
        assert requests.post(f"{API}/reservas/{S['r1']}/vender", headers=S["ger"]["h"]).status_code == 200
        lots = {l["lote"]: l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["tl"]}, headers=admin).json()}
        assert lots["01"]["status"] == "vendido"


# ---------- Notifications / feed / audit ----------
class TestFeed:
    def test_notifications(self, admin):
        n = requests.get(f"{API}/notifications", headers=S["ger"]["h"]).json()
        ev = {i["event"] for i in n["items"]}
        assert "aprovacao.reserva_extra" in ev and "aprovacao.desconto" in ev, ev
        assert requests.get(f"{API}/notifications", headers=admin).json()["unread"] >= 1

    def test_activities_audit(self, admin):
        assert len(requests.get(f"{API}/activities", headers=admin).json()) > 0
        a = requests.get(f"{API}/audit", headers=admin).json()
        assert any(x["action"] == "lote.vendido" for x in a)
        assert requests.get(f"{API}/audit", headers=S["cor"]["h"]).status_code == 403


# ---------- Cleanup: deactivate the TEST users this run created ----------
class TestZCleanup:
    def test_deactivate(self, admin):
        for k in ("cor", "ger"):
            u = S.get(k)
            if u:
                body = {kk: u[kk] for kk in ("name", "cpf", "phone", "email", "role")}
                body["superior_id"] = u.get("superior_id")
                body["active"] = False
                assert requests.put(f"{API}/users/{u['id']}", json=body, headers=admin).status_code == 200
