# Escala de plantões API regression (iteration 18): ordering, permissions, locais, gerar (rules), publish, trocas, ausência, solicitações, painel
import os
import unicodedata
import pytest
import requests

BASE = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/") + "/api"
PW = "Teste@123"
STATE = {}


def login(email, pw=PW):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    s.uid = r.json()["user"]["id"]
    return s


def norm(x):
    return unicodedata.normalize("NFD", x).encode("ascii", "ignore").decode().lower()


@pytest.fixture(scope="module")
def S():
    if not STATE:
        STATE["admin"] = login("admin@luhimoveis.com.br", "Admin@123")
        for k in ("gerente", "supervisor", "ana", "bruno", "carla", "davi"):
            STATE[k] = login(f"teste.{k}@luhimoveis.com.br")
    yield STATE
    _limpar()


def _limpar():
    """Remove tudo o que o teste criou (escala publicada não pode ser apagada pela API)."""
    import asyncio
    import sys as _s
    _s.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
    from motor.motor_asyncio import AsyncIOMotorClient

    async def run():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        locs = [x["id"] async for x in db.plantao_locais.find({"nome": {"$regex": "^TEST_"}}, {"id": 1})]
        escs = [x["id"] async for x in db.escalas.find({"local_ids": {"$in": locs}}, {"id": 1})]
        pls = [x["id"] async for x in db.plantoes.find({"escala_id": {"$in": escs}}, {"id": 1})]
        for c, q in (("escala_trocas", {"plantao_id": {"$in": pls}}), ("escala_ausencias", {"plantao_id": {"$in": pls}}), ("escala_log", {"escala_id": {"$in": escs}}),
                     ("plantoes", {"escala_id": {"$in": escs}}), ("escalas", {"id": {"$in": escs}}), ("plantao_locais", {"id": {"$in": locs}}),
                     ("escala_solicitacoes", {"corretor_nome": {"$regex": "^TESTE"}}), ("escala_modelos", {"nome": {"$regex": "^TEST"}})):
            await db[c].delete_many(q)
    asyncio.run(run())


# --- ordering / GARDEN
def test_loteamentos_sorted_and_garden(S):
    r = S["admin"].get(f"{BASE}/loteamentos")
    assert r.status_code == 200
    roots = [x for x in r.json() if not x.get("parent_id")]
    names = [x["nome"] for x in roots]
    print("roots:", names)
    assert names == sorted(names, key=norm)
    g = [x for x in roots if "GARDEN" in x["nome"].upper()]
    assert g, "GARDEN missing"
    assert g[0].get("tipo_empreendimento") == "Condomínio de apartamentos – alto padrão"
    STATE["lots"] = {x["nome"]: x["id"] for x in roots}


def test_produtos_sorted(S):
    r = S["admin"].get(f"{BASE}/produtos")
    assert r.status_code == 200
    data = r.json()
    names = [x.get("nome") or x.get("label") for x in (data if isinstance(data, list) else data.get("produtos", []))]
    names = [n for n in names if "terceiros" not in (n or "")]  # special non-loteamento entry kept last
    print("produtos:", names)
    assert names == sorted(names, key=norm)
    assert any("GARDEN" in (n or "").upper() for n in names)


# --- permissions
def test_corretor_forbidden(S):
    assert S["ana"].post(f"{BASE}/escalas/gerar", json={"inicio": "2026-11-16", "fim": "2026-11-22", "local_ids": []}).status_code == 403
    assert S["ana"].post(f"{BASE}/plantao-locais", json={"nome": "x", "dias": [1], "periodos": []}).status_code == 403
    assert S["supervisor"].post(f"{BASE}/plantao-locais", json={"nome": "x", "dias": [1], "periodos": []}).status_code == 403
    assert S["supervisor"].get(f"{BASE}/escala/painel", params={"inicio": "2026-11-01", "fim": "2026-11-30"}).status_code == 200


# --- locais & config
def test_create_locais(S):
    g = S["gerente"]
    bot = next(v for k, v in STATE["lots"].items() if "Botânico" in k)
    gar = next(v for k, v in STATE["lots"].items() if "GARDEN" in k.upper())
    r = g.post(f"{BASE}/plantao-locais", json={"tipo": "empreendimento", "empreendimento_id": bot, "nome": "TEST_Botanico", "dias": [1, 2, 3, 4, 5, 6],
                                                "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]})
    assert r.status_code == 200, r.text
    STATE["lb"] = r.json()
    r = g.post(f"{BASE}/plantao-locais", json={"tipo": "empreendimento", "empreendimento_id": gar, "nome": "TEST_Garden", "dias": [6],
                                                "periodos": [{"nome": "Dia", "inicio": "09:00", "fim": "17:00", "vagas": 1}]})
    assert r.status_code == 200, r.text
    STATE["lg"] = r.json()
    bad = g.post(f"{BASE}/plantao-locais", json={"tipo": "avulso", "nome": "TEST_bad", "dias": [1], "periodos": [{"nome": "M", "inicio": "13:00", "fim": "08:00"}]})
    assert bad.status_code == 400
    ids = [x["id"] for x in g.get(f"{BASE}/plantao-locais").json()]
    assert STATE["lb"]["id"] in ids and STATE["lg"]["id"] in ids


def test_config(S):
    r = S["gerente"].put(f"{BASE}/escala/config", json={"lembrete_hora": "19:30", "trocas_aprovacao": False, "oferecer_vaga": True})
    assert r.status_code == 200 and r.json()["lembrete_hora"] == "19:30"
    assert S["gerente"].put(f"{BASE}/escala/config", json={"lembrete_hora": "25:00"}).status_code == 400


# --- gerar with rules
def test_gerar_rules(S):
    g = S["gerente"]
    lb, lg = STATE["lb"], STATE["lg"]
    ana, bruno, carla, davi = (S[k].uid for k in ("ana", "bruno", "carla", "davi"))
    manha, tarde = lb["periodos"][0]["id"], lb["periodos"][1]["id"]
    body = {"nome": "TEST_escala", "inicio": "2026-11-16", "fim": "2026-11-29", "local_ids": [lb["id"], lg["id"]], "participantes": [ana, bruno, carla, davi],
            "modo": "igualitario", "regras": [
                {"tipo": "fixo", "corretor_id": ana, "dia_semana": 2, "local_id": lb["id"], "periodo_id": manha},
                {"tipo": "adicional", "corretor_id": ana, "qtd": 1},
                {"tipo": "indisponivel", "corretor_id": bruno, "data_inicio": "2026-11-17", "data_fim": "2026-11-19"},
                {"tipo": "periodo", "corretor_id": carla, "periodo": "tarde"}], "excecoes": []}
    r = g.post(f"{BASE}/escalas/gerar", json=body)
    assert r.status_code == 200, r.text
    e = r.json()
    STATE["esc"] = e
    pls = e["plantoes"]
    assert any(a["tipo"] == "focado" and a["corretor_id"] == davi and a["local_id"] == lg["id"] for a in e["avisos"])
    assert not any(p["corretor_id"] == davi and p["local_id"] == lg["id"] for p in pls)
    tues = [p for p in pls if p["data"] in ("2026-11-17", "2026-11-24") and p["periodo_id"] == manha]
    assert all(p["corretor_id"] == ana for p in tues), tues
    ana_auto = [p for p in pls if p["corretor_id"] == ana and p["origem"] == "auto"]
    assert len(ana_auto) <= 2, ana_auto  # 1/semana * 2 semanas
    assert not any(p["corretor_id"] == bruno and "2026-11-17" <= p["data"] <= "2026-11-19" for p in pls)
    assert not any(p["corretor_id"] == carla and p["periodo_id"] == manha for p in pls)
    # exceção GARDEN for Davi -> regenerate same draft
    body["escala_id"] = e["id"]
    body["excecoes"] = [f"{davi}|{lg['id']}"]
    r = g.post(f"{BASE}/escalas/gerar", json=body)
    assert r.status_code == 200
    e2 = r.json()
    assert e2["id"] == e["id"]
    assert not any(a["tipo"] == "focado" and a["corretor_id"] == davi for a in e2["avisos"])
    STATE["esc"] = e2
    print("vagas_abertas", e2["vagas_abertas"], "total", len(e2["plantoes"]))


def test_corretor_cannot_see_draft(S):
    assert S["ana"].get(f"{BASE}/escalas/{STATE['esc']['id']}").status_code == 403


def test_manual_edit_swap_include(S):
    g = S["gerente"]
    pls = STATE["esc"]["plantoes"]
    a = next(p for p in pls if p["corretor_id"] == S["bruno"].uid)
    b = next(p for p in pls if p["corretor_id"] and p["corretor_id"] != S["bruno"].uid and p["data"] != a["data"])
    r = g.post(f"{BASE}/plantoes/{a['id']}/trocar-com/{b['id']}")
    print("swap", r.status_code, r.text[:200])
    if r.status_code == 200:
        assert g.get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]
    # Davi (focado) cannot be put in Garden without exceção? exceção exists now -> ok; Carla in manhã must be rejected
    man = next(p for p in pls if p["periodo_id"] == STATE["lb"]["periodos"][0]["id"] and p["local_id"] == STATE["lb"]["id"])
    r = g.put(f"{BASE}/plantoes/{man['id']}", json={"corretor_id": S["carla"].uid})
    assert r.status_code == 400, r.text
    r = g.post(f"{BASE}/plantoes", json={"escala_id": STATE["esc"]["id"], "data": "2026-11-21", "local_id": STATE["lg"]["id"], "periodo_id": STATE["lg"]["periodos"][0]["id"]})
    assert r.status_code == 200 and r.json()["status"] == "vago"
    STATE["vago_incl"] = r.json()["id"]


def test_modelo(S):
    g = S["gerente"]
    r = g.post(f"{BASE}/escala/modelos", json={"nome": "TEST_modelo", "local_ids": [STATE["lb"]["id"]], "modo": "igualitario", "regras": []})
    assert r.status_code == 200
    STATE["modelo"] = r.json()["id"]
    assert any(m["id"] == STATE["modelo"] for m in g.get(f"{BASE}/escala/modelos").json())


def test_publish_and_minha(S):
    g = S["gerente"]
    assert g.post(f"{BASE}/escalas/{STATE['esc']['id']}/publicar").status_code == 200
    assert g.delete(f"{BASE}/escalas/{STATE['esc']['id']}").status_code == 400
    m = S["ana"].get(f"{BASE}/escala/minha").json()
    assert m["plantoes"] and m["proximo"]
    n = S["ana"].get(f"{BASE}/notifications").json() if S["ana"].get(f"{BASE}/notifications").status_code == 200 else []
    print("ana notifications:", str(n)[:300])


def test_troca_cessao_flow(S):
    ana, bruno = S["ana"], S["bruno"]
    mine = [p for p in ana.get(f"{BASE}/escala/minha").json()["plantoes"] if p["corretor_id"] == ana.uid]
    el = None
    for p in mine:
        cands = ana.get(f"{BASE}/plantoes/{p['id']}/elegiveis").json()
        el = next((c for c in cands if c["id"] == bruno.uid and c["plantoes"]), None)
        if el:
            break
    assert el, "no eligible troca with Bruno"
    contra = None
    for cp in el["plantoes"]:
        r = ana.post(f"{BASE}/plantoes/{p['id']}/troca", json={"tipo": "troca", "colega_id": bruno.uid, "plantao_colega_id": cp["id"]})
        if r.status_code == 200:
            contra = cp
            break
    assert contra, r.text
    t = r.json()
    assert ana.post(f"{BASE}/plantoes/{p['id']}/troca", json={"tipo": "oferta"}).status_code == 400  # duplicate
    lst = bruno.get(f"{BASE}/escala/trocas").json()
    assert any(x["id"] == t["id"] for x in lst)
    assert S["carla"].post(f"{BASE}/escala/trocas/{t['id']}/responder", json={"aceitar": True}).status_code == 403
    r = bruno.post(f"{BASE}/escala/trocas/{t['id']}/responder", json={"aceitar": True})
    assert r.status_code == 200, r.text
    pl = S["gerente"].get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]
    pm = {x["id"]: x for x in pl}
    assert pm[p["id"]]["corretor_id"] == bruno.uid and pm[contra["id"]]["corretor_id"] == ana.uid


def test_troca_aprovacao_gerente(S):
    g, ana, carla = S["gerente"], S["ana"], S["carla"]
    g.put(f"{BASE}/escala/config", json={"lembrete_hora": "19:30", "trocas_aprovacao": True, "oferecer_vaga": True})
    try:
        mine = [p for p in ana.get(f"{BASE}/escala/minha").json()["plantoes"] if p["corretor_id"] == ana.uid]
        done = False
        for p in mine:
            if carla.uid in [c["id"] for c in ana.get(f"{BASE}/plantoes/{p['id']}/elegiveis").json()]:
                r = ana.post(f"{BASE}/plantoes/{p['id']}/troca", json={"tipo": "cessao", "colega_id": carla.uid})
                if r.status_code == 200:
                    done = True
                    break
        if not done:
            # dados do teste: com a regra de sobreposição, Carla pode não estar livre em nenhum plantão da Ana — cria um em horário livre para as duas
            lb = STATE["lb"]
            tarde = lb["periodos"][1]
            pls = g.get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]
            busy = {(x["corretor_id"], x["data"]) for x in pls if x["inicio"] < tarde["fim"] and tarde["inicio"] < x["fim"]}
            d = next(x["data"] for x in pls if x["local_id"] == lb["id"] and (ana.uid, x["data"]) not in busy and (carla.uid, x["data"]) not in busy)
            r = g.post(f"{BASE}/plantoes", json={"escala_id": STATE["esc"]["id"], "data": d, "local_id": lb["id"], "periodo_id": tarde["id"], "corretor_id": ana.uid})
            assert r.status_code == 200, r.text
            p = r.json()
            r = ana.post(f"{BASE}/plantoes/{p['id']}/troca", json={"tipo": "cessao", "colega_id": carla.uid})
            done = r.status_code == 200
        assert done, r.text
        tid = r.json()["id"]
        r = carla.post(f"{BASE}/escala/trocas/{tid}/responder", json={"aceitar": True})
        assert r.status_code == 200 and r.json().get("aguardando_gerente")
        assert S["supervisor"].post(f"{BASE}/escala/trocas/{tid}/aprovar", json={"aprovar": True}).status_code == 403
        assert g.post(f"{BASE}/escala/trocas/{tid}/aprovar", json={"aprovar": True}).status_code == 200
        pm = {x["id"]: x for x in g.get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]}
        assert pm[p["id"]]["corretor_id"] == carla.uid
    finally:
        g.put(f"{BASE}/escala/config", json={"lembrete_hora": "18:00", "trocas_aprovacao": False, "oferecer_vaga": True})


def test_ausencia_vaga(S):
    ana = S["ana"]
    mine = [p for p in ana.get(f"{BASE}/escala/minha").json()["plantoes"] if p["corretor_id"] == ana.uid]
    p = mine[-1]
    assert ana.post(f"{BASE}/plantoes/{p['id']}/ausencia", json={"motivo": ""}).status_code == 400
    r = ana.post(f"{BASE}/plantoes/{p['id']}/ausencia", json={"motivo": "TEST_medico"})
    assert r.status_code == 200 and r.json()["antecipado"] is True
    pm = {x["id"]: x for x in S["gerente"].get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]}
    assert pm[p["id"]]["status"] == "vago" and pm[p["id"]]["ausente_id"] == ana.uid
    vagas = [t for t in S["gerente"].get(f"{BASE}/escala/trocas").json() if t["tipo"] == "vaga" and t["plantao_id"] == p["id"]]
    assert vagas
    STATE["vaga_tid"] = vagas[0]["id"]
    # eligible colleague sees and accepts
    for k in ("bruno", "carla", "davi"):
        if any(t["id"] == STATE["vaga_tid"] for t in S[k].get(f"{BASE}/escala/trocas").json()):
            r = S[k].post(f"{BASE}/escala/trocas/{STATE['vaga_tid']}/responder", json={"aceitar": True})
            assert r.status_code == 200, r.text
            pm = {x["id"]: x for x in S["gerente"].get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]}
            assert pm[p["id"]]["corretor_id"] == S[k].uid
            break


def test_solicitacoes_flow(S):
    ana, g = S["ana"], S["gerente"]
    assert ana.post(f"{BASE}/escala/solicitacoes", json={"tipo": "folga", "motivo": ""}).status_code == 400
    r = ana.post(f"{BASE}/escala/solicitacoes", json={"tipo": "folga", "data": "2026-11-26", "motivo": "TEST_folga"})
    assert r.status_code == 200
    s1 = r.json()["id"]
    r = ana.post(f"{BASE}/escala/solicitacoes", json={"tipo": "extra", "data": "2026-11-28", "local_id": STATE["lg"]["id"], "motivo": "TEST_extra"})
    s2 = r.json()["id"]
    assert any(x["id"] == s1 for x in S["supervisor"].get(f"{BASE}/escala/solicitacoes").json())
    assert not any(x["id"] == s1 for x in S["davi"].get(f"{BASE}/escala/solicitacoes").json())
    assert S["supervisor"].post(f"{BASE}/escala/solicitacoes/{s1}/decidir", json={"decisao": "atendida"}).status_code == 403
    assert g.post(f"{BASE}/escala/solicitacoes/{s1}/decidir", json={"decisao": "nao_atendida"}).status_code == 400
    assert g.post(f"{BASE}/escala/solicitacoes/{s1}/decidir", json={"decisao": "nao_atendida", "justificativa": "TEST_sem efetivo"}).status_code == 200
    f = g.get(f"{BASE}/escala/solicitacoes", params={"status": "nao_atendida"}).json()
    assert any(x["id"] == s1 for x in f)
    alt = {"acao": "atribuir", "plantao_id": STATE["vago_incl"], "corretor_id": ana.uid}
    pv = g.post(f"{BASE}/escala/solicitacoes/{s2}/previa", json=alt)
    assert pv.status_code == 200 and any(a["id"] == ana.uid for a in pv.json()["afetados"])
    r = g.post(f"{BASE}/escala/solicitacoes/{s2}/decidir", json={"decisao": "atendida", "alteracoes": [alt]})
    assert r.status_code == 200, r.text
    pm = {x["id"]: x for x in g.get(f"{BASE}/escalas/{STATE['esc']['id']}").json()["plantoes"]}
    assert pm[STATE["vago_incl"]]["corretor_id"] == ana.uid
    r = ana.post(f"{BASE}/escala/solicitacoes", json={"tipo": "outro", "motivo": "TEST_cancel"})
    s3 = r.json()["id"]
    assert ana.post(f"{BASE}/escala/solicitacoes/{s3}/cancelar").status_code == 200
    assert ana.post(f"{BASE}/escala/solicitacoes/{s3}/cancelar").status_code == 400


def test_painel_geral_pdf(S):
    g = S["gerente"]
    r = g.get(f"{BASE}/escala/painel", params={"inicio": "2026-11-01", "fim": "2026-11-30"})
    assert r.status_code == 200
    d = r.json()
    ana = next(c for c in d["corretores"] if c["corretor_id"] == S["ana"].uid)
    print("painel ana", ana, "vagas", d["vagas_nao_preenchidas"])
    assert ana["escalados"] > 0 and ana["ausencias"] >= 1
    sup = S["supervisor"].get(f"{BASE}/escala/painel", params={"inicio": "2026-11-01", "fim": "2026-11-30"}).json()
    assert not any(c["corretor_id"] == S["davi"].uid for c in sup["corretores"])
    h = g.get(f"{BASE}/escala/historico/{S['ana'].uid}").json()
    assert h["ausencias"] and h["solicitacoes"]
    assert S["bruno"].get(f"{BASE}/escala/historico/{S['ana'].uid}").status_code == 403
    gr = S["bruno"].get(f"{BASE}/escala/geral", params={"inicio": "2026-11-01", "fim": "2026-11-30", "local_id": STATE["lg"]["id"]}).json()
    assert gr and all(p["local_id"] == STATE["lg"]["id"] for p in gr)
    pdf = S["bruno"].get(f"{BASE}/escala/geral.pdf", params={"inicio": "2026-11-01", "fim": "2026-11-30"})
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_cleanup_modelo(S):
    assert S["gerente"].delete(f"{BASE}/escala/modelos/{STATE['modelo']}").status_code == 200
    print("PUBLISHED escala left:", STATE["esc"]["id"], "locais", STATE["lb"]["id"], STATE["lg"]["id"])
