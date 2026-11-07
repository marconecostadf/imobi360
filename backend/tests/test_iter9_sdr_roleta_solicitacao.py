# Iteration 9: SDR profile/equipe users, temp-password expiry, Roleta distribution, Solicitação de orçamento, Estrutura da equipe
# Run serially: pytest tests/test_iter9_sdr_roleta_solicitacao.py -n 0
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_central_vendas import API, ADMIN, gen_cpf, H  # noqa: E402

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UNIQUE = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOTANICO = "99475aa1-0ad1-428f-8839-e565634a9fc1"
PW = "TestPw1234"
TAG = uuid.uuid4().hex[:5]
S = {}


def lg(email, pw):
    return requests.post(f"{API}/auth/login", json={"email": email, "password": pw})


def body(name, role, produto=None, superior_id=None):
    return {"name": name, "cpf": gen_cpf(), "birth_date": "1990-05-10", "phone": "61999998888", "creci": f"T{uuid.uuid4().hex[:6].upper()}" if role != "SDR" else "",
            "endereco": {"cep": "70040-010", "logradouro": "SBN Quadra 1", "numero": "10", "complemento": "", "bairro": "Asa Norte", "cidade": "Brasília", "uf": "DF"},
            "produto": produto or {"modo": "todos", "itens": []}, "email": f"teste.{role.lower()}.{TAG}.{uuid.uuid4().hex[:4]}@example.com", "role": role,
            "superior_id": superior_id}


def mk(creator_h, role, produto=None, superior_id=None, activate=True):
    b = body(f"TESTE {role} {TAG} {uuid.uuid4().hex[:3]}", role, produto, superior_id)
    r = requests.post(f"{API}/equipe/usuarios", json=b, headers=creator_h)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["temp_password"] and d["id"]
    u = {"id": d["id"], "email": b["email"], "temp": d["temp_password"], "name": d["name"]}
    if activate:
        r = lg(b["email"], d["temp_password"])
        assert r.status_code == 200, r.text
        assert r.json()["user"]["must_change_password"] is True
        h = H(r.json()["token"])
        r = requests.post(f"{API}/auth/change-password", json={"current_password": d["temp_password"], "new_password": PW}, headers=h)
        assert r.status_code == 200, r.text
        r = lg(b["email"], PW)
        assert r.status_code == 200
        u["h"] = H(r.json()["token"])
    return u


@pytest.fixture(scope="module")
def admin():
    r = lg(ADMIN["email"], ADMIN["password"])
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


@pytest.fixture(scope="module")
def team(admin):
    g = mk(admin, "GERENTE")
    S["ger"] = g
    S["A"] = mk(g["h"], "CORRETOR")
    S["B"] = mk(g["h"], "CORRETOR")
    S["C"] = mk(g["h"], "CORRETOR", produto={"modo": "focado", "itens": [UNIQUE]})
    S["sdr"] = mk(g["h"], "SDR")
    yield S
    # cleanup roleta (other data cleaned by main agent script)
    for rid in S.get("roletas", []):
        requests.delete(f"{API}/roletas/{rid}", headers=admin)
    DB.settings.update_one({"id": "estrutura"}, {"$set": {"usa_gerente": True, "usa_supervisor": True, "usa_sdr": True}})


# ---------- equipe users / temp password ----------
class TestEquipeUsuarios:
    def test_team_created(self, team):
        u = DB.users.find_one({"id": team["sdr"]["id"]})
        assert u["role"] == "SDR" and u["superior_id"] == team["ger"]["id"] and u["creci"] == ""
        assert DB.users.find_one({"id": team["A"]["id"]})["superior_id"] == team["ger"]["id"]

    def test_temp_expired_403(self, team):
        u = mk(team["ger"]["h"], "CORRETOR", activate=False)
        DB.users.update_one({"id": u["id"]}, {"$set": {"temp_access_expires": (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()}})
        r = lg(u["email"], u["temp"])
        assert r.status_code == 403
        assert "Senha provisória expirada" in r.text

    def test_whatsapp_acesso_log_and_msgs(self, team):
        r = requests.post(f"{API}/users/{team['sdr']['id']}/acesso-whatsapp", headers=team["ger"]["h"])
        assert r.status_code == 200
        assert any("WhatsApp" in x["descricao"] for x in DB.users.find_one({"id": team["sdr"]["id"]})["historico"])
        m = requests.get(f"{API}/config/mensagens", headers=team["ger"]["h"]).json()
        assert "{SENHA_PROVISORIA}" in m["acesso_whatsapp"] and "{LINK_DO_ORCAMENTO}" in m["orcamento_whatsapp"]

    def test_gerente_cannot_create_gerente(self, team):
        r = requests.post(f"{API}/equipe/usuarios", json=body("TESTE x", "GERENTE"), headers=team["ger"]["h"])
        assert r.status_code == 400


# ---------- SDR permissions ----------
class TestSDRPerms:
    def test_propostas_forbidden(self, team):
        assert requests.get(f"{API}/propostas", headers=team["sdr"]["h"]).status_code == 403

    def test_allowed(self, team):
        assert requests.get(f"{API}/roletas", headers=team["sdr"]["h"]).status_code == 200
        assert requests.get(f"{API}/solicitacoes", headers=team["sdr"]["h"]).status_code == 200

    def test_calc_no_divisao(self, team, admin):
        lot = DB.lots.find_one({"loteamento_id": BOTANICO, "status": "disponivel"})
        p = {"loteamento_id": BOTANICO, "lote_id": lot["id"], "params": {}}
        r = requests.post(f"{API}/calc", json=p, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        assert '"divisao"' not in r.text
        ra = requests.post(f"{API}/calc", json=p, headers=admin)
        assert '"divisao"' in ra.text


# ---------- Roleta ----------
def new_lead(h, n):
    r = requests.post(f"{API}/leads", json={"nome": f"TESTE Lead {TAG} {n}", "telefone": "61988887777", "produto_id": BOTANICO, "origem": "teste"}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def oferta_of(lid):
    return (DB.leads.find_one({"id": lid}) or {}).get("oferta")


class TestRoleta:
    def test_create_and_distribution(self, team):
        A, B = team["A"], team["B"]
        r = requests.post(f"{API}/roletas", json={"nome": f"TESTE Roleta {TAG}", "produto_id": BOTANICO, "qtd_padrao": 1, "prazo_aceite_min": 15,
                                                  "membros": [{"user_id": A["id"], "qtd": 2}, {"user_id": B["id"]}], "dias": [0, 1, 2, 3, 4, 5, 6],
                                                  "hora_ini": "00:00", "hora_fim": "23:59", "status": "ativa", "fora_horario": "fila", "perde_vez": True}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        S["rid"] = r.json()["id"]
        S.setdefault("roletas", []).append(S["rid"])
        seq, S["leads"] = [], []
        for i in range(6):
            d = new_lead(team["sdr"]["h"], i)
            S["leads"].append(d["id"])
            seq.append(d["ofertado_a"])
        assert seq == [A["name"], A["name"], B["name"], A["name"], A["name"], B["name"]], seq

    def test_ofertas_listed_and_accept(self, team):
        A = team["A"]
        of = requests.get(f"{API}/leads-ofertas", headers=A["h"]).json()
        assert {S["leads"][0], S["leads"][1]} <= {x["id"] for x in of}
        r = requests.post(f"{API}/leads/{S['leads'][0]}/aceitar", headers=A["h"])
        assert r.status_code == 200
        ld = DB.leads.find_one({"id": S["leads"][0]})
        assert ld["corretor_id"] == A["id"] and ld["status"] == "atribuido" and ld["oferta"] is None
        # B can't accept A's offer
        assert requests.post(f"{API}/leads/{S['leads'][1]}/aceitar", headers=team["B"]["h"]).status_code == 404

    def test_refuse_passes_to_next(self, team):
        lid = S["leads"][5]
        assert oferta_of(lid)["corretor_id"] == team["B"]["id"]
        r = requests.post(f"{API}/leads/{lid}/recusar", headers=team["B"]["h"])
        assert r.status_code == 200
        assert oferta_of(lid)["corretor_id"] == team["A"]["id"]
        assert any(p["resultado"] == "recusado" for p in DB.leads.find_one({"id": lid})["passagens"])

    def test_expiry_job(self, team):
        lid = S["leads"][1]
        assert oferta_of(lid)["corretor_id"] == team["A"]["id"]
        DB.leads.update_one({"id": lid}, {"$set": {"oferta.expira_em": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()}})
        # accepting expired offer should fail
        assert requests.post(f"{API}/leads/{lid}/aceitar", headers=team["A"]["h"]).status_code == 400
        for _ in range(16):
            time.sleep(5)
            of = oferta_of(lid)
            if of and of["corretor_id"] != team["A"]["id"]:
                break
        ld = DB.leads.find_one({"id": lid})
        assert any(p["resultado"] == "expirado" for p in ld["passagens"]), ld["passagens"]
        assert ld["oferta"] and ld["oferta"]["corretor_id"] == team["B"]["id"], ld["oferta"]

    def test_ausente_skipped(self, team):
        r = requests.post(f"{API}/roletas/{S['rid']}/membros/{team['A']['id']}/ausente", json={"ausente": True}, headers=team["sdr"]["h"])
        assert r.status_code == 200
        names = [new_lead(team["sdr"]["h"], f"aus{i}")["ofertado_a"] for i in range(2)]
        assert names == [team["B"]["name"]] * 2, names
        requests.post(f"{API}/roletas/{S['rid']}/membros/{team['A']['id']}/ausente", json={"ausente": False}, headers=team["sdr"]["h"])

    def test_non_attending_requires_confirm(self, team):
        rt = requests.get(f"{API}/roletas/{S['rid']}", headers=team["sdr"]["h"]).json()
        payload = {k: rt[k] for k in ("nome", "produto_id", "qtd_padrao", "prazo_aceite_min", "dias", "hora_ini", "hora_fim", "status", "fora_horario", "perde_vez")}
        payload["membros"] = [{"user_id": m["user_id"], "qtd": m["qtd"], "ausente": m["ausente"]} for m in rt["membros"]] + [{"user_id": team["C"]["id"]}]
        r = requests.put(f"{API}/roletas/{S['rid']}", json=payload, headers=team["sdr"]["h"])
        assert r.status_code == 409 and "produto_nao_atendido" in r.text
        r = requests.put(f"{API}/roletas/{S['rid']}", json={**payload, "confirmar_excecao": True}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        rt = requests.get(f"{API}/roletas/{S['rid']}", headers=team["sdr"]["h"]).json()
        assert next(m for m in rt["membros"] if m["user_id"] == team["C"]["id"])["excecao"]

    def test_painel(self, team):
        r = requests.get(f"{API}/roletas/{S['rid']}/painel", headers=team["sdr"]["h"])
        assert r.status_code == 200
        p = r.json()
        rows = {x["user_id"]: x for x in p["linhas"]}
        a, b = rows[team["A"]["id"]], rows[team["B"]["id"]]
        assert a["aceitos"] == 1 and a["expirados"] == 1 and b["recusados"] == 1, p["linhas"]
        assert a["hoje"] >= 5 and b["hoje"] >= 4
        assert p["em_funcionamento"] is True and len(p["historico"]) >= 1


# ---------- Solicitação de orçamento ----------
class TestSolicitacao:
    def test_flow(self, team):
        A, sdr = team["A"], team["sdr"]
        sdrs = requests.get(f"{API}/solicitacoes-sdrs", headers=A["h"]).json()
        assert sdr["id"] in [s["id"] for s in sdrs]
        lots = list(DB.lots.find({"loteamento_id": UNIQUE, "status": "disponivel"}).limit(3))
        r = requests.post(f"{API}/solicitacoes", json={"lead_id": S["leads"][0], "loteamento_id": UNIQUE, "lote_ids": [lots[0]["id"], lots[1]["id"]],
                                                       "entrada": "10%", "prazo": "180", "sdr_id": sdr["id"]}, headers=A["h"])
        assert r.status_code == 200, r.text
        sid = r.json()["id"]
        S["sid"] = sid
        lst = requests.get(f"{API}/solicitacoes", headers=sdr["h"]).json()
        assert sid in [x["id"] for x in lst]
        assert requests.get(f"{API}/solicitacoes", headers=team["B"]["h"]).json() == [] or sid not in [x["id"] for x in requests.get(f"{API}/solicitacoes", headers=team["B"]["h"]).json()]
        assert requests.post(f"{API}/solicitacoes/{sid}/status", json={"status": "em_elaboracao"}, headers=sdr["h"]).status_code == 200
        cen = [{"nome": "C1", "params": {"data_base": "2026-11-06", "dia_vencimento": 25}}]
        # lot outside request
        r = requests.post(f"{API}/orcamentos", json={"solicitacao_id": sid, "loteamento_id": UNIQUE, "lote_id": lots[2]["id"], "cenarios": cen}, headers=sdr["h"])
        assert r.status_code == 400
        r = requests.post(f"{API}/orcamentos", json={"solicitacao_id": sid, "loteamento_id": UNIQUE, "lote_id": lots[0]["id"], "cenarios": cen}, headers=sdr["h"])
        assert r.status_code == 200, r.text
        oid = r.json()["id"]
        o = DB.orcamentos.find_one({"id": oid})
        assert o["corretor_id"] == A["id"] and o["montado_por_id"] == sdr["id"]
        # corretor sees orçamento
        assert requests.get(f"{API}/orcamentos/{oid}", headers=A["h"]).status_code == 200
        r = requests.post(f"{API}/solicitacoes/{sid}/envio", json={"orcamento_id": oid, "para": "cliente", "numero": "61988887777"}, headers=sdr["h"])
        assert r.status_code == 200, r.text
        tok = r.json()["public_token"]
        pdf = requests.get(f"{API}/public/orcamentos/{tok}/pdf")
        assert pdf.status_code == 200 and pdf.headers["content-type"].startswith("application/pdf") and pdf.content[:4] == b"%PDF"
        s = requests.get(f"{API}/solicitacoes/{sid}", headers=A["h"]).json()
        assert s["status"] == "enviada" and len(s["envios"]) == 1
        n = requests.get(f"{API}/notifications", headers=A["h"]).json()
        items = n["items"] if isinstance(n, dict) else n
        assert any(x["title"] == "Orçamento enviado ao cliente" for x in items)
        p = requests.get(f"{API}/solicitacoes-painel", headers=sdr["h"]).json()
        assert p["por_sdr"].get(sdr["name"], 0) >= 1 and p["tempo_medio_min"] is not None
        assert requests.get(f"{API}/public/orcamentos/invalidtoken/pdf").status_code == 404

    def test_corretor_cannot_envio(self, team):
        r = requests.post(f"{API}/solicitacoes/{S['sid']}/envio", json={"orcamento_id": "x", "para": "cliente", "numero": "61988887777"}, headers=team["A"]["h"])
        assert r.status_code == 403


# ---------- Estrutura ----------
class TestEstrutura:
    def _put(self, admin, **kw):
        e = requests.get(f"{API}/config/estrutura", headers=admin).json()
        b = {k: e[k] for k in ("usa_gerente", "usa_supervisor", "usa_sdr", "comissoes_nivel", "nivel_off_volta_imobiliaria", "senha_provisoria_h")}
        b.update(kw)
        return requests.put(f"{API}/config/estrutura", json=b, headers=admin)

    def test_conflict_409(self, admin, team):
        r = self._put(admin, usa_sdr=False)
        assert r.status_code == 409
        assert team["sdr"]["id"] in r.text

    def test_save_supervisor_off_and_meta(self, admin, team):
        r = self._put(admin, usa_supervisor=False, comissoes_nivel={BOTANICO: {"GERENTE": 1.5}})
        assert r.status_code == 200, r.text
        m = requests.get(f"{API}/meta", headers=admin).json()
        assert "SUPERVISOR" not in m["roles_ativos"] and "SDR" in m["roles_ativos"]
        assert requests.get(f"{API}/config/estrutura", headers=admin).json()["comissoes_nivel"][BOTANICO]["GERENTE"] == 1.5

    def test_sdr_off_without_sdrs(self, admin, team):
        others = list(DB.users.find({"role": "SDR", "active": True, "id": {"$ne": team["sdr"]["id"]}}))
        if others:
            pytest.skip("other SDRs exist")
        DB.users.update_one({"id": team["sdr"]["id"]}, {"$set": {"active": False}})
        try:
            r = self._put(admin, usa_sdr=False)
            assert r.status_code == 200, r.text
            m = requests.get(f"{API}/meta", headers=admin).json()
            assert "SDR" not in m["roles_ativos"]
        finally:
            r = self._put(admin, usa_sdr=True, usa_supervisor=True, usa_gerente=True, comissoes_nivel={})
            assert r.status_code == 200
            DB.users.update_one({"id": team["sdr"]["id"]}, {"$set": {"active": True}})
        assert set(requests.get(f"{API}/meta", headers=admin).json()["roles_ativos"]) == {"ADMIN", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"}
