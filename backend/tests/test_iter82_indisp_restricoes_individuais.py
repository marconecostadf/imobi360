# Iter82 — Escala: "+ Indisponibilidade" nas Restrições individuais do corretor (tela da escala)
#   same base escala_restricoes; escala_id -> supervisor (escala.indisp_escala) allowed; impacto_escala; retirar-indisponivel;
#   generation respects; abrangência (locais); VALIDAR erro restricao
import os
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TS = datetime.now().strftime("%H%M%S")
C = {"escalas": set(), "locais": [], "rest": set(), "since": None}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk_local(s, nome):
    body = {"nome": nome, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
            "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}
    r = s.post(f"{BASE}/plantao-locais", json=body)
    assert r.status_code == 200, r.text
    C["locais"].append(r.json()["id"])
    return r.json()


def manual(s, lid, ini, fim, part, nome):
    r = s.post(f"{BASE}/escalas/manual", json={"nome": nome, "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": part})
    assert r.status_code == 200, r.text
    C["escalas"].add(r.json()["id"])
    return r.json()


def colocar(s, eid, cid, data, lid, per, confirmar=False):
    r = s.post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": cid, "celulas": [{"data": data, "local_id": lid, "periodo_id": per}], "confirmar": confirmar})
    assert r.status_code == 200, r.text
    return r.json()["resultados"][0]


def criar(s, **body):
    r = s.post(f"{BASE}/escala/restricoes", json=body)
    if r.status_code == 200:
        C["rest"].add(r.json()["id"])
    return r


@pytest.fixture(scope="module")
def S():
    C["since"] = datetime.now(timezone.utc).isoformat()
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ger, sup = login("teste.gerente@luhimoveis.com.br"), login("teste.supervisor@luhimoveis.com.br")
    LA, LB = mk_local(adm, f"TEST_L82 A {TS}"), mk_local(adm, f"TEST_L82 B {TS}")
    ids = {k + "_id": uid(k) for k in ("ana", "bruno", "carla", "supervisor")}
    EA = manual(ger, LA["id"], "2027-07-01", "2027-07-31", [ids["ana_id"], ids["bruno_id"], ids["carla_id"]], f"TEST_E82 A {TS}")
    yield {"adm": adm, "ger": ger, "sup": sup, "LA": LA, "LB": LB, "EA": EA, **ids}
    for x in MDB.escalas.find({"local_ids": {"$in": C["locais"]}}, {"_id": 0, "id": 1}):
        C["escalas"].add(x["id"])
    es = list(C["escalas"])
    pls = [p["id"] for p in MDB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": C["locais"]}}]}, {"_id": 0, "id": 1})]
    MDB.plantoes.delete_many({"id": {"$in": pls}})
    MDB.escala_log.delete_many({"escala_id": {"$in": es}})
    MDB.escala_snap.delete_many({"escala_id": {"$in": es}})
    MDB.escalas.delete_many({"id": {"$in": es}})
    MDB.escalas_lixeira.delete_many({"$or": [{"escala_id": {"$in": es}}, {"local_ids": {"$in": C["locais"]}}]})
    MDB.escala_restricoes.delete_many({"id": {"$in": list(C["rest"])}})
    MDB.escala_conflitos.delete_many({"escalas.plantao_id": {"$in": pls}})
    MDB.audit.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"entity_id": {"$in": es + C["locais"] + list(C["rest"])}}, {"actor_name": {"$regex": "^TESTE –"}}]})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})
    tu = [x["id"] for x in MDB.users.find({"email": {"$regex": r"^teste\..*@luhimoveis\.com\.br$"}}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"user_id": {"$in": tu}, "created_at": {"$gte": C["since"]}})


def _dia(ano_mes, wd_py):  # first date in month with python weekday wd_py
    d = date.fromisoformat(f"{ano_mes}-01")
    while d.weekday() != wd_py:
        d += timedelta(days=1)
    return d


# ---------- permissions / history ----------
class TestPermissoes:
    def test_supervisor_cria_pela_escala(self, S):
        r = criar(S["sup"], corretor_id=S["ana_id"], tipo="datas", datas=["2027-07-28"], turno="dia", locais=[S["LA"]["id"]], escala_id=S["EA"]["id"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "aprovada" and d["corretor_id"] == S["ana_id"] and d["escala_id"] == S["EA"]["id"]
        assert d["historico"][0]["evento"] == f"Cadastrada pela escala {S['EA']['nome']}" and d["historico"][0]["por"] == "TESTE – Supervisora Sara"
        assert d["impacto_escala"] == []
        g = S["ger"].get(f"{BASE}/escala/restricoes", params={"corretor_id": S["ana_id"]}).json()
        assert any(x["id"] == d["id"] for x in g)
        S["r_sup"] = d["id"]

    def test_supervisor_sem_escala_cria_para_si_pendente(self, S):
        r = criar(S["sup"], corretor_id=S["ana_id"], tipo="datas", datas=["2027-07-29"])
        assert r.status_code == 400, r.text  # motivo obrigatório
        r = criar(S["sup"], corretor_id=S["ana_id"], tipo="datas", datas=["2027-07-29"], motivo="TEST_ consulta")
        assert r.status_code == 200, r.text
        assert r.json()["corretor_id"] == S["supervisor_id"] and r.json()["status"] == "pendente"

    def test_supervisor_put_delete(self, S):
        rid = S["r_sup"]
        body = {"corretor_id": S["ana_id"], "tipo": "datas", "datas": ["2027-07-27"], "turno": "manha", "locais": [S["LA"]["id"]]}
        assert S["sup"].put(f"{BASE}/escala/restricoes/{rid}", json=body).status_code == 403
        r = S["sup"].put(f"{BASE}/escala/restricoes/{rid}", json={**body, "escala_id": S["EA"]["id"]})
        assert r.status_code == 200, r.text
        assert r.json()["turno"] == "manha" and r.json()["historico"][-1]["evento"] == f"Alterada pela escala {S['EA']['nome']}"
        assert S["sup"].delete(f"{BASE}/escala/restricoes/{rid}").status_code == 403
        r = S["sup"].delete(f"{BASE}/escala/restricoes/{rid}", params={"escala_id": S["EA"]["id"]})
        assert r.status_code == 200, r.text
        assert MDB.escala_restricoes.count_documents({"id": rid}) == 0
        au = MDB.audit.find_one({"entity_id": rid, "action": "escala.indisponibilidade_excluida"})
        assert au and au["details"].get("escala_id") == S["EA"]["id"]

    def test_supervisor_escala_id_inexistente(self, S):
        """escala_id arbitrary/nonexistent should not grant manager rights"""
        r = criar(S["sup"], corretor_id=S["bruno_id"], tipo="datas", datas=["2027-12-24"], escala_id="nao-existe-xyz")
        S["fake_status"] = (r.status_code, r.json().get("status") if r.status_code == 200 else None)
        assert not (r.status_code == 200 and r.json()["status"] == "aprovada" and r.json()["corretor_id"] == S["bruno_id"]), f"fake escala_id accepted: {r.text[:200]}"

    def test_corretor_com_escala_id_nao_vira_gestor(self, S):
        ana = login("teste.ana@luhimoveis.com.br")
        r = criar(ana, corretor_id=S["bruno_id"], tipo="datas", datas=["2027-07-20"], escala_id=S["EA"]["id"], motivo="TEST_ x")
        assert r.status_code == 200 and r.json()["corretor_id"] == S["ana_id"] and r.json()["status"] == "pendente"
        assert ana.post(f"{BASE}/escalas/{S['EA']['id']}/retirar-indisponivel", json={"restricao_id": r.json()["id"]}).status_code == 403


# ---------- impacto / retirar ----------
class TestImpacto:
    def test_impacto_e_retirar(self, S):
        lid, per = S["LA"]["id"], S["LA"]["periodos"]
        eid = S["EA"]["id"]
        res = colocar(S["ger"], eid, S["bruno_id"], "2027-07-10", lid, per[0]["id"])
        assert res.get("plantao_id"), res
        res2 = colocar(S["ger"], eid, S["bruno_id"], "2027-07-11", lid, per[1]["id"])
        pid, pid2 = res["plantao_id"], res2["plantao_id"]
        r = criar(S["sup"], corretor_id=S["bruno_id"], tipo="periodo", inicio="2027-07-10", fim="2027-07-11", turno="manha", locais=[lid], escala_id=eid)
        assert r.status_code == 200, r.text
        im = r.json()["impacto_escala"]
        assert [x["plantao_id"] for x in im] == [pid], im  # only manhã plantão
        assert MDB.plantoes.find_one({"id": pid})["corretor_id"] == S["bruno_id"]  # not removed without confirmation
        rr = S["sup"].post(f"{BASE}/escalas/{eid}/retirar-indisponivel", json={"restricao_id": r.json()["id"]})
        assert rr.status_code == 200, rr.text
        d = rr.json()
        assert d["retirados"] == 1 and d["sugestoes"][0]["data"] == "2027-07-10"
        assert d["sugestoes"][0]["sugestao"] in ("TESTE – Corretora Ana", "TESTE – Corretora Carla"), d
        p = MDB.plantoes.find_one({"id": pid})
        assert p["corretor_id"] is None and p["status"] == "vago"  # substitute not placed
        assert MDB.plantoes.find_one({"id": pid2})["corretor_id"] == S["bruno_id"]
        S["r_bruno_manha"] = r.json()["id"]

    def test_validar_erro_restricao(self, S):
        lid, per = S["LA"]["id"], S["LA"]["periodos"]
        eid = S["EA"]["id"]
        assert colocar(S["ger"], eid, S["carla_id"], "2027-07-15", lid, per[0]["id"]).get("plantao_id")
        r = criar(S["ger"], corretor_id=S["carla_id"], tipo="datas", datas=["2027-07-15"], locais=[lid], escala_id=eid, motivo="TEST_ médico")
        assert r.status_code == 200 and len(r.json()["impacto_escala"]) == 1
        v = S["ger"].get(f"{BASE}/escalas/{eid}/validar")
        assert v.status_code == 200, v.text
        errs = [x for x in v.json()["erros"] if x["tipo"] == "restricao" and x["data"] == "2027-07-15"]
        assert errs and errs[0]["nivel"] == "erro", v.json()
        # placing manually on unavailable day without confirm -> blocked with message
        res = colocar(S["ger"], eid, S["carla_id"], "2027-07-15", lid, per[1]["id"])
        assert res.get("code") == "indisponivel" and "indisponível em 15/07/2027" in res["erro"] and "TEST_ médico" in res["erro"], res

    def test_supervisor_nao_confirma_excecao(self, S):
        """spec: exceção (manual) só pelo Gerente/Administrador"""
        lid, per = S["LA"]["id"], S["LA"]["periodos"]
        res = colocar(S["sup"], S["EA"]["id"], S["carla_id"], "2027-07-15", lid, per[1]["id"], confirmar=True)
        S["sup_exc"] = res
        assert not res.get("plantao_id"), f"supervisor confirmed exception on restricted day: {res}"


# ---------- generation / abrangência ----------
class TestGeracao:
    def test_gerar_respeita_tres_tipos(self, S):
        lid, eid = S["LA"]["id"], S["EA"]["id"]
        b = S["bruno_id"]
        rs = [criar(S["ger"], corretor_id=b, tipo="semana", dias=[2, 4], locais=[lid], escala_id=eid),
              criar(S["ger"], corretor_id=b, tipo="periodo", inicio="2027-08-15", fim="2027-08-20", locais=[lid], escala_id=eid),
              criar(S["ger"], corretor_id=b, tipo="datas", datas=["2027-08-27"], locais=[lid], escala_id=eid)]
        assert all(r.status_code == 200 for r in rs), [r.text for r in rs]
        lst = S["adm"].get(f"{BASE}/escala/restricoes", params={"corretor_id": b}).json()
        assert {r.json()["id"] for r in rs} <= {x["id"] for x in lst}
        g = S["ger"].post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_E82 Gen {TS}", "inicio": "2027-08-01", "fim": "2027-08-31", "local_ids": [lid],
                                                         "participantes": [S["ana_id"], b, S["carla_id"]]})
        assert g.status_code == 200, g.text
        e = g.json()
        C["escalas"].add(e["id"])
        dias_b = sorted({p["data"] for p in e["plantoes"] if p.get("corretor_id") == b})
        assert dias_b, "bruno never scheduled"
        bad = [d for d in dias_b if date.fromisoformat(d).weekday() in (1, 3) or "2027-08-15" <= d <= "2027-08-20" or d == "2027-08-27"]
        assert not bad, bad

    def test_abrangencia_somente_esta_vs_todas(self, S):
        LA, LB = S["LA"], S["LB"]
        a = S["ana_id"]
        EB = manual(S["ger"], LB["id"], "2027-07-01", "2027-07-31", [a, S["bruno_id"]], f"TEST_E82 B {TS}")
        r = criar(S["ger"], corretor_id=a, tipo="datas", datas=["2027-07-05"], locais=[LA["id"]], escala_id=S["EA"]["id"])
        assert r.status_code == 200
        res = colocar(S["ger"], S["EA"]["id"], a, "2027-07-05", LA["id"], LA["periodos"][0]["id"])
        assert res.get("code") == "indisponivel", res
        res = colocar(S["ger"], EB["id"], a, "2027-07-05", LB["id"], LB["periodos"][0]["id"])
        assert res.get("plantao_id") and not res.get("erro"), res
        r2 = criar(S["ger"], corretor_id=a, tipo="datas", datas=["2027-07-06"], locais=[], escala_id=S["EA"]["id"])
        assert r2.status_code == 200 and r2.json()["locais"] == []
        for E, L in ((S["EA"], LA), (EB, LB)):
            res = colocar(S["ger"], E["id"], a, "2027-07-06", L["id"], L["periodos"][0]["id"])
            assert res.get("code") == "indisponivel", (L["nome"], res)
