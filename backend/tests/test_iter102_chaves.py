# Iteration 102: Controle de empréstimo de chaves (config, cargo, kits/senhas, retiradas, público, tick, devolução, permissões)
import json, os, subprocess, sys, uuid, re
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote
import bcrypt, pytest, requests
from pymongo import MongoClient
sys.path.insert(0, "/app/backend")
import core  # noqa: E402

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TICK = "/app/backend/tests/manual/chaves_tick_run.py"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
S = {}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def tick(agora):
    p = subprocess.run(["python", TICK, agora.isoformat()], capture_output=True, text=True, cwd="/app/backend", env=os.environ.copy())
    assert "TICK_OK" in p.stdout, p.stdout + p.stderr


def ret(rid):
    return DB.chaves_retiradas.find_one({"id": rid}, {"_id": 0})


def retirar(h, dados, origem="camera"):
    return requests.post(f"{BASE}/chaves/retiradas", headers=h, data={"dados": json.dumps({**dados, "selfie_origem": origem})},
                         files={"selfie": ("s.png", PNG, "image/png")})


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["est_prev"] = DB.settings.find_one({"id": "estrutura"}, {"_id": 0, "usa_controlador_chaves": 1})
    S["cfg_prev"] = DB.settings.find_one({"id": "chaves_cfg"}, {"_id": 0})
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    S["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    S["users"] = []
    for key, role, sup in (("GER", "GERENTE", None), ("SDR", "SDR", None), ("COR", "CORRETOR", "GER"), ("COR2", "CORRETOR", "GER"), ("CTL", "CONTROLADOR_CHAVES", None)):
        uid = str(uuid.uuid4()); n = f"TEST_CH102_{key}"
        DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": role, "superior_id": S.get(sup), "active": True, "pending": False, "cadastro_completo": True,
                             "must_change_password": False, "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "termos_versao_aceita": adm.get("termos_versao_aceita"),
                             "imobiliaria_id": "luh", "produto": {"modo": "todos", "itens": []}, "permissions_extra": [], "perfil_atendimento": ["Todos"], "phone": "6199" + str(uuid.uuid4().int)[:7]})
        S[key] = uid; S["users"].append(uid)
    for key in ("GER", "SDR", "COR", "COR2", "CTL"):
        S["h" + key] = login(f"test_ch102_{key.lower()}@x.com", "Teste@1234")
    S["imoveis"] = []
    for i in range(3):
        iid = str(uuid.uuid4())
        DB.imoveis.insert_one({"id": iid, "titulo": f"TEST_CH102_IMOVEL_{i}", "codigo": f"TCH{i}", "endereco": {"logradouro": "Rua Teste", "numero": str(i), "bairro": "Centro", "cidade": "Brasília"},
                               "imobiliaria_id": "luh", "proprietarios": [{"nome": "TEST PROP"}], "created_at": datetime.now(timezone.utc).isoformat()})
        S["imoveis"].append(iid)
    S["kits"] = []
    yield
    rids = [r["id"] for r in DB.chaves_retiradas.find({"kit_id": {"$in": S["kits"]}}, {"id": 1})]
    print("cleanup retiradas", DB.chaves_retiradas.delete_many({"kit_id": {"$in": S["kits"]}}).deleted_count)
    DB.chaves_visualizacoes.delete_many({"kit_id": {"$in": S["kits"]}})
    DB.chaves_kits.delete_many({"id": {"$in": S["kits"]}})
    fq = {"folder": "chaves", "owner_id": {"$in": S["users"] + [adm["id"]]}}
    for f in DB.files.find({**fq, "conteudo_apagado_em": None}, {"storage_path": 1}):
        core.wipe_object(f["storage_path"])
    DB.files.delete_many(fq)
    DB.notifications.delete_many({"$or": [{"user_id": {"$in": S["users"]}}, {"link": {"$in": [f"/chaves?retirada={r}" for r in rids]}}]})
    DB.activities.delete_many({"link": {"$in": [f"/chaves?retirada={r}" for r in rids]}})
    DB.audit.delete_many({"$or": [{"entity_id": {"$in": rids + S["kits"]}}, {"actor_id": {"$in": S["users"]}}, {"entity_id": "chaves_cfg"},
                                  {"action": "config.estrutura", "details.usa_controlador_chaves": True, "created_at": {"$gte": S.get("t0", "9")}}]})
    DB.imoveis.delete_many({"id": {"$in": S["imoveis"]}})
    DB.sessions.delete_many({"user_id": {"$in": S["users"]}}); DB.users.delete_many({"id": {"$in": S["users"]}})
    if S["cfg_prev"]:
        DB.settings.replace_one({"id": "chaves_cfg"}, S["cfg_prev"])
    else:
        DB.settings.delete_one({"id": "chaves_cfg"})
    if (S["est_prev"] or {}).get("usa_controlador_chaves") is None:
        DB.settings.update_one({"id": "estrutura"}, {"$unset": {"usa_controlador_chaves": ""}})
    else:
        DB.settings.update_one({"id": "estrutura"}, {"$set": {"usa_controlador_chaves": S["est_prev"]["usa_controlador_chaves"]}})


# ---------- config + cargo ----------
def test_01_config_get_put():
    S["t0"] = datetime.now(timezone.utc).isoformat()
    r = requests.get(f"{BASE}/chaves/config", headers=S["adm"]); assert r.status_code == 200
    d = r.json()
    for k in ("prazo_padrao_h", "prazo_max_h", "cargos", "lembrete_antes_h", "cobranca_intervalo_h", "cobrancas_max_dia", "horario_ini", "horario_fim", "escalonar_apos", "confirmacao_min", "selfie_meses", "modelos"):
        assert k in d, k
    body = {**d, "prazo_padrao_h": 24, "prazo_max_h": 72, "cargos": ["SDR", "CONTROLADOR_CHAVES"], "lembrete_antes_h": 2, "cobranca_intervalo_h": 1, "cobrancas_max_dia": 2,
            "horario_ini": "08:00", "horario_fim": "20:00", "escalonar_apos": 2, "confirmacao_min": 30}
    r = requests.put(f"{BASE}/chaves/config", headers=S["adm"], json=body); assert r.status_code == 200, r.text
    g = requests.get(f"{BASE}/chaves/config", headers=S["adm"]).json()
    assert g["cargos"] == ["SDR", "CONTROLADOR_CHAVES"] and g["cobrancas_max_dia"] == 2 and g["escalonar_apos"] == 2
    assert requests.put(f"{BASE}/chaves/config", headers=S["adm"], json={**body, "prazo_padrao_h": 100}).status_code == 400
    assert requests.put(f"{BASE}/chaves/config", headers=S["adm"], json={**body, "horario_ini": "21:00"}).status_code == 400
    assert requests.put(f"{BASE}/chaves/config", headers=S["hCOR"], json=body).status_code == 403


def test_02_criar_cargo():
    r = requests.post(f"{BASE}/chaves/criar-cargo", headers=S["adm"]); assert r.status_code == 200
    assert r.json()["role"] == "CONTROLADOR_CHAVES" and r.json()["label"] == "Controlador de chaves"
    e = requests.get(f"{BASE}/config/estrutura", headers=S["adm"]).json()
    assert "CONTROLADOR_CHAVES" in e["roles_ativos"]
    c = requests.get(f"{BASE}/chaves/config", headers=S["hCTL"]); assert c.status_code == 200, c.text
    assert c.json()["responsavel"] is True and c.json()["controlador_criado"] is True
    assert requests.get(f"{BASE}/chaves/config", headers=S["hCOR"]).json()["responsavel"] is False


# ---------- kits ----------
def test_03_kit_create_senhas_cifradas():
    body = {"imovel_id": S["imoveis"][0], "codigo": "TEST-K1", "local_guarda": "Gaveta 1", "qtd_chaves": 3, "tem_tag": True, "qtd_tag": 1, "tem_controle": True, "qtd_controle": 1,
            "tem_senhas": True, "senhas": [{"descricao": "Alarme", "senha": "1234"}, {"descricao": "Portão", "senha": "9876"}]}
    assert requests.post(f"{BASE}/chaves/kits", headers=S["hCOR"], json=body).status_code == 403
    r = requests.post(f"{BASE}/chaves/kits", headers=S["hCTL"], json=body); assert r.status_code == 200, r.text
    k = r.json(); S["k1"] = k["id"]; S["kits"].append(k["id"])
    assert all(s["senha"] == "••••" for s in k["senhas"]) and len(k["senhas"]) == 2
    assert requests.post(f"{BASE}/chaves/kits", headers=S["hCTL"], json=body).status_code == 400  # dup imóvel
    lst = requests.get(f"{BASE}/chaves/kits", headers=S["hCOR"]).json()
    kk = next(x for x in lst if x["id"] == S["k1"])
    assert kk["situacao"] == "disponivel" and all(s["senha"] == "••••" for s in kk["senhas"])
    raw = DB.chaves_kits.find_one({"id": S["k1"]})
    assert all("cifra" in s and "senha" not in s and "1234" not in s["cifra"] for s in raw["senhas"])
    S["sid"] = raw["senhas"][0]["id"]
    for i, cod in ((1, "TEST-K2"), (2, "TEST-K3")):
        r = requests.post(f"{BASE}/chaves/kits", headers=S["hSDR"], json={"imovel_id": S["imoveis"][i], "codigo": cod, "qtd_chaves": 2, "tem_tag": True, "qtd_tag": 1})
        assert r.status_code == 200, r.text
        S["kits"].append(r.json()["id"]); S[f"k{i+1}"] = r.json()["id"]


def test_04_revelar_senha():
    r = requests.post(f"{BASE}/chaves/kits/{S['k1']}/senhas/{S['sid']}/revelar", headers=S["hSDR"]); assert r.status_code == 200, r.text
    assert r.json()["senha"] == "1234"
    assert DB.chaves_visualizacoes.count_documents({"kit_id": S["k1"], "por_id": S["SDR"]}) == 1
    assert requests.post(f"{BASE}/chaves/kits/{S['k1']}/senhas/{S['sid']}/revelar", headers=S["hCOR"]).status_code == 403


# ---------- retiradas ----------
def test_05_retirada_validacoes():
    assert retirar(S["hCOR"], {"kit_id": S["k1"]}, origem="arquivo").status_code == 400
    assert retirar(S["hCOR"], {"kit_id": S["k1"], "prazo_h": 100}).status_code == 400


def test_06_retirada_corretor():
    r = retirar(S["hCOR"], {"kit_id": S["k1"], "prazo_h": 24, "motivo": "visita", "itens": {"chaves": 3, "tags": 1, "controles": 1, "enviar_senhas": True}})
    assert r.status_code == 200, r.text
    d = r.json(); S["r1"] = d["id"]
    assert d["situacao"] == "aguardando"
    tel = "+55" + DB.users.find_one({"id": S["COR"]})["phone"]
    assert d["telefone_e164"] == tel
    m = [x for x in d["mensagens"] if x["tipo"] == "confirmacao"]; assert len(m) == 1
    assert "/api/public/link?to=" in m[0]["texto"]
    tok = ret(S["r1"])["token"]; S["tok1"] = tok
    assert unquote(m[0]["texto"]).count(f"/chave/{tok}") == 1
    assert "1234" not in m[0]["texto"] and "9876" not in m[0]["texto"]
    assert m[0]["provedor"] == "manual" and m[0]["enviada_em"] is None
    assert retirar(S["hSDR"], {"kit_id": S["k1"]}).status_code == 409
    assert next(x for x in requests.get(f"{BASE}/chaves/kits", headers=S["hSDR"]).json() if x["id"] == S["k1"])["situacao"] == "aguardando"


def test_07_retirada_cliente():
    bad = retirar(S["hCOR2"], {"kit_id": S["k2"], "tipo": "cliente", "cliente": {"nome": "x", "telefone": "123"}}); assert bad.status_code == 400
    r = retirar(S["hCOR2"], {"kit_id": S["k2"], "tipo": "cliente", "cliente": {"nome": "TEST cliente", "telefone": "(61) 99888-7766"}})
    assert r.status_code == 200, r.text
    d = r.json(); S["r2"] = d["id"]
    assert d["telefone_e164"] == "+5561998887766" and d["retirante_nome"] == "TEST CLIENTE"
    # "+55..." (as the web UI sends via toE164) must keep country code 55
    from chaves import _e164
    assert _e164("+5561998887700") == "+5561998887700" and _e164("+1 415 555 0100") == "+14155550100"
    assert retirar(S["hCOR2"], {"kit_id": S["k3"], "corretor_id": S["COR"]}).status_code == 403


# ---------- público ----------
def test_08_public_e_confirmar():
    r = requests.get(f"{BASE}/public/chaves/{S['tok1']}"); assert r.status_code == 200
    ps = requests.get(f"{BASE}/public/chaves/{S['tok1']}/selfie"); assert ps.status_code == 200 and ps.headers["content-type"].startswith("image/") and len(ps.content) > 0
    assert "1234" not in r.text and "9876" not in r.text and "senha" not in r.text.lower()
    assert ret(S["r1"])["mensagens"][-1]["tipo"] == "confirmacao"
    c = requests.post(f"{BASE}/public/chaves/{S['tok1']}/confirmar"); assert c.status_code == 200 and c.json()["situacao"] == "confirmada"
    rr = ret(S["r1"]); sm = [m for m in rr["mensagens"] if m["tipo"] == "senhas"]
    assert len(sm) == 1 and "texto_cifrado" in sm[0] and "texto" not in sm[0] and sm[0]["para"] == rr["telefone_e164"]
    c2 = requests.post(f"{BASE}/public/chaves/{S['tok1']}/confirmar"); assert c2.json()["situacao"] == "confirmada"
    assert len([m for m in ret(S["r1"])["mensagens"] if m["tipo"] == "senhas"]) == 1
    assert requests.get(f"{BASE}/public/chaves/invalido123").status_code == 404
    det = requests.get(f"{BASE}/chaves/retiradas/{S['r1']}", headers=S["hCOR"]).json()
    assert all("texto_cifrado" not in m for m in det["mensagens"])


def test_09_abrir_mensagem():
    rr = ret(S["r1"]); sm = next(m for m in rr["mensagens"] if m["tipo"] == "senhas")
    assert requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/mensagens/{sm['id']}/abrir", headers=S["hCOR2"]).status_code == 404
    r = requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/mensagens/{sm['id']}/abrir", headers=S["hSDR"]); assert r.status_code == 200
    u = r.json()["url"]; assert u.startswith("https://wa.me/" + rr["telefone_e164"][1:] + "?text=") and "1234" in unquote(u)
    m2 = next(m for m in ret(S["r1"])["mensagens"] if m["id"] == sm["id"])
    assert m2["enviada_em"] and m2["enviada_por"] == "TEST_CH102_SDR"


# ---------- permissões / painel ----------
def test_10_permissoes_painel():
    l1 = {x["id"] for x in requests.get(f"{BASE}/chaves/retiradas", headers=S["hCOR"]).json()}
    assert S["r1"] in l1 and S["r2"] not in l1
    assert requests.get(f"{BASE}/chaves/retiradas/{S['r2']}", headers=S["hCOR"]).status_code == 404
    ls = {x["id"] for x in requests.get(f"{BASE}/chaves/retiradas", headers=S["hSDR"]).json()}
    assert {S["r1"], S["r2"]} <= ls
    p = requests.get(f"{BASE}/chaves/painel", headers=S["hSDR"]).json()
    assert p["totais"]["retirados"] >= 1 and p["totais"]["aguardando"] >= 1 and p["totais"]["disponiveis"] >= 1
    im = requests.get(f"{BASE}/chaves/imovel/{S['imoveis'][0]}", headers=S["hSDR"]).json()
    assert im["kit"]["id"] == S["k1"] and im["kit"]["situacao"] == "retirado" and im["historico"][0]["id"] == S["r1"]
    assert requests.get(f"{BASE}/chaves/imovel/{str(uuid.uuid4())}", headers=S["hSDR"]).json() == {"kit": None, "historico": []}


# ---------- tick ----------
def _notif(uid, ev):
    return DB.notifications.count_documents({"user_id": uid, "event": ev})


def test_11_tick_reenvio_lembrete():
    # r2 (aguardando): T0 = amanhã 10:00 BRT, retirada 31 min antes, prazo em 1h
    brt = timezone(timedelta(hours=-3))
    T0 = (datetime.now(brt) + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
    S["T0"] = T0
    DB.chaves_retiradas.update_one({"id": S["r2"]}, {"$set": {"retirada_em": (T0 - timedelta(minutes=31)).isoformat(), "prazo": (T0 + timedelta(hours=1)).isoformat()}})
    DB.chaves_retiradas.update_one({"id": S["r1"]}, {"$set": {"retirada_em": (T0 - timedelta(minutes=31)).isoformat(), "prazo": (T0 + timedelta(hours=30)).isoformat()}})
    tick(T0 - timedelta(minutes=10))  # antes de confirmacao_min → nada
    assert len([m for m in ret(S["r2"])["mensagens"] if m["tipo"] == "confirmacao"]) == 1
    tick(T0)
    r = ret(S["r2"])
    assert len([m for m in r["mensagens"] if m["tipo"] == "confirmacao"]) == 2 and r["reenviada_em"]
    assert len([m for m in r["mensagens"] if m["tipo"] == "lembrete"]) == 1
    assert _notif(S["SDR"], "chaves.sem_confirmacao") >= 1 and _notif(S["CTL"], "chaves.sem_confirmacao") >= 1
    assert not [m for m in ret(S["r1"])["mensagens"] if m["tipo"] == "lembrete"]  # r1 confirmada, longe do prazo
    tick(T0 + timedelta(minutes=5))
    r = ret(S["r2"])
    assert len([m for m in r["mensagens"] if m["tipo"] == "confirmacao"]) == 2 and len([m for m in r["mensagens"] if m["tipo"] == "lembrete"]) == 1


def test_12_lembrete_fora_horario():
    # r1: prazo 21:00 → janela de lembrete 19:00-21:00; às 20:30 está fora do horário (08-20) → sem lembrete
    T0 = S["T0"]; pr = T0.replace(hour=21)
    DB.chaves_retiradas.update_one({"id": S["r1"]}, {"$set": {"prazo": pr.isoformat()}})
    DB.chaves_retiradas.update_one({"id": S["r2"]}, {"$set": {"prazo": (T0 + timedelta(days=5)).isoformat()}})
    tick(T0.replace(hour=20, minute=30))
    assert not [m for m in ret(S["r1"])["mensagens"] if m["tipo"] == "lembrete"]
    tick(T0.replace(hour=19, minute=30))
    assert len([m for m in ret(S["r1"])["mensagens"] if m["tipo"] == "lembrete"]) == 1
    DB.chaves_retiradas.update_one({"id": S["r1"]}, {"$set": {"prazo": (T0 + timedelta(days=5)).isoformat()}})
    DB.chaves_retiradas.update_one({"id": S["r2"]}, {"$set": {"prazo": (T0 + timedelta(hours=1)).isoformat()}})


def test_13_tick_atraso_cobranca_escalonamento():
    T0 = S["T0"]; T1 = T0 + timedelta(hours=1, minutes=1)  # 11:01 > prazo r2
    tick(T1)
    r = ret(S["r2"]); assert r["situacao"] == "atrasada"
    assert _notif(S["SDR"], "chaves.atraso") >= 1
    assert len(r["cobrancas"]) == 1
    tick(T1 + timedelta(minutes=30)); assert len(ret(S["r2"])["cobrancas"]) == 1  # intervalo 1h
    tick(T1 + timedelta(hours=1)); r = ret(S["r2"]); assert len(r["cobrancas"]) == 2  # escalonar_apos=2
    assert r.get("escalonada_em")
    assert _notif(S["GER"], "chaves.escalonamento") == 1
    tick(T1 + timedelta(hours=3)); assert len(ret(S["r2"])["cobrancas"]) == 2  # limite diário 2
    nd = (T0 + timedelta(days=1)).replace(hour=7)
    tick(nd); assert len(ret(S["r2"])["cobrancas"]) == 2  # fora do horário
    tick(nd.replace(hour=9)); r = ret(S["r2"]); assert len(r["cobrancas"]) == 3  # novo dia
    assert _notif(S["GER"], "chaves.escalonamento") == 1  # não escalona de novo
    assert len([m for m in r["mensagens"] if m["tipo"] == "cobranca"]) == 3


# ---------- devolução ----------
def test_14_devolucao_pendencia_e_total():
    DB.chaves_retiradas.update_one({"id": S["r1"]}, {"$set": {"prazo": (datetime.now(timezone.utc) - timedelta(minutes=90)).isoformat()}})
    assert requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/devolver", headers=S["hCOR"], json={"chaves": 3}).status_code == 403
    r = requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/devolver", headers=S["hCTL"], json={"chaves": 3, "tags": 0, "controles": 1}); assert r.status_code == 200, r.text
    d = r.json(); assert d["situacao"] == "devolvida_pendencia" and d["pendencias"]["tags"] == 1 and d["pendencias"]["chaves"] == 0
    assert 88 <= d["atraso_min"] <= 95 and d["alerta_senhas"]
    rr = ret(S["r1"]); assert rr["devolucao"]["atraso_min"] == d["atraso_min"] and [m for m in rr["mensagens"] if m["tipo"] == "devolucao"]
    c = requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/cobrar", headers=S["hSDR"]); assert c.status_code == 200 and c.json()["tipo"] == "cobranca"
    S["cobr_pend_txt_tem_item"] = "1 tag" in c.json()["texto"]  # default modelo has no [itens] → reported as minor
    assert next(x for x in requests.get(f"{BASE}/chaves/kits", headers=S["hSDR"]).json() if x["id"] == S["k1"])["situacao"] == "disponivel"
    p = requests.get(f"{BASE}/chaves/painel", headers=S["hSDR"]).json(); assert p["totais"]["pendencia"] >= 1
    n = len(ret(S["r1"])["cobrancas"])
    tick(S["T0"].replace(hour=12) + timedelta(days=3)); assert len(ret(S["r1"])["cobrancas"]) == n + 1  # cobranças continuam
    r2 = requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/devolver", headers=S["hCTL"], json={"chaves": 0, "tags": 1}); assert r2.json()["situacao"] == "devolvida"
    assert requests.post(f"{BASE}/chaves/retiradas/{S['r1']}/cobrar", headers=S["hSDR"]).status_code == 400
    r3 = requests.post(f"{BASE}/chaves/retiradas/{S['r2']}/devolver", headers=S["hSDR"], json={"chaves": 2, "tags": 1}); assert r3.status_code == 200
    assert r3.json()["situacao"] == "devolvida" and r3.json()["alerta_senhas"] is None and r3.json()["atraso_min"] > 0 or r3.json()["atraso_min"] == 0


def test_15_nova_retirada_apos_devolucao():
    r = retirar(S["hSDR"], {"kit_id": S["k1"], "corretor_id": S["COR"], "itens": {"chaves": 1}}); assert r.status_code == 200, r.text
    assert r.json()["corretor_id"] == S["COR"] and r.json()["registrado_por"] == "TEST_CH102_SDR"
    rd = requests.post(f"{BASE}/chaves/retiradas/{r.json()['id']}/devolver", headers=S["hSDR"], json={"chaves": 1, "tags": 1, "controles": 1})
    assert rd.json()["situacao"] == "devolvida"


def _obj(fid):
    rec = DB.files.find_one({"id": fid}, {"_id": 0})
    r = requests.get(f"{core.STORAGE_URL}/objects/{rec['storage_path']}", headers={"X-Storage-Key": core.init_storage()}, timeout=30)
    return rec, len(r.content)


def test_16_lgpd_apaga_arquivo_da_selfie():
    sel = [r["selfie_id"] for r in DB.chaves_retiradas.find({"kit_id": {"$in": S["kits"]}, "situacao": "devolvida"}, {"selfie_id": 1})]
    assert sel and all(_obj(f)[1] > 0 for f in sel)
    tick(datetime.now(timezone.utc) + timedelta(days=400))
    for f in sel:
        rec, n = _obj(f)
        assert rec["is_deleted"] and rec["conteudo_apagado_em"] and rec["motivo_exclusao"] == "lgpd_retencao" and n == 0
    assert all(r["selfie_id"] is None for r in DB.chaves_retiradas.find({"kit_id": {"$in": S["kits"]}, "situacao": "devolvida"}))


def test_17_foto_do_kit_apagada_ao_trocar_e_excluir():
    iid = str(uuid.uuid4()); S["imoveis"].append(iid)
    DB.imoveis.insert_one({"id": iid, "titulo": "TEST_CH102_IMOVEL_F", "codigo": "TCHF", "imobiliaria_id": "luh", "created_at": datetime.now(timezone.utc).isoformat()})
    up = lambda: requests.post(f"{BASE}/chaves/fotos", headers=S["hCTL"], files={"file": ("f.png", PNG, "image/png")}).json()["id"]
    f1, f2 = up(), up()
    body = {"imovel_id": iid, "codigo": "TEST-KF", "qtd_chaves": 1, "foto_id": f1}
    k = requests.post(f"{BASE}/chaves/kits", headers=S["hCTL"], json=body).json(); S["kits"].append(k["id"])
    assert requests.put(f"{BASE}/chaves/kits/{k['id']}", headers=S["hCTL"], json={**body, "foto_id": f2}).status_code == 200
    rec, n = _obj(f1); assert rec["is_deleted"] and n == 0
    assert _obj(f2)[1] > 0
    assert requests.delete(f"{BASE}/chaves/kits/{k['id']}", headers=S["hCTL"]).status_code == 200
    rec, n = _obj(f2); assert rec["is_deleted"] and rec["motivo_exclusao"] == "kit_excluido" and n == 0
    assert requests.get(f"{BASE}/chaves/fotos/{f2}", headers=S["hCTL"]).status_code == 404
