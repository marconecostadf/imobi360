# Iter 76: Escala manual (colocar/retirar/mover, sem plantão, completar, VALIDAR, publicar), presença no plantão e roletas "Exige presença".
# Run with: pytest tests/test_iter76_escala_manual_presenca.py -n 0 -v   (sequential: tests share state). Cleanup: tests/iter76_cleanup.py
import os, json, time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest, requests

BASE = os.environ.get("REACT_APP_BACKEND_URL") or open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0]
BASE = BASE.rstrip("/")
API = f"{BASE}/api"
GARDEN_EMP = "00dc8268-a04d-4820-9fe8-d4ea0e53687b"
STATE = "/tmp/iter76_state.json"
TZ = ZoneInfo("America/Sao_Paulo")


def _st():
    return json.load(open(STATE)) if os.path.exists(STATE) else {}


def _save(**kw):
    d = _st(); d.update(kw); json.dump(d, open(STATE, "w"))


def _push(key, v):
    d = _st(); d.setdefault(key, []).append(v); json.dump(d, open(STATE, "w"))


def login(email, pwd):
    s = requests.Session()
    r = s.post(f"{API}/auth/login", json={"email": email, "password": pwd, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


@pytest.fixture(scope="module")
def adm():
    return login("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def U(adm):
    cs = adm.get(f"{API}/escala/corretores").json()
    m = {c["name"]: c["id"] for c in cs}
    out = {k: m.get(n) for k, n in (("ana", "TESTE – Corretora Ana"), ("bruno", "TESTE – Corretor Bruno"), ("carla", "TESTE – Corretora Carla"), ("davi", "TESTE – Corretor Davi (Focado Botânico)"))}
    if not all(out.values()):
        pytest.skip(f"test brokers missing in /escala/corretores: {out}")
    return out


def _eid():
    eid = _st().get("lo_eid")
    if not eid:
        pytest.skip("lo_eid missing: test_01 did not run (seed users with scripts/seed_teste_escala.py and rm /tmp/iter76_state.json)")
    return eid


def cel(d, lid, pid=None):
    return {"data": d, "local_id": lid, "periodo_id": pid}


@pytest.fixture(scope="module")
def L(adm):
    st = _st()
    if st.get("L"):
        return st["L"]
    hi = adm.post(f"{API}/plantao-locais", json={"nome": "TEST_L76_HI", "tipo": "empreendimento", "empreendimento_id": GARDEN_EMP, "dias": [0, 1, 2, 3, 4, 5, 6],
                                                  "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 1, "turno": "manha"}], "prioridade": 1})
    assert hi.status_code == 200, hi.text
    lo = adm.post(f"{API}/plantao-locais", json={"nome": "TEST_L76_LO", "tipo": "empreendimento", "empreendimento_id": GARDEN_EMP, "dias": [1, 2, 3, 4, 5],
                                                  "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vagas": 2, "turno": "manha"},
                                                               {"nome": "Tarde", "inicio": "12:00", "fim": "18:00", "vagas": 1, "turno": "tarde"}], "prioridade": 98})
    assert lo.status_code == 200, lo.text
    hi, lo = hi.json(), lo.json()
    L = {"hi": hi["id"], "hi_m": hi["periodos"][0]["id"], "lo": lo["id"], "lo_m": lo["periodos"][0]["id"], "lo_t": lo["periodos"][1]["id"]}
    _save(L=L)
    return L


def colocar(adm, eid, uid, cels, de=None):
    r = adm.post(f"{API}/escalas/{eid}/colocar", json={"corretor_id": uid, "celulas": cels, **({"de_plantao_id": de} if de else {})})
    assert r.status_code == 200, r.text
    return r.json()


def validar(adm, eid):
    r = adm.get(f"{API}/escalas/{eid}/validar")
    assert r.status_code == 200, r.text
    return r.json()


def tipos(v, nivel):
    return {(x["tipo"], x["data"], x.get("corretor") or "") for x in v["erros" if nivel == "erro" else "alertas"]}


# ---------- Montagem manual ----------
class TestManual:
    def test_01_criar_manual(self, adm, U, L):
        r = adm.post(f"{API}/escalas/manual", json={"nome": "TEST_ESC76_LO", "inicio": "2027-03-01", "fim": "2027-03-14", "local_ids": [L["lo"]],
                                                   "participantes": [U["ana"], U["bruno"], U["carla"], U["davi"]],
                                                   "presenca": {"exigir": True, "antes_min": 20, "reenvio_min": 10, "aviso_gerente_min": 25}})
        assert r.status_code == 200, r.text
        e = r.json(); _save(lo_eid=e["id"]); _push("escalas", e["id"])
        assert e["montagem"] == "manual" and e["status"] == "rascunho"
        assert e["presenca"] == {"exigir": True, "antes_min": 20, "reenvio_min": 10, "aviso_gerente_min": 25}
        pls = e["plantoes"]
        assert len(pls) == 10 * 3, len(pls)  # 10 weekdays × (2 manhã + 1 tarde)
        assert all(p["corretor_id"] is None for p in pls)
        assert not any(p["data"] in ("2027-03-06", "2027-03-07") for p in pls)  # Sáb/Dom fechados

    def test_02_criar_manual_invalid(self, adm, L):
        _eid()
        assert adm.post(f"{API}/escalas/manual", json={"inicio": "2027-03-10", "fim": "2027-03-01", "local_ids": [L["lo"]]}).status_code == 400
        assert adm.post(f"{API}/escalas/manual", json={"inicio": "2027-03-01", "fim": "2027-03-05", "local_ids": []}).status_code == 400
        # sobreposição com a escala do mesmo local
        r = adm.post(f"{API}/escalas/manual", json={"inicio": "2027-03-05", "fim": "2027-03-08", "local_ids": [L["lo"]]})
        if r.status_code == 200:
            _push("escalas", r.json()["id"])
        assert r.status_code in (400, 409), r.text

    def test_03_colocar_multi_e_duplicado(self, adm, U, L):
        eid = _eid()
        d = colocar(adm, eid, U["ana"], [cel("2027-03-01", L["lo"], L["lo_m"]), cel("2027-03-02", L["lo"], L["lo_m"])])
        assert len(d["resultados"]) == 2 and all(x.get("plantao_id") for x in d["resultados"])
        ana = [p for p in d["escala"]["plantoes"] if p["corretor_id"] == U["ana"]]
        assert {p["data"] for p in ana} == {"2027-03-01", "2027-03-02"}
        d2 = colocar(adm, eid, U["ana"], [cel("2027-03-01", L["lo"], L["lo_m"])])
        assert "plantao_id" not in d2["resultados"][0] and d2["resultados"][0].get("alertas"), d2["resultados"]
        d3 = colocar(adm, eid, U["ana"], [cel("2027-04-20", L["lo"], L["lo_m"])])
        assert d3["resultados"][0].get("erro") == "Fora do período da escala"

    def test_04_colocar_dia_fechado(self, adm, U, L):
        eid = _eid()
        d = colocar(adm, eid, U["bruno"], [cel("2027-03-06", L["lo"], L["lo_m"])])  # sábado: local não funciona
        res = d["resultados"][0]
        print("closed-day result:", res)
        if res.get("plantao_id"):
            adm.post(f"{API}/plantoes/{res['plantao_id']}/retirar")
        assert res.get("erro") == "Dia sem plantão pela configuração do local", res
        assert not any(p["data"] == "2027-03-06" for p in d["escala"]["plantoes"])  # nothing created
        # iter77: celulas validated by pydantic -> 422 (not 500) when keys are missing
        for path, extra in (("colocar", {"corretor_id": U["bruno"]}), ("sem-plantao", {"motivo": "TEST x"}), ("sem-plantao/desmarcar", {})):
            r = adm.post(f"{API}/escalas/{eid}/{path}", json={**extra, "celulas": [{"data": "2027-03-02"}]})
            assert r.status_code == 422, (path, r.status_code, r.text[:200])
            r = adm.post(f"{API}/escalas/{eid}/{path}", json={**extra, "celulas": [{"local_id": L["lo"]}]})
            assert r.status_code == 422, (path, r.status_code, r.text[:200])

    def test_05_extra_e_mover(self, adm, U, L):
        eid = _eid()
        colocar(adm, eid, U["bruno"], [cel("2027-03-01", L["lo"], L["lo_m"])])
        d = colocar(adm, eid, U["carla"], [cel("2027-03-01", L["lo"], L["lo_m"])])
        pid = d["resultados"][0]["plantao_id"]
        seg = [p for p in d["escala"]["plantoes"] if p["data"] == "2027-03-01" and p["periodo_id"] == L["lo_m"]]
        assert len(seg) == 3  # vaga extra acima da quantidade
        v = validar(adm, eid)
        assert any(a["tipo"] == "vagas" and a["data"] == "2027-03-01" and "Acima" in a["motivo"] for a in v["alertas"])
        d = colocar(adm, eid, U["carla"], [cel("2027-03-03", L["lo"], L["lo_m"])], de=pid)
        seg = [p for p in d["escala"]["plantoes"] if p["data"] == "2027-03-01" and p["periodo_id"] == L["lo_m"]]
        assert len(seg) == 2 and U["carla"] not in [p["corretor_id"] for p in seg]  # extra slot removed when moved
        assert any(p["corretor_id"] == U["carla"] and p["data"] == "2027-03-03" for p in d["escala"]["plantoes"])

    def test_06_retirar(self, adm, U, L):
        eid = _eid()
        d = colocar(adm, eid, U["bruno"], [cel("2027-03-12", L["lo"], L["lo_m"])])
        pid = d["resultados"][0]["plantao_id"]
        r = adm.post(f"{API}/plantoes/{pid}/retirar")
        assert r.status_code == 200, r.text
        p = next(p for p in r.json()["plantoes"] if p["id"] == pid)
        assert p["corretor_id"] is None and p["status"] == "vago"

    def test_07_regras_validar(self, adm, U, L):
        eid = _eid()
        # restrição (Quarta) para Bruno e preferência obrigatória 'só manhã' para Carla
        r = adm.post(f"{API}/escala/restricoes", json={"corretor_id": U["bruno"], "dias": [3], "locais": [], "obs": "TEST_76"})
        assert r.status_code == 200, r.text; _push("restricoes", r.json().get("id") or r.json().get("restricao", {}).get("id"))
        r = adm.post(f"{API}/escala/preferencias", json={"corretor_id": U["carla"], "local_id": None, "manha": 100, "obrigatoria": True, "obs": "TEST_76"})
        assert r.status_code == 200, r.text; _push("prefs", r.json().get("id"))
        r = adm.post(f"{API}/escala/preferencias", json={"corretor_id": U["bruno"], "local_id": None, "manha": 100, "obrigatoria": False, "obs": "TEST_76"})
        assert r.status_code == 200, r.text; _push("prefs", r.json().get("id"))
        d = colocar(adm, eid, U["ana"], [cel("2027-03-01", L["lo"], L["lo_t"])])  # sobreposição 08-13 x 12-18
        assert d["resultados"][0].get("plantao_id")
        print("overlap drop alerts:", d["resultados"][0].get("alertas"))
        colocar(adm, eid, U["davi"], [cel("2027-03-09", L["lo"], L["lo_m"])])  # focado Botânico em GARDEN
        d = colocar(adm, eid, U["bruno"], [cel("2027-03-03", L["lo"], L["lo_t"])])  # restrição quarta
        print("restricao drop alerts:", d["resultados"][0].get("alertas"))
        colocar(adm, eid, U["carla"], [cel("2027-03-04", L["lo"], L["lo_t"])])  # pref obrigatória
        colocar(adm, eid, U["bruno"], [cel("2027-03-02", L["lo"], L["lo_m"])])  # dupla Ana+Bruno seg/ter
        colocar(adm, eid, U["bruno"], [cel("2027-03-05", L["lo"], L["lo_t"])])  # pref não atendida (não obrigatória)
        v = validar(adm, eid)
        print(json.dumps(v, ensure_ascii=False)[:3000])
        et = {(x["tipo"], x["data"]) for x in v["erros"]}
        at = {(x["tipo"], x["data"]) for x in v["alertas"]}
        assert ("sobreposicao", "2027-03-01") in et
        assert ("produto", "2027-03-09") in et
        assert ("restricao", "2027-03-03") in et
        assert ("preferencia", "2027-03-04") in et
        assert ("preferencia", "2027-03-05") in at
        assert ("dupla", "2027-03-02") in at
        assert any(t == "consecutivo" for t, _ in at)
        assert any(t == "vagas" for t, _ in at)
        for x in v["erros"] + v["alertas"]:
            for k in ("nivel", "tipo", "data", "local_id", "periodo_id", "corretor", "celula", "motivo"):
                assert k in x

    def test_08_folga_regra(self, adm, U, L):
        eid = _eid()
        e = adm.get(f"{API}/escalas/{eid}").json()
        body = {"nome": e["nome"], "inicio": e["inicio"], "fim": e["fim"], "local_ids": e["local_ids"], "participantes": e["participantes"],
                "regras": [{"corretor_id": U["ana"], "tipo": "indisponivel", "data_inicio": "2027-03-02", "data_fim": "2027-03-02"}], "presenca": e["presenca"]}
        r = adm.put(f"{API}/escalas/{eid}/config", json=body)
        assert r.status_code == 200, r.text
        assert r.json()["presenca"]["exigir"] is True  # presença preserved on config save
        v = validar(adm, eid)
        assert any(x["tipo"] == "folga" and x["data"] == "2027-03-02" for x in v["erros"])

    def test_09_sem_plantao(self, adm, U, L):
        eid = _eid()
        c = [cel("2027-03-04", L["lo"])]  # dia inteiro (Carla está na tarde)
        assert adm.post(f"{API}/escalas/{eid}/sem-plantao", json={"celulas": c, "motivo": "  "}).status_code == 400
        r = adm.post(f"{API}/escalas/{eid}/sem-plantao", json={"celulas": c, "motivo": "TEST Feriado"})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "confirmar_sem_plantao", r.text
        r = adm.post(f"{API}/escalas/{eid}/sem-plantao", json={"celulas": c, "motivo": "TEST Feriado", "remover": True})
        assert r.status_code == 200, r.text
        e = r.json()
        assert not [p for p in e["plantoes"] if p["data"] == "2027-03-04"]
        assert any(s["data"] == "2027-03-04" and s["motivo"] == "TEST Feriado" for s in e["sem_plantao"])
        d = colocar(adm, eid, U["ana"], [cel("2027-03-04", L["lo"], L["lo_m"])])
        assert d["resultados"][0].get("erro") == "Célula marcada sem plantão"
        # only one turno
        r = adm.post(f"{API}/escalas/{eid}/sem-plantao", json={"celulas": [cel("2027-03-11", L["lo"], L["lo_t"])], "motivo": "TEST Evento"})
        assert r.status_code == 200, r.text
        e = r.json()
        d11 = [p for p in e["plantoes"] if p["data"] == "2027-03-11"]
        assert d11 and all(p["periodo_id"] == L["lo_m"] for p in d11)

    def test_10_desmarcar(self, adm, L):
        eid = _eid()
        r = adm.post(f"{API}/escalas/{eid}/sem-plantao/desmarcar", json={"celulas": [cel("2027-03-04", L["lo"])]})
        assert r.status_code == 200, r.text
        e = r.json()
        assert len([p for p in e["plantoes"] if p["data"] == "2027-03-04"]) == 3
        assert not any(s["data"] == "2027-03-04" for s in e["sem_plantao"])
        assert any(s["data"] == "2027-03-11" for s in e["sem_plantao"])

    def test_11_completar(self, adm, U, L):
        eid = _eid()
        antes = {p["id"]: p["corretor_id"] for p in adm.get(f"{API}/escalas/{eid}").json()["plantoes"] if p["corretor_id"]}
        r = adm.post(f"{API}/escalas/{eid}/completar")
        assert r.status_code == 200, r.text
        d = r.json()
        print("preenchidas", d["preenchidas"], "vagas_abertas", d["escala"]["vagas_abertas"])
        assert d["preenchidas"] > 0
        depois = {p["id"]: p["corretor_id"] for p in d["escala"]["plantoes"]}
        assert all(depois.get(k) == v for k, v in antes.items())  # placed ones kept
        assert set(v for v in depois.values() if v) <= set(U.values())  # only participants
        assert not any(p["data"] == "2027-03-11" and p["periodo_id"] == L["lo_t"] for p in d["escala"]["plantoes"])

    def test_12_publicar_bloqueado(self, adm):
        eid = _eid()
        r = adm.post(f"{API}/escalas/{eid}/publicar")
        assert r.status_code == 409, r.text
        det = r.json()["detail"]
        assert det["code"] == "publicacao_bloqueada" and det["itens"]
        assert adm.get(f"{API}/escalas/{eid}").json()["status"] == "rascunho"

    def test_13_prioridade(self, adm, U, L):
        r = adm.post(f"{API}/escalas/manual", json={"nome": "TEST_ESC76_HI", "inicio": "2027-03-01", "fim": "2027-03-03", "local_ids": [L["hi"]], "participantes": [U["ana"]]})
        assert r.status_code == 200, r.text
        hid = r.json()["id"]; _push("escalas", hid)
        colocar(adm, hid, U["ana"], [cel("2027-03-02", L["hi"], L["hi_m"])])
        v = validar(adm, hid)
        r = adm.post(f"{API}/escalas/{hid}/publicar")
        if v["alertas"] and not v["erros"]:
            assert r.status_code == 409 and r.json()["detail"]["code"] == "confirmar_publicacao", r.text
            r = adm.post(f"{API}/escalas/{hid}/publicar?confirmar=true")
        assert r.status_code == 200, r.text
        v = validar(adm, _eid())
        assert any(x["tipo"] == "prioridade" and x["data"] == "2027-03-02" for x in v["erros"]), v["erros"]


# ---------- Presença ----------
class TestPresenca:
    def test_20_setup_hoje(self, adm, U):
        now = datetime.now(TZ)
        hj = now.date().isoformat()
        b_ini = (now + timedelta(minutes=75)).strftime("%H:%M")
        assert b_ini < "23:00", "run earlier in the day"
        r = adm.post(f"{API}/plantao-locais", json={"nome": "TEST_L76_PRES", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 97,
                                                     "periodos": [{"nome": "TEST Agora", "inicio": "00:01", "fim": "23:58", "vagas": 1, "turno": "outro"},
                                                                  {"nome": "TEST Breve", "inicio": b_ini, "fim": "23:59", "vagas": 1, "turno": "outro"}]})
        assert r.status_code == 200, r.text
        lc = r.json()
        r = adm.post(f"{API}/escalas/manual", json={"nome": "TEST_ESC76_PRES", "inicio": hj, "fim": hj, "local_ids": [lc["id"]], "participantes": [U["ana"], U["bruno"]],
                                                   "presenca": {"exigir": True, "antes_min": 90, "reenvio_min": 1, "aviso_gerente_min": 5}})
        assert r.status_code == 200, r.text
        eid = r.json()["id"]; _push("escalas", eid)
        a = colocar(adm, eid, U["ana"], [cel(hj, lc["id"], lc["periodos"][0]["id"])])["resultados"][0]["plantao_id"]
        b = colocar(adm, eid, U["bruno"], [cel(hj, lc["id"], lc["periodos"][1]["id"])])["resultados"][0]["plantao_id"]
        r = adm.post(f"{API}/escalas/{eid}/publicar?confirmar=true")
        assert r.status_code == 200, r.text
        _save(L_pres=lc["id"], pres_eid=eid, pa=a, pb=b)

    def test_21_meu_hoje_antes_min(self):
        st = _st()
        s = login("teste.bruno@luhimoveis.com.br", "Teste@123")
        r = s.get(f"{API}/plantao/meu-hoje"); assert r.status_code == 200
        row = next(x for x in r.json() if x["id"] == st["pb"])
        assert row["pode_marcar"] is True, row  # starts in 75 min; lembrete 60 but antes_min 90

    def test_22_tick_pedido_e_alerta_gerente(self, adm):
        st = _st()
        import subprocess
        q = 'db.notifications.find({chave:{$regex:"^presenca_(pedido|falta)\\\\|(%s|%s)"}},{_id:0,user_id:1,chave:1,title:1}).toArray()' % (st["pa"], st["pb"])
        mongo = open("/app/backend/.env").read()
        url = [l.split("=", 1)[1].strip().strip('"') for l in mongo.splitlines() if l.startswith("MONGO_URL")][0]
        dbn = [l.split("=", 1)[1].strip().strip('"') for l in mongo.splitlines() if l.startswith("DB_NAME")][0]
        out = ""
        for _ in range(14):
            out = subprocess.run(["mongosh", "--quiet", f"{url}/{dbn}", "--eval", f"printjson({q})"], capture_output=True, text=True).stdout
            if f"presenca_falta|{st['pa']}" in out and f"presenca_pedido|{st['pb']}" in out:
                break
            time.sleep(10)
        print(out)
        assert f"presenca_pedido|{st['pa']}|1" in out and "Confirme sua presença no plantão" in out
        assert f"presenca_falta|{st['pa']}" in out  # Ana's plantão started 00:01 → gerente alert
        assert f"presenca_pedido|{st['pb']}" in out  # within antes_min
        assert f"presenca_falta|{st['pb']}" not in out  # not started

    def test_23_presenca_gestor(self, adm):
        st = _st()
        assert adm.post(f"{API}/plantoes/{st['pb']}/presenca-gestor", json={"motivo": " "}).status_code == 400
        cor = login("teste.carla@luhimoveis.com.br", "Teste@123")
        assert cor.post(f"{API}/plantoes/{st['pb']}/presenca-gestor", json={"motivo": "x"}).status_code == 403
        r = adm.post(f"{API}/plantoes/{st['pb']}/presenca-gestor", json={"motivo": "TEST celular sem bateria"})
        assert r.status_code == 200, r.text
        p = r.json()["presenca"]
        assert p["motivo"] == "TEST celular sem bateria" and p["por"] and p["hora"]
        pl = next(x for x in adm.get(f"{API}/escalas/{st['pres_eid']}").json()["plantoes"] if x["id"] == st["pb"])
        assert pl["presenca"]["por"] and any("Presença confirmada pelo gestor" in h["descricao"] for h in pl["historico"])

    def test_24_roleta_exige_presenca(self, adm, U):
        r = adm.post(f"{API}/roletas", json={"nome": "TEST_ROL76_PADRAO", "produto_id": GARDEN_EMP, "status": "pausada", "membros": [{"user_id": U["ana"]}], "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00", "hora_fim": "23:59"})
        assert r.status_code == 200, r.text
        rid0 = r.json()["id"]; _push("roletas", rid0)
        assert adm.get(f"{API}/roletas/{rid0}").json().get("exige_presenca") is False
        r = adm.post(f"{API}/roletas", json={"nome": "TEST_ROL76_PRES", "produto_id": GARDEN_EMP, "membros": [{"user_id": U["ana"]}, {"user_id": U["carla"]}],
                                             "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00", "hora_fim": "23:59", "exige_presenca": True})
        assert r.status_code == 200, r.text
        rid = r.json()["id"]; _push("roletas", rid); _save(rid_pres=rid)
        # editing without the field keeps the value
        r = adm.put(f"{API}/roletas/{rid}", json={"nome": "TEST_ROL76_PRES", "produto_id": GARDEN_EMP, "membros": [{"user_id": U["ana"]}, {"user_id": U["carla"]}],
                                                  "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00", "hora_fim": "23:59"})
        assert r.status_code == 200, r.text
        assert adm.get(f"{API}/roletas/{rid}").json()["exige_presenca"] is True
        pn = adm.get(f"{API}/roletas/{rid}/painel")
        assert pn.status_code == 200, pn.text
        rows = {x["user_id"]: x for x in pn.json()["linhas"]}
        assert pn.json()["exige_presenca"] is True
        assert rows[U["ana"]].get("fora_presenca") is True and rows[U["carla"]].get("fora_presenca") is True  # nobody confirmed yet
        ana = login("teste.ana@luhimoveis.com.br", "Teste@123")
        r = ana.post(f"{API}/plantoes/{_st()['pa']}/presenca")
        assert r.status_code == 200, r.text
        rows = {x["user_id"]: x for x in adm.get(f"{API}/roletas/{rid}/painel").json()["linhas"]}
        assert rows[U["ana"]].get("fora_presenca") is False and rows[U["carla"]].get("fora_presenca") is True
        h = adm.get(f"{API}/plantao/presenca-hoje").json()
        row = next(x for x in h["plantoes"] if x["id"] == _st()["pa"])
        assert row["situacao"] == "chegou"


# ---------- iter77 retest: distribution with exige_presenca, painel skip, own antes_min ----------
def _mdb():
    import pymongo
    env = dict(l.split("=", 1) for l in open("/app/backend/.env").read().splitlines() if "=" in l)
    return pymongo.MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]


class TestIter77:
    def test_25_distribuicao_so_presente(self, adm, U):
        st = _st()
        rid = st.get("rid_pres") or pytest.skip("roleta from test_24 missing")
        ana = login("teste.ana@luhimoveis.com.br", "Teste@123")
        db = _mdb()
        dados = []
        try:
            for i in range(4):  # 2 members, 1 present: old code crashed on the 2nd lead (KeyError in _avancar after a new round)
                lid = f"TEST_LEAD77_{i}_{int(time.time())}"
                _push("leads", lid)
                db.leads.insert_one({"id": lid, "nome": f"TEST_LEAD77 {i}", "email": "", "telefone": "", "produto": {"id": GARDEN_EMP, "nome": "TEST"}, "status": "novo",
                                     "corretor_id": None, "tipo_imovel": None, "historico": [], "passagens": [], "created_at": datetime.utcnow().isoformat() + "+00:00", "imobiliaria_id": "luh"})
                r = adm.post(f"{API}/leads/{lid}/roleta", json={"roleta_id": rid})
                assert r.status_code == 200, (i, r.status_code, r.text[:300])
                dados.append(r.json()["ofertado_a"])
                pn = adm.get(f"{API}/roletas/{rid}/painel").json()
                assert pn["da_vez"] != U["carla"] and pn.get("proximo") != "TESTE – Corretora Carla", pn
                if r.json()["ofertado_a"]:
                    assert ana.post(f"{API}/leads/{lid}/aceitar").status_code == 200
            print("ofertado_a:", dados)
            assert dados == ["TESTE – Corretora Ana"] * 4, dados
            ld = db.leads.find_one({"id": lid}, {"_id": 0, "corretor_id": 1, "passagens": 1})
            assert ld["corretor_id"] == U["ana"] and all(p["corretor_id"] == U["ana"] for p in ld["passagens"])
        finally:  # don't let real GARDEN leads fall in the test roleta
            r = db.roletas.update_one({"id": rid}, {"$set": {"status": "pausada"}})

    def test_26_meu_hoje_antes_min_por_escala(self, adm, U):
        """Carla's plantão (own escala antes_min=10) starts in 75 min; the other escala has antes_min=90 -> Carla must NOT be able to mark yet."""
        db = _mdb()
        lem = (db.settings.find_one({"id": "alertas_plantao"}, {"_id": 0}) or {}).get("lembrete_min")
        print("lembrete_min stored:", lem)
        now = datetime.now(TZ)
        hj = now.date().isoformat()
        ini = (now + timedelta(minutes=75)).strftime("%H:%M")
        r = adm.post(f"{API}/plantao-locais", json={"nome": "TEST_L76_PRES2", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 96,
                                                     "periodos": [{"nome": "TEST Breve2", "inicio": ini, "fim": "23:59", "vagas": 1, "turno": "outro"}]})
        assert r.status_code == 200, r.text
        lc = r.json(); _save(L_pres2=lc["id"])
        r = adm.post(f"{API}/escalas/manual", json={"nome": "TEST_ESC76_PRES2", "inicio": hj, "fim": hj, "local_ids": [lc["id"]], "participantes": [U["carla"]],
                                                   "presenca": {"exigir": True, "antes_min": 10, "reenvio_min": 5, "aviso_gerente_min": 5}})
        assert r.status_code == 200, r.text
        eid = r.json()["id"]; _push("escalas", eid)
        pc = colocar(adm, eid, U["carla"], [cel(hj, lc["id"], lc["periodos"][0]["id"])])["resultados"][0]["plantao_id"]
        _save(pc=pc)
        assert adm.post(f"{API}/escalas/{eid}/publicar?confirmar=true").status_code == 200
        carla = login("teste.carla@luhimoveis.com.br", "Teste@123")
        row = next(x for x in carla.get(f"{API}/plantao/meu-hoje").json() if x["id"] == pc)
        if lem is None or int(lem) < 75:
            assert row["pode_marcar"] is False, row
            assert carla.post(f"{API}/plantoes/{pc}/presenca").status_code == 400
        bruno = login("teste.bruno@luhimoveis.com.br", "Teste@123")
        row = next(x for x in bruno.get(f"{API}/plantao/meu-hoje").json() if x["id"] == _st()["pb"])
        assert row["pode_marcar"] is True or row.get("presenca"), row  # own escala antes_min=90 still opens Bruno's (already confirmed by gestor in test_23)
