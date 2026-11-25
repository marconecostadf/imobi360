# Rodada Escala (itens 1-5) – API smoke: parametros, candidatos, diagnostico nao_participantes, quem-recebe, avisos log/relatorio, config avisos.
# Requires TEST data from tests/iter_rodada_escala_setup.py setup (TEST_RD_*). Never publishes nor distributes.
import os
from datetime import date, timedelta
import pytest
import requests
from dotenv import dotenv_values

BASE_URL = (os.environ.get("REACT_APP_BACKEND_URL") or dotenv_values("/app/frontend/.env")["REACT_APP_BACKEND_URL"]).rstrip("/")
L1, L2, E1, ROL = "TEST_RD_vs_stand1", "TEST_RD_vs_stand2", "TEST_RD_esc_pub", "TEST_RD_rol"
NEXT_MON = date.today() + timedelta(days=(7 - date.today().weekday()) + 7)


@pytest.fixture(scope="module")
def s():
    x = requests.Session()
    r = x.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code}")
    x.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return x


def test_parametros_locais(s):
    r = s.get(f"{BASE_URL}/api/escala/parametros", params={"local_ids": f"{L1},{L2}"})
    assert r.status_code == 200, r.text
    d = r.json()
    ids = [l["id"] for l in d["locais"]]
    assert L1 in ids and L2 in ids
    l1 = next(l for l in d["locais"] if l["id"] == L1)
    assert [p["inicio"] for p in l1["periodos"]] == ["00:00", "11:00"]


def test_candidatos_published_requires_edit_copy(s):
    r = s.get(f"{BASE_URL}/api/plantoes/TEST_RD_plptC/candidatos")
    assert r.status_code == 400 and "alterações pendentes" in r.text


def test_candidatos_groups(s):
    esc = next((x for x in s.get(f"{BASE_URL}/api/escalas-salvas").json() if x["nome"] == "TEST_RD Rascunho"), None)
    if not esc:
        pytest.skip("rascunho not created yet")
    e = s.get(f"{BASE_URL}/api/escalas/{esc['id']}").json()
    p = next(x for x in e["plantoes"] if x.get("corretor_id"))
    colega = next((x["corretor_id"] for x in e["plantoes"] if x["id"] != p["id"] and x["data"] == p["data"] and x["periodo_id"] == p["periodo_id"] and x.get("corretor_id")), None)
    r = s.get(f"{BASE_URL}/api/plantoes/{p['id']}/substitutos")
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d) == {"disponiveis", "com_alerta", "impedidos"}
    todos = d["disponiveis"] + d["com_alerta"] + d["impedidos"]
    ids = [c["id"] for c in todos]
    assert p["corretor_id"] not in ids  # current corretor excluded
    if colega:
        assert colega not in [c["id"] for c in d["disponiveis"]], "colega no mesmo turno listado como disponível"
    for g in d.values():
        flags = [c["participa"] for c in g]
        assert flags == sorted(flags, reverse=True)
    for c in d["impedidos"]:
        assert c.get("motivo")
    print({k: [(c["name"], c.get("motivo") or c.get("alertas")) for c in g if c["id"].startswith("TEST_RD") or c["id"] == colega] for k, g in d.items()})


def test_candidatos_404(s):
    assert s.get(f"{BASE_URL}/api/plantoes/nao-existe/candidatos").status_code == 404


def test_diagnostico_nao_participantes(s):
    body = {"inicio": NEXT_MON.isoformat(), "fim": (NEXT_MON + timedelta(days=2)).isoformat(), "local_ids": [L1], "participantes": ["TEST_RD_A", "TEST_RD_B", "TEST_RD_C", "TEST_RD_D"],
            "modo": "igualitario", "pesos": {}, "quantidades": {}, "regras": [], "excecoes": []}
    r = s.post(f"{BASE_URL}/api/escala/diagnostico", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    nomes = {c["nome"] for c in d["corretores"]}
    assert nomes and all(n.startswith("TEST_RD") for n in nomes), nomes
    assert d["nao_participantes"], "expected real corretores as nao_participantes"
    assert all("não participa" in c["motivo"] for c in d["nao_participantes"])
    assert not any(c["nome"].startswith("TEST_RD Corretor A") for c in d["nao_participantes"])


def test_quem_recebe_simulado_manha(s):
    r = s.get(f"{BASE_URL}/api/roletas/{ROL}/quem-recebe", params={"data": date.today().isoformat(), "hora": "09:00"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["simulado"] is True
    rec = {x["nome"] for x in d["recebem"]}
    assert rec == {"TEST_RD Corretor A", "TEST_RD Corretor B"}, d
    nao = {x["nome"]: x["motivo"] for x in d["nao_recebem"]}
    assert {"TEST_RD Corretor C", "TEST_RD Corretor D", "TEST_RD Corretor E"} <= set(nao)
    assert all(nao.values())
    print("proxima_troca:", d.get("proxima_troca"), "turno:", d.get("turno"))


def test_quem_recebe_simulado_tarde(s):
    d = s.get(f"{BASE_URL}/api/roletas/{ROL}/quem-recebe", params={"data": date.today().isoformat(), "hora": "15:00"}).json()
    assert d["turno"]["inicio"] == "11:00"
    nao = {x["nome"]: x["motivo"] for x in d["nao_recebem"]}
    rec = {x["nome"] for x in d["recebem"]}
    # C/D on plantão; TEST users have no push -> notif_bloqueio set by notif_horario.tick -> "notificações desligadas"
    for n in ("TEST_RD Corretor C", "TEST_RD Corretor D"):
        assert n in rec or nao.get(n) == "notificações desligadas", d
    assert nao.get("TEST_RD Corretor A") == "não está de plantão neste local/turno"


def test_quem_recebe_outro_dia_sem_plantao(s):
    d = s.get(f"{BASE_URL}/api/roletas/{ROL}/quem-recebe", params={"data": (date.today() + timedelta(days=3)).isoformat(), "hora": "09:00"}).json()
    assert d["recebem"] == [] or d.get("sem_plantao"), d
    print("sem_plantao msg:", d.get("sem_plantao"))


def test_quem_recebe_invalid_and_not_distributing(s):
    before = s.get(f"{BASE_URL}/api/roletas/{ROL}").json() if s.get(f"{BASE_URL}/api/roletas/{ROL}").status_code == 200 else None
    assert s.get(f"{BASE_URL}/api/roletas/{ROL}/quem-recebe", params={"data": "2026-13-45", "hora": "99:99"}).status_code == 400
    assert s.get(f"{BASE_URL}/api/roletas/nao-existe/quem-recebe").status_code == 404
    s.get(f"{BASE_URL}/api/roletas/{ROL}/quem-recebe")
    if before:
        after = s.get(f"{BASE_URL}/api/roletas/{ROL}").json()
        assert after.get("pos") == before.get("pos") and after.get("na_vez") == before.get("na_vez")


def test_avisos_log_relatorio(s):
    r = s.get(f"{BASE_URL}/api/escala/avisos/log")
    assert r.status_code == 200 and isinstance(r.json(), list)
    r = s.get(f"{BASE_URL}/api/escala/avisos/relatorio")
    assert r.status_code == 200, r.text
    d = r.json()
    assert "rotina" in d and "linhas" in d
    mine = [l for l in d["linhas"] if (l.get("corretor") or "").startswith("TEST_RD")]
    assert len(mine) == 4, mine
    assert {"vespera", "antes"} <= set(mine[0])


def test_config_avisos_roundtrip(s):
    orig = s.get(f"{BASE_URL}/api/escala/config").json()
    try:
        r = s.put(f"{BASE_URL}/api/escala/config", json={**orig, "lembrete_hora": "19:30", "aviso_antes_h": 3, "aviso_vespera_ativo": False, "aviso_antes_ativo": True})
        assert r.status_code == 200, r.text
        g = s.get(f"{BASE_URL}/api/escala/config").json()
        assert g["lembrete_hora"] == "19:30" and g["aviso_antes_h"] == 3 and g["aviso_vespera_ativo"] is False
        assert s.put(f"{BASE_URL}/api/escala/config", json={**orig, "aviso_antes_h": 0}).status_code == 400
        assert s.put(f"{BASE_URL}/api/escala/config", json={**orig, "aviso_antes_h": 13}).status_code == 400
        assert s.put(f"{BASE_URL}/api/escala/config", json={**orig, "lembrete_hora": "25:00"}).status_code == 400
    finally:
        s.put(f"{BASE_URL}/api/escala/config", json=orig)


def test_gerar_rascunho_for_ui(s):
    body = {"nome": "TEST_RD Rascunho", "inicio": NEXT_MON.isoformat(), "fim": (NEXT_MON + timedelta(days=2)).isoformat(), "local_ids": [L1],
            "participantes": ["TEST_RD_A", "TEST_RD_B", "TEST_RD_C", "TEST_RD_D"], "modo": "igualitario", "pesos": {}, "quantidades": {}, "regras": [], "excecoes": []}
    if any(x["nome"] == "TEST_RD Rascunho" for x in s.get(f"{BASE_URL}/api/escalas-salvas").json()):
        pytest.skip("rascunho already exists")
    r = s.post(f"{BASE_URL}/api/escalas/gerar", json=body)
    assert r.status_code == 200, r.text
    e = r.json()
    assert e["status"] == "rascunho" and e["plantoes"]
    assert all((p.get("corretor_id") or "TEST_RD").startswith("TEST_RD") for p in e["plantoes"])
    lst = s.get(f"{BASE_URL}/api/escalas-salvas").json()
    assert any(x["id"] == e["id"] for x in lst)
    print("RASCUNHO_ID", e["id"])
