"""Iter64 – v1.0.13 Painel da Roleta em Fila/Caixinhas: kanban, ordem arrastável, incluir/retirar/devolver, nova rodada
(ordem padrão x manter_ordem), aleatória, versão/hash, prefs, minha posição e permissões. Run: pytest tests/test_iter64_roleta_ordem.py -n 0"""
import os
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
load_dotenv("/app/frontend/.env")
from core import hash_password  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
T0 = datetime.now(timezone.utc).isoformat()
PW = "Teste@123"
ST = {"users": [], "roletas": [], "leads": []}
PROD = mdb.loteamentos.find_one({"nome": {"$regex": "Vale do Sol"}}, {"_id": 0, "id": 1, "nome": 1}) or mdb.loteamentos.find_one({}, {"_id": 0, "id": 1, "nome": 1})


def login(email, pw=PW):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


def mk_user(key, role):
    uid = str(uuid.uuid4())
    mdb.users.insert_one({"id": uid, "email": f"test_ro_{key}_{SUF}@x.com", "name": f"TEST_RO {key.upper()} {SUF}", "role": role, "imobiliaria_id": "luh", "active": True, "pending": False,
                          "cadastro_completo": True, "must_change_password": False, "password_hash": hash_password(PW), "superior_id": None,
                          "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": T0})
    ST["users"].append(uid)
    return uid


def roleta_body(nome, membros, **kw):
    return {"nome": nome, "produto_id": PROD["id"], "membros": [{"user_id": u} for u in membros], "qtd_padrao": 1, "dias": [0, 1, 2, 3, 4, 5, 6],
            "hora_ini": "00:00", "hora_fim": "23:59", "status": "ativa", "confirmar_excecao": True, **kw}


def mk_roleta(adm, nome, membros, **kw):
    r = adm.post(f"{BASE}/roletas", json=roleta_body(nome, membros, **kw))
    assert r.status_code == 200, r.text
    ST["roletas"].append(r.json()["id"])
    return r.json()["id"]


def send_lead(adm, rid):
    lid = str(uuid.uuid4())
    mdb.leads.insert_one({"id": lid, "nome": f"TEST_RO LEAD {SUF} {len(ST['leads'])}", "telefone": "119" + uuid.uuid4().hex[:8].translate(str.maketrans("abcdef", "123456")),
                          "email": "", "produto": PROD, "imobiliaria_id": "luh", "status": "novo", "corretor_id": None, "oferta": None, "historico": [], "passagens": [], "created_at": T0})
    ST["leads"].append(lid)
    r = adm.post(f"{BASE}/leads/{lid}/roleta", json={"roleta_id": rid})
    assert r.status_code == 200, r.text
    return (mdb.leads.find_one({"id": lid}, {"_id": 0, "oferta": 1}).get("oferta") or {}).get("corretor_id")


def kb(s, rid):
    r = s.get(f"{BASE}/roletas/{rid}/kanban")
    assert r.status_code == 200, r.text
    return r.json()


def ids(k, col):
    return [c["user_id"] for c in k["colunas"][col]]


@pytest.fixture(scope="module", autouse=True)
def setup():
    ST["c"] = [mk_user(f"c{i}", "CORRETOR") for i in range(1, 5)]
    ST["sdr_id"] = mk_user("sdr", "SDR")
    ST["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    ST["sdr"] = login(f"test_ro_sdr_{SUF}@x.com")
    ST["c3s"] = login(f"test_ro_c3_{SUF}@x.com")
    ST["rid"] = mk_roleta(ST["adm"], f"TEST_RO Seq {SUF}", ST["c"])
    yield
    mdb.roletas.delete_many({"id": {"$in": ST["roletas"]}})
    mdb.leads.delete_many({"id": {"$in": ST["leads"]}})
    for c in ("sessions", "push_fila", "sessoes_hist", "notifications"):
        mdb[c].delete_many({"user_id": {"$in": ST["users"]}})
    mdb.notifications.delete_many({"created_at": {"$gte": T0}, "message": {"$regex": f"TEST_RO.*{SUF}"}})
    mdb.users.delete_many({"id": {"$in": ST["users"]}})


CARD_FIELDS = {"user_id", "nome", "photo_id", "posicao", "rodada", "recebeu_rodada", "ultimo_lead_em", "recebidos_turno", "recebidos_dia", "origem", "turno",
               "escala", "produtos", "notificacoes", "participando", "leads_abertos", "motivo"}


# ---------- kanban structure ----------
class TestKanban:
    def test_structure(self):
        k = kb(ST["adm"], ST["rid"])
        c = ST["c"]
        assert set(k["colunas"]) == {"proximo", "fila", "recebeu", "fora"}
        assert k["forma"] == "sequencial" and k["manter_ordem"] is False and "versao" in k
        assert ids(k, "proximo") == [c[0]] and ids(k, "fila") == c[1:]
        card = k["colunas"]["proximo"][0]
        assert CARD_FIELDS <= set(card), CARD_FIELDS - set(card)
        assert card["posicao"] == 1 and k["colunas"]["fila"][2]["posicao"] == 4 and card["recebeu_rodada"] is False

    def test_versao_endpoint(self):
        r = ST["adm"].get(f"{BASE}/roletas/{ST['rid']}/kanban/versao")
        assert r.status_code == 200 and "hash" in r.json() and "versao" in r.json()
        ST["h0"] = r.json()["hash"]


# ---------- ordem, devolver, retirar/incluir, nova rodada ----------
class TestOrdemFluxo:
    def test_move_4th_to_1st(self):
        c, rid = ST["c"], ST["rid"]
        r = ST["adm"].post(f"{BASE}/roletas/{rid}/ordem", json={"ordem": [c[3], c[0], c[1], c[2]]})
        assert r.status_code == 200, r.text
        assert r.json()["versao"]["n"] >= 1 and r.json()["versao"]["por_id"]
        k = kb(ST["adm"], rid)
        assert ids(k, "proximo") == [c[3]] and ids(k, "fila") == [c[0], c[1], c[2]]
        assert [x["posicao"] for x in k["colunas"]["fila"]] == [2, 3, 4]
        hist = mdb.roletas.find_one({"id": rid}, {"historico": 1})["historico"]
        assert any("Ordem de atendimento alterada. Antes:" in h["descricao"] and "→ Nova:" in h["descricao"] for h in hist)
        v = ST["adm"].get(f"{BASE}/roletas/{rid}/kanban/versao").json()
        assert v["hash"] != ST["h0"] and v["versao"]["por"]

    def test_lead_goes_to_moved(self):
        assert send_lead(ST["adm"], ST["rid"]) == ST["c"][3]
        k = kb(ST["adm"], ST["rid"])
        assert ST["c"][3] in ids(k, "recebeu")
        card = next(x for x in k["colunas"]["recebeu"] if x["user_id"] == ST["c"][3])
        assert card["recebeu_rodada"] is True and card["recebidos_dia"] == 1 and card["ultimo_lead_em"]
        assert ids(k, "proximo") == [ST["c"][0]]

    def test_devolver(self):
        c, rid, adm = ST["c"], ST["rid"], ST["adm"]
        r = adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": c[0], "acao": "devolver"})
        assert r.status_code == 400
        r = adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": c[3], "acao": "devolver"})
        assert r.status_code == 200, r.text
        k = kb(adm, rid)
        assert c[3] in ids(k, "proximo") + ids(k, "fila") and c[3] not in ids(k, "recebeu")
        assert any("Vez devolvida" in h["descricao"] for h in mdb.roletas.find_one({"id": rid}, {"historico": 1})["historico"])
        assert send_lead(adm, rid) == c[3]

    def test_retirar_incluir(self):
        c, rid, adm = ST["c"], ST["rid"], ST["adm"]
        r = adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": c[1], "acao": "retirar", "motivo": "Consulta médica"})
        assert r.status_code == 200, r.text
        k = kb(adm, rid)
        fora = next(x for x in k["colunas"]["fora"] if x["user_id"] == c[1])
        assert "Consulta médica" in (fora["motivo"] or "")
        assert send_lead(adm, rid) == c[0]
        assert send_lead(adm, rid) == c[2]  # c2 retirado não recebe
        r = adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": c[1], "acao": "incluir"})
        assert r.status_code == 200, r.text
        k = kb(adm, rid)
        assert ids(k, "proximo") == [c[1]] and not k["colunas"]["fora"]
        hist = " | ".join(h["descricao"] for h in mdb.roletas.find_one({"id": rid}, {"historico": 1})["historico"])
        assert "retirado(a) do turno" in hist and "incluído(a) no turno" in hist
        assert send_lead(adm, rid) == c[1]

    def test_nova_rodada_volta_ordem_padrao(self):
        c, rid, adm = ST["c"], ST["rid"], ST["adm"]
        assert send_lead(adm, rid) == c[0]  # nova rodada: ordem padrão c1,c2,c3,c4
        k = kb(adm, rid)
        assert k["rodada"] == 2
        assert ids(k, "proximo") + ids(k, "fila") == [c[1], c[2], c[3]]
        assert any("voltou à ordem padrão" in h["descricao"] for h in mdb.roletas.find_one({"id": rid}, {"historico": 1})["historico"])

    def test_acao_invalida_e_nao_membro(self):
        adm, rid = ST["adm"], ST["rid"]
        assert adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["c"][0], "acao": "xpto"}).status_code == 400
        assert adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["sdr_id"], "acao": "retirar"}).status_code == 400


# ---------- manter_ordem ----------
class TestManterOrdem:
    def _ciclo(self, manter):
        a, b = ST["c"][0], ST["c"][1]
        adm = ST["adm"]
        rid = mk_roleta(adm, f"TEST_RO Manter{int(manter)} {SUF}", [a, b])
        if manter:
            r = adm.put(f"{BASE}/roletas/{rid}", json=roleta_body(f"TEST_RO Manter1 {SUF}", [a, b], manter_ordem=True))
            assert r.status_code == 200, r.text
            assert kb(adm, rid)["manter_ordem"] is True
        assert adm.post(f"{BASE}/roletas/{rid}/ordem", json={"ordem": [b, a]}).status_code == 200
        assert send_lead(adm, rid) == b
        assert send_lead(adm, rid) == a
        return send_lead(adm, rid)

    def test_sem_manter_volta(self):
        assert self._ciclo(False) == ST["c"][0]

    def test_com_manter_mantem(self):
        assert self._ciclo(True) == ST["c"][1]


# ---------- aleatória ----------
class TestAleatoria:
    def test_aleatoria(self):
        adm = ST["adm"]
        rid = mk_roleta(adm, f"TEST_RO Aleat {SUF}", ST["c"][:3], forma="aleatoria")
        k = kb(adm, rid)
        assert k["forma"] == "aleatoria" and not k["colunas"]["proximo"] and len(k["colunas"]["fila"]) == 3
        assert all(x["posicao"] is None for x in k["colunas"]["fila"])
        assert adm.post(f"{BASE}/roletas/{rid}/ordem", json={"ordem": ST["c"][:3][::-1]}).status_code == 400
        assert adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["c"][0], "acao": "retirar"}).status_code == 200


# ---------- prefs, minha posição, permissões ----------
class TestPrefsPermsPosicao:
    def test_prefs_roleta(self):
        s = ST["sdr"]
        assert s.put(f"{BASE}/me/prefs/roleta", json={"view": "caixinhas"}).status_code == 200
        assert s.get(f"{BASE}/me/prefs/roleta").json() == {"view": "caixinhas"}
        assert s.put(f"{BASE}/me/prefs/roleta", json={"view": "fila"}).json() == {"view": "fila"}

    def test_corretor_403(self):
        s, rid = ST["c3s"], ST["rid"]
        assert s.get(f"{BASE}/roletas/{rid}/kanban").status_code == 403
        assert s.get(f"{BASE}/roletas/{rid}/kanban/versao").status_code == 403
        assert s.post(f"{BASE}/roletas/{rid}/ordem", json={"ordem": []}).status_code == 403
        assert s.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["c"][2], "acao": "retirar"}).status_code == 403

    def test_sdr_allowed(self):
        s, rid = ST["sdr"], ST["rid"]
        k = kb(s, rid)
        cur = ids(k, "proximo") + ids(k, "fila")
        r = s.post(f"{BASE}/roletas/{rid}/ordem", json={"ordem": cur[::-1]})
        assert r.status_code == 200, r.text
        assert (ids(kb(s, rid), "proximo") + ids(kb(s, rid), "fila")) == cur[::-1]

    def test_minha_posicao(self):
        r = ST["c3s"].get(f"{BASE}/roletas-minha-posicao")
        assert r.status_code == 200, r.text
        d = {x["roleta"]: x for x in r.json()}
        x = d[f"TEST_RO Seq {SUF}"]
        assert set(x) >= {"roleta", "posicao", "aleatoria", "recebeu_rodada"}
        k = kb(ST["adm"], ST["rid"])
        pos = {c["user_id"]: c["posicao"] for c in k["colunas"]["proximo"] + k["colunas"]["fila"]}
        assert x["posicao"] == pos.get(ST["c"][2])
        assert d[f"TEST_RO Aleat {SUF}"]["aleatoria"] is True and d[f"TEST_RO Aleat {SUF}"]["posicao"] is None

    def test_minha_posicao_retirado(self):
        """Corretor retirado do turno não deve ver 'já recebeu nesta rodada'."""
        adm, rid = ST["adm"], ST["rid"]
        assert adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["c"][2], "acao": "retirar"}).status_code == 200
        d = {x["roleta"]: x for x in ST["c3s"].get(f"{BASE}/roletas-minha-posicao").json()}
        x = d.get(f"TEST_RO Seq {SUF}")
        adm.post(f"{BASE}/roletas/{rid}/fila/acao", json={"user_id": ST["c"][2], "acao": "incluir"})
        assert x is None or x["recebeu_rodada"] is False, f"retirado aparece como recebeu: {x}"
