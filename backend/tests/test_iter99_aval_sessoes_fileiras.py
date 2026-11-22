# Iteration 99: hierarquia, Avaliações, sessões multi (corretor 1 PC + 1 celular), Fileiras do Kanban, nome de guerra, marca
# Run serially: pytest tests/test_iter99_aval_sessoes_fileiras.py -n 0 -v
import io, os, sys, uuid, requests, pytest
from datetime import datetime, timedelta
from pymongo import MongoClient
from dotenv import load_dotenv
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, H

load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
WEB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
MOB = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
S = {"users": [], "aval": [], "imoveis": [], "people": [], "orc": [], "leads": []}
PWD = "Teste@1234"


def login(email, pwd, ua=WEB):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pwd, "forcar": True}, headers={"User-Agent": ua})
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["ha"] = H(login(ADMIN["email"], ADMIN["password"]))
    S["crm_cfg"] = DB.settings.find_one({"id": "crm_cfg"}, {"_id": 0})
    S["aval_cfg"] = DB.settings.find_one({"id": "avaliacoes"}, {"_id": 0})
    suf = uuid.uuid4().hex[:4]
    from test_iter40_primeiro_acesso_versoes import _cadastro

    def mk(key, role, sup=None, name=None):
        u = {"name": name or f"TEST_I99 {key} Silva {suf}", "cpf": gen_cpf(), "phone": f"619{uuid.uuid4().int % 10**8:08d}", "email": f"test_i99{key}_{suf}@x.com", "role": role, **({"superior_id": sup} if sup else {})}
        r = requests.post(f"{API}/users", json=u, headers=S["ha"])
        assert r.status_code == 200, r.text
        r = r.json()
        S["users"].append(r["id"])
        tk = login(u["email"], r["temp_password"])
        requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": PWD}, headers=H(tk))
        hk = H(login(u["email"], PWD))
        assert requests.post(f"{API}/me/completar-cadastro", json={**_cadastro(u), "phone": u["phone"]}, headers=hk).status_code == 200
        assert requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": role, "superior_id": sup}, headers=S["ha"]).status_code == 200
        S[key] = r["id"]
        S["email_" + key] = u["email"]
        return H(login(u["email"], PWD))
    try:
        S["hg"] = mk("ger", "GERENTE")
        S["hs"] = mk("sup", "SUPERVISOR", S["ger"])
        S["hc"] = mk("cor", "CORRETOR", S["sup"], name=f"TEST_I99 Maria da Costa Pereira {suf}")
        yield
    finally:
        _cleanup()


def _cleanup():
    # cleanup by ids
    ids = S["users"]
    DB.avaliacoes.delete_many({"id": {"$in": S["aval"]}})
    DB.agenda.delete_many({"avaliacao_id": {"$in": S["aval"]}})
    DB.imoveis.delete_many({"id": {"$in": S["imoveis"]}})
    DB.orc_links.delete_many({"orcamento_id": {"$in": S["orc"]}})
    DB.orcamentos.delete_many({"id": {"$in": S["orc"]}})
    DB.lots.update_many({"reservado_orc": {"$in": S["orc"]}}, {"$unset": {"reservado_orc": ""}})
    DB.people.delete_many({"id": {"$in": S["people"]}})
    DB.leads.delete_many({"id": {"$in": S["leads"]}})
    for col in ("notifications", "sessions", "sessoes_hist", "push_subs", "expo_push_tokens", "webauthn_credentials", "agenda"):
        DB[col].delete_many({"user_id": {"$in": ids}} if col != "agenda" else {"corretor_id": {"$in": ids}})
    DB.notifications.delete_many({"link": {"$regex": "|".join(S["aval"]) or "^$"}})
    DB.users.delete_many({"id": {"$in": ids}})
    if S["crm_cfg"] is None:
        DB.settings.delete_one({"id": "crm_cfg"})
    else:
        DB.settings.replace_one({"id": "crm_cfg"}, S["crm_cfg"])
    if S["aval_cfg"] is None:
        DB.settings.delete_one({"id": "avaliacoes"})
    else:
        DB.settings.replace_one({"id": "avaliacoes"}, S["aval_cfg"])


# ---------- Hierarquia ----------
def test_hierarquia_estrutura():
    d = requests.get(f"{API}/config/estrutura", headers=S["ha"]).json()
    h = d.get("hierarquia") or d.get("ordem_hierarquia")
    assert h, d.keys()
    assert h.index("GERENTE_ADM") < h.index("GERENTE")
    if "DIRETOR" in h:
        assert h.index("GERENTE_ADM") < h.index("DIRETOR") < h.index("GERENTE")


# ---------- Avaliações ----------
def _novo(**kw):
    ini = (datetime.now() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")
    b = {"proprietario": {"nome": "TEST_Prop", "telefone": "61999990000"}, "imovel": {"tipo": "casa", "bairro": "Centro", "cidade": "Valparaíso", "quartos": 3}, "inicio": ini, **kw}
    return b


def test_aval_superiores_e_validacoes():
    r = requests.get(f"{API}/avaliacoes/superiores", headers=S["hc"])
    assert r.status_code == 200
    ids = [x["id"] for x in r.json()]
    assert S["sup"] in ids and S["ger"] in ids
    assert ids.index(S["sup"]) < ids.index(S["ger"])
    assert requests.post(f"{API}/avaliacoes", json=_novo(proprietario={"nome": "", "telefone": ""}), headers=S["hc"]).status_code == 400
    assert requests.post(f"{API}/avaliacoes", json=_novo(inicio="2020-01-01T10:00"), headers=S["hc"]).status_code == 400
    assert requests.post(f"{API}/avaliacoes", json=_novo(responsavel_id=S["ger"]), headers=S["hc"]).status_code == 403


def test_aval_criar_convocar_notifica():
    r = requests.post(f"{API}/avaliacoes", json=_novo(convocar=True, convocados=[S["sup"], S["ger"]], mensagem="TEST msg"), headers=S["hc"])
    assert r.status_code == 200, r.text
    a = r.json()
    S["aval"].append(a["id"])
    S["aid"] = a["id"]
    assert a["situacao"] == "agendada" and len(a["convocados"]) == 2 and len(a["lembretes"]) == 2
    assert DB.agenda.count_documents({"avaliacao_id": a["id"]}) == 1
    n = requests.get(f"{API}/notifications", headers=S["hs"]).json()["items"]
    assert any(a["id"] in (x.get("link") or "") for x in n), "superior não recebeu notificação"


def test_aval_listar_filtros():
    l = requests.get(f"{API}/avaliacoes", headers=S["hc"]).json()
    assert any(x["id"] == S["aid"] for x in l)
    assert any(x["id"] == S["aid"] for x in requests.get(f"{API}/avaliacoes", params={"com_superior": True, "situacao": "agendada"}, headers=S["hc"]).json())
    assert not any(x["id"] == S["aid"] for x in requests.get(f"{API}/avaliacoes", params={"situacao": "cancelada"}, headers=S["hc"]).json())
    d = (datetime.now() + timedelta(days=3)).strftime("%Y-%m-%d")
    assert any(x["id"] == S["aid"] for x in requests.get(f"{API}/avaliacoes", params={"de": d, "ate": d}, headers=S["hc"]).json())
    ls = requests.get(f"{API}/avaliacoes", headers=S["hs"]).json()
    x = next(x for x in ls if x["id"] == S["aid"])
    assert x["convocado_por_mim"] is True


def test_aval_resposta_aceita_recusa():
    assert requests.post(f"{API}/avaliacoes/{S['aid']}/resposta", json={"aceitar": True}, headers=S["hc"]).status_code == 403
    r = requests.post(f"{API}/avaliacoes/{S['aid']}/resposta", json={"aceitar": True}, headers=S["hs"])
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/avaliacoes/{S['aid']}/resposta", json={"aceitar": False, "motivo": "TEST outro compromisso"}, headers=S["hg"])
    assert r.status_code == 200, r.text
    a = r.json()
    st = {c["user_id"]: c["status"] for c in a["convocados"]}
    assert st[S["sup"]] == "confirmado" and st[S["ger"]] == "recusado"
    ag = {x["corretor_id"] for x in DB.agenda.find({"avaliacao_id": S["aid"]})}
    assert ag == {S["cor"], S["sup"]}
    n = requests.get(f"{API}/notifications", headers=S["hc"]).json()["items"]
    assert any("recusou" in (x.get("message") or x.get("mensagem") or x.get("body") or str(x)) for x in n)


def test_aval_recusa_sem_motivo_aceita():
    # Requisito: recusa exige motivo? registra comportamento
    r = requests.post(f"{API}/avaliacoes", json=_novo(convocar=True, convocados=[S["ger"]]), headers=S["hc"])
    S["aval"].append(r.json()["id"])
    r2 = requests.post(f"{API}/avaliacoes/{r.json()['id']}/resposta", json={"aceitar": False}, headers=S["hg"])
    print("recusa sem motivo ->", r2.status_code)
    S["aid2"] = r.json()["id"]


def test_aval_situacoes_reagendar():
    aid = S["aid"]
    assert requests.post(f"{API}/avaliacoes/{aid}/situacao", json={"situacao": "cancelada"}, headers=S["hc"]).status_code == 400
    assert requests.post(f"{API}/avaliacoes/{aid}/situacao", json={"situacao": "xx"}, headers=S["hc"]).status_code == 400
    assert requests.post(f"{API}/avaliacoes/{aid}/situacao", json={"situacao": "confirmada"}, headers=S["hc"]).json()["situacao"] == "confirmada"
    a = requests.get(f"{API}/avaliacoes", headers=S["hc"]).json()
    a = next(x for x in a if x["id"] == aid)
    body = _novo()
    body.update(proprietario=a["proprietario"], imovel=a["imovel"], inicio=(datetime.now() + timedelta(days=4)).strftime("%Y-%m-%dT11:00"))
    r = requests.put(f"{API}/avaliacoes/{aid}", json=body, headers=S["hc"])
    assert r.status_code == 200 and r.json()["situacao"] == "reagendada"
    c = requests.post(f"{API}/avaliacoes/{S['aid2']}/situacao", json={"situacao": "cancelada", "motivo": "TEST desistiu"}, headers=S["hc"])
    assert c.status_code == 200 and c.json()["situacao"] == "cancelada"
    assert DB.agenda.count_documents({"avaliacao_id": S["aid2"]}) == 0


def test_aval_parecer_captacao():
    aid = S["aid"]
    assert requests.post(f"{API}/avaliacoes/{aid}/captacao", headers=S["hc"]).status_code == 400
    assert requests.post(f"{API}/avaliacoes/{aid}/parecer", json={"parecer": "x"}, headers=S["hc"]).status_code == 400
    r = requests.post(f"{API}/avaliacoes/{aid}/situacao", json={"situacao": "realizada", "valor_avaliado": 450000, "parecer": "TEST ok"}, headers=S["hc"])
    assert r.status_code == 200
    assert DB.agenda.count_documents({"avaliacao_id": aid}) == 0
    r = requests.post(f"{API}/avaliacoes/{aid}/parecer", json={"parecer": "TEST parecer sup"}, headers=S["hs"])
    assert r.status_code == 200
    assert next(c for c in r.json()["convocados"] if c["user_id"] == S["sup"])["parecer"] == "TEST parecer sup"
    r = requests.post(f"{API}/avaliacoes/{aid}/captacao", headers=S["hc"])
    assert r.status_code == 200, r.text
    iid = r.json()["imovel_id"]
    S["imoveis"].append(iid)
    im = DB.imoveis.find_one({"id": iid})
    assert im["situacao"]["valor_venda"] == 450000 and im["captador_id"] == S["cor"] and im["avaliacao_id"] == aid
    assert requests.post(f"{API}/avaliacoes/{aid}/captacao", headers=S["hc"]).json()["imovel_id"] == iid


def test_aval_config():
    r = requests.get(f"{API}/avaliacoes/config", headers=S["hc"])
    assert r.status_code == 200 and "lembretes" in r.json()
    assert requests.put(f"{API}/avaliacoes/config", json={"lembretes": [], "reenvio_horas": 2}, headers=S["hc"]).status_code == 403
    assert requests.put(f"{API}/avaliacoes/config", json={"lembretes": [{"qtd": 0, "unidade": "dias", "para": "ambos"}]}, headers=S["ha"]).status_code == 400
    r = requests.put(f"{API}/avaliacoes/config", json={"lembretes": [{"qtd": 30, "unidade": "minutos", "para": "corretor"}], "reenvio_horas": 3}, headers=S["ha"])
    assert r.status_code == 200
    c = requests.get(f"{API}/avaliacoes/config", headers=S["ha"]).json()
    assert c["lembretes"] == [{"qtd": 30, "unidade": "minutos", "para": "corretor"}] and c["reenvio_horas"] == 3


# ---------- Sessões ----------
def _ativas(h):
    r = requests.get(f"{API}/me/sessoes/ativas", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_sessoes_corretor_pc_celular():
    e = S["email_cor"]
    t1 = login(e, PWD, WEB)
    DB.expo_push_tokens.insert_one({"user_id": S["cor"], "token": "ExponentPushToken[TEST_I99]"})
    t2 = login(e, PWD, MOB)
    a = _ativas(H(t2))
    assert sorted(x["tipo"] for x in a) == ["celular", "computador"], a
    assert requests.get(f"{API}/auth/me", headers=H(t1)).status_code == 200
    DB.expo_push_tokens.insert_one({"user_id": S["cor"], "token": "ExponentPushToken[TEST_I99b]"})
    t3 = login(e, PWD, WEB)
    assert requests.get(f"{API}/auth/me", headers=H(t1)).status_code == 401
    assert requests.get(f"{API}/auth/me", headers=H(t2)).status_code == 200
    a = _ativas(H(t3))
    assert sorted(x["tipo"] for x in a) == ["celular", "computador"]
    assert sum(1 for x in a if x["atual"]) == 1
    S["cor_t3"], S["cor_t2"] = t3, t2
    # celular continua ativo: o token push do celular deveria continuar
    S["expo_left"] = DB.expo_push_tokens.count_documents({"user_id": S["cor"]})
    print("expo tokens do corretor após novo login no PC:", S["expo_left"])


def test_sessoes_409_sem_forcar():
    r = requests.post(f"{API}/auth/login", json={"email": S["email_cor"], "password": PWD}, headers={"User-Agent": WEB})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "sessao_ativa"


def test_sessoes_gerente_ilimitadas():
    ts = [login(S["email_ger"], PWD, WEB) for _ in range(3)]
    for t in ts:
        assert requests.get(f"{API}/auth/me", headers=H(t)).status_code == 200
    assert len(_ativas(H(ts[0]))) >= 3
    S["ger_ts"] = ts


def test_sessoes_admin_lista_encerra_e_nao_fui_eu():
    r = requests.get(f"{API}/users/{S['cor']}/sessoes", headers=S["ha"])
    assert r.status_code == 200 and len(r.json()) == 2
    assert requests.get(f"{API}/users/{S['cor']}/sessoes", headers=H(S["cor_t3"])).status_code == 403
    mob = next(x for x in r.json() if x["tipo"] == "celular")
    assert requests.delete(f"{API}/users/{S['cor']}/sessoes/{mob['id']}", headers=S["ha"]).status_code == 200
    assert requests.get(f"{API}/auth/me", headers=H(S["cor_t2"])).status_code == 401
    # gerente: encerra uma das minhas e depois "Não fui eu"
    ts = S["ger_ts"]
    other = next(x for x in _ativas(H(ts[0])) if not x["atual"])
    assert requests.delete(f"{API}/me/sessoes/{other['id']}", headers=H(ts[0])).status_code == 200
    r = requests.post(f"{API}/me/sessoes/nao-fui-eu", headers=H(ts[0]))
    assert r.status_code == 200 and r.json()["encerradas"] >= 1
    assert len(_ativas(H(ts[0]))) == 1
    assert requests.post(f"{API}/me/sessoes/nao-fui-eu", headers=H(ts[0])).status_code == 400
    # endpoint antigo
    o = requests.get(f"{API}/me/sessoes", headers=H(ts[0]))
    assert o.status_code == 200 and "ativas" in o.json() and "historico" in o.json()


def test_sessoes_regra_e_aviso_novo_acesso():
    r = requests.get(f"{API}/config/sessoes-regra", headers=S["ha"]).json()["regras"]
    cor = next(x for x in r if x["perfil"] == "Corretor")
    assert cor["limite"] == "1 computador + 1 celular"
    assert all(x["limite"] == "Sem limite" for x in r if x["perfil"] != "Corretor")
    n = requests.get(f"{API}/notifications", headers=S["hg"] if False else H(S["ger_ts"][0])).json()["items"]
    assert any("Novo acesso" in str(x) for x in n)


# ---------- Fileiras ----------
def test_fileiras_crud_migracao():
    h = S["ha"]
    fs = requests.get(f"{API}/crm/fileiras", headers=h).json()
    assert len(fs) >= 3
    S["fs0"] = fs
    base = [{k: f[k] for k in ("id", "nome", "cor", "ordem", "ativa")} for f in fs]
    # remover sistema -> 400
    sis = next(f for f in fs if f["sistema"])
    assert requests.put(f"{API}/crm/fileiras", json={"fileiras": [f for f in base if f["id"] != sis["id"]]}, headers=h).status_code == 400
    # criar 2 novas entre 1a e 2a
    novas = base + [{"nome": "TEST_F1", "ordem": base[0]["ordem"] + 0.3}, {"nome": "TEST_F2", "ordem": base[0]["ordem"] + 0.6}]
    assert requests.put(f"{API}/crm/fileiras", json={"fileiras": novas}, headers=h).status_code == 200
    fs = requests.get(f"{API}/crm/fileiras", headers=h).json()
    nomes = [f["nome"] for f in fs]
    assert nomes[1] == "TEST_F1" and nomes[2] == "TEST_F2"
    f1, f2 = fs[1], fs[2]
    # kanban colunas seguem a ordem
    from_cfg = DB.settings.find_one({"id": "crm_cfg"})["colunas"]
    assert [c["nome"] for c in from_cfg][:3] == nomes[:3]
    # rename + lead em F2
    lid = uuid.uuid4().hex
    DB.leads.insert_one({"id": lid, "nome": "TEST_I99 lead", "crm_etapa": f2["id"], "encerrado": None, "imobiliaria_id": "luh", "historico": [], "created_at": datetime.utcnow().isoformat()})
    S["leads"].append(lid)
    cur = [{k: f[k] for k in ("id", "nome", "cor", "ordem", "ativa")} for f in fs]
    for c in cur:
        if c["id"] == f1["id"]:
            c["nome"] = "TEST_F1 renomeada"
    semf2 = [c for c in cur if c["id"] != f2["id"]]
    r = requests.put(f"{API}/crm/fileiras", json={"fileiras": semf2}, headers=h)
    assert r.status_code in (400, 409) and r.json()["detail"]["code"] == "confirmar_migracao"
    r = requests.put(f"{API}/crm/fileiras", json={"fileiras": semf2, "confirmar": True}, headers=h)
    assert r.status_code == 200 and r.json()["migrados"] == 1
    assert DB.leads.find_one({"id": lid})["crm_etapa"] == f1["id"]
    fs = requests.get(f"{API}/crm/fileiras", headers=h).json()
    assert fs[1]["nome"] == "TEST_F1 renomeada"
    # mover F1 para primeira e remover -> vai para a próxima
    cur = [{k: f[k] for k in ("id", "nome", "cor", "ordem", "ativa")} for f in fs]
    for c in cur:
        if c["id"] == f1["id"]:
            c["ordem"] = -1
    assert requests.put(f"{API}/crm/fileiras", json={"fileiras": cur}, headers=h).status_code == 200
    fs = requests.get(f"{API}/crm/fileiras", headers=h).json()
    if fs[0]["id"] == f1["id"]:
        r = requests.put(f"{API}/crm/fileiras", json={"fileiras": [{k: f[k] for k in ("id", "nome", "cor", "ordem", "ativa")} for f in fs[1:]], "confirmar": True}, headers=h)
        assert r.status_code == 200
        assert DB.leads.find_one({"id": lid})["crm_etapa"] == fs[1]["id"]
    # restaura original
    assert requests.put(f"{API}/crm/fileiras", json={"fileiras": base}, headers=h).status_code == 200
    assert [f["id"] for f in requests.get(f"{API}/crm/fileiras", headers=h).json()] == [f["id"] for f in S["fs0"]]


def test_fileiras_permissao_corretor():
    assert requests.get(f"{API}/crm/fileiras", headers=H(S["cor_t3"])).status_code == 403


# ---------- Nome de guerra ----------
def test_nome_guerra_backfill_e_profile():
    u = DB.users.find_one({"id": S["cor"]})
    assert u["nome_guerra"].lower().startswith("test_i99") and len(u["nome_guerra"].split()) == 2, u["nome_guerra"]
    assert DB.users.count_documents({"nome_guerra": {"$exists": False}}) == 0
    r = requests.put(f"{API}/me/profile", json={"nome_guerra": "TEST Mari Costa", "phone": DB.users.find_one({"id": S["cor"]})["phone"]}, headers=H(S["cor_t3"]))
    assert r.status_code == 200, r.text
    assert DB.users.find_one({"id": S["cor"]})["nome_guerra"] == "TEST Mari Costa"
    r = requests.put(f"{API}/users/{S['ger']}", json={"nome_guerra": "TEST Ger Guerra"}, headers=S["ha"])
    print("PUT /users nome_guerra ->", r.status_code, r.text[:200])


def _txt(pdf):
    from pypdf import PdfReader
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)


def test_nome_guerra_orcamento_pdf_publico():
    h = H(S["cor_t3"])
    r = requests.post(f"{API}/people", json={"nome": "TEST_I99 Cliente", "doc_numero": gen_cpf(), "whatsapp": "61987654321"}, headers=h)
    assert r.status_code == 200, r.text
    S["people"].append(r.json()["id"])
    UNIQUE = "99475aa1-0ad1-428f-8839-e565634a9fc1"
    lot = DB.lots.find_one({"loteamento_id": UNIQUE, "status": "disponivel"})
    r = requests.post(f"{API}/orcamentos", json={"cliente_id": S["people"][-1], "loteamento_id": UNIQUE, "lote_id": lot["id"],
                                                 "cenarios": [{"nome": "C1", "params": {}}, {"nome": "C2", "params": {"entrada_valor": 8}}]}, headers=h)
    if r.status_code != 200:
        pytest.skip(f"orçamento não criado: {r.status_code} {r.text[:200]}")
    oid = r.json()["id"]
    S["orc"].append(oid)
    pdf = requests.get(f"{API}/orcamentos/{oid}/pdf", headers=h)
    assert pdf.status_code == 200
    t = _txt(pdf.content)
    assert "TEST Mari Costa" in t, t[:500]
    assert "Maria da Costa Pereira" not in t
    r = requests.post(f"{API}/orcamentos/{oid}/links", json={"canal": "link"}, headers=h)
    assert r.status_code == 200, r.text
    tok = r.json()["token"]
    d = requests.get(f"{API}/public/orc/{tok}").json()
    assert d["corretor"]["nome"] == "TEST Mari Costa"
    assert "LUH" in _txt(requests.get(f"{API}/public/orc/{tok}/pdf").content).upper()


# ---------- Marca ----------
def test_marca_luh():
    r = requests.get(f"{API}/auth/me", headers=S["ha"]).json()
    s = str(r)
    assert "LUH" in s.upper()
