# Iteration 8: Unique calc final rule, signup->completar cadastro->aprovação, equipe cadastro, leads/atribuição/crítica, agenda/status/indicadores, permissions
# Run serially: pytest tests/test_iter8_unique_leads_agenda.py -n 0
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_central_vendas import API, ADMIN, gen_cpf, H  # noqa: E402

S = {"users": [], "leads": []}
PW = "TestPw1234"
UNIQUE = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOTANICO = "99475aa1-0ad1-428f-8839-e565634a9fc1"
LOT_299 = "2d25096f-5a2d-46b0-bbd2-77342851682d"
LOT_210 = "7b24d1b4-0296-4faa-a0a8-3cd159be6bb1"
TAG = uuid.uuid4().hex[:6]


def lg(email, pw):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw})


@pytest.fixture(scope="module")
def admin():
    r = lg(ADMIN["email"], ADMIN["password"])
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


def cad_body(name, produto=None, cpf=None, creci=None):
    return {"name": name, "cpf": cpf or gen_cpf(), "birth_date": "1990-05-10", "phone": "61999998888",
            "creci": creci or f"T{uuid.uuid4().hex[:6].upper()}",
            "endereco": {"cep": "70040-010", "logradouro": "SBN Quadra 1", "numero": "10", "complemento": "", "bairro": "Asa Norte", "cidade": "Brasília", "uf": "DF"},
            "produto": produto or {"modo": "todos", "itens": []}}


def make_user(admin, tag, role, superior=None):
    email = f"teste.i8{tag}{TAG}@example.com"
    body = {"name": f"TESTE I8 {tag}", "cpf": gen_cpf(), "phone": "61999990000", "email": email, "role": role, "active": True, "superior_id": superior}
    r = requests.post(f"{API}/users", json=body, headers=admin)
    assert r.status_code == 200, r.text
    uid, temp = r.json()["id"], r.json()["temp_password"]
    t = lg(email, temp).json()["token"]
    c = requests.post(f"{API}/auth/change-password", json={"current_password": temp, "new_password": PW}, headers=H(t))
    assert c.status_code == 200, c.text
    S["users"].append(uid)
    tok = lg(email, PW).json()["token"]
    return {"id": uid, "email": email, "h": H(tok)}


def calc(admin, lote, params):
    r = requests.post(f"{API}/calc", json={"loteamento_id": UNIQUE, "lote_id": lote, "params": {"data_base": "2026-11-06", "dia_vencimento": 25, **params}}, headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


def plano(res, pid):
    return [(s["qtd"], s["valor"]) for s in next(p for p in res["planos"] if p["id"] == pid)["series"]]


# ---------- Unique calc via API ----------
class TestUniqueCalc:
    def test_caso1(self, admin):
        r = calc(admin, LOT_299, {"entrada_valor": 8, "prazo": 180})
        assert r["valor_final"] == 290990.3 and r["desconto_total"] == 8999.7
        assert r["entrada"]["comissao"] == 14549.52 and r["entrada"]["ato"] == 23549.22
        assert r["saldo"] == 267441.08 and plano(r, "180") == [(180, 2433.84)]

    def test_caso1a_sem_avista(self, admin):
        r = calc(admin, LOT_299, {"entrada_valor": 8, "prazo": 180, "urba_avista": False})
        assert r["entrada"]["comissao"] == 14999.5 and r["saldo"] == 275990.8 and plano(r, "180") == [(180, 2511.65)]

    def test_caso2(self, admin):
        r = calc(admin, LOT_299, {"entrada_valor": 10, "prazo": 180})
        assert r["saldo"] == 255741.47 and plano(r, "180") == [(180, 2327.37)] and r["entrada"]["ato"] == 29249.03

    def test_caso3(self, admin):
        r = calc(admin, LOT_210, {"entrada_valor": 15, "entrada_parcelas": 2, "plano_facil": True})
        assert r["saldo"] == 126616.49 and plano(r, "plano_facil") == [(24, 1299.0), (156, 1531.35)]
        assert r["valor_final"] == 189351.0 and r["entrada"]["comissao"] == 9467.55


# ---------- Signup / completar cadastro / aprovação ----------
class TestSignup:
    def test_setup_team(self, admin):
        S["ger"] = make_user(admin, "ger", "GERENTE")
        S["corf"] = make_user(admin, "corf", "CORRETOR", S["ger"]["id"])
        S["cort"] = make_user(admin, "cort", "CORRETOR", S["ger"]["id"])
        S["sdr"] = make_user(admin, "sdr", "SDR", S["ger"]["id"])
        S["other"] = make_user(admin, "other", "CORRETOR")

    def test_signup_only_name_email_pw(self):
        email = f"teste.i8signup{TAG}@example.com"
        r = requests.post(f"{API}/auth/signup", json={"name": "TESTE I8 Signup", "email": email, "password": PW})
        assert r.status_code == 200, r.text
        S["su_email"] = email
        lr = lg(email, PW)
        assert lr.status_code == 200, lr.text
        u = lr.json()["user"]
        assert u.get("must_change_password") is True and u.get("pending") is True
        S["su_id"] = u["id"]
        S["users"].append(u["id"])
        S["su_h"] = H(lr.json()["token"])

    def test_completar_before_change_pw_rejected(self):
        r = requests.post(f"{API}/me/completar-cadastro", json=cad_body("TESTE I8 Signup"), headers=S["su_h"])
        assert r.status_code == 400

    def test_aprovar_before_cadastro_rejected(self, admin):
        r = requests.post(f"{API}/users/{S['su_id']}/aprovar", json={"role": "CORRETOR", "superior_id": S["ger"]["id"]}, headers=admin)
        assert r.status_code == 400

    def test_change_pw_and_complete(self):
        c = requests.post(f"{API}/auth/change-password", json={"current_password": PW, "new_password": PW + "x"}, headers=S["su_h"])
        assert c.status_code == 200, c.text
        S["su_h"] = H(lg(S["su_email"], PW + "x").json()["token"])
        bad = cad_body("TESTE I8 Signup", cpf="11111111112")
        assert requests.post(f"{API}/me/completar-cadastro", json=bad, headers=S["su_h"]).status_code == 400
        foc = cad_body("TESTE I8 Signup", produto={"modo": "focado", "itens": []})
        assert requests.post(f"{API}/me/completar-cadastro", json=foc, headers=S["su_h"]).status_code == 400
        ok = cad_body("TESTE I8 Signup", produto={"modo": "focado", "itens": [UNIQUE]})
        r = requests.post(f"{API}/me/completar-cadastro", json=ok, headers=S["su_h"])
        assert r.status_code == 200, r.text
        me = requests.get(f"{API}/auth/me", headers=S["su_h"]).json()
        assert me["cadastro_completo"] is True and me["pending"] is True and me["produto"]["itens"] == [UNIQUE]

    def test_pending_403_on_leads(self):
        assert requests.get(f"{API}/leads", headers=S["su_h"]).status_code == 403
        assert requests.get(f"{API}/agenda", headers=S["su_h"]).status_code == 403

    def test_admin_notified_and_approves(self, admin):
        n = requests.get(f"{API}/notifications", headers=admin).json()["items"]
        assert any("TESTE I8 Signup" in x["message"] for x in n)
        r = requests.post(f"{API}/users/{S['su_id']}/aprovar", json={"role": "CORRETOR", "superior_id": S["ger"]["id"]}, headers=admin)
        assert r.status_code == 200, r.text
        h = H(lg(S["su_email"], PW + "x").json()["token"])
        assert requests.get(f"{API}/leads", headers=h).status_code == 200
        n2 = requests.get(f"{API}/notifications", headers=h).json()["items"]
        assert any(x["title"] == "Cadastro aprovado" for x in n2)

    def test_recusar_blocks_login(self, admin):
        email = f"teste.i8recusa{TAG}@example.com"
        assert requests.post(f"{API}/auth/signup", json={"name": "TESTE I8 Recusa", "email": email, "password": PW}).status_code == 200
        lr = lg(email, PW)
        uid = lr.json()["user"]["id"]
        S["users"].append(uid)
        r = requests.post(f"{API}/users/{uid}/recusar", headers=admin)
        assert r.status_code == 200, r.text
        assert lg(email, PW).status_code == 403


# ---------- Equipe cadastro ----------
class TestEquipe:
    def test_edit_focado(self, admin):
        b = cad_body("TESTE I8 corf", produto={"modo": "focado", "itens": [UNIQUE]})
        r = requests.put(f"{API}/equipe/{S['corf']['id']}/cadastro", json=b, headers=admin)
        assert r.status_code == 200, r.text
        S["corf_cpf"] = b["cpf"]

    def test_invalid_and_duplicate_cpf(self, admin):
        assert requests.put(f"{API}/equipe/{S['cort']['id']}/cadastro", json=cad_body("x", cpf="12345678900"), headers=admin).status_code == 400
        r = requests.put(f"{API}/equipe/{S['cort']['id']}/cadastro", json=cad_body("x", cpf=S["corf_cpf"]), headers=admin)
        assert r.status_code == 400 and "CPF" in r.text

    def test_gerente_cannot_edit_outside_team(self):
        r = requests.put(f"{API}/equipe/{S['other']['id']}/cadastro", json=cad_body("x"), headers=S["ger"]["h"])
        assert r.status_code == 403


# ---------- Leads ----------
class TestLeads:
    def test_create_leads(self, admin):
        for i in range(3):
            r = requests.post(f"{API}/leads", json={"nome": f"TESTE I8 Lead {i}", "email": "", "telefone": "(61) 98888-777" + str(i), "produto_id": BOTANICO, "origem": "Instagram"}, headers=admin)
            assert r.status_code == 200, r.text
            S["leads"].append(r.json()["id"])
        d = requests.get(f"{API}/leads/{S['leads'][0]}", headers=admin).json()
        assert d["status"] == "novo" and d["produto"]["id"] == BOTANICO and d["telefone"] == "61988887770"

    def test_invalid_lead(self, admin):
        assert requests.post(f"{API}/leads", json={"nome": "TESTE x", "telefone": "123", "produto_id": BOTANICO}, headers=admin).status_code == 400
        assert requests.post(f"{API}/leads", json={"nome": "TESTE x", "telefone": "61988887777", "produto_id": "zzz"}, headers=admin).status_code == 400

    def test_critica_produto_and_confirm(self, admin):
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": [S["leads"][0]], "corretor_id": S["corf"]["id"]}, headers=admin)
        assert r.status_code == 409 and "não atende o produto" in r.text
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": [S["leads"][0]], "corretor_id": S["corf"]["id"], "confirmar_excecao": True}, headers=admin)
        assert r.status_code == 200 and r.json()["excecoes"] == 1
        d = requests.get(f"{API}/leads/{S['leads'][0]}", headers=admin).json()
        assert d["status"] == "atribuido" and d["excecao_produto"]["por_nome"] and any("exceção" in h["descricao"] for h in d["historico"])

    def test_batch_assign_by_gerente(self):
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": S["leads"][1:], "corretor_id": S["cort"]["id"]}, headers=S["ger"]["h"])
        assert r.status_code == 200, r.text
        assert r.json()["atribuidos"] == 2
        n = requests.get(f"{API}/notifications", headers=S["cort"]["h"]).json()["items"]
        assert any("2 novos leads" in x["title"] for x in n)

    def test_gerente_cannot_assign_outside_team(self):
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": [S["leads"][1]], "corretor_id": S["other"]["id"]}, headers=S["ger"]["h"])
        assert r.status_code == 403

    def test_corretor_scope(self):
        mine = requests.get(f"{API}/leads", headers=S["cort"]["h"]).json()
        assert {x["id"] for x in mine} == set(S["leads"][1:])
        assert requests.get(f"{API}/leads/{S['leads'][0]}", headers=S["cort"]["h"]).status_code == 404
        assert requests.post(f"{API}/leads", json={"nome": "TESTE x", "telefone": "61988887777", "produto_id": BOTANICO}, headers=S["cort"]["h"]).status_code == 403

    def test_sdr_permissions(self):
        assert requests.get(f"{API}/leads", headers=S["sdr"]["h"]).status_code == 200
        assert requests.get(f"{API}/agenda", headers=S["sdr"]["h"]).status_code == 200  # iter9: SDR now has agenda.ver

    def test_filters(self, admin):
        r = requests.get(f"{API}/leads", params={"corretor_id": S["cort"]["id"], "produto": BOTANICO, "status": "atribuido"}, headers=admin).json()
        assert {x["id"] for x in r} == set(S["leads"][1:])

    def test_obs(self):
        r = requests.post(f"{API}/leads/{S['leads'][1]}/observacoes", json={"texto": "TESTE obs"}, headers=S["cort"]["h"])
        assert r.status_code == 200 and r.json()["autor"]
        d = requests.get(f"{API}/leads/{S['leads'][1]}", headers=S["cort"]["h"]).json()
        assert d["observacoes"][-1]["texto"] == "TESTE obs"


# ---------- Agenda ----------
def fut(days, h=14):
    return (datetime.now(timezone.utc) + timedelta(days=days)).replace(hour=h, minute=0, second=0, microsecond=0).isoformat()


class TestAgenda:
    def test_create_and_statuses(self):
        h = S["cort"]["h"]
        lid = S["leads"][1]
        r = requests.post(f"{API}/agenda", json={"lead_id": lid, "inicio": fut(1), "tipo": "visita", "descricao": "TESTE"}, headers=h)
        assert r.status_code == 200, r.text
        a1 = r.json()["id"]
        assert requests.get(f"{API}/leads/{lid}", headers=h).json()["status"] == "agendado"
        assert requests.post(f"{API}/agenda/{a1}/status", json={"status": "confirmado"}, headers=h).status_code == 200
        assert requests.post(f"{API}/agenda/{a1}/status", json={"status": "visitou"}, headers=h).status_code == 400
        r = requests.post(f"{API}/agenda/{a1}/status", json={"status": "visitou", "observacao": "TESTE foi"}, headers=h)
        assert r.status_code == 200
        assert requests.get(f"{API}/leads/{lid}", headers=h).json()["status"] == "em_atendimento"
        assert requests.post(f"{API}/agenda/{a1}/status", json={"status": "confirmado"}, headers=h).status_code == 400
        n = requests.get(f"{API}/notifications", headers=S["ger"]["h"]).json()["items"]
        assert any(x["event"] == "agenda.status" for x in n)

    def test_noshow_and_remarcar(self):
        h = S["cort"]["h"]
        lid = S["leads"][2]
        a = requests.post(f"{API}/agenda", json={"lead_id": lid, "inicio": fut(2), "tipo": "ligacao"}, headers=h).json()["id"]
        r = requests.post(f"{API}/agenda/{a}/status", json={"status": "no_show", "observacao": "TESTE nao veio"}, headers=h)
        assert r.status_code == 200
        d = requests.get(f"{API}/leads/{lid}", headers=h).json()
        assert d["alerta_contato"] is True
        b = requests.post(f"{API}/agenda", json={"lead_id": lid, "inicio": fut(3), "tipo": "reuniao"}, headers=h).json()["id"]
        assert requests.post(f"{API}/agenda/{b}/status", json={"status": "remarcado"}, headers=h).status_code == 400
        r = requests.post(f"{API}/agenda/{b}/status", json={"status": "remarcado", "nova_data": fut(5)}, headers=h)
        assert r.status_code == 200 and r.json()["novo"]["status"] == "agendado" and r.json()["novo"]["remarcado_de"] == b
        d = requests.get(f"{API}/leads/{lid}", headers=h).json()
        st = {x["id"]: x["status"] for x in d["agendamentos"]}
        assert st[b] == "remarcado" and st[r.json()["novo"]["id"]] == "agendado"

    def test_agenda_scope(self, admin):
        mine = requests.get(f"{API}/agenda", headers=S["cort"]["h"]).json()
        assert all(x["corretor_id"] == S["cort"]["id"] for x in mine) and len(mine) >= 4
        assert requests.get(f"{API}/agenda", headers=S["corf"]["h"]).json() == [] or all(x["corretor_id"] == S["corf"]["id"] for x in requests.get(f"{API}/agenda", headers=S["corf"]["h"]).json())
        g = requests.get(f"{API}/agenda", params={"corretor_id": S["cort"]["id"]}, headers=S["ger"]["h"]).json()
        assert len(g) == len(mine)
        a = requests.get(f"{API}/agenda", params={"corretor_id": S["cort"]["id"]}, headers=admin).json()
        assert len(a) == len(mine)

    def test_corretor_cannot_schedule_other_lead(self):
        r = requests.post(f"{API}/agenda", json={"lead_id": S["leads"][0], "inicio": fut(1), "tipo": "visita"}, headers=S["cort"]["h"])
        assert r.status_code == 404

    def test_indicadores(self, admin):
        assert requests.get(f"{API}/agenda-indicadores", headers=S["cort"]["h"]).status_code == 403
        r = requests.get(f"{API}/agenda-indicadores", headers=S["ger"]["h"])
        assert r.status_code == 200
        row = next(x for x in r.json()["linhas"] if x["corretor_id"] == S["cort"]["id"])
        assert row["agendados"] == 4 and row["visitou"] == 1 and row["no_show"] == 1 and row["remarcados"] == 1

    def test_converter_lead(self):
        h = S["cort"]["h"]
        lid = S["leads"][1]
        r = requests.post(f"{API}/people", json={"nome": "TESTE I8 Cliente", "doc_numero": gen_cpf(), "tipos": ["cliente"], "lead_id": lid}, headers=h)
        assert r.status_code == 200, r.text
        S["person"] = r.json()["id"]
        d = requests.get(f"{API}/leads/{lid}", headers=h).json()
        assert d["status"] == "convertido" and d["cliente_id"] == S["person"]
