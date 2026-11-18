"""Iter62 – NOVA RODADA 11 itens: prefs kanban, origens do lead, aniversários, orçamento multi-cenário/PDF comparativo,
escala (prioridade/regras/restrições/conflitos), autocadastro (RG órgão/UF + docs pendentes). Run: pytest tests/test_iter62_rodada11.py -n 0"""
import asyncio
import os
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
LOOP = asyncio.new_event_loop()
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
T0 = datetime.now(timezone.utc).isoformat()
SUF = uuid.uuid4().hex[:6]
ST = {"leads": [], "origens": [], "orcs": [], "locais": [], "escalas": [], "restr": [], "people": [], "autos": [], "conf": []}
PRE_TESTE = {u["email"] for u in mdb.users.find({"email": {"$regex": r"^teste\."}}, {"email": 1})}


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def cpf_ok():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


@pytest.fixture(scope="module", autouse=True)
def setup():
    subprocess.run([sys.executable, "/app/backend/scripts/seed_teste_escala.py"], check=True, capture_output=True)
    ids = {u["email"].split(".")[1].split("@")[0]: u["id"] for u in mdb.users.find({"email": {"$regex": r"^teste\."}}, {"_id": 0, "id": 1, "email": 1})}
    ST["ids"] = ids
    ST["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    ST["ger"] = login("teste.gerente@luhimoveis.com.br", "Teste@123")
    ST["ana"] = login("teste.ana@luhimoveis.com.br", "Teste@123")
    ST["esc_cfg"] = mdb.settings.find_one({"id": "escala"}, {"_id": 0})
    ST["aniv_cfg"] = mdb.settings.find_one({"id": "aniversarios_cfg"}, {"_id": 0})
    yield
    # ---- cleanup (only what this run created) ----
    for k in ("leads",):
        mdb.leads.delete_many({"id": {"$in": ST["leads"]}})
    mdb.leads.delete_many({"nome": {"$regex": f"^TESTE.*{SUF}"}})
    mdb.lead_origens.delete_many({"id": {"$in": ST["origens"]}})
    mdb.lead_origens.delete_many({"descricao": {"$regex": f"^TESTE.*{SUF}"}})
    mdb.orcamentos.delete_many({"id": {"$in": ST["orcs"]}})
    mdb.plantoes.delete_many({"escala_id": {"$in": ST["escalas"]}})
    mdb.escalas.delete_many({"id": {"$in": ST["escalas"]}})
    mdb.escala_log.delete_many({"escala_id": {"$in": ST["escalas"]}}) if "escala_log" in mdb.list_collection_names() else None
    mdb.plantao_locais.delete_many({"id": {"$in": ST["locais"]}})
    mdb.escala_restricoes.delete_many({"corretor_id": {"$in": list(ids.values())}})
    mdb.escala_conflitos.delete_many({"corretor_id": {"$in": list(ids.values())}})
    mdb.people.delete_many({"id": {"$in": ST["people"]}})
    mdb.autocadastros.delete_many({"id": {"$in": ST["autos"]}})
    mdb.aniversarios_envios.delete_many({"data": {"$in": ["2027-02-28", "2028-02-29"]}})
    mdb.notifications.delete_many({"created_at": {"$gte": T0}, "$or": [{"user_id": {"$in": list(ids.values())}}, {"message": {"$regex": "TESTE"}}, {"title": {"$regex": "TESTE"}}]})
    mdb.activities.delete_many({"created_at": {"$gte": T0}, "$or": [{"message": {"$regex": "TESTE"}}, {"title": {"$regex": "TESTE"}}]})
    mdb.settings.replace_one({"id": "escala"}, ST["esc_cfg"]) if ST["esc_cfg"] else mdb.settings.delete_one({"id": "escala"})
    if ST["aniv_cfg"]:
        mdb.settings.replace_one({"id": "aniversarios_cfg"}, ST["aniv_cfg"])
    novos = [u["id"] for u in mdb.users.find({"email": {"$regex": r"^teste\.", "$nin": list(PRE_TESTE)}}, {"id": 1})]
    for c in ("sessions", "push_fila", "sessoes_hist", "notifications"):
        mdb[c].delete_many({"user_id": {"$in": novos}})
    mdb.users.delete_many({"id": {"$in": novos}})


# ---------- 5 Kanban prefs ----------
class TestPrefs:
    def test_kanban_pref_roundtrip_and_isolated(self):
        ger, ana = ST["ger"], ST["ana"]
        assert ger.put(f"{BASE}/me/prefs/kanban", json={"modo": "colorido"}).json() == {"modo": "colorido"}
        assert ger.get(f"{BASE}/me/prefs/kanban").json().get("modo") == "colorido"
        assert ana.get(f"{BASE}/me/prefs/kanban").json().get("modo") != "colorido"
        assert ger.get(f"{BASE}/me/prefs/xyz").status_code == 404
        assert ger.put(f"{BASE}/me/prefs/kanban", json={"modo": "normal"}).status_code == 200
        assert ger.get(f"{BASE}/me/prefs/kanban").json()["modo"] == "normal"


# ---------- 7 Origens ----------
class TestOrigens:
    def test_lista_iniciais(self):
        r = ST["adm"].get(f"{BASE}/origens")
        nomes = [o["descricao"] for o in r.json()]
        for n in ["Plantão Stand", "Plantão Tenda", "Campanha Meta", "Panfletagem", "Faixas"]:
            assert n in nomes
        assert all("usos" in o for o in r.json())

    def test_corretor_403(self):
        assert ST["ana"].post(f"{BASE}/origens", json={"descricao": f"TESTE X {SUF}"}).status_code == 403
        assert ST["ana"].delete(f"{BASE}/origens/xxx").status_code == 403
        assert ST["ana"].put(f"{BASE}/origens-ordem", json={"ids": []}).status_code == 403

    def test_crud_rename_inativar_delete(self):
        adm = ST["adm"]
        r = adm.post(f"{BASE}/origens", json={"descricao": f"TESTE Origem {SUF}"})
        assert r.status_code == 200, r.text
        oid = r.json()["id"]
        ST["origens"].append(oid)
        assert adm.post(f"{BASE}/origens", json={"descricao": f"teste  origem {SUF}"}).status_code == 400
        lid = str(uuid.uuid4())
        mdb.leads.insert_one({"id": lid, "nome": f"TESTE Lead Orig {SUF}", "telefone": "61999990000", "origem": f"TESTE Origem {SUF}", "status": "novo",
                              "corretor_id": ST["ids"]["ana"], "proprio": True, "historico": [], "created_at": T0})
        ST["leads"].append(lid)
        assert adm.put(f"{BASE}/origens/{oid}", json={"descricao": f"TESTE Origem Ren {SUF}", "ativa": True}).status_code == 200
        assert mdb.leads.find_one({"id": lid})["origem"] == f"TESTE Origem Ren {SUF}"
        assert adm.delete(f"{BASE}/origens/{oid}").status_code == 400
        assert adm.put(f"{BASE}/origens/{oid}", json={"descricao": f"TESTE Origem Ren {SUF}", "ativa": False}).status_code == 200
        ativas = [o["descricao"] for o in adm.get(f"{BASE}/origens?ativas=true").json()]
        assert f"TESTE Origem Ren {SUF}" not in ativas
        # lead novo com origem inativa/inexistente -> 400
        r = adm.post(f"{BASE}/leads", json={"nome": f"TESTE Lead Inv {SUF}", "telefone": "61988887777", "produto_id": UNI, "origem": f"TESTE Origem Ren {SUF}"})
        assert r.status_code == 400 and "Origem inválida" in r.json()["detail"], r.text
        r = adm.post(f"{BASE}/leads", json={"nome": f"TESTE Lead Inv {SUF}", "telefone": "61988887777", "produto_id": UNI, "origem": "Origem Que Nao Existe"})
        assert r.status_code == 400 and "Origem inválida" in r.json()["detail"], r.text
        r2 = adm.post(f"{BASE}/origens", json={"descricao": f"TESTE Livre {SUF}"})
        assert adm.delete(f"{BASE}/origens/{r2.json()['id']}").status_code == 200

    def test_ordem(self):
        adm = ST["adm"]
        cur = adm.get(f"{BASE}/origens").json()
        ids = [o["id"] for o in cur]
        assert adm.put(f"{BASE}/origens-ordem", json={"ids": ids}).status_code == 200
        assert [o["id"] for o in adm.get(f"{BASE}/origens").json()] == ids

    def test_alterar_origem_lead(self):
        adm, ger, ana = ST["adm"], ST["ger"], ST["ana"]
        r = adm.post(f"{BASE}/origens", json={"descricao": f"TESTE Orig2 {SUF}"})
        ST["origens"].append(r.json()["id"])
        lid = str(uuid.uuid4())
        mdb.leads.insert_one({"id": lid, "nome": f"TESTE Lead Edit {SUF}", "telefone": "61999990001", "origem": "Faixas", "status": "em_atendimento",
                              "corretor_id": ST["ids"]["ana"], "proprio": True, "historico": [], "created_at": T0})
        ST["leads"].append(lid)
        r = ana.put(f"{BASE}/leads/{lid}/editar", json={"origem": f"TESTE Orig2 {SUF}"})
        assert r.status_code == 403, r.text
        r = ger.put(f"{BASE}/leads/{lid}/editar", json={"origem": f"TESTE Orig2 {SUF}", "motivo_origem": "teste"})
        assert r.status_code == 200, r.text
        ld = mdb.leads.find_one({"id": lid})
        assert ld["origem"] == f"TESTE Orig2 {SUF}" and ld["origem_original"] == "Faixas"
        assert ld["origem_historico"][-1]["de"] == "Faixas"
        assert ld["corretor_id"] == ST["ids"]["ana"] and ld["status"] == "em_atendimento"
        r = adm.post(f"{BASE}/leads-origem", json={"lead_ids": [lid], "origem": "Panfletagem"})
        assert r.status_code == 200 and r.json()["alterados"] == 1
        ld = mdb.leads.find_one({"id": lid})
        assert ld["origem"] == "Panfletagem" and ld["origem_original"] == "Faixas" and len(ld["origem_historico"]) == 2
        r = adm.get(f"{BASE}/leads", params={"origem_original": "Faixas"})
        assert r.status_code == 200
        items = r.json() if isinstance(r.json(), list) else r.json().get("items", [])
        assert any(x["id"] == lid for x in items)
        assert ana.post(f"{BASE}/leads-origem", json={"lead_ids": [lid], "origem": "Faixas"}).status_code == 403


# ---------- 8 Aniversários ----------
class TestAniversarios:
    def test_cfg_permissoes(self):
        assert ST["ana"].get(f"{BASE}/config/aniversarios").status_code == 403
        assert ST["ana"].get(f"{BASE}/aniversarios").status_code == 403
        c = ST["ger"].get(f"{BASE}/config/aniversarios").json()
        assert "sem_data" in c and c["horario"]
        body = {k: c[k] for k in ("ativo", "horario", "canais", "modelo_aviso", "modelo_parabens", "parabens_automatico")}
        assert ST["ger"].put(f"{BASE}/config/aniversarios", json={**body, "horario": "25:00"}).status_code == 400
        assert ST["ger"].put(f"{BASE}/config/aniversarios", json=body).status_code == 200

    def test_disparar_e_card(self):
        import routes_aniversarios as ra
        ids = ST["ids"]
        mdb.users.update_one({"id": ids["ana"]}, {"$set": {"birth_date": "1992-02-29", "phone": "61999998888"}})
        mdb.users.update_one({"id": ids["gerente"]}, {"$set": {"birth_date": "1985-02-28"}})
        mdb.aniversarios_envios.delete_many({"data": "2027-02-28"})
        n = LOOP.run_until_complete(ra.disparar(date(2027, 2, 28)))
        assert n >= 1
        notes = list(mdb.notifications.find({"event": "equipe.aniversario", "created_at": {"$gte": T0}}, {"_id": 0}))
        ger_n = [x for x in notes if x["user_id"] == ids["gerente"]]
        assert len(ger_n) == 1 and "Ana" in ger_n[0]["message"] and "aniversário de TESTE – Gerente Gil" not in ger_n[0]["message"]
        assert "anos" not in ger_n[0]["message"]
        per_user = {}
        for x in notes:
            per_user[x["user_id"]] = per_user.get(x["user_id"], 0) + 1
        assert all(v == 1 for v in per_user.values())
        assert LOOP.run_until_complete(ra.disparar(date(2027, 2, 28))) == 0  # no duplicate same day
        assert ra.faz_hoje("1992-02-29", date(2027, 2, 28)) and not ra.faz_hoje("1992-02-29", date(2028, 2, 28))
        r = ST["ger"].get(f"{BASE}/aniversarios")
        assert r.status_code == 200 and set(r.json()) == {"hoje", "proximos"}


# ---------- 2/3 Orçamentos multi-cenário ----------
class TestOrcamento:
    def _body(self, cens):
        if not ST.get("cli"):
            pid = str(uuid.uuid4())
            mdb.people.insert_one({"id": pid, "nome": f"TESTE Cliente Orc {SUF}", "tipos": ["cliente"], "owner_id": None, "created_at": T0, "documentos": [], "historico": []})
            ST["people"].append(pid)
            ST["cli"] = pid
        return {"cliente_id": ST["cli"], "loteamento_id": UNI, "valor_simulacao": 199990, "cenarios": cens}

    def test_limites(self):
        adm = ST["adm"]
        cens = [{"nome": f"C{i}", "params": {"prazo": 180 - i * 12}} for i in range(5)]
        r = adm.post(f"{BASE}/orcamentos", json=self._body(cens))
        assert r.status_code == 400 and "4" in r.json()["detail"]
        r = adm.post(f"{BASE}/orcamentos", json=self._body([{"nome": "A", "params": {}}, {"nome": "B", "params": {"_nome_auto": True}}]))
        assert r.status_code == 400 and "Este cenário já existe" in r.json()["detail"]

    def test_preview_pdf_e_salvar(self):
        adm = ST["adm"]
        cens = [{"nome": "UNIQUE – VALOR R$ 199.990,00", "params": {"_nome_auto": True}},
                {"nome": "UNIQUE – VALOR R$ 199.990,00 - PF", "params": {"_nome_auto": True, "plano_facil": True}}]
        r = adm.post(f"{BASE}/orcamentos/preview/pdf", json=self._body(cens))
        assert r.status_code == 200, r.text[:300]
        assert r.content[:4] == b"%PDF"
        cd = r.headers.get("content-disposition", "")
        print("CD:", cd)
        assert "filename*=UTF-8''" in cd and "2%20cen" in cd  # same base -> "<base> - 2 cenários"
        assert b"842" in r.content[:3000] or b"841.8" in r.content  # landscape A4 mediabox
        cens2 = [{"nome": "A TESTE", "params": {}}, {"nome": "B TESTE", "params": {"plano_facil": True}}]
        r = adm.post(f"{BASE}/orcamentos/preview/pdf", json=self._body(cens2))
        assert "A%20TESTE%20x%20B%20TESTE" in r.headers.get("content-disposition", "")
        r1 = adm.post(f"{BASE}/orcamentos/preview/pdf", json=self._body(cens2[:1]))
        assert r1.status_code == 200 and b"/MediaBox [ 0 0 595" in r1.content
        cens3 = cens2 + [{"nome": "C TESTE", "params": {"prazo": 120}}]
        r = adm.post(f"{BASE}/orcamentos", json=self._body(cens3))
        assert r.status_code == 200, r.text[:300]
        ST["orcs"].append(r.json()["id"])
        o = adm.get(f"{BASE}/orcamentos/{r.json()['id']}").json()
        assert len(o["cenarios"]) == 3
        p = adm.get(f"{BASE}/orcamentos/{o['id']}/pdf", params={"cenarios": "0,2"})
        assert p.status_code == 200
        cd = p.headers.get("content-disposition", "")
        print("CD sel:", cd)
        assert "A%20TESTE%20x%20C%20TESTE" in cd and "B%20TESTE" not in cd
        lst = adm.get(f"{BASE}/orcamentos").json()
        mine = next(x for x in (lst if isinstance(lst, list) else lst.get("items", [])) if x["id"] == o["id"])
        assert len(mine["cenarios"]) == 3


# ---------- 9-11 Escala ----------
D0 = date(2026, 12, 13)  # domingo


def _local(nome, prio, dias, vagas=1):
    r = ST["adm"].post(f"{BASE}/plantao-locais", json={"nome": f"TESTE {nome} {SUF}", "tipo": "avulso", "dias": dias, "prioridade": prio,
                                                       "periodos": [{"nome": "Dia", "inicio": "09:00", "fim": "17:00", "vagas": vagas}]})
    assert r.status_code == 200, r.text
    ST["locais"].append(r.json()["id"])
    return r.json()


def _gerar(locais, ini, fim, part):
    r = ST["adm"].post(f"{BASE}/escalas/gerar", json={"nome": f"TESTE Escala {SUF}", "inicio": ini.isoformat(), "fim": fim.isoformat(),
                                                      "local_ids": [l["id"] for l in locais], "participantes": part})
    assert r.status_code == 200, r.text
    ST["escalas"].append(r.json()["id"])
    return r.json()


class TestEscala:
    def test_prioridade_persistida(self):
        a = _local("EscA", 1, [0, 1, 2, 3, 4, 5, 6], 2)
        b = _local("EscB", 2, [1, 2, 3, 4, 5, 6], 1)
        ST["A"], ST["B"] = a, b
        got = {x["id"]: x for x in ST["adm"].get(f"{BASE}/plantao-locais").json()}
        assert got[a["id"]]["prioridade"] == 1 and got[b["id"]]["prioridade"] == 2

    def test_rotacao_sem_consecutivo(self):
        ids = ST["ids"]
        c = _local("EscC", 5, [0, 1, 2, 3, 4, 5, 6], 1)
        e = _gerar([c], D0, D0 + timedelta(days=5), [ids["ana"], ids["bruno"], ids["carla"]])
        pls = sorted(e["plantoes"], key=lambda p: p["data"])
        seq = [p["corretor_id"] for p in pls]
        assert all(seq[i] != seq[i + 1] for i in range(len(seq) - 1)), seq
        assert e["avisos"][0]["tipo"] == "resumo" and "0 exceções" in e["avisos"][0]["mensagem"]
        mdb.plantoes.delete_many({"escala_id": e["id"]})  # don't let it influence the next scenarios as "externos"

    def test_gerar_dois_locais_sem_duplo_dia(self):
        ids = ST["ids"]
        e = _gerar([ST["A"], ST["B"]], D0, D0 + timedelta(days=6), [ids["ana"], ids["bruno"], ids["carla"]])
        ST["E"] = e
        dia = {}
        for p in e["plantoes"]:
            if p["corretor_id"]:
                dia.setdefault((p["corretor_id"], p["data"]), set()).add(p["local_id"])
        assert all(len(v) == 1 for v in dia.values())
        exc = [a for a in e["avisos"] if a["tipo"] == "excecao_regra"]
        assert e["avisos"][0]["tipo"] == "resumo" and f"com {len(exc)} exceções" in e["avisos"][0]["mensagem"]
        assert len(exc) > 0  # 3 corretores x 3 vagas/dia -> consecutivos inevitáveis

    def test_restricao_hard_e_pendente(self):
        ids, adm, ana = ST["ids"], ST["adm"], ST["ana"]
        r = ana.post(f"{BASE}/escala/restricoes", json={"dias": [3], "motivo": "TESTE faculdade"})
        assert r.status_code == 200 and r.json()["status"] == "pendente"
        rid = r.json()["id"]
        assert ana.post(f"{BASE}/escala/restricoes", json={"dias": [3]}).status_code == 400
        assert adm.post(f"{BASE}/escala/restricoes/{rid}/decidir", json={"aprovar": True}).status_code == 200
        r = ST["ger"].post(f"{BASE}/escala/restricoes", json={"corretor_id": ids["bruno"], "dias": [3]})
        assert r.status_code == 200 and r.json()["status"] == "aprovada"
        c = _local("EscD", 6, [0, 1, 2, 3, 4, 5, 6], 1)
        e = _gerar([c], D0, D0 + timedelta(days=6), [ids["ana"], ids["bruno"]])
        for p in e["plantoes"]:
            if date.fromisoformat(p["data"]).weekday() == 2:  # quarta
                assert p["corretor_id"] is None
        assert any(a["tipo"] == "vaga_sem_corretor" for a in e["avisos"])
        ST["E_restr"] = e

    def test_manual_put_prioridade(self):
        e = ST["E"]
        A, B = ST["A"]["id"], ST["B"]["id"]
        mdb.escala_restricoes.delete_many({"corretor_id": {"$in": [ST["ids"]["ana"], ST["ids"]["bruno"]]}})
        mdb.plantoes.delete_many({"escala_id": ST["E_restr"]["id"]})
        pls = e["plantoes"]
        segunda = (D0 + timedelta(days=1)).isoformat()
        a_day = [p for p in pls if p["data"] == segunda and p["local_id"] == A]
        b_day = [p for p in pls if p["data"] == segunda and p["local_id"] == B][0]
        em_a = a_day[0]["corretor_id"]
        r = ST["adm"].put(f"{BASE}/plantoes/{b_day['id']}", json={"corretor_id": em_a})
        assert r.status_code == 400, r.text
        # B (lower prio) person -> A slot: 409 confirmar_escala, then confirmar=true moves
        em_b = b_day["corretor_id"]
        r = ST["adm"].put(f"{BASE}/plantoes/{a_day[0]['id']}", json={"corretor_id": em_b})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "confirmar_escala", r.text
        r = ST["adm"].put(f"{BASE}/plantoes/{a_day[0]['id']}", json={"corretor_id": em_b, "confirmar": True})
        assert r.status_code == 200, r.text
        assert mdb.plantoes.find_one({"id": b_day["id"]})["corretor_id"] is None

    def test_manual_put_prioridade_horario_diferente(self):
        """Same rule when the lower-priority plantão has non-overlapping hours (isolates the _ocupado block)."""
        e, adm, ids = ST["E"], ST["adm"], ST["ids"]
        f = adm.post(f"{BASE}/plantao-locais", json={"nome": f"TESTE EscF {SUF}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 3,
                                                   "periodos": [{"nome": "Noite", "inicio": "18:00", "fim": "21:00", "vagas": 1}]}).json()
        ST["locais"].append(f["id"])
        dia = (D0 + timedelta(days=4)).isoformat()
        pa = next(p for p in mdb.plantoes.find({"escala_id": e["id"], "local_id": ST["A"]["id"], "data": dia}, {"_id": 0}))
        livre = next(u for u in (ids["ana"], ids["bruno"], ids["carla"]) if not mdb.plantoes.find_one({"escala_id": e["id"], "data": dia, "corretor_id": u, "local_id": ST["A"]["id"]}))
        mdb.plantoes.update_many({"escala_id": e["id"], "data": dia, "corretor_id": livre}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago"}})
        r = adm.post(f"{BASE}/plantoes", json={"escala_id": e["id"], "data": dia, "local_id": f["id"], "periodo_id": f["periodos"][0]["id"], "corretor_id": livre, "confirmar": True})
        assert r.status_code == 200, r.text
        pf = r.json()["id"]
        r = adm.put(f"{BASE}/plantoes/{pa['id']}", json={"corretor_id": livre})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "confirmar_escala", r.text
        r = adm.put(f"{BASE}/plantoes/{pa['id']}", json={"corretor_id": livre, "confirmar": True})
        assert r.status_code == 200, r.text
        assert mdb.plantoes.find_one({"id": pf})["corretor_id"] is None
        assert mdb.notifications.find_one({"user_id": livre, "created_at": {"$gte": T0}, "message": {"$regex": "retirado"}})

    def test_plantao_extra(self):
        e = ST["E"]
        r = ST["adm"].post(f"{BASE}/plantoes", json={"escala_id": e["id"], "data": D0.isoformat(), "local_id": ST["B"]["id"], "periodo_id": ST["B"]["periodos"][0]["id"]})
        assert r.status_code == 409 and r.json()["detail"]["code"] == "confirmar_extra"
        r = ST["adm"].post(f"{BASE}/plantoes", json={"escala_id": e["id"], "data": D0.isoformat(), "local_id": ST["B"]["id"], "periodo_id": ST["B"]["periodos"][0]["id"], "confirmar_extra": True})
        assert r.status_code == 200, r.text

    def test_config_regras_toggle(self):
        c = ST["adm"].get(f"{BASE}/escala/config").json()
        r = ST["adm"].put(f"{BASE}/escala/config", json={**c, "regra_consecutivo": False, "regra_dupla": False})
        assert r.status_code == 200 and r.json()["regra_consecutivo"] is False and r.json()["regra_dupla"] is False
        ST["adm"].put(f"{BASE}/escala/config", json=c)

    def test_conflitos(self):
        e = ST["E"]
        ana = ST["ids"]["ana"]
        hoje = date.today().isoformat()
        assert ST["ana"].get(f"{BASE}/escala/conflitos").status_code == 403
        # pre-check real data has no conflicts that verificar would mutate
        grupos = {}
        for p in mdb.plantoes.find({"data": {"$gte": hoje}, "corretor_id": {"$ne": None}, "escala_id": {"$nin": ST["escalas"]}}, {"_id": 0}):
            grupos.setdefault((p["corretor_id"], p["data"]), set()).add(p["local_id"])
        if any(len(v) > 1 for v in grupos.values()):
            pytest.skip("Real data has same-day conflicts; skipping verificar to avoid mutating real escalas")
        pa = next(p for p in e["plantoes"] if p["local_id"] == ST["A"]["id"] and p["data"] == (D0 + timedelta(days=2)).isoformat())
        uid = mdb.plantoes.find_one({"id": pa["id"]})["corretor_id"]
        pb = next(p for p in e["plantoes"] if p["local_id"] == ST["B"]["id"] and p["data"] == pa["data"])
        mdb.plantoes.update_one({"id": pb["id"]}, {"$set": {"corretor_id": uid, "corretor_nome": "TESTE dup", "status": "escalado"}})
        r = ST["adm"].post(f"{BASE}/escala/conflitos/verificar")
        assert r.status_code == 200 and r.json()["encontrados"] >= 1
        assert mdb.plantoes.find_one({"id": pb["id"]})["corretor_id"] is None
        lst = ST["adm"].get(f"{BASE}/escala/conflitos").json()
        cf = next(x for x in lst if x["corretor_id"] == uid and x["data"] == pa["data"])
        assert cf["tipo"] == "duas_escalas"
        r = ST["adm"].post(f"{BASE}/escala/conflitos/{cf['id']}/resolver", json={"manter_plantao_id": pa["id"]})
        assert r.status_code == 200
        # escala PUBLICADA: só mostra a prévia; aplica após confirmação do gerente
        mdb.escalas.update_one({"id": e["id"]}, {"$set": {"status": "publicada"}})
        try:
            pa2 = next(p for p in e["plantoes"] if p["local_id"] == ST["A"]["id"] and p["data"] == (D0 + timedelta(days=3)).isoformat())
            uid2 = mdb.plantoes.find_one({"id": pa2["id"]})["corretor_id"]
            pb2 = next(p for p in e["plantoes"] if p["local_id"] == ST["B"]["id"] and p["data"] == pa2["data"])
            mdb.plantoes.update_one({"id": pb2["id"]}, {"$set": {"corretor_id": uid2, "corretor_nome": "TESTE dup2", "status": "escalado"}})
            r = ST["adm"].post(f"{BASE}/escala/conflitos/verificar", json={})
            assert r.status_code == 200 and r.json()["precisa_confirmar"] is True, r.text
            assert any(x["plantao_id"] == pb2["id"] for x in r.json()["previa"])
            assert mdb.plantoes.find_one({"id": pb2["id"]})["corretor_id"] == uid2
            r = ST["adm"].post(f"{BASE}/escala/conflitos/verificar", json={"confirmar": True})
            assert r.status_code == 200 and r.json()["precisa_confirmar"] is False
            assert mdb.plantoes.find_one({"id": pb2["id"]})["corretor_id"] is None
        finally:
            mdb.escalas.update_one({"id": e["id"]}, {"$set": {"status": "rascunho"}})


# ---------- 4 Autocadastro ----------
class TestAutocadastro:
    def test_rg_orgao_uf_e_pendentes(self):
        adm = ST["adm"]
        r = adm.post(f"{BASE}/autocadastros", json={"nome": f"TESTE Auto {SUF}", "telefone": "61991112222"})
        assert r.status_code == 200, r.text
        ST["autos"].append(r.json()["id"])
        tok = mdb.autocadastros.find_one({"id": r.json()["id"]})["token"]
        ST["auto_tok"] = tok
        assert requests.get(f"{BASE}/public/autocadastro/{tok}").status_code == 200
        time.sleep(6)
        dados = {"nome": f"TESTE Auto {SUF}", "doc_numero": cpf_ok(), "data_nascimento": "1990-05-05", "whatsapp": "61991112222", "estado_civil": "Solteiro(a)",
                 "doc_tipo": "RG", "rg": "1234567"}
        r = requests.post(f"{BASE}/public/autocadastro/{tok}", json={"dados": {**dados, "doc_numero": "11111111111"}, "aceite_lgpd": True})
        assert r.status_code == 400 and "CPF" in r.json()["detail"]
        r = requests.post(f"{BASE}/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True})
        assert r.status_code == 400 and "Informe o órgão emissor e a UF" in r.json()["detail"]
        r = requests.post(f"{BASE}/public/autocadastro/{tok}", json={"dados": {**dados, "orgao_expedidor": "ssp", "rg_uf": "df", "whatsapp": "6199"}, "aceite_lgpd": True})
        assert r.status_code == 400 and "Telefone inválido" in r.json()["detail"]
        r = requests.post(f"{BASE}/public/autocadastro/{tok}", json={"dados": {**dados, "orgao_expedidor": "ssp", "rg_uf": "df"}, "aceite_lgpd": True,
                                                                    "docs_pendentes": ["Comprovante de residência"]})
        assert r.status_code == 200, r.text
        assert mdb.autocadastros.find_one({"token": tok})["dados"]["whatsapp"] == "+5561991112222"
        a = mdb.autocadastros.find_one({"token": tok})
        assert a["dados"]["orgao_expedidor"] == "SSP/DF" and a["docs_pendentes"] == ["Comprovante de residência"]
        assert mdb.notifications.find_one({"event": "autocadastro.docs_pendentes", "created_at": {"$gte": T0}, "title": {"$regex": "Documentação pendente"}})
        r = adm.post(f"{BASE}/autocadastros/{a['id']}/validar", json={"dados": a["dados"]})
        assert r.status_code == 200, r.text
        pid = r.json()["pessoa_id"]
        ST["people"].append(pid)
        pe = mdb.people.find_one({"id": pid})
        assert pe["documentacao_pendente"] == ["Comprovante de residência"] and pe["whatsapp"] == "61991112222"
