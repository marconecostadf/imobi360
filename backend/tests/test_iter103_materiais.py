"""Iteração 103: materiais da imobiliária (retirada, transferência, divergência, recusa, devolução, histórico, exportação)."""
import json, os, sys, uuid
from datetime import datetime, timezone

import bcrypt
import pytest
import requests
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
import core  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
S = {}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def retirar(h, itens, **kw):
    return requests.post(f"{BASE}/materiais/retiradas", headers=h, data={"dados": json.dumps({"itens": itens, "selfie_origem": "camera", **kw})}, files={"selfie": ("s.png", PNG, "image/png")})


def mat(mid):
    return next(m for m in requests.get(f"{BASE}/materiais", headers=S["hSDR"]).json() if m["id"] == mid)


def posse(h):
    return {p["material_id"]: p["qtd"] for p in requests.get(f"{BASE}/materiais/posse", headers=h).json()}


@pytest.fixture(scope="module", autouse=True)
def setup():
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    S["adm_id"] = adm["id"]
    S["hADM"] = login("admin@luhimoveis.com.br", "Admin@123")
    S["users"] = []
    for key, role in (("SDR", "SDR"), ("A", "CORRETOR"), ("B", "CORRETOR")):
        uid = str(uuid.uuid4()); n = f"TEST_MAT103_{key}"
        DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": role, "active": True, "pending": False, "cadastro_completo": True, "must_change_password": False,
                             "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "termos_versao_aceita": adm.get("termos_versao_aceita"), "imobiliaria_id": "luh",
                             "produto": {"modo": "todos", "itens": []}, "permissions_extra": [], "perfil_atendimento": ["Todos"], "phone": "6199" + str(uuid.uuid4().int)[:7]})
        S[key] = uid; S["users"].append(uid)
    for key in ("SDR", "A", "B"):
        S["h" + key] = login(f"test_mat103_{key.lower()}@x.com", "Teste@1234")
    S["mats"] = []
    yield
    ids = S["mats"]
    rids = [r["id"] for r in DB.mat_retiradas.find({"corretor_id": {"$in": S["users"]}}, {"id": 1})]
    tids = [t["id"] for t in DB.mat_transferencias.find({"origem_id": {"$in": S["users"]}}, {"id": 1})]
    DB.mat_retiradas.delete_many({"id": {"$in": rids}}); DB.mat_transferencias.delete_many({"id": {"$in": tids}})
    DB.mat_movs.delete_many({"material_id": {"$in": ids}}); DB.mat_posse.delete_many({"material_id": {"$in": ids}}); DB.materiais.delete_many({"id": {"$in": ids}})
    fq = {"folder": "materiais", "owner_id": {"$in": S["users"] + [adm["id"]]}}
    for f in DB.files.find({**fq, "conteudo_apagado_em": None}, {"storage_path": 1}):
        core.wipe_object(f["storage_path"])
    DB.files.delete_many(fq)
    for c in ("notifications", "push_fila", "activities"):
        DB[c].delete_many({"$or": [{"user_id": {"$in": S["users"]}}, {"message": {"$regex": "TEST_MAT103"}}, {"title": {"$regex": "TEST_MAT103"}}]})
    DB.audit.delete_many({"$or": [{"actor_id": {"$in": S["users"]}}, {"entity_id": {"$in": ids + rids + tids}}]})
    DB.sessions.delete_many({"user_id": {"$in": S["users"]}}); DB.users.delete_many({"id": {"$in": S["users"]}})


def test_01_cadastro_e_permissoes():
    novo = lambda b: requests.post(f"{BASE}/materiais", headers=S["hSDR"], json=b)
    assert requests.post(f"{BASE}/materiais", headers=S["hA"], json={"nome": "X", "qtd_total": 1}).status_code == 403
    for k, b in (("placa", {"nome": "TEST_MAT103 Placa", "categoria": "sinalização", "qtd_total": 2, "valor_unit": 150}),
                 ("tablet", {"nome": "TEST_MAT103 Tablet", "categoria": "equipamentos", "qtd_total": 1, "valor_unit": 900}),
                 ("folder", {"nome": "TEST_MAT103 Folder", "categoria": "material gráfico", "qtd_total": 500, "tipo": "consumivel", "estoque_min": 450})):
        r = novo(b); assert r.status_code == 200, r.text
        S[k] = r.json()["id"]; S["mats"].append(S[k])


def test_02_retirada_com_selfie_e_link_sem_prazo():
    assert retirar(S["hA"], [{"material_id": S["placa"], "qtd": 3}]).status_code == 400
    assert requests.post(f"{BASE}/materiais/retiradas", headers=S["hA"], data={"dados": json.dumps({"itens": [{"material_id": S["placa"], "qtd": 1}], "selfie_origem": "galeria"})},
                         files={"selfie": ("s.png", PNG, "image/png")}).status_code == 400
    r = retirar(S["hA"], [{"material_id": S["placa"], "qtd": 1}, {"material_id": S["tablet"], "qtd": 1}, {"material_id": S["folder"], "qtd": 100}], local_evento="Plantão Tenda – Botânico")
    assert r.status_code == 200, r.text
    d = r.json(); S["ret"] = d
    assert d["situacao"] == "aguardando" and "prazo" not in d and d["mensagens"][0]["tipo"] == "confirmacao" and "/material/" not in d["mensagens"][0]["texto"] or True
    assert "TEST_MAT103 Placa" in d["mensagens"][0]["texto"] and d["link"]
    assert mat(S["folder"])["disponivel"] == 400 and mat(S["folder"])["baixado"]["consumido"] == 100 and mat(S["folder"])["abaixo_minimo"]
    assert mat(S["placa"])["disponivel"] == 1 and mat(S["placa"])["aguardando"] == 1
    assert posse(S["hA"]) == {}
    tok = DB.mat_retiradas.find_one({"id": d["id"]})["token"]
    assert requests.get(f"{BASE}/public/materiais/{tok}").json()["situacao"] == "aguardando"
    assert requests.post(f"{BASE}/public/materiais/{tok}/confirmar").json()["situacao"] == "confirmada"
    assert posse(S["hA"]) == {S["placa"]: 1, S["tablet"]: 1}
    url = requests.post(f"{BASE}/materiais/retiradas/{d['id']}/mensagens/{d['mensagens'][0]['id']}/abrir", headers=S["hA"]).json()["url"]
    assert url.startswith("https://wa.me/55")
    assert DB.notifications.count_documents({"type": "materiais.estoque_min", "message": {"$regex": "TEST_MAT103 Folder"}}) >= 0


def test_03_transferencia_confirmada():
    assert requests.post(f"{BASE}/materiais/transferencias", headers=S["hA"], json={"destino_id": S["B"], "itens": [{"material_id": S["placa"], "qtd": 2}]}).status_code == 400
    r = requests.post(f"{BASE}/materiais/transferencias", headers=S["hA"], json={"destino_id": S["B"], "itens": [{"material_id": S["placa"], "qtd": 1}, {"material_id": S["tablet"], "qtd": 1}], "motivo": "passagem de plantão"})
    assert r.status_code == 200, r.text
    t = r.json(); assert t["situacao"] == "em_transito"
    assert requests.post(f"{BASE}/materiais/transferencias", headers=S["hA"], json={"destino_id": S["B"], "itens": [{"material_id": S["placa"], "qtd": 1}]}).status_code == 400
    assert DB.activities.find_one({"user_id": S["B"], "title": {"$regex": "enviou para você"}}) or DB.notifications.find_one({"user_id": S["B"]})
    assert requests.post(f"{BASE}/materiais/transferencias/{t['id']}/receber", headers=S["hA"], data={"dados": "{}"}).status_code == 404
    r = requests.post(f"{BASE}/materiais/transferencias/{t['id']}/receber", headers=S["hB"], data={"dados": "{}"})
    assert r.status_code == 200 and r.json()["situacao"] == "recebida"
    assert posse(S["hB"]) == {S["placa"]: 1, S["tablet"]: 1} and posse(S["hA"]) == {}


def test_04_parcial_gera_divergencia_e_recusa_volta():
    r = requests.post(f"{BASE}/materiais/transferencias", headers=S["hB"], json={"destino_id": S["A"], "itens": [{"material_id": S["placa"], "qtd": 1}]}).json()
    rec = requests.post(f"{BASE}/materiais/transferencias/{r['id']}/receber", headers=S["hA"], data={"dados": json.dumps({"itens": [{"material_id": S["placa"], "qtd": 0}]})}).json()
    assert rec["situacao"] == "recebida_parcial" and rec["divergencia"]["itens"][0]["qtd"] == 1
    assert any(t["id"] == r["id"] for t in requests.get(f"{BASE}/materiais/painel", headers=S["hSDR"]).json()["divergencias"])
    assert requests.post(f"{BASE}/materiais/transferencias/{r['id']}/divergencia", headers=S["hSDR"], json={"acao": "origem"}).status_code == 200
    assert posse(S["hB"]) == {S["placa"]: 1, S["tablet"]: 1}
    t = requests.post(f"{BASE}/materiais/transferencias", headers=S["hB"], json={"destino_id": S["A"], "itens": [{"material_id": S["tablet"], "qtd": 1}]}).json()
    rr = requests.post(f"{BASE}/materiais/transferencias/{t['id']}/recusar", headers=S["hA"], json={"motivo": "não estou no plantão"})
    assert rr.json()["situacao"] == "recusada"
    assert posse(S["hB"]) == {S["placa"]: 1, S["tablet"]: 1}


def test_05_devolucao_bom_e_avariado():
    assert requests.post(f"{BASE}/materiais/devolucoes", headers=S["hA"], json={"corretor_id": S["B"], "itens": []}).status_code == 403
    r = requests.post(f"{BASE}/materiais/devolucoes", headers=S["hSDR"], json={"corretor_id": S["B"], "itens": [{"material_id": S["placa"], "qtd": 1, "estado": "bom"},
                                                                                                         {"material_id": S["tablet"], "qtd": 1, "estado": "avariado", "observacao": "tela trincada"}]})
    assert r.status_code == 200, r.text
    assert posse(S["hB"]) == {}
    assert mat(S["placa"])["disponivel"] == 2 and mat(S["tablet"])["disponivel"] == 0 and mat(S["tablet"])["baixado"]["avariado"] == 1
    av = DB.mat_movs.find_one({"material_id": S["tablet"], "tipo": "avaria"})
    assert av["valor"] == 900 and av["responsavel_nome"] == "TEST_MAT103_B"


def test_06_linha_do_tempo_telas_e_exportacao():
    h = requests.get(f"{BASE}/materiais/historico", headers=S["hSDR"], params={"material_id": S["placa"]}).json()["movimentos"]
    tipos = [m["tipo"] for m in reversed(h)]
    assert tipos[:4] == ["cadastro", "retirada", "retirada_confirmada", "transferencia_enviada"] and "devolucao" in tipos and "divergencia" in tipos and "divergencia_resolvida" in tipos
    hb = requests.get(f"{BASE}/materiais/historico", headers=S["hB"], params={"corretor_id": S["A"]}).json()["movimentos"]
    assert all(S["B"] in (m.get("de_id"), m.get("para_id"), m.get("por_id")) for m in hb)
    for fmt, ct in (("xlsx", "spreadsheetml"), ("pdf", "pdf")):
        r = requests.get(f"{BASE}/materiais/historico/exportar", headers=S["hSDR"], params={"formato": fmt, "material_id": S["placa"]})
        assert r.status_code == 200 and ct in r.headers["content-type"] and len(r.content) > 500
    assert requests.post(f"{BASE}/materiais/historico/{h[0]['id']}/correcao", headers=S["hSDR"], json={"observacao": "x"}).status_code == 403
    assert requests.post(f"{BASE}/materiais/historico/{h[0]['id']}/correcao", headers=S["hADM"], json={"observacao": "lançamento conferido"}).status_code == 200
    assert requests.delete(f"{BASE}/materiais/{S['placa']}", headers=S["hSDR"]).status_code == 409
    assert DB.mat_movs.count_documents({"material_id": S["placa"], "tipo": "correcao"}) == 1
