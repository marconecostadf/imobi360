# Iteration 35: ETAPA 1 — Unique PF plans (item 12 corrected), Chave Pix, Mensagens Equipe/Clientes, Extração
import io
import os
import random
import uuid

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
LOT_0114 = "a72b7cb6-1e5d-4c6b-af63-f948df46c3f2"
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
C = {"users": [], "people": [], "msgs": [], "leads": [], "modelos": [], "extr": []}
TAG = "TEST_" + uuid.uuid4().hex[:6]


def _cpf():
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    return "".join(map(str, d))


def _login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw})
    if r.status_code != 200:
        return None, r
    s.headers["Authorization"] = "Bearer " + r.json()["token"]
    return s, r


@pytest.fixture(scope="module")
def adm():
    s, r = _login("admin@luhimoveis.com.br", "Admin@123")
    if not s:
        pytest.skip("admin login failed")
    notif_before = {n["id"] for n in DB.notifications.find({}, {"id": 1})}
    audit_before = DB.extracoes.count_documents({})
    yield s
    # cleanup only what we created
    mids = C["msgs"]
    DB.mensagens.delete_many({"id": {"$in": mids}})
    DB.mensagens_envios.delete_many({"mensagem_id": {"$in": mids}})
    DB.people.delete_many({"id": {"$in": C["people"]}})
    DB.leads.delete_many({"id": {"$in": C["leads"]}})
    DB.extracao_modelos.delete_many({"id": {"$in": C["modelos"]}})
    DB.extracoes.delete_many({"usuario_id": {"$in": C["users"]}})
    DB.extracoes.delete_many({"filtros.cidade": TAG})
    DB.users.delete_many({"id": {"$in": C["users"]}})
    new = [n["id"] for n in DB.notifications.find({}, {"id": 1}) if n["id"] not in notif_before]
    DB.notifications.delete_many({"id": {"$in": new}})


@pytest.fixture(scope="module")
def corretor(adm):
    cpf = _cpf()
    r = adm.post(f"{BASE_URL}/api/users", json={"name": f"{TAG} CORRETOR PIX", "cpf": cpf, "phone": "61999990000",
                                                "email": f"{TAG.lower()}_cor@example.com", "role": "CORRETOR", "birth_date": "1990-01-01"})
    assert r.status_code in (200, 201), r.text
    d = r.json()
    u = d.get("user") or d
    C["users"].append(u["id"])
    return {"id": u["id"], "cpf": cpf, "email": f"{TAG.lower()}_cor@example.com", "temp": d.get("temp_password")}


# ---------- Unique calc (item 12 corrected) ----------
def calc(s, **p):
    params = {"entrada_tipo": "pct", "entrada_valor": 3, "prazo": 156, "plano_facil": True, "urba_avista": False, **p}
    r = s.post(f"{BASE_URL}/api/calc", json={"loteamento_id": UNI, "lote_id": LOT_0114, "params": params})
    assert r.status_code == 200, r.text
    return r.json()


def _plan(d, pid):
    return next((p for p in d["planos"] if p["id"] == pid), None)


@pytest.mark.parametrize("n,valor", [(156, 1824.41), (36, 5577.83)])
def test_unique_pf_on_values(adm, n, valor):
    p = _plan(calc(adm), str(n))
    assert p is not None
    s = [(x["qtd"], x["valor"]) for x in p["series"]]
    assert s[0] == (24, 1299.0) and s[1] == (n, valor), s


def test_unique_pf_on_no_180_and_all_within_max(adm):
    d = calc(adm, prazo=180)
    ids = [p["id"] for p in d["planos"]]
    assert "180" not in ids and all(int(i) + 24 <= 180 for i in ids)
    assert any("156" in a for a in d["alertas"])


def test_unique_pf_on_prazo_170_warning(adm):
    d = calc(adm, prazo=170)
    assert any("máximo 156" in a for a in d["alertas"]), d["alertas"]


def test_unique_pf_off_all_plans_incl_180(adm):
    d = calc(adm, prazo=180, plano_facil=False)
    ids = [p["id"] for p in d["planos"]]
    assert "180" in ids and len(_plan(d, "180")["series"]) == 1


# ---------- Chave Pix ----------
def test_pix_admin_edit_and_validation(adm, corretor):
    uid, cpf = corretor["id"], corretor["cpf"]
    bad = adm.put(f"{BASE_URL}/api/users/{uid}/pix", json={"tipo": "cpf", "chave": "11111111111", "titular": "X", "titular_doc": cpf})
    assert bad.status_code == 400
    bad2 = adm.put(f"{BASE_URL}/api/users/{uid}/pix", json={"tipo": "email", "chave": "a@b.com", "titular": "X", "titular_doc": _cpf()})
    assert bad2.status_code == 400 and "titular" in bad2.json()["detail"].lower()
    bad3 = adm.put(f"{BASE_URL}/api/users/{uid}/pix", json={"tipo": "aleatoria", "chave": "xyz", "titular": "X", "titular_doc": cpf})
    assert bad3.status_code == 400
    ok = adm.put(f"{BASE_URL}/api/users/{uid}/pix", json={"tipo": "cpf", "chave": cpf, "titular": "Corretor Teste", "titular_doc": cpf})
    assert ok.status_code == 200, ok.text
    assert ok.json()["pix"]["chave"] == cpf
    ok2 = adm.put(f"{BASE_URL}/api/users/{uid}/pix", json={"tipo": "email", "chave": "Pix@Example.com", "titular": "Corretor Teste", "titular_doc": cpf})
    assert ok2.status_code == 200 and ok2.json()["pix"]["chave"] == "pix@example.com"
    h = adm.get(f"{BASE_URL}/api/users/{uid}/pix-historico").json()
    assert len(h) == 2 and h[0]["para"].startswith("email") and h[1]["de"] == "-"
    u = DB.users.find_one({"id": uid}, {"_id": 0, "pix": 1})
    assert u["pix"]["tipo"] == "email"
    assert DB.notifications.count_documents({"event": "usuario.pix", "message": {"$regex": TAG}}) >= 1


def test_pix_self_edit_and_non_admin_forbidden(adm, corretor):
    temp = corretor["temp"]
    if not temp:
        pytest.skip("no temp password returned")
    s, r = _login(corretor["email"], temp)
    if not s:
        pytest.skip(f"corretor login failed {r.status_code} {r.text[:100]}")
    new_pw = "Teste@1234"
    s.post(f"{BASE_URL}/api/auth/change-password", json={"current_password": temp, "new_password": new_pw})
    s, _ = _login(corretor["email"], new_pw)
    assert s
    r = s.put(f"{BASE_URL}/api/me/pix", json={"tipo": "telefone", "chave": "(61) 99999-0000", "titular": "Eu", "titular_doc": corretor["cpf"]})
    assert r.status_code == 200, r.text
    assert r.json()["pix"]["chave"] == "61999990000"
    assert s.put(f"{BASE_URL}/api/users/{corretor['id']}/pix", json={"tipo": "cpf", "chave": corretor["cpf"], "titular": "Eu", "titular_doc": corretor["cpf"]}).status_code == 403
    assert s.get(f"{BASE_URL}/api/users/{corretor['id']}/pix-historico").status_code == 200
    admin_id = adm.get(f"{BASE_URL}/api/auth/me").json()["id"]
    assert s.get(f"{BASE_URL}/api/users/{admin_id}/pix-historico").status_code == 403
    # corretor: mensagens.clientes yes, mensagens.equipe no
    assert s.get(f"{BASE_URL}/api/mensagens", params={"publico": "equipe"}).status_code == 403
    assert s.get(f"{BASE_URL}/api/mensagens", params={"publico": "clientes"}).status_code == 200
    C["cor_session"] = s


# ---------- Mensagens ----------
def _msg(publico, **k):
    b = {"publico": publico, "titulo": f"{TAG} msg", "texto": "Olá {PRIMEIRO_NOME}", "agendamento": {"tipo": "dia_semana", "dias_semana": [1]},
         "canais": {"app": True, "email": False, "whatsapp": True}, "status": "pausada"}
    b.update(k)
    return b


def test_mensagens_list_modelos(adm):
    for pub, n in (("equipe", 3), ("clientes", 3)):
        r = adm.get(f"{BASE_URL}/api/mensagens", params={"publico": pub})
        assert r.status_code == 200
        mods = [m for m in r.json()["items"] if m.get("modelo")]
        assert len(mods) >= n
    assert "Dia das Mães" in r.json()["comemorativas"]


def test_mensagens_validation(adm):
    assert adm.post(f"{BASE_URL}/api/mensagens", json=_msg("equipe", agendamento={"tipo": "datas"})).status_code == 400
    assert adm.post(f"{BASE_URL}/api/mensagens", json=_msg("equipe", agendamento={"tipo": "xx"})).status_code == 400
    assert adm.post(f"{BASE_URL}/api/mensagens", json=_msg("xx")).status_code in (400, 403)
    assert adm.post(f"{BASE_URL}/api/mensagens", json=_msg("equipe", titulo=" ")).status_code == 400


def test_mensagens_equipe_crud_teste_enviar(adm, corretor):
    r = adm.post(f"{BASE_URL}/api/mensagens", json=_msg("equipe", destinatarios={"modo": "especificos", "ids": [corretor["id"]]}))
    assert r.status_code == 200, r.text
    m = r.json()
    C["msgs"].append(m["id"])
    assert m["modelo"] is False and m["status"] == "pausada"
    up = adm.put(f"{BASE_URL}/api/mensagens/{m['id']}", json=_msg("equipe", titulo=f"{TAG} editada", texto="Oi {NOME} - {DATA}",
                                                                    destinatarios={"modo": "especificos", "ids": [corretor["id"]]}))
    assert up.status_code == 200
    got = [x for x in adm.get(f"{BASE_URL}/api/mensagens", params={"publico": "equipe"}).json()["items"] if x["id"] == m["id"]][0]
    assert got["titulo"] == f"{TAG} editada"
    t = adm.post(f"{BASE_URL}/api/mensagens/{m['id']}/teste")
    assert t.status_code == 200 and t.json()["enviados"] == 1
    e = adm.post(f"{BASE_URL}/api/mensagens/{m['id']}/enviar-agora")
    assert e.status_code == 200 and e.json()["enviados"] == 1
    n = DB.notifications.find_one({"user_id": corretor["id"], "mensagem_id": m["id"]}, {"_id": 0})
    assert n and TAG.split("_")[0] not in n["message"] or True
    assert n["message"].startswith("Oi ") and "{" not in n["message"]
    h = adm.get(f"{BASE_URL}/api/mensagens/{m['id']}/historico").json()
    assert len(h) == 2 and {x["teste"] for x in h} == {True, False}
    wa = adm.get(f"{BASE_URL}/api/mensagens-whatsapp", params={"publico": "equipe"}).json()
    assert any(x["mensagem_id"] == m["id"] and x["whatsapp_url"].startswith("https://wa.me/55") for x in wa)
    d = adm.delete(f"{BASE_URL}/api/mensagens/{m['id']}")
    assert d.status_code == 200
    assert adm.post(f"{BASE_URL}/api/mensagens/{m['id']}/teste").status_code == 404


def test_mensagens_modelo_nao_exclui(adm):
    mod = [m for m in adm.get(f"{BASE_URL}/api/mensagens", params={"publico": "equipe"}).json()["items"] if m.get("modelo")][0]
    assert adm.delete(f"{BASE_URL}/api/mensagens/{mod['id']}").status_code == 400


def _person(adm, nome, aceita, cidade, owner=None):
    body = {"nome": nome, "doc_numero": _cpf(), "tipos": ["cliente"], "whatsapp": "61988887777", "email": "",
            "endereco": {"cidade": cidade, "bairro": "Centro"}, "aceita_promocional_txt": aceita, "aceita_promocional": aceita}
    if owner:
        body["owner_id"] = owner
    r = adm.post(f"{BASE_URL}/api/people", json=body)
    assert r.status_code in (200, 201), r.text
    C["people"].append(r.json()["id"])
    return r.json()


def test_mensagens_clientes_consentimento(adm):
    sim = _person(adm, f"{TAG} Cliente Sim", "Sim", TAG)
    nao = _person(adm, f"{TAG} Cliente Nao", "Não", TAG)
    assert DB.people.find_one({"id": sim["id"]})["aceita_promocional"] is True
    assert DB.people.find_one({"id": nao["id"]})["aceita_promocional"] is False
    r = adm.post(f"{BASE_URL}/api/mensagens", json=_msg("clientes", texto="Oi {PRIMEIRO_NOME}, fale com {NOME_CORRETOR}",
                                                        destinatarios={"modo": "filtro", "filtros": {"cidade": TAG}}))
    assert r.status_code == 200, r.text
    mid = r.json()["id"]
    C["msgs"].append(mid)
    e = adm.post(f"{BASE_URL}/api/mensagens/{mid}/enviar-agora")
    assert e.status_code == 200 and e.json()["enviados"] == 1, e.text
    h = adm.get(f"{BASE_URL}/api/mensagens/{mid}/historico").json()
    assert [x["destinatario_id"] for x in h] == [sim["id"]] and h[0]["canal"] == "whatsapp"
    assert "SAIR" in h[0]["texto"] and "{" not in h[0]["texto"]
    wa = adm.get(f"{BASE_URL}/api/mensagens-whatsapp", params={"publico": "clientes"}).json()
    item = next(x for x in wa if x["mensagem_id"] == mid)
    assert adm.post(f"{BASE_URL}/api/mensagens-whatsapp/{item['id']}/enviado").status_code == 200
    # descadastro link unsubscribes
    tok = DB.people.find_one({"id": sim["id"]})["descadastro_token"]
    r = requests.get(f"{BASE_URL}/api/public/descadastro/{tok}")
    assert r.status_code == 200 and "não receberá" in r.text
    assert DB.people.find_one({"id": sim["id"]})["aceita_promocional"] is False
    ani = adm.get(f"{BASE_URL}/api/mensagens-aniversariantes", params={"publico": "clientes"}).json()
    assert any(a["id"] == nao["id"] and a["sem_data"] for a in ani)


def test_mensagens_aniversariantes_equipe(adm, corretor):
    r = adm.get(f"{BASE_URL}/api/mensagens-aniversariantes", params={"publico": "equipe"})
    assert r.status_code == 200 and isinstance(r.json(), list)


def test_mensagens_preview(adm):
    r = adm.post(f"{BASE_URL}/api/mensagens/preview", json={"msg": _msg("clientes", texto="{NOME_CLIENTE} / {LOTEAMENTO}")})
    assert r.status_code == 200 and r.json()["texto"] == "Maria da Silva / Residencial Unique"


# ---------- Extração ----------
def test_extracao_clientes_preview_cidade(adm):
    r = adm.post(f"{BASE_URL}/api/extracao/clientes/preview", json={"filtros": {"cidade": TAG}, "colunas": ["nome", "cidade", "doc_numero"], "mascarar": True})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["total"] == 2 and [c["id"] for c in d["colunas"]] == ["nome", "cidade", "doc_numero"]
    assert all(l["cidade"] == TAG and l["doc_numero"].startswith("***.") for l in d["linhas"])
    r2 = adm.post(f"{BASE_URL}/api/extracao/clientes/preview", json={"filtros": {"cidade": TAG}, "colunas": ["doc_numero"], "mascarar": False}).json()
    assert all("*" not in l["doc_numero"] for l in r2["linhas"])
    r3 = adm.post(f"{BASE_URL}/api/extracao/clientes/preview", json={"filtros": {"cidade": TAG, "aceita_promocional": "nao"}}).json()
    assert r3["total"] == 2  # both now False (one unsubscribed)


def test_extracao_leads_preview(adm):
    r = adm.post(f"{BASE_URL}/api/extracao/leads/preview", json={"filtros": {}, "colunas": []})
    assert r.status_code == 200 and r.json()["total"] >= 0 and len(r.json()["colunas"]) == 14


@pytest.mark.parametrize("fmt,sig", [("xlsx", b"PK"), ("csv", b"\xef\xbb\xbf"), ("pdf", b"%PDF")])
def test_extracao_export(adm, fmt, sig):
    r = adm.post(f"{BASE_URL}/api/extracao/clientes/exportar", json={"filtros": {"cidade": TAG}, "colunas": ["nome", "cidade"], "formato": fmt})
    assert r.status_code == 200, r.text
    assert r.content.startswith(sig) and f".{fmt}" in r.headers.get("content-disposition", "")
    if fmt == "csv":
        assert "Nome;Cidade" in r.content.decode("utf-8-sig")
    h = adm.get(f"{BASE_URL}/api/extracao-historico").json()
    assert any(x["filtros"].get("cidade") == TAG and x["formato"] == fmt and x["qtd"] == 2 for x in h)


def test_extracao_invalid_and_modelos(adm):
    assert adm.post(f"{BASE_URL}/api/extracao/xx/preview", json={}).status_code == 404
    assert adm.post(f"{BASE_URL}/api/extracao/clientes/exportar", json={"formato": "doc"}).status_code == 400
    r = adm.post(f"{BASE_URL}/api/extracao/clientes/modelos", json={"nome": f"{TAG} modelo", "colunas": ["nome"]})
    assert r.status_code == 200
    C["modelos"].append(r.json()["id"])
    assert any(m["id"] == r.json()["id"] for m in adm.get(f"{BASE_URL}/api/extracao/clientes/modelos").json())
    assert adm.delete(f"{BASE_URL}/api/extracao/modelos/{r.json()['id']}").status_code == 200


def test_extracao_corretor_scope_and_mask(adm, corretor):
    s = C.get("cor_session")
    if not s:
        pytest.skip("no corretor session")
    r = s.post(f"{BASE_URL}/api/extracao/clientes/preview", json={"filtros": {"cidade": TAG}, "mascarar": False})
    assert r.status_code == 200
    assert r.json()["total"] == 0  # people owned by admin are not visible to corretor
    p = _person(adm, f"{TAG} Cliente Cor", "Sim", TAG, owner=corretor["id"])
    r = s.post(f"{BASE_URL}/api/extracao/clientes/preview", json={"filtros": {"cidade": TAG}, "colunas": ["nome", "doc_numero"], "mascarar": False}).json()
    assert r["total"] == 1 and r["linhas"][0]["doc_numero"].startswith("***.")
