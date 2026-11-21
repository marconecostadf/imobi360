# Iter84 — Escala: percentual de período (floor), preferência 100% obrigatória, inversão manhã/tarde (gerador + manual),
#   regras quebradas (avisos/log/validar), plantões vagos (candidatos, preencher com motivo, manter vago), colocar com motivo,
#   /plantoes/{pid}/quebra, aviso "Plantão vago" ao gerente em escala publicada
import os
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TS = datetime.now().strftime("%H%M%S")
C = {"escalas": set(), "locais": [], "rest": set(), "sol": set(), "since": None}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk_local(s, nome, um=False):
    body = {"nome": nome, "um_plantao_por_dia": um, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
            "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}
    r = s.post(f"{BASE}/plantao-locais", json=body)
    assert r.status_code == 200, r.text
    C["locais"].append(r.json()["id"])
    return r.json()


def gerar(s, lid, ini, fim, part, regras=None, nome="G"):
    r = s.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_E84 {nome} {TS}", "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": part,
                                               "modo": "igualitario", "regras": regras or []})
    assert r.status_code == 200, r.text
    C["escalas"].add(r.json()["id"])
    return r.json()


def manual(s, lid, ini, fim, part, nome):
    r = s.post(f"{BASE}/escalas/manual", json={"nome": f"TEST_E84 {nome} {TS}", "inicio": ini, "fim": fim, "local_ids": [lid], "participantes": part})
    assert r.status_code == 200, r.text
    C["escalas"].add(r.json()["id"])
    return r.json()


def colocar(s, eid, cid, data, lid, per, confirmar=False, motivo=""):
    r = s.post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": cid, "celulas": [{"data": data, "local_id": lid, "periodo_id": per}], "confirmar": confirmar, "motivo": motivo})
    assert r.status_code == 200, r.text
    return r.json()["resultados"][0]


def criar_rest(s, **body):
    r = s.post(f"{BASE}/escala/restricoes", json=body)
    assert r.status_code == 200, r.text
    C["rest"].add(r.json()["id"])
    return r.json()["id"]


def contagem(e, L, cid):
    m_id, t_id = L["periodos"][0]["id"], L["periodos"][1]["id"]
    m = sum(1 for p in e["plantoes"] if p["corretor_id"] == cid and p["periodo_id"] == m_id)
    t = sum(1 for p in e["plantoes"] if p["corretor_id"] == cid and p["periodo_id"] == t_id)
    return m, t


def cel(e, L, d, i):
    return [p for p in e["plantoes"] if p["data"] == d and p["periodo_id"] == L["periodos"][i]["id"]]


@pytest.fixture(scope="module")
def S():
    C["since"] = datetime.now(timezone.utc).isoformat()
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ger = login("teste.gerente@luhimoveis.com.br")
    ids = {k: uid(k) for k in ("ana", "bruno", "carla", "gerente")}
    L = {k: mk_local(adm, f"TEST_L84 {k} {TS}", k in ("pct", "inv", "pub")) for k in ("pct", "inv", "vag", "man", "pub")}
    yield {"adm": adm, "ger": ger, "ids": ids, "L": L}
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
    MDB.escala_solicitacoes.delete_many({"id": {"$in": list(C["sol"])}})
    MDB.escala_trocas.delete_many({"plantao_id": {"$in": pls}})
    rx = {"$regex": f"TEST_E84|TEST_L84|{'|'.join(es) or 'zzz'}"}
    nids = [n["id"] for n in MDB.notifications.find({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"id": {"$in": nids}})
    MDB.push_fila.delete_many({"notif_id": {"$in": nids}})
    MDB.activities.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]})
    MDB.audit.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"entity_id": {"$in": es + C["locais"] + list(C["rest"])}}, {"actor_name": {"$regex": "^TESTE –"}}]})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})


# ---- 1) percentual de período (arredondamento para baixo)
class TestPercentual:
    @pytest.mark.parametrize("ini,fim,periodo,pct,esp", [("2027-09-01", "2027-09-10", "manha", 80, (8, 2)),
                                                          ("2027-10-01", "2027-10-10", "manha", 75, (7, 3)),
                                                          ("2027-11-01", "2027-11-09", "tarde", 50, (5, 4))])
    def test_pct(self, S, ini, fim, periodo, pct, esp):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["pct"]
        e = gerar(S["ger"], L["id"], ini, fim, [a, b], [{"tipo": "periodo", "corretor_id": a, "periodo": periodo, "percentual": pct}], f"pct{pct}")
        m, t = contagem(e, L, a)
        pq = [x for x in e["avisos"] if x["tipo"] == "regra_quebrada" and x.get("regra") == "Percentual de período"]
        print(f"{pct}% {periodo}: manhã {m} tarde {t}; quebras pct: {[x['motivo'] for x in pq]}")
        assert (m, t) == esp or pq, f"esperado {esp}, obtido {(m, t)} sem aviso"
        # rodada inversão/duplas: a inversão manhã/tarde tem prioridade sobre o percentual; com 2 corretores o percentual vira regra quebrada
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert not [x for x in v["alertas"] if x["tipo"] == "percentual"] or pq

    def test_pct100_obrigatorio(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["pct"]
        e = gerar(S["ger"], L["id"], "2027-12-01", "2027-12-06", [a, b], [{"tipo": "periodo", "corretor_id": a, "periodo": "manha"}], "pct100")
        m, t = contagem(e, L, a)
        assert t == 0 and m > 0, (m, t)
        p = next(p for p in cel(e, L, "2027-12-02", 1))
        r = S["ger"].put(f"{BASE}/plantoes/{p['id']}", json={"corretor_id": a})
        print(r.status_code, r.text[:200])
        assert r.status_code in (400, 409)
        assert "Preferência de período" in r.text and "só faz plantão no período da manhã" in r.text


# ---- 3) inversão no gerador
class TestInversaoGerador:
    def test_alterna(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["inv"]
        e = gerar(S["ger"], L["id"], "2027-12-13", "2027-12-16", [a, b], [], "inv")
        ds = ["2027-12-13", "2027-12-14", "2027-12-15", "2027-12-16"]
        pares = [(cel(e, L, d, 0)[0]["corretor_id"], cel(e, L, d, 1)[0]["corretor_id"]) for d in ds]
        print(pares)
        assert all(x and y and x != y for x, y in pares), pares
        for i in range(1, len(ds)):
            assert pares[i] == (pares[i - 1][1], pares[i - 1][0]), f"dia {ds[i]} sem inversão: {pares}"
        res = next(x for x in e["avisos"] if x["tipo"] == "resumo")
        assert res["mensagem"].startswith("Escala gerada com")
        for x in e["avisos"]:
            print("AVISO", x["tipo"], x["mensagem"])
        qb = [x for x in e["avisos"] if x["tipo"] == "regra_quebrada"]
        assert all(x["regra"] and x["onde"] and x["quem"] and x["motivo"] for x in qb)
        assert any(q["origem"] == "gerador" for p in e["plantoes"] for q in p.get("quebras") or []) == bool(qb)
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert not [x for x in v["alertas"] if x["tipo"] == "inversao"]


# ---- 4/5) regras quebradas + vagas abertas na geração, candidatos, preencher, manter vago
class TestVagas:
    def test_fluxo(self, S):
        a, b, c = S["ids"]["ana"], S["ids"]["bruno"], S["ids"]["carla"]
        L = S["L"]["vag"]
        d2 = "2027-09-15"
        for x in (a, b, c):
            criar_rest(S["adm"], corretor_id=x, tipo="datas", datas=[d2], motivo="TEST_ indisp")
        e = gerar(S["ger"], L["id"], "2027-09-14", "2027-09-16", [a, b, c], [], "vag")
        S["E_vag"] = e
        assert all(p["corretor_id"] is None for p in e["plantoes"] if p["data"] == d2), "indisponibilidade quebrada pelo gerador"
        vg = [x for x in e["avisos"] if x["tipo"] == "vaga_aberta"]
        assert len(vg) == 2, vg
        for x in vg:
            assert x["data"] == d2 and x["abertas"] and x["motivo"] and x["local_nome"] and x["periodo_nome"]
            assert "só 0 corretor(es) disponível(is)" in x["motivo"], x["motivo"]
        print("vaga:", vg[0]["mensagem"])
        res = next(x for x in e["avisos"] if x["tipo"] == "resumo")
        print("resumo:", res["mensagem"])
        assert "2 plantão(ões) vago(s)" in res["mensagem"]
        qb = [x for x in e["avisos"] if x["tipo"] == "regra_quebrada"]
        for x in qb:
            assert x["regra"] and x["onde"] and x["quem"] and x["motivo"]
        lg = S["ger"].get(f"{BASE}/escalas/{e['id']}/log").json()
        lg = lg if isinstance(lg, list) else lg.get("itens") or lg.get("log") or []
        assert len([x for x in lg if "Regra quebrada pelo gerador automático" in x["descricao"]]) == len(qb)
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert "quebradas" in v and "vagas" in v
        assert len(v["vagas"]) == 2, v["vagas"]
        # candidatos: todos indisponíveis
        pm = cel(e, L, d2, 0)[0]
        pt = cel(e, L, d2, 1)[0]
        cd = S["ger"].get(f"{BASE}/plantoes/{pm['id']}/candidatos").json()
        print({k: [(u["name"], u.get("motivo")) for u in cd[k]] for k in ("disponiveis", "com_quebra", "indisponiveis")})
        assert {u["id"] for u in cd["indisponiveis"]} == {a, b, c}
        assert all(u.get("motivo") for u in cd["indisponiveis"])
        # libera carla
        rid = next(r["id"] for r in MDB.escala_restricoes.find({"id": {"$in": list(C["rest"])}, "corretor_id": c}))
        assert S["adm"].delete(f"{BASE}/escala/restricoes/{rid}").status_code == 200
        C["rest"].discard(rid)
        cd = S["ger"].get(f"{BASE}/plantoes/{pm['id']}/candidatos").json()
        livres = {u["id"]: u for u in cd["disponiveis"] + cd["com_quebra"]}
        assert c in livres, cd
        quebra = c in {u["id"] for u in cd["com_quebra"]}
        if quebra:
            r = S["ger"].put(f"{BASE}/plantoes/{pm['id']}", json={"corretor_id": c})
            assert r.status_code == 409 and r.json()["detail"].get("pede_motivo") is True, r.text
            r = S["ger"].put(f"{BASE}/plantoes/{pm['id']}", json={"corretor_id": c, "confirmar": True})
            assert r.status_code == 400 and "Informe o motivo da quebra de regra" in r.text, r.text
        r = S["ger"].put(f"{BASE}/plantoes/{pm['id']}", json={"corretor_id": c, "confirmar": True, "motivo": "TEST_ cobertura"})
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["corretor_id"] == c
        if quebra:
            assert p["quebras"][-1]["origem"] == "manual" and p["quebras"][-1]["motivo"] == "TEST_ cobertura" and p["quebras"][-1]["por"]
        # manter vago
        r = S["ger"].post(f"{BASE}/plantoes/{pt['id']}/manter-vago", json={"motivo": ""})
        assert r.status_code == 400
        r = S["ger"].post(f"{BASE}/plantoes/{pt['id']}/manter-vago", json={"motivo": "TEST_ sem gente"})
        assert r.status_code == 200 and r.json()["vago_confirmado"] is True
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert v["vagas"] == [], v["vagas"]
        # colocar ana (indisponível) com confirmar sem motivo / com motivo -> usa outro plantão (tarde d2 confirmado vago)
        rs = colocar(S["ger"], e["id"], a, d2, L["id"], L["periodos"][1]["id"], confirmar=True)
        assert rs.get("erro") == "Informe o motivo da exceção", rs
        rs = colocar(S["ger"], e["id"], a, d2, L["id"], L["periodos"][1]["id"], confirmar=True, motivo="TEST_ exceção")
        assert rs.get("plantao_id"), rs
        pl = MDB.plantoes.find_one({"id": rs["plantao_id"]}, {"_id": 0})
        assert pl["corretor_id"] == a and pl["vago_confirmado"] is False
        q = pl["quebras"][-1]
        assert q["origem"] == "manual" and q["motivo"] == "TEST_ exceção" and q["por"] == "TESTE – Gerente Gil", q
        # quebra manual registrada no histórico
        r = S["ger"].post(f"{BASE}/plantoes/{rs['plantao_id']}/quebra", json={"regra": "Dias consecutivos", "motivo": ""})
        assert r.status_code == 400
        r = S["ger"].post(f"{BASE}/plantoes/{rs['plantao_id']}/quebra", json={"regra": "Dias consecutivos", "motivo": "TEST_ manual"})
        assert r.status_code == 200, r.text
        lg = S["ger"].get(f"{BASE}/escalas/{e['id']}/log").json()
        lg = lg if isinstance(lg, list) else lg.get("itens") or lg.get("log") or []
        assert any("Regra quebrada (alteração manual): Dias consecutivos" in x["descricao"] and "TEST_ manual" in x["descricao"] and x["usuario"] == "TESTE – Gerente Gil" for x in lg)
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert any("TEST_ manual" in x["motivo"] for x in v["quebradas"]), v["quebradas"]


# ---- 3) inversão manual + VALIDAR
class TestInversaoManual:
    def test_inverter(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["man"]
        m_id, t_id = L["periodos"][0]["id"], L["periodos"][1]["id"]
        e = manual(S["ger"], L["id"], "2027-09-20", "2027-09-21", [a, b], "man")
        for d in ("2027-09-20", "2027-09-21"):
            colocar(S["ger"], e["id"], a, d, L["id"], m_id)
            colocar(S["ger"], e["id"], b, d, L["id"], t_id)
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        inv = [x for x in v["alertas"] if x["tipo"] == "inversao"]
        assert inv and inv[0]["acao"] == {"tipo": "inverter", "data": "2027-09-21", "local_id": L["id"]}, inv
        assert inv[0].get("quebrada") is True and inv[0] in v["quebradas"]
        rid = criar_rest(S["adm"], corretor_id=a, tipo="datas", datas=["2027-09-21"], turno="tarde", motivo="TEST_ tarde")
        r = S["ger"].post(f"{BASE}/escalas/{e['id']}/inverter", json={"data": "2027-09-21", "local_id": L["id"]})
        print(r.status_code, r.text[:200])
        assert r.status_code == 400
        S["adm"].delete(f"{BASE}/escala/restricoes/{rid}")
        C["rest"].discard(rid)
        r = S["ger"].post(f"{BASE}/escalas/{e['id']}/inverter", json={"data": "2027-09-21", "local_id": L["id"]})
        assert r.status_code == 200, r.text
        e2 = r.json()
        assert cel(e2, L, "2027-09-21", 0)[0]["corretor_id"] == b and cel(e2, L, "2027-09-21", 1)[0]["corretor_id"] == a
        v = S["ger"].get(f"{BASE}/escalas/{e['id']}/validar").json()
        assert not [x for x in v["alertas"] if x["tipo"] == "inversao"]


# ---- 5) escala publicada: corretor removido -> gerente avisado com link vaga=
class TestPublicada:
    def test_aviso_vaga(self, S):
        a, b = S["ids"]["ana"], S["ids"]["bruno"]
        L = S["L"]["pub"]
        e = gerar(S["ger"], L["id"], "2027-09-25", "2027-09-26", [a, b], [], "pub")
        r = S["adm"].post(f"{BASE}/escalas/{e['id']}/publicar", params={"confirmar": True})
        assert r.status_code == 200, r.text
        p = next(p for p in e["plantoes"] if p["corretor_id"])
        r = S["ger"].put(f"{BASE}/plantoes/{p['id']}", json={"corretor_id": None})
        print("PUT direto em publicada:", r.status_code, r.text[:150])
        dono = login(MDB.users.find_one({"id": p["corretor_id"]})["email"])
        r = dono.post(f"{BASE}/escala/solicitacoes", json={"tipo": "outro", "plantao_id": p["id"], "motivo": "TEST_ sair"})
        if r.status_code != 200:
            tipos = r.text
            r = dono.post(f"{BASE}/escala/solicitacoes", json={"tipo": "mudar_dia", "plantao_id": p["id"], "motivo": "TEST_ sair"})
            print("tipo remover falhou:", tipos[:100])
        assert r.status_code == 200, r.text
        C["sol"].add(r.json()["id"])
        r = S["ger"].post(f"{BASE}/escala/solicitacoes/{r.json()['id']}/decidir", json={"decisao": "atendida", "alteracoes": [{"acao": "remover", "plantao_id": p["id"]}]})
        assert r.status_code == 200, r.text
        n = MDB.notifications.find_one({"user_id": S["ids"]["gerente"], "title": "Plantão vago", "link": {"$regex": f"vdata={p['data']}&vlocal={p['local_id']}&vper={p['periodo_id']}"}})
        assert n, "gerente não recebeu 'Plantão vago' com link vdata/vlocal/vper"
        print("notif:", n["message"], n["link"])
