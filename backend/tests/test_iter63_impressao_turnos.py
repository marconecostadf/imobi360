"""Iter63 – v1.0.12: impressão direta (PDF A4 + rodapé + histórico), preferência de turno, quantidade por dia/TODOS e exceções.
Run: python -m pytest -n 0 backend/tests/test_iter63_impressao_turnos.py"""
import io
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from pypdf import PdfReader

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
T0 = datetime.now(timezone.utc).isoformat()
SUF = uuid.uuid4().hex[:6]
ST = {"orcs": [], "props": [], "people": [], "locais": [], "escalas": [], "exc": [], "prefs": []}
PRE_TESTE = {u["email"] for u in mdb.users.find({"email": {"$regex": r"^teste\."}}, {"email": 1})}


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def pdf_info(content):
    rd = PdfReader(io.BytesIO(content))
    txt = [p.extract_text() or "" for p in rd.pages]
    return rd, txt


def check_footer(content, user_name):
    rd, txt = pdf_info(content)
    n = len(rd.pages)
    for i, t in enumerate(txt):
        assert "Impresso em" in t and user_name in t, t[-300:]
        assert f"Página {i + 1} de {n}" in t, t[-300:]
    return rd, txt


@pytest.fixture(scope="module", autouse=True)
def setup():
    subprocess.run([sys.executable, "/app/backend/scripts/seed_teste_escala.py"], check=True, capture_output=True)
    ST["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    ST["adm_user"] = ST["adm"].get(f"{BASE}/auth/me").json()
    ST["ana"] = login("teste.ana@luhimoveis.com.br", "Teste@123")
    ST["uids"] = {k: mdb.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"] for k in ("ana", "bruno", "carla", "davi", "gerente")}
    yield
    ids = list(ST["uids"].values())
    for eid in ST["escalas"]:
        mdb.plantoes.delete_many({"escala_id": eid}); mdb.escala_log.delete_many({"escala_id": eid}); mdb.escalas.delete_many({"id": eid})
    mdb.escala_qtd_exc.delete_many({"id": {"$in": ST["exc"]}})
    mdb.escala_qtd_exc.delete_many({"local_id": {"$in": ST["locais"]}})
    mdb.escala_prefs.delete_many({"corretor_id": {"$in": ids}})
    mdb.plantao_locais.delete_many({"id": {"$in": ST["locais"]}})
    mdb.orcamentos.delete_many({"id": {"$in": ST["orcs"]}})
    mdb.propostas.delete_many({"id": {"$in": ST["props"]}})
    mdb.people.delete_many({"id": {"$in": ST["people"]}})
    refs = ST["orcs"] + ST["props"] + [UNI, BOT, None]
    mdb.impressoes.delete_many({"data": {"$gte": T0}, "usuario_id": {"$in": ids + [ST["adm_user"]["id"]]}, "ref_id": {"$in": refs}})
    for c in ("notifications", "push_fila"):
        if c in mdb.list_collection_names():
            mdb[c].delete_many({"$or": [{"user_id": {"$in": ids}}, {"message": {"$regex": "TESTE – |TESTE Garden"}}]})
    mdb.audit.delete_many({"entity_id": {"$in": ST["locais"]}})
    for k, uid in ST["uids"].items():
        if f"teste.{k}@luhimoveis.com.br" not in PRE_TESTE:
            mdb.sessions.delete_many({"user_id": uid}) if "sessions" in mdb.list_collection_names() else None
            mdb.users.delete_one({"id": uid})
    if "teste.supervisor@luhimoveis.com.br" not in PRE_TESTE:
        mdb.users.delete_one({"email": "teste.supervisor@luhimoveis.com.br"})


# ---------- 1. Impressão ----------
class TestImpressao:
    def test_espelho_grade_lista(self):
        adm, nm = ST["adm"], ST["adm_user"]["name"]
        for fmt in ("grade", "lista"):
            r = adm.get(f"{BASE}/imprimir/espelho", params={"loteamento_id": UNI, "status": "disponivel", "formato": fmt})
            assert r.status_code == 200, r.text[:300]
            assert r.headers["content-type"].startswith("application/pdf")
            rd, txt = check_footer(r.content, nm)
            assert float(rd.pages[0].mediabox.width) > float(rd.pages[0].mediabox.height)  # paisagem
            print(fmt, "pages", len(rd.pages))
        assert mdb.impressoes.count_documents({"tipo": "espelho", "ref_id": UNI, "data": {"$gte": T0}}) >= 2
        r = adm.get(f"{BASE}/imprimir/espelho", params={"loteamento_id": "nao-existe"})
        assert r.status_code == 404

    def test_tabela(self):
        r = ST["adm"].get(f"{BASE}/imprimir/tabela", params={"loteamento_id": UNI})
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        check_footer(r.content, ST["adm_user"]["name"])
        assert mdb.impressoes.count_documents({"tipo": "tabela", "ref_id": UNI, "data": {"$gte": T0}}) >= 1

    def _orc_body(self, cens):
        if not ST.get("cli"):
            pid = str(uuid.uuid4())
            mdb.people.insert_one({"id": pid, "nome": f"TESTE Cliente Imp {SUF}", "tipos": ["cliente"], "owner_id": None, "created_at": T0, "documentos": [], "historico": []})
            ST["people"].append(pid); ST["cli"] = pid
        return {"cliente_id": ST["cli"], "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": cens}

    def test_orcamento_salvo_e_previa(self):
        adm, nm = ST["adm"], ST["adm_user"]["name"]
        cens = [{"nome": "A TESTE", "params": {}}, {"nome": "B TESTE", "params": {"plano_facil": True}}, {"nome": "C TESTE", "params": {"prazo": 120}}]
        r = adm.post(f"{BASE}/orcamentos", json=self._orc_body(cens))
        assert r.status_code == 200, r.text[:300]
        oid = r.json()["id"]; ST["orcs"].append(oid)
        r = adm.get(f"{BASE}/imprimir/orcamento/{oid}", params={"cenarios": "0,1"})
        assert r.status_code == 200, r.text[:300]
        rd, txt = check_footer(r.content, nm)
        assert float(rd.pages[0].mediabox.width) > float(rd.pages[0].mediabox.height)  # comparativo paisagem
        assert "C TESTE" not in " ".join(txt)
        r1 = adm.get(f"{BASE}/imprimir/orcamento/{oid}", params={"cenarios": "0"})
        rd1, _ = check_footer(r1.content, nm)
        assert float(rd1.pages[0].mediabox.width) < float(rd1.pages[0].mediabox.height)  # 1 cenário retrato
        o = mdb.orcamentos.find_one({"id": oid})
        assert sum(1 for h in o.get("historico", []) if h.get("acao") == "impresso") == 2
        assert mdb.impressoes.count_documents({"tipo": "orcamento", "ref_id": oid}) == 2
        # corretor não vê orçamento alheio
        assert ST["ana"].get(f"{BASE}/imprimir/orcamento/{oid}").status_code == 404
        # prévia
        r = adm.post(f"{BASE}/imprimir/orcamento", json=self._orc_body(cens[:2]))
        assert r.status_code == 200 and r.content[:4] == b"%PDF", r.text[:300]
        check_footer(r.content, nm)
        assert mdb.impressoes.count_documents({"tipo": "orcamento_previa", "usuario_id": ST["adm_user"]["id"], "data": {"$gte": T0}}) >= 1

    def test_proposta_via_cliente_interna(self):
        adm, nm = ST["adm"], ST["adm_user"]["name"]
        lot = mdb.lots.find_one({"loteamento_id": BOT, "status": "disponivel"}, {"_id": 0})
        res = adm.post(f"{BASE}/calc", json={"loteamento_id": BOT, "lote_id": lot["id"], "params": {"entrada_tipo": "pct", "entrada_valor": 8}})
        assert res.status_code == 200, res.text[:300]
        res = res.json()
        l = mdb.loteamentos.find_one({"id": BOT}, {"_id": 0})
        pid = f"test-prop-{SUF}"
        cli = {"id": f"test-cli-{SUF}", "nome": "TESTE CLIENTE PROP IMP", "doc_numero": "52998224725", "conjuge": None}
        p = {"id": pid, "numero": 99000 + int(SUF[:3], 16) % 999, "status": "aguardando_aprovacao", "cliente_id": cli["id"], "cliente": cli,
             "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao")}, "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")},
             "params": {"entrada_tipo": "pct", "entrada_valor": 8}, "plano_id": res["planos"][0]["id"], "resultado": res, "corretor_id": ST["adm_user"]["id"],
             "corretor": {"id": ST["adm_user"]["id"], "name": nm}, "assinaturas": [], "envios": [], "documentos": [], "historico": [], "created_at": T0, "venda": False}
        mdb.propostas.insert_one(dict(p)); ST["props"].append(pid)
        r = adm.get(f"{BASE}/imprimir/proposta/{pid}", params={"via_cliente": "true"})
        assert r.status_code == 200, r.text[:300]
        _, txt = check_footer(r.content, nm)
        t_cli = " ".join(txt)
        assert "Via do cliente" in t_cli and "divisão" not in t_cli
        r = adm.get(f"{BASE}/imprimir/proposta/{pid}", params={"via_cliente": "false"})
        assert r.status_code == 200
        t_int = " ".join(pdf_info(r.content)[1])
        assert "Via do cliente" not in t_int
        print("divisão na via interna:", "divisão" in t_int)
        hist = mdb.propostas.find_one({"id": pid})["historico"]
        assert sum(1 for h in hist if h.get("acao") == "impresso") == 2
        assert ST["ana"].get(f"{BASE}/imprimir/proposta/{pid}").status_code == 404
        assert adm.get(f"{BASE}/imprimir/proposta/nao-existe").status_code == 404


# ---------- 2/3. Escala: local qtd, preferências, exceções, gerador, manual ----------
def _per():
    return [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1, "turno": "manha"}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1, "turno": "tarde"}]


class TestEscalaTurnos:
    def test_01_local_qtd(self):
        adm = ST["adm"]
        r = adm.post(f"{BASE}/plantao-locais", json={"nome": f"TESTE Garden {SUF}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "periodos": _per(), "prioridade": 90})
        assert r.status_code == 200, r.text
        lc = r.json(); ST["locais"].append(lc["id"]); ST["lc"] = lc
        m, t = lc["periodos"][0]["id"], lc["periodos"][1]["id"]
        qtd = {str(d): {m: 1, t: 1} for d in range(1, 6)}
        qtd["6"] = {m: 2, t: 2}; qtd["0"] = {m: "TODOS", t: "todos"}
        body = {"nome": lc["nome"], "tipo": "avulso", "dias": lc["dias"], "periodos": lc["periodos"], "prioridade": 90}
        for bad in ("0", "abc", -1):
            r = adm.put(f"{BASE}/plantao-locais/{lc['id']}", json={**body, "qtd": {"1": {m: bad}}})
            assert r.status_code == 400, (bad, r.text)
        r = adm.put(f"{BASE}/plantao-locais/{lc['id']}", json={**body, "periodos": [{**lc["periodos"][0], "turno": "noite"}, lc["periodos"][1]]})
        assert r.status_code == 400
        # dia fora de dias ignorado
        r = adm.put(f"{BASE}/plantao-locais/{lc['id']}", json={**body, "dias": [1, 2, 3, 4, 5, 6], "qtd": {"0": {m: 3}, "1": {m: 2}}})
        assert r.status_code == 200
        d = mdb.plantao_locais.find_one({"id": lc["id"]})
        assert d["qtd"] == {"1": {m: 2}}
        r = adm.put(f"{BASE}/plantao-locais/{lc['id']}", json={**body, "qtd": qtd})
        assert r.status_code == 200, r.text
        d = mdb.plantao_locais.find_one({"id": lc["id"]})
        assert d["qtd"]["0"] == {m: "TODOS", t: "TODOS"} and d["qtd"]["6"][m] == 2
        assert d["periodos"][0]["turno"] == "manha"
        ST["m"], ST["t"] = m, t

    def test_02_prefs_validacao_e_fluxo(self):
        adm, ana, u, lid = ST["adm"], ST["ana"], ST["uids"], ST["lc"]["id"]
        assert adm.post(f"{BASE}/escala/preferencias", json={"corretor_id": u["ana"], "manha": 150}).status_code == 400
        assert adm.post(f"{BASE}/escala/preferencias", json={"corretor_id": u["ana"], "manha": -5}).status_code == 400
        assert adm.post(f"{BASE}/escala/preferencias", json={"corretor_id": u["ana"], "manha": 70, "obrigatoria": True}).status_code == 400
        assert ana.post(f"{BASE}/escala/preferencias", json={"manha": 100, "obrigatoria": True, "motivo": "x"}).status_code == 403
        assert ana.post(f"{BASE}/escala/preferencias", json={"manha": 60}).status_code == 400  # motivo
        r = ana.post(f"{BASE}/escala/preferencias", json={"manha": 60, "motivo": "Faculdade à tarde", "local_id": lid})
        assert r.status_code == 200 and r.json()["status"] == "pendente" and r.json()["corretor_id"] == u["ana"]
        pend = r.json()["id"]
        mine = ana.get(f"{BASE}/escala/preferencias").json()
        assert mine and all(x["corretor_id"] == u["ana"] for x in mine)
        assert ana.post(f"{BASE}/escala/preferencias/{pend}/decidir", json={"aprovar": True}).status_code == 403
        r = adm.post(f"{BASE}/escala/preferencias/{pend}/decidir", json={"aprovar": True})
        assert r.status_code == 200
        assert mdb.escala_prefs.find_one({"id": pend})["status"] == "aprovada"
        n = mdb.notifications.count_documents({"user_id": u["ana"], "title": "Preferência de turno"}) if "notifications" in mdb.list_collection_names() else -1
        print("notif decisão ana:", n)
        # gerente cria (substitui a anterior aprovada do mesmo corretor/local)
        for k, m, ob in (("ana", 70, False), ("bruno", 20, False), ("carla", 100, True)):
            r = adm.post(f"{BASE}/escala/preferencias", json={"corretor_id": u[k], "local_id": lid, "manha": m, "obrigatoria": ob, "obs": "TESTE"})
            assert r.status_code == 200 and r.json()["status"] == "aprovada" and r.json()["tarde"] == 100 - m
        assert mdb.escala_prefs.count_documents({"corretor_id": u["ana"], "local_id": lid, "status": "aprovada"}) == 1
        assert mdb.escala_prefs.find_one({"corretor_id": u["ana"], "status": "aprovada"})["manha"] == 70
        # delete (corretor só pendente própria)
        r = ana.post(f"{BASE}/escala/preferencias", json={"manha": 50, "motivo": "teste del"})
        assert ana.delete(f"{BASE}/escala/preferencias/{r.json()['id']}").status_code == 200
        apr = mdb.escala_prefs.find_one({"corretor_id": u["ana"], "status": "aprovada"})["id"]
        assert ana.delete(f"{BASE}/escala/preferencias/{apr}").status_code == 404

    def test_03_excecoes_crud(self):
        adm, lid = ST["adm"], ST["lc"]["id"]
        base = {"local_id": lid, "inicio": "2027-03-03", "fim": "2027-03-03", "dias": [], "turnos": "ambos", "qtd": 4, "motivo": "TESTE Evento"}
        for bad in ({"qtd": -1}, {"qtd": "xx"}, {"motivo": " "}, {"turnos": "noite"}, {"fim": "2027-03-01"}, {"dias": [7]}):
            r = adm.post(f"{BASE}/escala/qtd-excecoes", json={**base, **bad})
            assert r.status_code == 400, (bad, r.text)
        assert ST["ana"].post(f"{BASE}/escala/qtd-excecoes", json=base).status_code == 403
        r = adm.post(f"{BASE}/escala/qtd-excecoes", json=base)
        assert r.status_code == 200 and r.json()["qtd"] == 4 and r.json()["escalas_afetadas"] == 0
        ST["exc"].append(r.json()["id"])
        r = adm.post(f"{BASE}/escala/qtd-excecoes", json={**base, "qtd": 2, "motivo": "TESTE menor"})  # sobreposição -> maior
        ST["exc"].append(r.json()["id"])
        r = adm.post(f"{BASE}/escala/qtd-excecoes", json={**base, "inicio": "2027-03-08", "fim": "2027-03-10", "turnos": "manha", "qtd": "todos", "motivo": "TESTE Feirão"})
        assert r.status_code == 200 and r.json()["qtd"] == "TODOS"
        ST["exc"].append(r.json()["id"])
        x = ST["exc"][1]
        r = adm.put(f"{BASE}/escala/qtd-excecoes/{x}", json={**base, "qtd": 3, "motivo": "TESTE menor2"})
        assert r.status_code == 200 and r.json()["qtd"] == 3
        assert adm.put(f"{BASE}/escala/qtd-excecoes/nao", json=base).status_code == 404
        assert any(e["id"] == x for e in adm.get(f"{BASE}/escala/qtd-excecoes").json())

    def test_04_gerar(self):
        adm, u, lid, m, t = ST["adm"], ST["uids"], ST["lc"]["id"], ST["m"], ST["t"]
        part = [u["ana"], u["bruno"], u["carla"], u["davi"]]
        r = adm.post(f"{BASE}/escalas/gerar", json={"nome": f"TESTE {SUF}", "inicio": "2027-03-01", "fim": "2027-03-14", "local_ids": [lid], "participantes": part})
        assert r.status_code == 200, r.text[:500]
        e = r.json(); ST["escalas"].append(e["id"]); ST["e"] = e
        pls = list(mdb.plantoes.find({"escala_id": e["id"]}, {"_id": 0}))
        by = {}
        for p in pls:
            by.setdefault((p["data"], p["periodo_id"]), []).append(p)
        from datetime import date, timedelta
        d0 = date(2027, 3, 1)
        erros = []
        for i in range(14):
            d = d0 + timedelta(days=i)
            wd = (d.weekday() + 1) % 7
            for pid, turno in ((m, "manha"), (t, "tarde")):
                lst = by.get((d.isoformat(), pid), [])
                if d.isoformat() == "2027-03-03":
                    exp = 4
                elif "2027-03-08" <= d.isoformat() <= "2027-03-10" and turno == "manha":
                    exp = "TODOS"
                elif wd == 0:
                    exp = "TODOS"
                elif wd == 6:
                    exp = 2
                else:
                    exp = 1
                if exp == "TODOS":
                    expected_n = 3 if turno == "tarde" else 4  # carla obrigatória só manhã
                    if len(lst) != expected_n or not all(p.get("todos") and p.get("origem") == "todos" for p in lst):
                        erros.append((d.isoformat(), turno, exp, len(lst)))
                elif len(lst) != exp:
                    erros.append((d.isoformat(), turno, exp, len(lst)))
                for p in lst:
                    assert p["turno"] == turno and p["necessario"] == exp, p
        assert not erros, erros
        exc_pl = [p for p in pls if p["data"] == "2027-03-03"]
        assert all(p.get("excecao_motivo") == "TESTE Evento" for p in exc_pl)  # maior (4) prevalece
        assert all(p.get("excecao_motivo") == "TESTE Feirão" for p in pls if p["data"] == "2027-03-08" and p["periodo_id"] == m)
        assert not any(p["corretor_id"] == u["carla"] and p["turno"] == "tarde" for p in pls)
        av = e["avisos"]
        todos = [a for a in av if a["tipo"] == "todos"]
        assert todos and any("preferência obrigatória" in x["motivo"] for a in todos for x in a["excluidos"]), todos[:2]
        # percentuais (sem TODOS)
        def pct(c):
            ps = [p for p in pls if p["corretor_id"] == c and p.get("origem") != "todos"]
            return round(100 * sum(p["turno"] == "manha" for p in ps) / max(1, len(ps))), len(ps)
        print("ana", pct(u["ana"]), "bruno", pct(u["bruno"]), "carla", pct(u["carla"]), "davi", pct(u["davi"]))
        print("avisos tipos:", {a["tipo"] for a in av}, [a["mensagem"] for a in av if a["tipo"] in ("preferencia", "falta", "resumo")])
        for c, alvo in ((u["ana"], 70), (u["bruno"], 20)):
            p_, n_ = pct(c)
            assert abs(p_ - alvo) <= 25 or any(a["tipo"] == "preferencia" and a.get("corretor_id") == c for a in av), (c, p_, alvo)
        assert pct(u["carla"])[0] == 100

    def test_05_falta_aviso(self):
        """Exceção qtd 6 num dia com 4 corretores -> aviso 'falta' (rascunho regerado)."""
        adm, lid, e = ST["adm"], ST["lc"]["id"], ST["e"]
        r = adm.post(f"{BASE}/escala/qtd-excecoes", json={"local_id": lid, "inicio": "2027-03-02", "fim": "2027-03-02", "turnos": "tarde", "qtd": 6, "motivo": "TESTE falta"})
        ST["exc"].append(r.json()["id"])
        assert r.json()["escalas_afetadas"] == 1
        r = adm.post(f"{BASE}/escalas/gerar", json={"escala_id": e["id"], "nome": e["nome"], "inicio": "2027-03-01", "fim": "2027-03-14", "local_ids": [lid], "participantes": e["participantes"]})
        assert r.status_code == 200
        av = r.json()["avisos"]
        f = [a for a in av if a["tipo"] == "falta"]
        assert any("02/03" in a["mensagem"] for a in f), [a["mensagem"] for a in av][:10]
        adm.delete(f"{BASE}/escala/qtd-excecoes/{ST['exc'][-1]}")
        r = adm.post(f"{BASE}/escalas/gerar", json={"escala_id": e["id"], "nome": e["nome"], "inicio": "2027-03-01", "fim": "2027-03-14", "local_ids": [lid], "participantes": e["participantes"]})
        assert r.status_code == 200

    def test_06_manual(self):
        adm, u, e = ST["adm"], ST["uids"], ST["e"]
        pls = list(mdb.plantoes.find({"escala_id": e["id"]}, {"_id": 0}))
        wk = [p for p in pls if p["turno"] == "tarde" and p["necessario"] == 1 and p["data"] < "2027-03-06"]
        alvo = next(p for p in wk if p["corretor_id"] != u["ana"] and not any(q["corretor_id"] == u["ana"] and q["data"] == p["data"] for q in pls))
        r = adm.put(f"{BASE}/plantoes/{alvo['id']}", json={"corretor_id": u["ana"]})
        assert r.status_code == 409, r.text
        assert "Turno fora da preferência do corretor" in str(r.json()["detail"])
        r = adm.put(f"{BASE}/plantoes/{alvo['id']}", json={"corretor_id": u["ana"], "confirmar": True})
        assert r.status_code == 200 and r.json()["corretor_id"] == u["ana"]
        alvo2 = next(p for p in wk if p["id"] != alvo["id"] and not any(q["corretor_id"] == u["carla"] and q["data"] == p["data"] for q in pls))
        r = adm.put(f"{BASE}/plantoes/{alvo2['id']}", json={"corretor_id": u["carla"]})
        assert r.status_code == 409 and "OBRIGATÓRIA" in str(r.json()["detail"]), r.text
        r = adm.put(f"{BASE}/plantoes/{alvo2['id']}", json={"corretor_id": u["carla"], "confirmar": True})
        assert r.status_code == 200 and r.json()["corretor_id"] == u["carla"]
        # incluir acima / excluir abaixo
        man = next(p for p in pls if p["turno"] == "manha" and p["necessario"] == 1 and p["data"] == "2027-03-04")
        body = {"escala_id": e["id"], "data": man["data"], "local_id": man["local_id"], "periodo_id": man["periodo_id"]}
        r = adm.post(f"{BASE}/plantoes", json=body)
        assert r.status_code == 409 and "Acima da quantidade prevista" in str(r.json()["detail"]), r.text
        r = adm.post(f"{BASE}/plantoes", json={**body, "confirmar": True})
        assert r.status_code == 200, r.text
        novo = r.json()
        assert novo["necessario"] == 1 and novo["turno"] == "manha"
        assert adm.delete(f"{BASE}/plantoes/{novo['id']}").status_code == 200  # 2 -> 1 ok
        r = adm.delete(f"{BASE}/plantoes/{man['id']}")
        assert r.status_code == 409 and "Abaixo da quantidade prevista" in str(r.json()["detail"]), r.text
        assert adm.delete(f"{BASE}/plantoes/{man['id']}", params={"confirmar": "true"}).status_code == 200
        assert mdb.plantoes.find_one({"id": man["id"]}) is None

    def test_07_regerar_publicada(self):
        adm, u, e, lid = ST["adm"], ST["uids"], ST["e"], ST["lc"]["id"]
        assert adm.post(f"{BASE}/escalas/{e['id']}/publicar").status_code == 200
        antes = list(mdb.plantoes.find({"escala_id": e["id"], "data": "2027-03-11"}, {"_id": 0}))
        r = adm.post(f"{BASE}/escala/qtd-excecoes", json={"local_id": lid, "inicio": "2027-03-11", "fim": "2027-03-11", "turnos": "manha", "qtd": 3, "motivo": "TESTE Regerar"})
        assert r.status_code == 200 and r.json()["escalas_afetadas"] == 1
        xid = r.json()["id"]; ST["exc"].append(xid)
        r = adm.post(f"{BASE}/escala/qtd-excecoes/{xid}/regerar")
        assert r.status_code == 200, r.text
        assert r.json()["incluidos"] == 2, r.json()
        depois = list(mdb.plantoes.find({"escala_id": e["id"], "data": "2027-03-11"}, {"_id": 0}))
        assert {p["id"] for p in antes} <= {p["id"] for p in depois}
        man = [p for p in depois if p["turno"] == "manha"]
        assert len(man) == 3 and len({p["corretor_id"] for p in man if p["corretor_id"]}) == len([p for p in man if p["corretor_id"]])
        inc = [p["corretor_id"] for p in depois if p["id"] not in {a["id"] for a in antes} and p["corretor_id"]]
        assert inc
        assert mdb.notifications.count_documents({"user_id": {"$in": inc}, "title": "Você foi incluído na escala"}) >= 1
        # segundo regerar não duplica
        assert adm.post(f"{BASE}/escala/qtd-excecoes/{xid}/regerar").json()["incluidos"] == 0
        assert adm.delete(f"{BASE}/escala/qtd-excecoes/{xid}").status_code == 200
        assert adm.delete(f"{BASE}/escala/qtd-excecoes/{xid}").status_code == 404
