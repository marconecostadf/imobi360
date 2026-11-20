# Iter80 — retest of iter79 fixes: colocar move (de_plantao_id) only retires origin when placed; impacto substitute among participants + admins=False;
# decidir notification text (motivo + decidido por); verificar() conflitos honours turno + excecao_confirmada + new situacao (in-memory plantões, no real data touched)
# Requires: scripts/seed_teste_escala.py run + imobiliaria_id='luh' on teste.* users.
import asyncio
import os
import sys
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PW = "Teste@123"
C = {"restr": [], "escalas": [], "locais": []}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk(s, **kw):
    r = s.post(f"{BASE}/escala/restricoes", json=kw)
    if r.status_code == 200:
        C["restr"].append(r.json()["id"])
    return r


@pytest.fixture(scope="module")
def S():
    since = datetime.now(timezone.utc).isoformat()
    ger = login("teste.gerente@luhimoveis.com.br")
    loc = ger.post(f"{BASE}/plantao-locais", json={"nome": "TEST_Local Iter80", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 50,
                                                   "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1},
                                                                {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]})
    assert loc.status_code == 200, loc.text
    loc = loc.json()
    C["locais"].append(loc["id"])
    ids = {k: uid(k) for k in ("ana", "bruno", "carla", "gerente")}
    r = ger.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_Escala Iter80", "inicio": "2028-03-01", "fim": "2028-03-14", "local_ids": [loc["id"]],
                                                "participantes": [ids["ana"], ids["bruno"], ids["carla"]]})
    assert r.status_code == 200, r.text
    C["escalas"].append(r.json()["id"])
    yield {"ger": ger, "loc": loc, "esc": r.json(), "since": since, **ids}
    esc = [e["id"] for e in MDB.escalas.find({"$or": [{"id": {"$in": C["escalas"]}}, {"origem_id": {"$in": C["escalas"]}}]})]
    MDB.plantoes.delete_many({"escala_id": {"$in": esc}})
    MDB.escala_log.delete_many({"escala_id": {"$in": esc}})
    MDB.escalas.delete_many({"id": {"$in": esc}})
    MDB.escala_restricoes.delete_many({"id": {"$in": C["restr"]}})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})


def cel(S, d, i=0):
    return {"local_id": S["loc"]["id"], "periodo_id": S["loc"]["periodos"][i]["id"], "data": d}


def pl(S, d, i):
    return MDB.plantoes.find_one({"escala_id": S["esc"]["id"], "data": d, "periodo_id": S["loc"]["periodos"][i]["id"]})


def set_pl(S, d, i, who):
    p = pl(S, d, i)
    MDB.plantoes.update_one({"id": p["id"]}, {"$set": {"corretor_id": S[who] if who else None, "corretor_nome": f"TESTE {who}" if who else None,
                                                       "status": "escalado" if who else "vago", "excecao_confirmada": False}})
    return p["id"]


# ---------- move (drag) ----------
class TestMover:
    def test_mover_para_indisponivel_sem_confirmar_mantem_origem(self, S):
        assert mk(S["ger"], corretor_id=S["ana"], tipo="datas", datas=["2028-03-08"], motivo="TEST mover").status_code == 200
        origem = set_pl(S, "2028-03-06", 0, "ana")
        set_pl(S, "2028-03-08", 1, None)
        r = S["ger"].post(f"{BASE}/escalas/{S['esc']['id']}/colocar", json={"corretor_id": S["ana"], "celulas": [cel(S, "2028-03-08", 1)], "de_plantao_id": origem})
        assert r.status_code == 200, r.text
        res = r.json()["resultados"][0]
        assert res.get("code") == "indisponivel" and "motivo: TEST mover" in res["erro"]
        assert MDB.plantoes.find_one({"id": origem})["corretor_id"] == S["ana"]
        assert pl(S, "2028-03-08", 1).get("corretor_id") != S["ana"]
        S["origem"] = origem

    def test_mover_para_indisponivel_confirmar_move(self, S):
        origem = S["origem"]
        r = S["ger"].post(f"{BASE}/escalas/{S['esc']['id']}/colocar", json={"corretor_id": S["ana"], "celulas": [cel(S, "2028-03-08", 1)], "de_plantao_id": origem, "confirmar": True})
        res = r.json()["resultados"][0]
        assert res.get("plantao_id"), res
        dest = MDB.plantoes.find_one({"id": res["plantao_id"]})
        assert dest["corretor_id"] == S["ana"] and dest.get("excecao_confirmada") is True
        o = MDB.plantoes.find_one({"id": origem})
        assert o is None or o.get("corretor_id") is None

    def test_mover_normal_move(self, S):
        origem = set_pl(S, "2028-03-02", 0, "bruno")
        set_pl(S, "2028-03-03", 0, None)
        r = S["ger"].post(f"{BASE}/escalas/{S['esc']['id']}/colocar", json={"corretor_id": S["bruno"], "celulas": [cel(S, "2028-03-03", 0)], "de_plantao_id": origem})
        assert r.json()["resultados"][0].get("plantao_id")
        assert pl(S, "2028-03-03", 0)["corretor_id"] == S["bruno"]
        o = MDB.plantoes.find_one({"id": origem})
        assert o is None or o.get("corretor_id") is None

    def test_mover_para_celula_onde_ja_esta_mantem_origem(self, S):
        origem = set_pl(S, "2028-03-04", 0, "carla")
        set_pl(S, "2028-03-05", 0, "carla")
        r = S["ger"].post(f"{BASE}/escalas/{S['esc']['id']}/colocar", json={"corretor_id": S["carla"], "celulas": [cel(S, "2028-03-05", 0)], "de_plantao_id": origem})
        assert not r.json()["resultados"][0].get("plantao_id")
        assert MDB.plantoes.find_one({"id": origem})["corretor_id"] == S["carla"]


# ---------- decidir notification ----------
class TestDecidir:
    def test_notificacao_tem_motivo_e_decisor(self, S):
        ana = login("teste.ana@luhimoveis.com.br")
        mot = f"TEST dentista {datetime.now().strftime('%H%M%S%f')}"
        r = mk(ana, tipo="datas", datas=["2028-03-10"], motivo=mot)
        assert r.status_code == 200 and r.json()["status"] == "pendente"
        rid = r.json()["id"]
        d = S["ger"].post(f"{BASE}/escala/restricoes/{rid}/decidir", json={"aprovar": True})
        assert d.status_code == 200, d.text
        n = MDB.notifications.find_one({"user_id": S["ana"], "title": "Indisponibilidade aprovada", "created_at": {"$gte": S["since"]}}, sort=[("created_at", -1)])
        assert n, "corretor não notificado"
        print("msg:", n["message"])
        assert f"motivo: {mot}" in n["message"] and "decidido por TESTE – Gerente Gil" in n["message"] and "10/03" in n["message"]


# ---------- impacto ----------
class TestImpacto:
    def test_sugestao_so_participantes_e_sem_admins(self, S):
        eid = S["esc"]["id"]
        # clear exceptions so publish is not blocked
        MDB.plantoes.update_many({"escala_id": eid, "$or": [{"excecao_confirmada": True}, {"data": {"$in": ["2028-03-08", "2028-03-10"]}}]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago", "excecao_confirmada": False}})
        r = S["ger"].post(f"{BASE}/escalas/{eid}/publicar", params={"confirmar": True})
        assert r.status_code == 200, r.text
        p = MDB.plantoes.find_one({"escala_id": eid, "corretor_id": S["carla"], "data": {"$gte": "2028-03-09"}}, sort=[("data", 1)])
        if not p:
            pytest.skip("carla sem plantão")
        r = mk(S["ger"], corretor_id=S["carla"], tipo="datas", datas=[p["data"]], motivo="TEST impacto80")
        assert r.status_code == 200 and r.json()["impacto"], r.text
        ns = list(MDB.notifications.find({"event": "escala.indisponivel_escalado", "created_at": {"$gte": S["since"]}, "message": {"$regex": "Carla"}}))
        assert ns
        msg = ns[0]["message"]
        print("msg:", msg, "targets:", [n["user_id"] for n in ns])
        if "sugestão:" in msg:
            sug = msg.split("sugestão:")[1].split(";")[0].strip()
            assert sug.startswith("TESTE"), f"sugestão fora dos participantes: {sug}"
        admins = {u["id"] for u in MDB.users.find({"role": {"$in": ["ADMIN", "GERENTE_ADM"]}}, {"id": 1})}
        assert not admins & {n["user_id"] for n in ns}, "admins notificados"
        assert S["gerente"] in {n["user_id"] for n in ns}


# ---------- verificar (conflitos) — in-memory plantões, writes captured ----------
class _Cur:
    def __init__(self, docs):
        self.docs = docs

    async def to_list(self, n):
        return list(self.docs)


class _Pl:
    def __init__(self, docs):
        self.docs = docs

    def find(self, q, proj=None):
        return _Cur(self.docs)


class _Conf:
    def __init__(self):
        self.ups = []

    async def update_one(self, f, u, upsert=False):
        self.ups.append(u["$set"])


class _DB:
    def __init__(self, real, docs):
        self._real, self.plantoes, self.escala_conflitos = real, _Pl(docs), _Conf()

    def __getattr__(self, k):
        return getattr(self._real, k)


class TestVerificar:
    def test_verificar_turno_excecao_situacao(self, S):
        d = (date.today() + timedelta(days=10)).isoformat()
        d2 = (date.today() + timedelta(days=11)).isoformat()
        assert mk(S["ger"], corretor_id=S["bruno"], tipo="datas", datas=[d, d2], turno="manha", motivo="TEST verif").status_code == 200
        sys.path.insert(0, "/app/backend")
        os.chdir("/app/backend")
        import escala_regras as er
        base = {"escala_id": "TEST_x", "local_id": S["loc"]["id"], "local_nome": "TEST", "corretor_id": S["bruno"], "corretor_nome": "TESTE bruno"}
        docs = [{**base, "id": "TEST_tarde", "data": d, "turno": "tarde"},
                {**base, "id": "TEST_manha", "data": d2, "turno": "manha"},
                {**base, "id": "TEST_exc", "data": d2, "turno": "manha", "excecao_confirmada": True}]
        real = er.db
        fake = _DB(real, docs)

        async def run():
            er.db = fake
            try:
                return await er.verificar(None)
            finally:
                er.db = real
        vistos, _ = asyncio.run(run())
        ids = [v["escalas"][0]["plantao_id"] for v in vistos if v["tipo"] == "restricao"]
        print(vistos)
        assert ids == ["TEST_manha"], ids
        sit = next(v["situacao"] for v in vistos if v["tipo"] == "restricao")
        assert sit == "Corretor indisponível – motivo: TEST verif"
