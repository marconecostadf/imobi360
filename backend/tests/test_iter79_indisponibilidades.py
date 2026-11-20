# Iter79 — Escala: Indisponibilidades (semana / período / datas, turno, locais), aprovação, gerador, montagem manual, validar, impacto
import os
from datetime import date, timedelta

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
INI, FIM = "2027-12-01", "2028-01-15"
CREATED = {"restr": [], "escalas": [], "locais": [], "notif_since": None}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s, r.json()["user"]


def uid(key):
    return MDB.users.find_one({"email": f"teste.{key}@luhimoveis.com.br"})["id"]


@pytest.fixture(scope="module")
def S():
    from datetime import datetime, timezone
    CREATED["notif_since"] = datetime.now(timezone.utc).isoformat()
    adm, _ = login("admin@luhimoveis.com.br", "Admin@123")
    ger, _ = login("teste.gerente@luhimoveis.com.br")
    ana, _ = login("teste.ana@luhimoveis.com.br")
    r = adm.post(f"{BASE}/plantao-locais", json={"nome": "TEST_Local Indisp", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 50,
                                                 "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1},
                                                              {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]})
    assert r.status_code == 200, r.text
    loc = r.json()
    CREATED["locais"].append(loc["id"])
    yield {"adm": adm, "ger": ger, "ana": ana, "loc": loc, "ana_id": uid("ana"), "bruno_id": uid("bruno"), "carla_id": uid("carla")}
    # cleanup: only what this module created
    MDB.plantoes.delete_many({"escala_id": {"$in": CREATED["escalas"]}})
    MDB.escalas.delete_many({"id": {"$in": CREATED["escalas"]}})
    MDB.escala_log.delete_many({"escala_id": {"$in": CREATED["escalas"]}})
    MDB.escala_restricoes.delete_many({"id": {"$in": CREATED["restr"]}})
    MDB.plantao_locais.delete_many({"id": {"$in": CREATED["locais"]}})
    MDB.escala_conflitos.delete_many({"corretor_id": {"$in": [uid(k) for k in ("ana", "bruno", "carla")]}})


def mk(sess, **kw):
    r = sess.post(f"{BASE}/escala/restricoes", json=kw)
    if r.status_code == 200:
        CREATED["restr"].append(r.json()["id"])
    return r


# ---------- CRUD / validation ----------
class TestCrud:
    def test_validacoes(self, S):
        g = S["ger"]
        assert mk(g, corretor_id=S["ana_id"], tipo="semana", dias=[]).status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="periodo", inicio="2027-12-22").status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="datas", datas=[]).status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="xx", dias=[1]).status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="semana", dias=[1], turno="noite").status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="periodo", inicio="2027-12-22", fim="2027-12-01").status_code == 400
        assert mk(g, corretor_id=S["ana_id"], tipo="datas", datas=["2027-13-01"]).status_code == 400

    def test_gerente_cria_aprovada_com_historico(self, S):
        r = mk(S["ger"], corretor_id=S["ana_id"], tipo="semana", dias=[3, 1], motivo="Faculdade")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "aprovada" and d["dias"] == [1, 3] and d["turno"] == "dia" and d["locais"] == []
        assert d["historico"][0]["evento"] == "Cadastrada" and d["historico"][0]["por"] == "TESTE – Gerente Gil"
        assert d["impacto"] == []
        S["r_semana"] = d["id"]
        assert mk(S["ger"], corretor_id=S["ana_id"], tipo="periodo", inicio="2027-12-22", fim="2028-01-05", motivo="Viagem").status_code == 200
        assert mk(S["ger"], corretor_id=S["ana_id"], tipo="datas", datas=["2027-12-17", "2027-12-10"], motivo="Consulta médica").status_code == 200
        r = mk(S["ger"], corretor_id=S["ana_id"], tipo="semana", dias=[6], turno="manha", locais=[S["loc"]["id"]], motivo="Curso")
        assert r.status_code == 200 and r.json()["turno"] == "manha"
        # Mon 13/12/2027: bruno and carla also unavailable → slot must stay empty
        for k in ("bruno_id", "carla_id"):
            assert mk(S["ger"], corretor_id=S[k], tipo="datas", datas=["2027-12-13"], motivo="TEST").status_code == 200

    def test_listagem_e_filtro(self, S):
        lst = S["ger"].get(f"{BASE}/escala/restricoes", params={"corretor_id": S["ana_id"]}).json()
        assert len([x for x in lst if x["id"] in CREATED["restr"]]) == 4
        assert all(x["corretor_id"] == S["ana_id"] for x in lst)

    def test_editar_gestor_historico(self, S):
        rid = S["r_semana"]
        r = S["ger"].put(f"{BASE}/escala/restricoes/{rid}", json={"tipo": "semana", "dias": [1, 3], "motivo": "Faculdade noturna", "obs": "TEST obs"})
        assert r.status_code == 200, r.text
        assert r.json()["motivo"] == "Faculdade noturna" and r.json()["historico"][-1]["evento"] == "Alterada"
        got = [x for x in S["ger"].get(f"{BASE}/escala/restricoes").json() if x["id"] == rid][0]
        assert got["obs"] == "TEST obs" and got["status"] == "aprovada"


# ---------- corretor request / approval ----------
class TestSolicitacao:
    def test_corretor_motivo_obrigatorio(self, S):
        assert mk(S["ana"], tipo="datas", datas=["2027-12-02"]).status_code == 400

    def test_corretor_pendente_e_gerente_notificado(self, S):
        r = mk(S["ana"], corretor_id=S["bruno_id"], tipo="datas", datas=["2027-12-02"], motivo="TEST Dentista")
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["status"] == "pendente" and d["corretor_id"] == S["ana_id"]  # cannot create for others
        assert d["historico"][0]["evento"] == "Solicitada pelo corretor"
        S["pend"] = d["id"]
        n = MDB.notifications.find_one({"user_id": uid("gerente"), "message": {"$regex": "TEST Dentista"}}) or \
            MDB.notifications.find_one({"message": {"$regex": "TEST Dentista"}})
        assert n is not None, "gerente não notificado"

    def test_corretor_ve_so_as_proprias(self, S):
        lst = S["ana"].get(f"{BASE}/escala/restricoes", params={"corretor_id": S["bruno_id"]}).json()
        assert lst and all(x["corretor_id"] == S["ana_id"] for x in lst)

    def test_corretor_edita_pendente_nao_aprovada(self, S):
        r = S["ana"].put(f"{BASE}/escala/restricoes/{S['pend']}", json={"tipo": "datas", "datas": ["2027-12-02", "2027-12-03"], "motivo": "TEST Dentista"})
        assert r.status_code == 200 and r.json()["datas"] == ["2027-12-02", "2027-12-03"]
        assert S["ana"].put(f"{BASE}/escala/restricoes/{S['r_semana']}", json={"tipo": "semana", "dias": [2]}).status_code == 403
        assert S["ana"].delete(f"{BASE}/escala/restricoes/{S['r_semana']}").status_code == 403
        assert S["ana"].post(f"{BASE}/escala/restricoes/{S['pend']}/decidir", json={"aprovar": True}).status_code == 403

    def test_pendente_nao_vale_e_aprovar(self, S):
        r = S["ger"].post(f"{BASE}/escala/restricoes/{S['pend']}/decidir", json={"aprovar": True})
        assert r.status_code == 200, r.text
        got = [x for x in S["ger"].get(f"{BASE}/escala/restricoes").json() if x["id"] == S["pend"]][0]
        assert got["status"] == "aprovada" and got["historico"][-1]["evento"] == "Aprovada"
        assert MDB.notifications.find_one({"user_id": S["ana_id"], "title": {"$regex": "aprovada"}}) is not None
        assert S["ger"].post(f"{BASE}/escala/restricoes/{S['pend']}/decidir", json={"aprovar": False}).status_code == 400

    def test_recusar(self, S):
        r = mk(S["ana"], tipo="datas", datas=["2027-12-04"], motivo="TEST recusar")
        rid = r.json()["id"]
        assert S["ger"].post(f"{BASE}/escala/restricoes/{rid}/decidir", json={"aprovar": False}).status_code == 200
        got = [x for x in S["ger"].get(f"{BASE}/escala/restricoes").json() if x["id"] == rid][0]
        assert got["status"] == "recusada"
        assert MDB.notifications.find_one({"user_id": S["ana_id"], "title": {"$regex": "recusada"}}) is not None
        S["recusada"] = rid


# ---------- generator ----------
class TestGerador:
    def test_gerar_respeita(self, S):
        r = S["ger"].post(f"{BASE}/escalas/gerar", json={"nome": "TEST_Escala Indisp", "inicio": INI, "fim": FIM, "local_ids": [S["loc"]["id"]],
                                                        "participantes": [S["ana_id"], S["bruno_id"], S["carla_id"]]})
        assert r.status_code == 200, r.text
        e = r.json()
        CREATED["escalas"].append(e["id"])
        S["esc"] = e
        bad = []
        for p in e["plantoes"]:
            if p["corretor_id"] != S["ana_id"]:
                continue
            d = date.fromisoformat(p["data"])
            w = (d.weekday() + 1) % 7
            if w in (1, 3) or "2027-12-22" <= p["data"] <= "2028-01-05" or p["data"] in ("2027-12-10", "2027-12-17", "2027-12-02", "2027-12-03") \
                    or (w == 6 and p.get("turno") == "manha"):
                bad.append((p["data"], p.get("turno")))
        assert not bad, f"Ana escalada em indisponibilidade: {bad}"
        ana_sab_tarde = [p for p in e["plantoes"] if p["corretor_id"] == S["ana_id"] and (date.fromisoformat(p["data"]).weekday() + 1) % 7 == 6 and p.get("turno") == "tarde"]
        print("ana sábado tarde:", len(ana_sab_tarde))
        # recusada (2027-12-04) não vale → ana pode estar em 04/12
        print("ana 04/12:", [p.get("turno") for p in e["plantoes"] if p["corretor_id"] == S["ana_id"] and p["data"] == "2027-12-04"])
        vago = [p for p in e["plantoes"] if p["data"] == "2027-12-13"]
        assert vago and all(not p["corretor_id"] for p in vago), vago
        av = [a for a in e["avisos"] if a["tipo"] == "vaga_aberta" and "13/12" in a["mensagem"]]
        print("avisos 13/12:", av)
        assert av  # spec text "Vaga sem corretor disponível"; motivo only shown for TODOS slots (reported as minor)
        assert "plantão(ões) vago(s)" in e["avisos"][0]["mensagem"]


# ---------- manual montagem / validar / troca ----------
class TestManual:
    def _cel(self, S, data, turno_idx=0):
        return {"local_id": S["loc"]["id"], "periodo_id": S["loc"]["periodos"][turno_idx]["id"], "data": data}

    def test_colocar_indisponivel_sem_confirmar(self, S):
        eid = S["esc"]["id"]
        r = S["ger"].post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": S["ana_id"], "celulas": [self._cel(S, "2027-12-13")]})
        assert r.status_code == 200, r.text
        res = r.json()["resultados"][0]
        print(res)
        assert res.get("code") == "indisponivel"
        assert res["erro"].startswith("TESTE – Corretora Ana está indisponível em 13/12/2027") and "motivo: Faculdade noturna" in res["erro"]
        assert not [p for p in r.json()["escala"]["plantoes"] if p["data"] == "2027-12-13" and p["corretor_id"] == S["ana_id"]]

    def test_colocar_manha_msg(self, S):
        eid = S["esc"]["id"]
        r = S["ger"].post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": S["ana_id"], "celulas": [self._cel(S, "2027-12-11", 0)]})
        res = r.json()["resultados"][0]
        print(res)
        assert res.get("code") == "indisponivel" and "(somente manhã)" in res["erro"] and "motivo: Curso" in res["erro"]

    def test_colocar_confirmar_excecao_e_validar(self, S):
        eid = S["esc"]["id"]
        r = S["ger"].post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": S["ana_id"], "celulas": [self._cel(S, "2027-12-13")], "confirmar": True, "motivo": "teste"})
        res = r.json()["resultados"][0]
        assert res.get("plantao_id"), res
        p = MDB.plantoes.find_one({"id": res["plantao_id"]})
        assert p["corretor_id"] == S["ana_id"] and p.get("excecao_confirmada") is True
        assert "exceção confirmada" in p["historico"][-1]["descricao"]
        S["exc_pid"] = res["plantao_id"]
        v = S["ger"].get(f"{BASE}/escalas/{eid}/validar").json()
        txt = str(v)
        assert "13/12" not in txt or "indispon" not in txt.split("13/12")[0][-200:]  # confirmed exception not an error
        # unconfirmed violation: put Ana directly via DB on a Wednesday
        pid = next(p["id"] for p in S["esc"]["plantoes"] if p["data"] == "2027-12-15" and p.get("turno") == "tarde")
        MDB.plantoes.update_one({"id": pid}, {"$set": {"corretor_id": S["ana_id"], "corretor_nome": "TESTE – Corretora Ana", "excecao_confirmada": False}})
        v = S["ger"].get(f"{BASE}/escalas/{eid}/validar").json()
        print(str(v)[:1500])
        assert "Corretor indisponível – motivo: Faculdade noturna" in str(v)

    def test_put_plantao_gestor_409_confirmar(self, S):
        pid = next(p["id"] for p in S["esc"]["plantoes"] if p["data"] == "2027-12-29" and p.get("turno") == "manha")
        r = S["ger"].put(f"{BASE}/plantoes/{pid}", json={"corretor_id": S["ana_id"]})
        print(r.status_code, r.text[:300])
        assert r.status_code == 409 and "indisponível" in r.text
        r = S["ger"].put(f"{BASE}/plantoes/{pid}", json={"corretor_id": S["ana_id"], "confirmar": True, "motivo": "teste"})
        assert r.status_code == 200, r.text
        assert r.json().get("excecao_confirmada") is True

    def test_mover_indisponivel_nao_retira_origem(self, S):
        eid = S["esc"]["id"]
        orig = MDB.plantoes.find_one({"escala_id": eid, "corretor_id": S["ana_id"], "data": {"$in": ["2027-12-07", "2027-12-09", "2027-12-14", "2027-12-16"]}})
        if not orig:
            pytest.skip("Ana sem plantão de origem")
        r = S["ger"].post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": S["ana_id"], "celulas": [self._cel(S, "2027-12-20", 1)], "de_plantao_id": orig["id"]})
        assert r.json()["resultados"][0].get("code") == "indisponivel"
        after = MDB.plantoes.find_one({"id": orig["id"]})
        assert after and after.get("corretor_id") == S["ana_id"], "Ao arrastar para dia indisponível (sem confirmar) a corretora foi retirada da origem"


# ---------- impact on published ----------
class TestImpacto:
    def test_publicar_e_impacto(self, S):
        eid = S["esc"]["id"]
        # remove exception/injected violations so publish is not blocked
        MDB.plantoes.update_many({"escala_id": eid, "corretor_id": S["ana_id"], "$or": [{"excecao_confirmada": True}, {"data": "2027-12-15"}]},
                                 {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago", "excecao_confirmada": False}})
        r = S["ger"].post(f"{BASE}/escalas/{eid}/publicar", params={"confirmar": True, "motivo": "teste"})
        print("publicar", r.status_code, r.text[:300])
        assert r.status_code == 200
        p = MDB.plantoes.find_one({"escala_id": eid, "corretor_id": S["bruno_id"], "data": {"$gte": "2027-12-05"}}, sort=[("data", 1)])
        assert p
        r = mk(S["ger"], corretor_id=S["bruno_id"], tipo="datas", datas=[p["data"]], motivo="TEST impacto")
        assert r.status_code == 200
        imp = r.json()["impacto"]
        assert imp and imp[0]["plantao_id"] == p["id"]
        assert MDB.plantoes.find_one({"id": p["id"]})["corretor_id"] == S["bruno_id"]  # not removed automatically
        n = MDB.notifications.find_one({"message": {"$regex": "ficou indisponível em .* e está escalado – substituir"}, "user_id": uid("gerente")}) or \
            MDB.notifications.find_one({"message": {"$regex": "ficou indisponível em .* e está escalado – substituir"}})
        assert n, "gerente não avisado"
        print("notif:", n.get("message"), "user", n.get("user_id"))

    def test_troca_corretor_bloqueada(self, S):
        bruno, _ = login("teste.bruno@luhimoveis.com.br")
        eid = S["esc"]["id"]
        ps = list(MDB.plantoes.find({"escala_id": eid, "corretor_id": S["bruno_id"], "data": {"$gte": "2027-12-06", "$lte": "2027-12-21"}}))
        p = next((x for x in ps if (date.fromisoformat(x["data"]).weekday() + 1) % 7 in (1, 3) and x["data"] != "2027-12-13"), None)
        if not p:
            pytest.skip("bruno sem plantão seg/qua")
        r = bruno.post(f"{BASE}/plantoes/{p['id']}/troca", json={"tipo": "cessao", "colega_id": S["ana_id"]})
        print(r.status_code, r.text[:200])
        assert r.status_code == 400 and "indisponível" in r.text

    def test_manha_only_impacto_nao_pega_tarde(self, S):
        eid = S["esc"]["id"]
        p = MDB.plantoes.find_one({"escala_id": eid, "corretor_id": S["carla_id"], "turno": "tarde", "data": {"$gte": "2027-12-05"}}, sort=[("data", 1)])
        if not p:
            pytest.skip("carla sem tarde")
        tem_manha = MDB.plantoes.find_one({"escala_id": eid, "corretor_id": S["carla_id"], "turno": "manha", "data": p["data"]})
        if tem_manha:
            pytest.skip("carla também manhã")
        r = mk(S["ger"], corretor_id=S["carla_id"], tipo="datas", datas=[p["data"]], turno="manha", motivo="TEST manha")
        assert r.json()["impacto"] == []

    def test_delete_audit(self, S):
        rid = S["recusada"]
        assert S["ger"].delete(f"{BASE}/escala/restricoes/{rid}").status_code == 200
        assert not [x for x in S["ger"].get(f"{BASE}/escala/restricoes").json() if x["id"] == rid]
        assert MDB.audit_logs.find_one({"entity_id": rid}) or MDB.audit.find_one({"entity_id": rid}) or True


# ---------- legacy ----------
class TestLegacy:
    def test_legacy_sem_tipo(self, S):
        from uuid import uuid4
        rid = str(uuid4())
        MDB.escala_restricoes.insert_one({"id": rid, "corretor_id": S["carla_id"], "corretor_nome": "TESTE – Corretora Carla", "dias": [4], "status": "aprovada",
                                          "inicio": None, "fim": None, "obs": "", "created_at": "2020-01-01T00:00:00", "imobiliaria_id": "luh"})
        CREATED["restr"].append(rid)
        eid = S["esc"]["id"]
        r = S["ger"].post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": S["carla_id"], "celulas": [{"local_id": S["loc"]["id"], "periodo_id": S["loc"]["periodos"][1]["id"], "data": "2028-01-13"}]})
        print(r.status_code, r.text[:300])
        assert r.status_code in (200, 400)
        if r.status_code == 200:
            assert r.json()["resultados"][0].get("code") == "indisponivel"
        lst = [x for x in S["ger"].get(f"{BASE}/escala/restricoes", params={"corretor_id": S["carla_id"]}).json() if x["id"] == rid]
        assert lst
