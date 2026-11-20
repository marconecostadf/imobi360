# Iter81 — Escala: exclusão (rascunho/publicada, futuros/inteira), lixeira/restauração/definitivo, permissões, auditoria;
#          Local: "Não permitir o mesmo corretor nos dois plantões do mesmo dia" (gerador, TODOS, manual, validar, troca)
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
HJ = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
D = lambda n: (HJ + timedelta(days=n)).isoformat()  # noqa: E731
C = {"escalas": set(), "locais": [], "lixeira": set(), "since": None, "qexc": [], "trocas": []}
TS = os.environ.get("TS_SUF", datetime.now().strftime("%H%M%S"))


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk_local(s, nome, um=False, vagas=1):
    body = {"nome": nome, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60, "um_plantao_por_dia": um,
            "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": vagas}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": vagas}]}
    r = s.post(f"{BASE}/plantao-locais", json=body)
    assert r.status_code == 200, r.text
    C["locais"].append(r.json()["id"])
    return r.json()


def put_local(s, lc, **kw):
    body = {k: lc[k] for k in ("nome", "tipo", "dias", "prioridade", "periodos", "qtd")}
    body["um_plantao_por_dia"] = lc.get("um_plantao_por_dia", False)
    body.update(kw)
    return s.put(f"{BASE}/plantao-locais/{lc['id']}", json=body)


def manual(s, lid, ini, fim, part, nome):
    r = s.post(f"{BASE}/escalas/manual", json={"nome": nome, "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": part})
    if r.status_code == 200:
        C["escalas"].add(r.json()["id"])
    return r


def colocar(s, eid, cid, data, lid, per, confirmar=False):
    r = s.post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": cid, "celulas": [{"data": data, "local_id": lid, "periodo_id": per}], "confirmar": confirmar, "motivo": "teste" if confirmar else ""})
    assert r.status_code == 200, r.text
    return r.json()["resultados"][0]


def lix_item(eid):
    return MDB.escalas_lixeira.find_one({"escala_id": eid}, {"_id": 0, "escala": 0, "plantoes": 0}, sort=[("em", -1)])


@pytest.fixture(scope="module")
def S():
    C["since"] = datetime.now(timezone.utc).isoformat()
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ger, sup, ana, bruno = (login(f"teste.{k}@luhimoveis.com.br") for k in ("gerente", "supervisor", "ana", "bruno"))
    L1 = mk_local(adm, f"TEST_L81 Excluir {TS}")
    L2 = mk_local(adm, f"TEST_L81 UmPlantao {TS}")
    ids = {k + "_id": uid(k) for k in ("ana", "bruno", "carla")}
    yield {"adm": adm, "ger": ger, "sup": sup, "ana": ana, "bruno": bruno, "L1": L1, "L2": L2, **ids, "part": list(ids.values())}
    # cleanup: only what this module created
    for x in MDB.escalas.find({"local_ids": {"$in": C["locais"]}}, {"_id": 0, "id": 1}):
        C["escalas"].add(x["id"])
    es = list(C["escalas"])
    pls = [p["id"] for p in MDB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": C["locais"]}}]}, {"_id": 0, "id": 1})]
    MDB.escala_trocas.delete_many({"$or": [{"id": {"$in": C["trocas"]}}, {"plantao_id": {"$in": pls}}, {"plantao_contra_id": {"$in": pls}}]})
    MDB.plantoes.delete_many({"id": {"$in": pls}})
    MDB.escala_log.delete_many({"escala_id": {"$in": es}})
    MDB.escala_snap.delete_many({"escala_id": {"$in": es}})
    MDB.escalas.delete_many({"id": {"$in": es}})
    MDB.escalas_lixeira.delete_many({"$or": [{"escala_id": {"$in": es}}, {"local_ids": {"$in": C["locais"]}}]})
    MDB.escala_qtd_excecoes.delete_many({"id": {"$in": C["qexc"]}})
    MDB.audit.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"entity_id": {"$in": es + C["locais"]}}, {"actor_name": {"$regex": "^TESTE –"}}]})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})
    tu = [x["id"] for x in MDB.users.find({"email": {"$regex": r"^teste\..*@luhimoveis\.com\.br$"}}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"user_id": {"$in": tu}, "created_at": {"$gte": C["since"]}})


# ---------- migração ----------
def test_locais_reais_desligados(S):
    r = S["adm"].get(f"{BASE}/plantao-locais")
    assert r.status_code == 200
    reais = [lc for lc in r.json() if not lc["nome"].startswith("TEST_")]
    assert reais and all(lc.get("um_plantao_por_dia") is False for lc in reais), [(lc["nome"], lc.get("um_plantao_por_dia")) for lc in reais]
    assert S["L1"]["um_plantao_por_dia"] is False


# ---------- rascunho ----------
class TestRascunho:
    def test_excluir_e_restaurar_rascunho(self, S):
        lid = S["L1"]["id"]
        r = manual(S["ger"], lid, "2027-03-01", "2027-03-05", S["part"], f"TEST_R81 Rasc {TS}")
        assert r.status_code == 200, r.text
        eid, n = r.json()["id"], len(r.json()["plantoes"])
        imp = S["ger"].get(f"{BASE}/escalas/{eid}/impacto-exclusao")
        assert imp.status_code == 200, imp.text
        m = imp.json()
        for k in ("inicio", "fim", "locais", "plantoes_futuros", "corretores", "trocas_pendentes", "alteracoes_pendentes", "turno_andamento", "iniciada", "corte", "modo_padrao", "motivos"):
            assert k in m, k
        assert m["status"] == "rascunho" and m["modo_padrao"] == "inteira" and m["iniciada"] is False and m["locais"] == [S["L1"]["nome"]]
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={})
        assert r.status_code == 200, r.text
        assert r.json()["avisados"] == 0 and r.json()["removidos"] == n
        assert S["ger"].get(f"{BASE}/escalas/{eid}").status_code == 404
        lx = S["ger"].get(f"{BASE}/escalas-lixeira")
        assert lx.status_code == 200
        it = next(x for x in lx.json() if x["escala_id"] == eid)
        assert it["situacao_antes"] == "rascunho" and it["por"] == "TESTE – Gerente Gil" and it["n_plantoes"] == n and "expira_em" in it
        exp = datetime.fromisoformat(it["expira_em"]) - datetime.fromisoformat(it["em"])
        assert 29 <= exp.days <= 30
        rr = S["ger"].post(f"{BASE}/escalas-lixeira/{it['id']}/restaurar")
        assert rr.status_code == 200, rr.text
        assert rr.json()["id"] == eid
        e = S["ger"].get(f"{BASE}/escalas/{eid}").json()
        assert e["status"] == "rascunho" and len(e["plantoes"]) == n
        assert MDB.escalas_lixeira.count_documents({"id": it["id"]}) == 0
        acts = {a["action"] for a in MDB.audit.find({"entity_id": eid}, {"_id": 0, "action": 1})}
        assert {"escala.excluida", "escala.restaurada"} <= acts
        S["rasc_ger"] = eid

    def test_permissoes_supervisor_corretor(self, S):
        lid = S["L1"]["id"]
        r = manual(S["sup"], lid, "2027-03-10", "2027-03-12", S["part"], f"TEST_R81 Sup {TS}")
        assert r.status_code == 200, r.text
        sid = r.json()["id"]
        r = S["sup"].post(f"{BASE}/escalas/{S['rasc_ger']}/excluir", json={})
        assert r.status_code == 403, r.text
        for path in (f"/escalas/{sid}/impacto-exclusao", "/escalas-lixeira"):
            assert S["ana"].get(f"{BASE}{path}").status_code == 403
        assert S["ana"].post(f"{BASE}/escalas/{sid}/excluir", json={}).status_code == 403
        r = S["sup"].post(f"{BASE}/escalas/{sid}/excluir", json={})
        assert r.status_code == 200, r.text
        # supervisor has no lixeira / restore
        assert S["sup"].get(f"{BASE}/escalas-lixeira").status_code == 403
        it = lix_item(sid)
        assert S["sup"].post(f"{BASE}/escalas-lixeira/{it['id']}/restaurar").status_code == 403
        assert S["ger"].delete(f"{BASE}/escalas-lixeira/{it['id']}").status_code == 403
        r = S["adm"].delete(f"{BASE}/escalas-lixeira/{it['id']}")
        assert r.status_code == 200, r.text
        assert MDB.escalas_lixeira.count_documents({"id": it["id"]}) == 0
        assert MDB.audit.count_documents({"entity_id": sid, "action": "escala.excluida_definitivamente"}) == 1
        # cleanup ger rascunho
        assert S["ger"].post(f"{BASE}/escalas/{S['rasc_ger']}/excluir", json={}).status_code == 200


# ---------- publicada não iniciada ----------
class TestPublicadaNaoIniciada:
    def test_excluir_inteira_e_restaurar(self, S):
        lid, pers = S["L1"]["id"], S["L1"]["periodos"]
        r = manual(S["ger"], lid, "2027-04-01", "2027-04-05", S["part"], f"TEST_R81 Pub {TS}")
        eid = r.json()["id"]
        res = colocar(S["ger"], eid, S["ana_id"], "2027-04-02", lid, pers[0]["id"])
        assert res.get("plantao_id"), res
        colocar(S["ger"], eid, S["bruno_id"], "2027-04-03", lid, pers[1]["id"])
        p = S["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true")
        assert p.status_code == 200, p.text
        m = S["ger"].get(f"{BASE}/escalas/{eid}/impacto-exclusao").json()
        assert m["status"] == "publicada" and m["iniciada"] is False and m["modo_padrao"] == "inteira" and m["plantoes_futuros"] == 2
        assert sorted(c["nome"] for c in m["corretores"]) == ["TESTE – Corretor Bruno", "TESTE – Corretora Ana"]
        assert S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "", "palavra": "EXCLUIR"}).status_code == 400
        assert S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Plantão cancelado", "palavra": "excluirx"}).status_code == 400
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Plantão cancelado", "palavra": "EXCLUIR"})
        assert r.status_code == 200, r.text
        assert r.json()["modo"] == "inteira" and r.json()["avisados"] == 2
        assert MDB.plantoes.count_documents({"escala_id": eid}) == 0 and MDB.escalas.count_documents({"id": eid}) == 0
        n = MDB.notifications.find_one({"user_id": S["ana_id"], "message": {"$regex": "foi cancelada a partir de 01/04/2027"}})
        assert n and "02/04/2027" in n["message"] and "foram removidos" in n["message"]
        geral = S["ana"].get(f"{BASE}/escala/minha")
        assert geral.status_code == 200 and eid not in str(geral.json())
        au = MDB.audit.find_one({"entity_id": eid, "action": "escala.excluida"})
        assert au["details"]["motivo"] == "Plantão cancelado" and au["details"]["plantoes"] >= 2
        # período livre
        r2 = manual(S["ger"], lid, "2027-04-01", "2027-04-05", S["part"], f"TEST_R81 Nova {TS}")
        assert r2.status_code == 200, r2.text
        it = lix_item(eid)
        rr = S["ger"].post(f"{BASE}/escalas-lixeira/{it['id']}/restaurar")
        assert rr.status_code == 409 and "ocupado" in rr.text, rr.text
        assert S["ger"].post(f"{BASE}/escalas/{r2.json()['id']}/excluir", json={}).status_code == 200
        rr = S["ger"].post(f"{BASE}/escalas-lixeira/{it['id']}/restaurar")
        assert rr.status_code == 200, rr.text
        e = S["ger"].get(f"{BASE}/escalas/{eid}").json()
        assert e["status"] == "rascunho" and "published_at" not in e
        assert sum(1 for x in e["plantoes"] if x.get("corretor_id")) == 2
        assert S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={}).status_code == 200


# ---------- publicada já iniciada ----------
class TestPublicadaIniciada:
    def test_futuros_e_inteira(self, S):
        lid, pers = S["L1"]["id"], S["L1"]["periodos"]
        r = manual(S["ger"], lid, D(-3), D(5), S["part"], f"TEST_R81 Ini {TS}")
        assert r.status_code == 200, r.text
        eid = r.json()["id"]
        assert colocar(S["ger"], eid, S["ana_id"], D(-2), lid, pers[0]["id"]).get("plantao_id")
        r_f = colocar(S["ger"], eid, S["ana_id"], D(2), lid, pers[0]["id"])
        assert r_f.get("plantao_id"), r_f
        colocar(S["ger"], eid, S["bruno_id"], D(3), lid, pers[1]["id"])
        p = S["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true")
        assert p.status_code == 200, p.text
        # pending cessão ana -> carla
        t = S["ana"].post(f"{BASE}/plantoes/{r_f['plantao_id']}/troca", json={"tipo": "cessao", "colega_id": S["carla_id"]})
        assert t.status_code == 200, t.text
        C["trocas"].append(t.json()["id"])
        m = S["ger"].get(f"{BASE}/escalas/{eid}/impacto-exclusao").json()
        assert m["iniciada"] is True and m["modo_padrao"] == "futuros" and m["corte"] == D(0) and m["trocas_pendentes"] == 1 and m["turno_andamento"] == []
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Escala montada errada", "palavra": "EXCLUIR"})
        assert r.status_code == 403, r.text
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "futuros", "motivo": "Escala montada errada", "palavra": "EXCLUIR"})
        assert r.status_code == 200, r.text
        assert r.json()["modo"] == "futuros" and r.json()["avisados"] == 2
        e = S["ger"].get(f"{BASE}/escalas/{eid}").json()
        assert e["fim"] == D(-1) and e["status"] == "publicada"
        assert all(x["data"] < D(0) for x in e["plantoes"]) and any(x.get("corretor_id") == S["ana_id"] and x["data"] == D(-2) for x in e["plantoes"])
        tr = MDB.escala_trocas.find_one({"plantao_id": r_f["plantao_id"]})
        assert tr["status"] == "cancelada"
        it = lix_item(eid)
        assert it["modo"] == "futuros" and it["inicio"] == D(0) and it["fim"] == D(5)
        S["fut_tid"], S["ini_eid"] = it["id"], eid
        # admin can delete whole started escala
        r = S["adm"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Outro: teste", "palavra": "excluir"})
        assert r.status_code == 200, r.text
        assert MDB.escalas.count_documents({"id": eid}) == 0

    def test_restaurar_futuros_como_rascunho(self, S):
        rr = S["ger"].post(f"{BASE}/escalas-lixeira/{S['fut_tid']}/restaurar")
        assert rr.status_code == 200, rr.text
        nid = rr.json()["id"]
        C["escalas"].add(nid)
        e = S["ger"].get(f"{BASE}/escalas/{nid}").json()
        assert e["status"] == "rascunho" and e["inicio"] == D(0) and e["fim"] == D(5) and "(restaurada)" in e["nome"]
        assert S["ger"].post(f"{BASE}/escalas/{nid}/excluir", json={}).status_code == 200

    def test_turno_em_andamento_corte_amanha(self, S):
        lid, pers = S["L1"]["id"], S["L1"]["periodos"]
        r = manual(S["ger"], lid, D(-1), D(3), S["part"], f"TEST_R81 Andamento {TS}")
        eid = r.json()["id"]
        colocar(S["ger"], eid, S["bruno_id"], D(2), lid, pers[0]["id"])
        assert S["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true").status_code == 200
        hm = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%H:%M")
        if not ("00:01" < hm < "23:58"):
            pytest.skip("too close to midnight")
        MDB.plantoes.update_one({"escala_id": eid, "data": D(0), "periodo_id": pers[0]["id"]},
                                {"$set": {"corretor_id": S["carla_id"], "corretor_nome": "TESTE – Corretora Carla", "inicio": "00:00", "fim": "23:59", "status": "escalado"}})
        m = S["ger"].get(f"{BASE}/escalas/{eid}/impacto-exclusao").json()
        assert m["corte"] == D(1) and len(m["turno_andamento"]) == 1
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "futuros", "motivo": "Plantão cancelado", "palavra": "EXCLUIR"})
        assert r.status_code == 200, r.text
        e = S["ger"].get(f"{BASE}/escalas/{eid}").json()
        assert e["fim"] == D(0) and any(x["data"] == D(0) and x.get("corretor_id") == S["carla_id"] for x in e["plantoes"])

    def test_gerente_escala_comeca_hoje(self, S):
        """Escala que começa HOJE, sem turno em andamento: gerente deveria conseguir excluir (nenhum dia passou)."""
        lid = S["L1"]["id"]
        r = manual(S["ger"], lid, D(10), D(12), S["part"], f"TEST_R81 Hoje {TS}")
        eid = r.json()["id"]
        assert S["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true").status_code == 200
        MDB.escalas.update_one({"id": eid}, {"$set": {"inicio": D(0)}})  # simulates escala starting today
        m = S["ger"].get(f"{BASE}/escalas/{eid}/impacto-exclusao").json()
        rs = [S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": md, "motivo": "Plantão cancelado", "palavra": "EXCLUIR"}) for md in ("futuros", "inteira")]
        S["hoje_status"] = [x.status_code for x in rs]
        if all(x.status_code == 403 for x in rs):
            S["adm"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Plantão cancelado", "palavra": "EXCLUIR"})
        assert any(x.status_code == 200 for x in rs), f"gerente cannot delete escala starting today: {[x.text for x in rs]} impacto={m['iniciada']},{m['corte']}"


# ---------- local: um plantão por dia ----------
class TestUmPlantao:
    def test_ligar_flag_e_permissao(self, S):
        r = put_local(S["sup"], S["L2"], um_plantao_por_dia=True)
        assert r.status_code == 403
        r = put_local(S["ger"], S["L2"], um_plantao_por_dia=True)
        assert r.status_code == 200, r.text
        assert r.json()["conflitos_dois"] == []
        S["L2"]["um_plantao_por_dia"] = True
        assert MDB.audit.count_documents({"entity_id": S["L2"]["id"], "action": "escala.local_um_plantao"}) == 1

    def test_gerador_nunca_dois(self, S):
        lid = S["L2"]["id"]
        r = S["ger"].post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_R81 Gen {TS}", "inicio": "2027-05-01", "fim": "2027-05-31", "local_ids": [lid], "participantes": S["part"]})
        assert r.status_code == 200, r.text
        e = r.json()
        C["escalas"].add(e["id"])
        dia = {}
        for p in e["plantoes"]:
            if p.get("corretor_id"):
                dia.setdefault((p["corretor_id"], p["data"]), set()).add(p["periodo_id"])
        assert dia and all(len(v) == 1 for v in dia.values())
        assert e["vagas_abertas"] == 0
        assert S["ger"].post(f"{BASE}/escalas/{e['id']}/excluir", json={}).status_code == 200

    def test_gerador_poucos_corretores_vagas(self, S):
        lid = S["L2"]["id"]
        lc = dict(S["L2"])
        lc["periodos"] = [{**p, "vagas": 2} for p in lc["periodos"]]
        assert put_local(S["ger"], lc).status_code == 200
        r = S["ger"].post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_R81 Gen2 {TS}", "inicio": "2027-05-01", "fim": "2027-05-07", "local_ids": [lid], "participantes": S["part"]})
        assert r.status_code == 200, r.text
        e = r.json()
        C["escalas"].add(e["id"])
        dia = {}
        for p in e["plantoes"]:
            if p.get("corretor_id"):
                dia.setdefault((p["corretor_id"], p["data"]), set()).add(p["periodo_id"])
        assert all(len(v) == 1 for v in dia.values())
        assert e["vagas_abertas"] >= 7
        tipos = {a.get("tipo") for a in e["avisos"] if isinstance(a, dict)}
        assert "vaga_aberta" in tipos, e["avisos"][:5]
        S["gen2_vaga_sem"] = "vaga_aberta" in tipos
        assert S["ger"].post(f"{BASE}/escalas/{e['id']}/excluir", json={}).status_code == 200
        assert put_local(S["ger"], S["L2"]).status_code == 200

    def test_todos_dividido_entre_turnos(self, S):
        lid = S["L2"]["id"]
        lc = dict(S["L2"])
        lc["qtd"] = {str(d): {p["id"]: "TODOS" for p in lc["periodos"]} for d in range(7)}
        assert put_local(S["ger"], lc).status_code == 200, "set TODOS"
        r = S["ger"].post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_R81 Todos {TS}", "inicio": "2027-05-10", "fim": "2027-05-12", "local_ids": [lid], "participantes": S["part"]})
        assert put_local(S["ger"], S["L2"]).status_code == 200
        assert r.status_code == 200, r.text
        e = r.json()
        C["escalas"].add(e["id"])
        for d in ("2027-05-10", "2027-05-11", "2027-05-12"):
            por = {}
            for p in e["plantoes"]:
                if p["data"] == d and p.get("corretor_id"):
                    por.setdefault(p["corretor_id"], []).append(p["periodo_id"])
            assert set(por) == set(S["part"]), (d, por)
            assert all(len(v) == 1 for v in por.values()), (d, por)
            assert len({v[0] for v in por.values()}) == 2, f"all in one turn on {d}"
        assert S["ger"].post(f"{BASE}/escalas/{e['id']}/excluir", json={}).status_code == 200

    def test_manual_validar_troca(self, S):
        lid, pers = S["L2"]["id"], S["L2"]["periodos"]
        m, t = pers[0]["id"], pers[1]["id"]
        r = manual(S["ger"], lid, "2027-06-01", "2027-06-04", S["part"], f"TEST_R81 Man {TS}")
        eid = r.json()["id"]
        assert colocar(S["ger"], eid, S["ana_id"], "2027-06-01", lid, m).get("plantao_id")
        res = colocar(S["ger"], eid, S["ana_id"], "2027-06-01", lid, t)
        assert res.get("code") == "indisponivel" and "já está no plantão da manhã deste dia neste local" in res["erro"], res
        assert res["erro"].startswith("TESTE – Corretora Ana")
        res = colocar(S["ger"], eid, S["ana_id"], "2027-06-01", lid, t, confirmar=True)
        assert res.get("plantao_id"), res
        assert MDB.plantoes.find_one({"id": res["plantao_id"]})["excecao_dois"] is True
        v = S["ger"].get(f"{BASE}/escalas/{eid}/validar")
        assert v.status_code == 200, v.text
        its = [x for x in (v.json()["erros"] + v.json()["alertas"]) if x["tipo"] == "dois_plantoes"]
        assert its and all(x["nivel"] == "alerta" for x in its), v.json()
        # erro: created with flag OFF, then flag ON
        assert put_local(S["ger"], S["L2"], um_plantao_por_dia=False).status_code == 200
        assert colocar(S["ger"], eid, S["bruno_id"], "2027-06-02", lid, m).get("plantao_id")
        r2 = colocar(S["ger"], eid, S["bruno_id"], "2027-06-02", lid, t)
        assert r2.get("plantao_id") and not r2.get("erro"), r2  # flag OFF allows
        bruno_tarde = r2["plantao_id"]
        r3 = put_local(S["ger"], S["L2"], um_plantao_por_dia=True)
        assert r3.status_code == 200 and r3.json()["conflitos_dois"] == []  # rascunho is not checked (only published)
        v = S["ger"].get(f"{BASE}/escalas/{eid}/validar").json()
        its = [x for x in (v["erros"] + v["alertas"]) if x["tipo"] == "dois_plantoes" and x["data"] == "2027-06-02"]
        assert its and all(x["nivel"] == "erro" for x in its), v
        assert S["ger"].post(f"{BASE}/plantoes/{bruno_tarde}/retirar").status_code == 200
        # troca: ana manhã 06-03, carla tarde 06-03; publish; carla cede tarde to ana -> blocked
        colocar(S["ger"], eid, S["ana_id"], "2027-06-03", lid, m)
        rc = colocar(S["ger"], eid, S["carla_id"], "2027-06-03", lid, t)
        p = S["ger"].post(f"{BASE}/escalas/{eid}/publicar?confirmar=true")
        assert p.status_code == 200, p.text
        cf = put_local(S["ger"], S["L2"], um_plantao_por_dia=False)
        cf = put_local(S["ger"], S["L2"], um_plantao_por_dia=True)
        conf = cf.json()["conflitos_dois"]
        assert any(x["data"] == "2027-06-01" and x["corretor"] == "TESTE – Corretora Ana" for x in conf), conf
        carla = login("teste.carla@luhimoveis.com.br")
        tr = carla.post(f"{BASE}/plantoes/{rc['plantao_id']}/troca", json={"tipo": "cessao", "colega_id": S["ana_id"]})
        assert tr.status_code == 400 and "já está no plantão da manhã" in tr.text, tr.text
        # flag OFF -> allowed
        assert put_local(S["ger"], S["L2"], um_plantao_por_dia=False).status_code == 200
        el = carla.get(f"{BASE}/plantoes/{rc['plantao_id']}/elegiveis")
        assert el.status_code == 200 and any(x["id"] == S["ana_id"] for x in el.json()), el.text
        S["man_eid"] = eid
        r = S["ger"].post(f"{BASE}/escalas/{eid}/excluir", json={"modo": "inteira", "motivo": "Plantão cancelado", "palavra": "EXCLUIR"})
        assert r.status_code == 200, r.text
