# Iter86 — inversão manhã/tarde (gerador, vizinhos de outra escala, Gerar novamente com dias, alerta manual em colocar),
#   distribuição uniforme do percentual (_seq_alvo), variação de duplas (aviso 'duplas'), desempate aleatório. Só dados 2027/2028 TEST_.
import os
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@123"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TS = datetime.now().strftime("%H%M%S")
C = {"escalas": set(), "locais": [], "since": None}


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def uid(k):
    return MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"]


def mk_local(s, nome, um=False, vagas=1):
    body = {"nome": nome, "um_plantao_por_dia": um, "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
            "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": vagas}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": vagas}]}
    r = s.post(f"{BASE}/plantao-locais", json=body)
    assert r.status_code == 200, r.text
    C["locais"].append(r.json()["id"])
    return next(x for x in s.get(f"{BASE}/plantao-locais").json() if x["id"] == r.json()["id"])


def gerar(s, L, ini, fim, part, regras=None, escala_id=None, dias=None, ok=True):
    body = {"nome": f"TEST_E86 {TS}", "inicio": ini, "fim": fim, "local_ids": [L["id"]], "participantes": part, "modo": "igualitario", "regras": regras or []}
    if escala_id:
        body["escala_id"] = escala_id
    if dias:
        body["dias"] = dias
    r = s.post(f"{BASE}/escalas/gerar", json=body)
    if r.status_code == 200:
        C["escalas"].add(r.json()["id"])
    if ok:
        assert r.status_code == 200, r.text
        return r.json()
    return r


def grade(e, L):
    """{data: (sorted manhã ids, sorted tarde ids)}"""
    out = {}
    for p in e["plantoes"]:
        if p.get("corretor_id"):
            i = 0 if p["periodo_id"] == L["periodos"][0]["id"] else 1
            out.setdefault(p["data"], ([], []))[i].append(p["corretor_id"])
    return {d: (sorted(m), sorted(t)) for d, (m, t) in out.items()}


def nxt(d, k=1):
    return (date.fromisoformat(d) + timedelta(days=k)).isoformat()


def sem_repeticao(g):
    bad = [d for d in sorted(g) if nxt(d) in g and g[d][0] and g[d][1] and g[d] == g[nxt(d)]]
    return bad


def seq(e, L, c):
    return "".join("M" if p["periodo_id"] == L["periodos"][0]["id"] else "T" for p in sorted(e["plantoes"], key=lambda p: p["data"]) if p.get("corretor_id") == c)


def run_max(s):
    m = r = 0
    for i, ch in enumerate(s):
        r = r + 1 if i and ch == s[i - 1] else 1
        m = max(m, r)
    return m


@pytest.fixture(scope="module")
def S():
    C["since"] = datetime.now(timezone.utc).isoformat()
    adm = login("admin@luhimoveis.com.br", "Admin@123")
    ids = {k: uid(k) for k in ("ana", "bruno", "carla", "davi")}
    cfg0 = adm.get(f"{BASE}/escala/config").json()
    yield {"adm": adm, "ids": ids}
    adm.put(f"{BASE}/escala/config", json={"regra_dupla": cfg0.get("regra_dupla", True), "regra_consecutivo": cfg0.get("regra_consecutivo", True)})
    for x in MDB.escalas.find({"local_ids": {"$in": C["locais"]}}, {"_id": 0, "id": 1}):
        C["escalas"].add(x["id"])
    es = list(C["escalas"])
    pls = [p["id"] for p in MDB.plantoes.find({"$or": [{"escala_id": {"$in": es}}, {"local_id": {"$in": C["locais"]}}]}, {"_id": 0, "id": 1})]
    MDB.plantoes.delete_many({"id": {"$in": pls}})
    for c in ("escala_log", "escala_snap", "escala_snapshots"):
        MDB[c].delete_many({"escala_id": {"$in": es}})
    MDB.escalas.delete_many({"id": {"$in": es}})
    MDB.escalas_lixeira.delete_many({"$or": [{"escala_id": {"$in": es}}, {"local_ids": {"$in": C["locais"]}}]})
    MDB.escala_conflitos.delete_many({"escalas.plantao_id": {"$in": pls}})
    rx = {"$regex": f"TEST_E86|TEST_L86|{'|'.join(es) or 'zzz'}"}
    nids = [n["id"] for n in MDB.notifications.find({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]}, {"_id": 0, "id": 1})]
    MDB.notifications.delete_many({"id": {"$in": nids}})
    MDB.push_fila.delete_many({"notif_id": {"$in": nids}})
    MDB.activities.delete_many({"created_at": {"$gte": C["since"]}, "$or": [{"message": rx}, {"link": rx}]})
    MDB.audit.delete_many({"created_at": {"$gte": C["since"]}, "entity_id": {"$in": es + C["locais"]}})
    MDB.plantao_locais.delete_many({"id": {"$in": C["locais"]}})


# ---- Item 1: inversão no gerador (ligado/desligado)
@pytest.mark.parametrize("lig", [True, False])
def test_2_corretores_alterna_todo_dia(S, lig):
    a, i = S["adm"], S["ids"]
    a.put(f"{BASE}/escala/config", json={"regra_dupla": lig, "regra_consecutivo": lig})
    L = mk_local(a, f"TEST_L86 alt{lig} {TS}")
    ini = "2027-06-01" if lig else "2027-06-15"
    e = gerar(a, L, ini, nxt(ini, 9), [i["ana"], i["bruno"]])
    g = grade(e, L)
    assert len(g) == 10
    assert sem_repeticao(g) == [], g
    v = a.get(f"{BASE}/escalas/{e['id']}/validar").json()
    assert not [x for x in v["alertas"] if x["tipo"] == "inversao"], v["alertas"]
    assert not [x for x in e["avisos"] if x.get("regra") == "Inversão manhã/tarde"]


def test_3_corretores_um_plantao_por_dia(S):
    a, i = S["adm"], S["ids"]
    a.put(f"{BASE}/escala/config", json={"regra_dupla": True, "regra_consecutivo": True})
    L = mk_local(a, f"TEST_L86 um {TS}", um=True)
    e = gerar(a, L, "2027-06-25", "2027-06-30", [i["ana"], i["bruno"], i["carla"]])
    g = grade(e, L)
    assert len(g) == 6
    for d, (m, t) in g.items():
        assert not set(m) & set(t), (d, m, t)
    assert sem_repeticao(g) == []


# ---- Item 1: vizinho (dia anterior de outra escala do mesmo local)
def test_inversao_vs_escala_anterior(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 viz {TS}")
    part = [i["ana"], i["bruno"]]
    e1 = gerar(a, L, "2027-07-01", "2027-07-03", part)
    g1 = grade(e1, L)
    for _ in range(4):  # aleatório: repetir para pegar os dois sorteios
        e2 = gerar(a, L, "2027-07-04", "2027-07-06", part)
        g2 = grade(e2, L)
        assert g2["2027-07-04"] == (g1["2027-07-03"][1], g1["2027-07-03"][0]), (g1["2027-07-03"], g2["2027-07-04"])
        a.delete(f"{BASE}/escalas/{e2['id']}")


def test_inversao_vs_escala_anterior_com_copia_alteracao(S):
    """Escala anterior publicada e com cópia 'alteracao' aberta: os plantões do dia D aparecem 2x (origem + cópia)."""
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 vizpub {TS}")
    part = [i["ana"], i["bruno"]]
    e1 = gerar(a, L, "2027-08-01", "2027-08-03", part)
    r = a.post(f"{BASE}/escalas/{e1['id']}/publicar?confirmar=true")
    assert r.status_code == 200, r.text
    r = a.post(f"{BASE}/escalas/{e1['id']}/editar")
    assert r.status_code == 200, r.text
    C["escalas"].add(r.json()["id"])
    g1 = grade(e1, L)
    falhas = 0
    for _ in range(4):
        e2 = gerar(a, L, "2027-08-04", "2027-08-06", part)
        g2 = grade(e2, L)
        print("viz-copia", g1["2027-08-03"], g2["2027-08-04"])
        falhas += g2["2027-08-04"] != (g1["2027-08-03"][1], g1["2027-08-03"][0])
        a.delete(f"{BASE}/escalas/{e2['id']}")
    assert falhas == 0, f"{falhas}/4 gerações não inverteram em relação à escala anterior (publicada + cópia)"


# ---- Item 1: Gerar novamente com dias (dias mantidos são referência)
def test_regerar_dia_do_meio(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 rg {TS}")
    part = [i["ana"], i["bruno"]]
    e = gerar(a, L, "2027-09-01", "2027-09-05", part)
    for _ in range(3):
        e = gerar(a, L, "2027-09-01", "2027-09-05", part, escala_id=e["id"], dias=["2027-09-03"])
        g = grade(e, L)
        assert sem_repeticao(g) == [], g


def test_regerar_primeiro_dia_vs_dia_seguinte_mantido(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 rg1 {TS}")
    part = [i["ana"], i["bruno"]]
    e = gerar(a, L, "2027-09-10", "2027-09-14", part)
    falhas = 0
    for _ in range(4):
        e = gerar(a, L, "2027-09-10", "2027-09-14", part, escala_id=e["id"], dias=["2027-09-10"])
        g = grade(e, L)
        rep = sem_repeticao(g)
        invq = [x for x in e["avisos"] if x.get("regra") == "Inversão manhã/tarde"]
        falhas += bool(rep and not invq)
    assert falhas == 0, f"{falhas}/4: dia regenerado repete a turma do dia seguinte mantido, sem inverter e sem regra quebrada"


# ---- Item 1: montagem manual -> alerta em colocar
def test_colocar_alerta_inversao(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 man {TS}")
    r = a.post(f"{BASE}/escalas/manual", json={"nome": f"TEST_E86 man {TS}", "inicio": "2027-10-01", "fim": "2027-10-02", "local_ids": [L["id"]],
                                                "participantes": [i["ana"], i["bruno"]]})
    assert r.status_code == 200, r.text
    eid = r.json()["id"]
    C["escalas"].add(eid)
    M, T = L["periodos"][0]["id"], L["periodos"][1]["id"]

    def col(c, d, p):
        r = a.post(f"{BASE}/escalas/{eid}/colocar", json={"corretor_id": c, "celulas": [{"data": d, "local_id": L["id"], "periodo_id": p}], "confirmar": True, "motivo": "TEST motivo"})
        assert r.status_code == 200, r.text
        return r.json()
    col(i["ana"], "2027-10-01", M)
    col(i["bruno"], "2027-10-01", T)
    col(i["ana"], "2027-10-02", M)
    res = col(i["bruno"], "2027-10-02", T)
    al = [x for c in res.get("celulas", res.get("resultado", [])) for x in c.get("alertas", [])] if isinstance(res, dict) else []
    txt = str(res)
    assert "Inversão manhã/tarde: mesmos corretores de Sex 01/10 e Sáb 02/10 sem inverter" in txt, txt[:600]
    v = a.get(f"{BASE}/escalas/{eid}/validar").json()
    assert [x for x in v["alertas"] if x["tipo"] == "inversao"], v["alertas"]


# ---- Item 3: percentual uniforme
@pytest.mark.parametrize("pct,maxrun", [(80, 5), (50, 2)])
def test_percentual_uniforme_3_corretores(S, pct, maxrun):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 pct{pct} {TS}")
    e = gerar(a, L, "2027-11-01", "2027-11-20", [i["ana"], i["bruno"], i["carla"]],
              regras=[{"corretor_id": i["ana"], "tipo": "periodo", "periodo": "manha", "percentual": pct}])
    s = seq(e, L, i["ana"])
    n = len(s)
    q = [x for x in e["avisos"] if x.get("regra") in ("Distribuição uniforme do percentual", "Percentual de período")]
    if q:
        assert q[0]["motivo"], q
        pytest.skip(f"percentual não atendido mas registrado: {s} {q[0]['mensagem'][:150]}")
    assert s.count("M") == n * pct // 100, s
    assert run_max(s) <= maxrun and "TT" not in s, s
    if pct == 50:
        assert "MM" not in s and "TT" not in s, s
    assert sem_repeticao(grade(e, L)) == []


def test_percentual_2_corretores_inversao_prevalece(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 pct2 {TS}")
    e = gerar(a, L, "2027-12-01", "2027-12-10", [i["ana"], i["bruno"]],
              regras=[{"corretor_id": i["ana"], "tipo": "periodo", "periodo": "manha", "percentual": 80}])
    assert sem_repeticao(grade(e, L)) == []
    q = [x for x in e["avisos"] if x.get("regra") == "Percentual de período"]
    assert q and "previsto manhã 8/10" in q[0]["motivo"], [x.get("mensagem") for x in e["avisos"]][:6]


def test_percentual_inf_400(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 inf {TS}")
    r = gerar(a, L, "2028-01-01", "2028-01-03", [i["ana"], i["bruno"]], ok=False,
              regras=[{"corretor_id": i["ana"], "tipo": "periodo", "periodo": "manha", "percentual": "inf"}])
    assert r.status_code == 400, r.text


# ---- Item 2: variação de duplas + aleatório
def test_aviso_duplas_e_aleatorio(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 dup {TS}", vagas=2)
    part = list(i.values())
    e = gerar(a, L, "2028-02-01", "2028-02-14", part)
    d = [x for x in e["avisos"] if x["tipo"] == "duplas"]
    assert d and d[0]["mensagem"].startswith("Variação de duplas: ") and "dupla(s) diferente(s)" in d[0]["mensagem"], d
    assert d[0]["diferentes"] == 6, d  # 4 corretores -> 6 duplas possíveis, todas usadas
    assert "mais repetidas:" in d[0]["mensagem"]
    cnt = [t["vezes"] for t in d[0]["top"]]
    assert max(cnt) - min(cnt) <= 3, d[0]["top"]
    res = {repr(sorted(grade(e, L).items()))}
    for _ in range(3):
        e = gerar(a, L, "2028-02-01", "2028-02-14", part, escala_id=e["id"])
        res.add(repr(sorted(grade(e, L).items())))
        assert sem_repeticao(grade(e, L)) == []
    assert len(res) >= 2, "4 gerações idênticas — sem desempate aleatório"


# ---- Item 1: indisponibilidade de manhã impede a inversão -> regra quebrada com motivo (ou vaga aberta), nunca descumpre a indisponibilidade
def test_indisp_manha_bloqueia_inversao(S):
    a, i = S["adm"], S["ids"]
    L = mk_local(a, f"TEST_L86 ind {TS}")
    M = L["periodos"][0]["id"]
    regras = [{"corretor_id": c, "tipo": "indisponivel", "data_inicio": "2028-03-02", "data_fim": "2028-03-02", "periodo_id": M} for c in (i["ana"],)]
    e = gerar(a, L, "2028-03-01", "2028-03-04", [i["ana"], i["bruno"]], regras=regras)
    g = grade(e, L)
    print("indisp", {d: (["A" if x == i["ana"] else "B" for x in m], ["A" if x == i["ana"] else "B" for x in t]) for d, (m, t) in g.items()})
    assert i["ana"] not in g.get("2028-03-02", ([], []))[0]
    rep = sem_repeticao(g)
    inv = [x for x in e["avisos"] if x.get("regra") == "Inversão manhã/tarde"]
    print("rep", rep, [x["mensagem"] for x in inv])
    assert not rep or inv
