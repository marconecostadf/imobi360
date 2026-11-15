# Iter 43 — Nova rodada PARTE 2 (items 1, 2, 7, 11, 12) API tests
import os, io, uuid, time, requests, pytest
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
LOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]
T = {"leads": [], "people": [], "auto": [], "users": []}
S = {}
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")


def gen_cpf():
    import random
    while True:
        n = [random.randint(0, 9) for _ in range(9)]
        if len(set(n)) > 1:
            break
    for i in (9, 10):
        s = sum(n[k] * ((i + 1) - k) for k in range(i))
        n.append((s * 10) % 11 % 10)
    return "".join(map(str, n))


def old_iso(sec=30):
    return (datetime.now(timezone.utc) - timedelta(seconds=sec)).isoformat()


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"})
    assert r.status_code == 200
    S["h"] = {"Authorization": "Bearer " + r.json()["token"]}
    yield
    # cleanup only by ids we created
    if T["leads"]:
        mdb.leads.delete_many({"id": {"$in": T["leads"]}})
    if T["people"]:
        for p in mdb.people.find({"id": {"$in": T["people"]}}, {"documentos": 1}):
            ids = [d["id"] for d in p.get("documentos") or []]
            mdb.files.delete_many({"id": {"$in": ids}})
        mdb.files.delete_many({"folder": {"$in": [f"pessoas/{x}" for x in T["people"]]}})
        mdb.people.delete_many({"id": {"$in": T["people"]}})
        for col in ("notifications", "push_fila", "activities"):
            mdb[col].delete_many({"link": {"$in": [f"/clientes/{x}" for x in T["people"]]}})
    if T["auto"]:
        for a in mdb.autocadastros.find({"id": {"$in": T["auto"]}}):
            mdb.files.delete_many({"id": {"$in": [d["id"] for d in a.get("documentos") or []]}})
        mdb.files.delete_many({"folder": {"$in": [f"autocadastro/{x}" for x in T["auto"]]}})
        # autocadastros auto-created against our leads/people
        T["auto"] += [a["id"] for a in mdb.autocadastros.find({"$or": [{"lead_id": {"$in": T["leads"]}}, {"pessoa_id": {"$in": T["people"]}}]}, {"id": 1})]
        mdb.autocadastros.delete_many({"id": {"$in": T["auto"]}})
        _lk = {"link": {"$in": [f"/autocadastro/{x}" for x in T["auto"]]}}
        for col in ("notifications", "push_fila", "activities"):
            mdb[col].delete_many(_lk)
    if T["users"]:
        mdb.users.delete_many({"id": {"$in": T["users"]}})
        mdb.sessions.delete_many({"user_id": {"$in": T["users"]}})


def _lead(nome=None, email=""):
    tel = "6199" + str(uuid.uuid4().int)[:7]
    nome = nome or f"TEST_I43 Lead {uuid.uuid4().hex[:4]}"
    r = requests.post(f"{API}/leads", json={"nome": nome, "telefone": tel, "email": email, "produto_id": LOT, "origem": "Teste"}, headers=S["h"])
    assert r.status_code == 200, r.text
    T["leads"].append(r.json()["id"])
    return {**r.json(), "nome": nome}, tel


def _person(**kw):
    d = {"nome": f"TEST_I43 Pessoa {uuid.uuid4().hex[:4]}", "doc_numero": gen_cpf(), "tipos": ["cliente"], "whatsapp": "6198" + str(uuid.uuid4().int)[:7], **kw}
    r = requests.post(f"{API}/people", json=d, headers=S["h"])
    assert r.status_code == 200, r.text
    T["people"].append(r.json()["id"])
    return r.json(), d


# ---- ITEM 11: identidade pública
class TestItem11:
    def test_public_endpoints(self):
        r = requests.get(f"{API}/public/logo", allow_redirects=False)
        assert r.status_code in (200, 302, 307), r.status_code
        assert requests.get(f"{API}/public/icone", allow_redirects=False).status_code in (200, 302, 307)
        c = requests.get(f"{API}/public/contato").json()
        assert set(c) >= {"nome", "telefone", "whatsapp", "email"}
        print("contato", c)

    def test_link_og(self):
        r = requests.get(f"{API}/public/link", params={"to": "/passo-a-passo", "t": "X<y>"})
        assert r.status_code == 200 and 'og:image' in r.text and "/passo-a-passo" in r.text and "X&lt;y&gt;" in r.text
        assert requests.get(f"{API}/public/link", params={"to": "//evil.com"}).status_code == 400
        assert requests.get(f"{API}/public/link", params={"to": "https://evil.com"}).status_code == 400

    def test_passo(self):
        j = requests.get(f"{API}/public/passo-a-passo").json()
        assert len(j["passos"]) == 8 and j["link_sistema"].startswith("http")
        r = requests.get(f"{API}/public/passo-a-passo.pdf")
        assert r.status_code == 200 and r.content[:4] == b"%PDF"


# ---- ITEM 1: lead -> cliente
class TestItem1:
    def test_busca_e_conversao(self):
        ld, tel = _lead(email=f"test_i43_{uuid.uuid4().hex[:5]}@example.com")
        S["lead1"], S["lead1_tel"] = ld, tel
        res = requests.get(f"{API}/leads-conversao", params={"q": ld["nome"]}, headers=S["h"]).json()
        x = next(i for i in res if i["id"] == ld["id"])
        assert x["ja_cliente"] is False
        res2 = requests.get(f"{API}/leads-conversao", params={"q": tel[-6:]}, headers=S["h"]).json()
        assert any(i["id"] == ld["id"] for i in res2)

    def test_duplicados_e_vincular(self):
        p, d = _person()
        S["p1"], S["p1d"] = p, d
        dup = requests.get(f"{API}/people-duplicados", params={"cpf": d["doc_numero"]}, headers=S["h"]).json()
        assert dup and dup[0]["id"] == p["id"] and dup[0]["visivel"] is True
        dup2 = requests.get(f"{API}/people-duplicados", params={"telefone": d["whatsapp"]}, headers=S["h"]).json()
        assert any(x["id"] == p["id"] for x in dup2)
        assert requests.get(f"{API}/people-duplicados", headers=S["h"]).json() == []
        r = requests.post(f"{API}/leads/{S['lead1']['id']}/vincular-cliente", json={"cliente_id": p["id"]}, headers=S["h"])
        assert r.status_code == 200, r.text
        res = requests.get(f"{API}/leads-conversao", params={"q": S["lead1"]["nome"]}, headers=S["h"]).json()
        assert next(i for i in res if i["id"] == S["lead1"]["id"])["ja_cliente"] is True
        h = requests.get(f"{API}/people/{p['id']}/lead-historico", headers=S["h"]).json()
        assert len(h) == 1 and h[0]["id"] == S["lead1"]["id"] and isinstance(h[0]["historico"], list)

    def test_vincular_404(self):
        r = requests.post(f"{API}/leads/naoexiste/vincular-cliente", json={"cliente_id": S["p1"]["id"]}, headers=S["h"])
        assert r.status_code == 404


# ---- ITEM 7: vários documentos
class TestItem7:
    def test_lote_tipo_paginas_substituir(self):
        p, d = _person()
        files = [("files", ("a.png", PNG, "image/png")), ("files", ("b.png", PNG, "image/png"))]
        r = requests.post(f"{API}/people/{p['id']}/documentos/lote", files=files, data={"sugerir_ia": "false"}, headers=S["h"])
        assert r.status_code == 200, r.text
        its = r.json()
        assert len(its) == 2 and its[0]["tipo"] == "Tipo não informado"
        fid = its[0]["id"]
        bad = requests.post(f"{API}/people/{p['id']}/documentos/lote", files=[("files", ("x.txt", b"hi", "text/plain"))], headers=S["h"])
        assert bad.status_code == 400
        assert requests.put(f"{API}/people/{p['id']}/documentos/{fid}", json={"rotulo": "Outro"}, headers=S["h"]).status_code == 400
        assert requests.put(f"{API}/people/{p['id']}/documentos/{fid}", json={"rotulo": "Foo"}, headers=S["h"]).status_code == 400
        r = requests.put(f"{API}/people/{p['id']}/documentos/{fid}", json={"rotulo": "Identidade (RG)", "titular": "conjuge"}, headers=S["h"])
        assert r.status_code == 200 and r.json()["tipo"] == "RG/CNH (cônjuge)"
        r = requests.put(f"{API}/people/{p['id']}/documentos/{its[1]['id']}", json={"rotulo": "Outro", "descricao": "Procuração"}, headers=S["h"])
        assert r.status_code == 200
        assert requests.put(f"{API}/people/{p['id']}/documentos/naoexiste", json={"rotulo": "CPF"}, headers=S["h"]).status_code == 404
        r = requests.post(f"{API}/people/{p['id']}/documentos/{fid}/paginas", files={"file": ("p2.png", PNG, "image/png")}, headers=S["h"])
        assert r.status_code == 200
        pessoa = requests.get(f"{API}/people/{p['id']}", headers=S["h"]).json()
        doc = next(x for x in pessoa["documentos"] if x["id"] == fid)
        assert doc["tipo"] == "RG/CNH (cônjuge)" and len(doc["paginas"]) == 1
        outro = next(x for x in pessoa["documentos"] if x["id"] == its[1]["id"])
        assert outro["tipo"] == "Outro: Procuração"
        r = requests.post(f"{API}/people/{p['id']}/documentos/{fid}/substituir", files={"file": ("n.png", PNG, "image/png")}, headers=S["h"])
        assert r.status_code == 200
        nid = r.json()["id"]
        pessoa = requests.get(f"{API}/people/{p['id']}", headers=S["h"]).json()
        doc = next(x for x in pessoa["documentos"] if x["id"] == nid)
        assert doc["paginas"] == [] and doc["tipo"] == "RG/CNH (cônjuge)"
        # AI read on 'Outro' not available
        r = requests.post(f"{API}/people/{p['id']}/documentos/{its[1]['id']}/ler", headers=S["h"])
        assert r.status_code == 400

    def test_lote_com_ia(self):
        p, d = _person()
        r = requests.post(f"{API}/people/{p['id']}/documentos/lote", files=[("files", ("a.png", PNG, "image/png"))], headers=S["h"], timeout=120)
        assert r.status_code == 200, r.text
        print("sugestao IA:", r.json()[0].get("sugestao"))


# ---- ITEM 2: autocadastro
class TestItem2:
    def test_config(self):
        cfg = requests.get(f"{API}/config/autocadastro", headers=S["h"]).json()
        assert "{LINK}" in cfg["mensagem"] and cfg["validade_dias"] == 7
        assert requests.put(f"{API}/config/autocadastro", json={"mensagem": "sem link", "validade_dias": 7}, headers=S["h"]).status_code == 400
        assert requests.put(f"{API}/config/autocadastro", json={"mensagem": "x {LINK}", "validade_dias": 61}, headers=S["h"]).status_code == 400
        assert requests.put(f"{API}/config/autocadastro", json={"mensagem": "x {LINK}", "validade_dias": 0}, headers=S["h"]).status_code == 400

    def test_gerar_por_lead(self):
        ld, tel = _lead()
        S["lead2"] = ld
        r = requests.post(f"{API}/autocadastros", json={"lead_id": ld["id"]}, headers=S["h"])
        assert r.status_code == 200, r.text
        j = r.json()
        T["auto"].append(j["id"])
        assert "/api/public/link?to=" in j["link"] and "%2Fcadastro%2F" in j["link"]
        assert j["whatsapp_url"].startswith("https://wa.me/55") and j["link"].split("?")[0] in j["mensagem"]
        assert ld["nome"].split(" ")[0].capitalize() in j["mensagem"]
        tok = mdb.autocadastros.find_one({"id": j["id"]})["token"]
        S["tok"], S["aid"] = tok, j["id"]
        og = requests.get(j["link"])
        assert og.status_code == 200 and f"/cadastro/{tok}" in og.text
        pub = requests.get(f"{API}/public/autocadastro/{tok}").json()
        assert pub["prefill"]["nome"] == ld["nome"].upper() and pub["aberto_em"]

    def test_gerar_invalido(self):
        assert requests.post(f"{API}/autocadastros", json={"nome": "X", "telefone": "123"}, headers=S["h"]).status_code == 400

    def test_token_invalido(self):
        assert requests.get(f"{API}/public/autocadastro/invalido123").status_code == 410

    def test_public_validacoes(self):
        tok = S["tok"]
        cpf = gen_cpf()
        S["auto_cpf"] = cpf
        base = {"nome": "TEST_I43 Auto Cliente", "doc_numero": cpf, "data_nascimento": "1990-01-01", "whatsapp": "61991112222", "estado_civil": "Solteiro(a)"}
        def post(**kw):
            b = {"dados": base, "aceite_lgpd": True, "aberto_em": old_iso(), **kw}
            return requests.post(f"{API}/public/autocadastro/{tok}", json=b)
        assert post(site="bot").status_code == 400
        requests.get(f"{API}/public/autocadastro/{tok}")
        assert post().status_code == 400  # aberto_em agora é registrado no servidor (GET)
        time.sleep(5.5)
        assert post(aceite_lgpd=False).status_code == 400
        assert post(dados={**base, "doc_numero": "11111111111"}).status_code == 400
        assert post(dados={**base, "estado_civil": "Casado(a)"}).status_code == 400
        assert post(dados={**base, "nome": ""}).status_code == 400
        up = requests.post(f"{API}/public/autocadastro/{tok}/documentos", files=[("files", ("rg.png", PNG, "image/png"))], timeout=120)
        assert up.status_code == 200, up.text
        r = post(aceite_mensagens=True)
        assert r.status_code == 200, r.text
        # after received, public link closed
        assert requests.get(f"{API}/public/autocadastro/{tok}").status_code == 410

    def test_aberto_em_omitido_bypassa_5s(self):
        # code review: empty aberto_em skips the 5s anti-bot check
        r = requests.post(f"{API}/autocadastros", json={"nome": "TEST_I43 Bypass", "telefone": "61993334444"}, headers=S["h"])
        T["auto"].append(r.json()["id"])
        tok = mdb.autocadastros.find_one({"id": r.json()["id"]})["token"]
        b = {"dados": {"nome": "TEST_I43 Bypass", "doc_numero": gen_cpf(), "data_nascimento": "1990-01-01", "whatsapp": "61993334444", "estado_civil": "Solteiro(a)"}, "aceite_lgpd": True}
        r = requests.post(f"{API}/public/autocadastro/{tok}", json=b)
        print("no aberto_em ->", r.status_code)
        S["bypass_status"] = r.status_code
        S["aid_bypass"] = mdb.autocadastros.find_one({"token": tok})["id"]

    def test_listar_devolver_validar(self):
        lst = requests.get(f"{API}/autocadastros", headers=S["h"]).json()
        a = next(x for x in lst if x["id"] == S["aid"])
        assert a["status"] == "recebido" and "token" not in a
        det = requests.get(f"{API}/autocadastros/{S['aid']}", headers=S["h"]).json()
        assert det["dados"]["doc_numero"] == S["auto_cpf"] and det["existente"] is None and len(det["documentos"]) == 1
        assert requests.post(f"{API}/autocadastros/{S['aid']}/devolver", json={"motivo": " "}, headers=S["h"]).status_code == 400
        r = requests.post(f"{API}/autocadastros/{S['aid']}/devolver", json={"motivo": "Foto do RG ilegível"}, headers=S["h"])
        assert r.status_code == 200 and r.json()["whatsapp_url"].startswith("https://wa.me/55")
        pub = requests.get(f"{API}/public/autocadastro/{S['tok']}").json()
        time.sleep(5.5)
        assert pub["motivo_devolucao"] == "Foto do RG ilegível" and pub["prefill"]["doc_numero"] == S["auto_cpf"]
        assert requests.post(f"{API}/autocadastros/{S['aid']}/validar", json={"dados": det["dados"]}, headers=S["h"]).status_code == 400
        r = requests.post(f"{API}/public/autocadastro/{S['tok']}", json={"dados": pub["prefill"], "aceite_lgpd": True, "aberto_em": old_iso()})
        assert r.status_code == 200, r.text
        r = requests.post(f"{API}/autocadastros/{S['aid']}/validar", json={"dados": det["dados"]}, headers=S["h"])
        assert r.status_code == 200, r.text
        pid = r.json()["pessoa_id"]
        T["people"].append(pid)
        assert r.json()["existente"] is False
        p = requests.get(f"{API}/people/{pid}", headers=S["h"]).json()
        assert p["doc_numero"] == S["auto_cpf"] and "cliente" in p["tipos"] and len(p["documentos"]) == 1
        ld = requests.get(f"{API}/leads/{S['lead2']['id']}", headers=S["h"]).json()
        assert ld.get("cliente_id") == pid and ld["status"] == "convertido"
        assert requests.post(f"{API}/autocadastros/{S['aid']}/validar", json={"dados": det["dados"]}, headers=S["h"]).status_code == 400

    def test_validar_existente_por_cpf(self):
        p, d = _person()
        r = requests.post(f"{API}/autocadastros", json={"pessoa_id": p["id"]}, headers=S["h"])
        assert r.status_code == 200
        T["auto"].append(r.json()["id"])
        tok = mdb.autocadastros.find_one({"id": r.json()["id"]})["token"]
        pub = requests.get(f"{API}/public/autocadastro/{tok}").json()
        assert pub["prefill"]["doc_numero"] == d["doc_numero"]
        time.sleep(5.5)
        dados = {**pub["prefill"], "data_nascimento": "1985-05-05", "estado_civil": "Solteiro(a)", "profissao": "TEST_Prof"}
        assert requests.post(f"{API}/public/autocadastro/{tok}", json={"dados": dados, "aceite_lgpd": True, "aberto_em": old_iso()}).status_code == 200
        det = requests.get(f"{API}/autocadastros/{r.json()['id']}", headers=S["h"]).json()
        assert det["existente"]["id"] == p["id"]
        v = requests.post(f"{API}/autocadastros/{r.json()['id']}/validar", json={"dados": det["dados"]}, headers=S["h"]).json()
        assert v["existente"] is True and v["pessoa_id"] == p["id"]
        assert requests.get(f"{API}/people/{p['id']}", headers=S["h"]).json()["profissao"] == "TEST_Prof"

    def test_substituido_nao_afeta_outros(self):
        # code review: update_many with {"pessoa_id": None} in $or marks unrelated autocadastros as substituido
        r1 = requests.post(f"{API}/autocadastros", json={"nome": "TEST_I43 Avulso", "telefone": "61995556666"}, headers=S["h"])
        a1 = r1.json()["id"]; T["auto"].append(a1)
        ld, _ = _lead()
        r2 = requests.post(f"{API}/autocadastros", json={"lead_id": ld["id"]}, headers=S["h"])
        T["auto"].append(r2.json()["id"])
        st = mdb.autocadastros.find_one({"id": a1})["status"]
        assert st == "enviado", f"autocadastro avulso não relacionado virou '{st}' ao gerar link para outro lead"


# ---- ITEM 12: envio de acesso (somente usuários fictícios @example.com)
class TestItem12:
    def test_config_msg(self):
        j = requests.get(f"{API}/config/acesso-mensagem", headers=S["h"]).json()
        assert "{SENHA_PROVISORIA}" in j["padrao"]
        assert requests.put(f"{API}/config/acesso-mensagem", json={"mensagem": "sem placeholders"}, headers=S["h"]).status_code == 400
        assert requests.put(f"{API}/config/acesso-mensagem", json={"mensagem": "{LINK_DO_SISTEMA} only"}, headers=S["h"]).status_code == 400

    def test_acessos_e_envio(self):
        email = f"test_i43_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{API}/users", json={"name": "TEST_I43 Corretor Fict", "cpf": gen_cpf(), "phone": "61997778888", "email": email, "role": "CORRETOR"}, headers=S["h"])
        assert r.status_code == 200, r.text
        uid = r.json()["id"]; T["users"].append(uid)
        acs = requests.get(f"{API}/equipe/acessos", headers=S["h"]).json()
        u = next(x for x in acs if x["id"] == uid)
        assert u["status_acesso"] == "Não enviado"
        assert all(x["role"] != "ADMIN" for x in acs)
        assert requests.post(f"{API}/equipe/enviar-acesso", json={"user_ids": []}, headers=S["h"]).status_code == 400
        r = requests.post(f"{API}/equipe/enviar-acesso", json={"user_ids": [uid]}, headers=S["h"], timeout=60)
        assert r.status_code == 200, r.text
        out = r.json()
        assert len(out) == 1 and out[0]["com_senha"] is True and out[0]["whatsapp_url"].startswith("https://wa.me/5561997778888")
        print("email_ok", out[0]["email_ok"], out[0]["status"])
        assert out[0]["status"] == "Enviado"
        import re
        m = re.search(r"Senha provisória: (\S+)", out[0]["mensagem"])
        assert m
        lg = requests.post(f"{API}/auth/login", json={"email": email, "password": m.group(1)})
        assert lg.status_code == 200, lg.text
        u = mdb.users.find_one({"id": uid})
        assert len(u["acesso_envios"]) == 1 and u["temp_access_expires"] > datetime.now(timezone.utc).isoformat()
        # so_passo doesn't reset password
        r = requests.post(f"{API}/equipe/enviar-acesso", json={"user_ids": [uid], "so_passo": True}, headers=S["h"], timeout=60)
        assert r.json()[0]["com_senha"] is False and "passo a passo" in r.json()[0]["mensagem"]
        assert requests.post(f"{API}/auth/login", json={"email": email, "password": m.group(1)}).status_code == 200
        # expired -> 'Enviado – senha vencida'
        mdb.users.update_one({"id": uid}, {"$set": {"temp_access_expires": "2000-01-01T00:00:00+00:00"}})
        u = next(x for x in requests.get(f"{API}/equipe/acessos", headers=S["h"]).json() if x["id"] == uid)
        assert u["status_acesso"] == "Enviado – senha vencida"
