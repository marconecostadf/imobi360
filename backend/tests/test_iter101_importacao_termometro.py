# Iteration 101: Importação de planilha (ler/validar/confirmar/relatório/desfazer), Termômetro (PUT/relatório/extração),
# Roleta editor validation only for participants (ausente=false). Only TEST_ data, everything created is deleted by id at the end.
import io, os, uuid
from collections import Counter
import pytest, requests
from pymongo import MongoClient
from openpyxl import Workbook, load_workbook

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6].upper()
PW = "Teste@1234"
S = {}  # shared state
CREATED = {"users": [], "leads": [], "importacoes": [], "roletas": [], "tmp": []}


def login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def mk_user(name, role, superior=None, produto=None, active=True):
    import bcrypt
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "termos_versao_aceita": 1})
    uid = str(uuid.uuid4())
    DB.users.insert_one({"id": uid, "name": name, "email": f"{name.lower()}@x.com", "role": role, "superior_id": superior, "active": active, "pending": False,
                         "cadastro_completo": True, "must_change_password": False, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(),
                         "termos_versao_aceita": adm.get("termos_versao_aceita"), "imobiliaria_id": "luh", "produto": produto or {"modo": "todos", "itens": []},
                         "permissions_extra": [], "perfil_atendimento": ["Todos"], "phone": "6199" + SUF[:0] + str(uuid.uuid4().int)[:7], "created_at": "2026-11-22T00:00:00+00:00"})
    CREATED["users"].append(uid)
    return uid


def mk_lead(nome, tel, cid):
    lid = str(uuid.uuid4())
    DB.leads.insert_one({"id": lid, "nome": nome, "telefone": tel, "telefone_e164": "+55" + tel, "corretor_id": cid, "status": "atribuido", "encerrado": None,
                         "created_at": "2026-11-01T12:00:00+00:00", "historico": [], "observacoes": [], "produto": {"id": "x", "nome": "x"}, "crm_etapa": "novo", "imobiliaria_id": "luh"})
    CREATED["leads"].append(lid)
    return lid


def csv_bytes(rows):
    return ("\n".join(";".join(r) for r in rows)).encode("utf-8")


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["adm"] = login("admin@luhimoveis.com.br", "Admin@123")
    prods = requests.get(f"{BASE}/produtos", headers=S["adm"]).json()
    S["lotA"], S["lotB"] = prods[0], prods[1]
    S["g"] = mk_user(f"TEST_IMP_GER{SUF}", "GERENTE")
    S["c1"] = mk_user(f"TEST_IMP_COR1{SUF}", "CORRETOR", superior=S["g"], produto={"modo": "focado", "itens": [S["lotA"]["id"]]})
    S["c2"] = mk_user(f"TEST_IMP_COR2{SUF}", "CORRETOR")
    S["inat"] = mk_user(f"TEST_IMP_INAT{SUF}", "CORRETOR", active=False)
    S["hg"] = login(f"test_imp_ger{SUF.lower()}@x.com", PW)
    S["h1"] = login(f"test_imp_cor1{SUF.lower()}@x.com", PW)
    S["h2"] = login(f"test_imp_cor2{SUF.lower()}@x.com", PW)
    S["exist"] = mk_lead(f"TEST_IMP_EXIST{SUF}", "61991234506", S["c1"])
    S["outro"] = mk_lead(f"TEST_IMP_OUTRO{SUF}", "61991234507", S["c2"])
    yield
    # cleanup by ids
    lids = list(set(CREATED["leads"] + [l for i in DB.importacoes.find({"id": {"$in": CREATED["importacoes"]}}) for l in i.get("leads", [])]))
    DB.agenda.delete_many({"lead_id": {"$in": lids}})
    DB.fu_eventos.delete_many({"lead_id": {"$in": lids}})
    DB.leads.delete_many({"id": {"$in": lids}})
    DB.importacoes.delete_many({"id": {"$in": CREATED["importacoes"]}})
    DB.import_tmp.delete_many({"$or": [{"id": {"$in": CREATED["tmp"]}}, {"por_id": {"$in": CREATED["users"]}}]})
    DB.roletas.delete_many({"id": {"$in": CREATED["roletas"]}})
    DB.notifications.delete_many({"$or": [{"user_id": {"$in": CREATED["users"]}}, {"message": {"$regex": SUF}}]})
    DB.sessions.delete_many({"user_id": {"$in": CREATED["users"]}})
    DB.users.delete_many({"id": {"$in": CREATED["users"]}})


ROWS = [["Cliente", "Celular", "Data", "Obs", "Temperatura"],
        [f"test_imp_a{SUF}", "(61) 99123-4501", "15/10/2026", "obs A", "Quente"],
        [f"TEST_IMP_B{SUF}", "+55 61 99123-4502", "2026-10-16", "", "morno"],
        [f"TEST_IMP_C{SUF}", "061991234503", "data ruim", "", "Frio"],
        ["", "61991234504", "", "", ""],
        [f"TEST_IMP_E{SUF}", "12345", "", "", ""],
        [f"TEST_IMP_A2{SUF}", "61991234501", "", "", ""],
        [f"TEST_IMP_EXIST{SUF}", "61991234506", "", "", ""],
        [f"TEST_IMP_OUTRO{SUF}", "61991234507", "", "", ""],
        [f"TEST_IMP_F{SUF}", "5561991234508", "", "", ""],
        [f"TEST_IMP_G{SUF}", "(61) 3333-4509", "", "", ""]]
MAPA = {"nome": 0, "telefone": 1, "data": 2, "anotacao": 3, "termometro": 4}


def ler(h, nome, dados):
    r = requests.post(f"{BASE}/importacao/ler", headers=h, files={"arquivo": (nome, dados)})
    if r.ok:
        CREATED["tmp"].append(r.json()["tmp_id"])
    return r


class TestImportacao:
    def test_ler_csv_sugestao(self):
        r = ler(S["h1"], "t.csv", csv_bytes(ROWS))
        assert r.status_code == 200, r.text
        a = r.json()["abas"][0]
        assert a["sugestao"] == MAPA
        assert a["total"] == 10
        S["tmp"], S["aba"] = r.json()["tmp_id"], a["nome"]

    def test_ler_xlsx_sugestao(self):
        wb = Workbook(); ws = wb.active
        for row in ROWS[:3]:
            ws.append(row)
        b = io.BytesIO(); wb.save(b)
        r = ler(S["h1"], "t.xlsx", b.getvalue())
        assert r.status_code == 200, r.text
        assert r.json()["abas"][0]["sugestao"] == MAPA

    def test_ler_formato_invalido(self):
        r = ler(S["h1"], "t.txt", b"a,b")
        assert r.status_code == 400

    def test_produtos_focado(self):
        r = requests.get(f"{BASE}/importacao/produtos", headers=S["h1"])
        assert r.status_code == 200
        assert [p["id"] for p in r.json()] == [S["lotA"]["id"]]
        r2 = requests.get(f"{BASE}/importacao/produtos", headers=S["h2"])
        assert len(r2.json()) > 1

    def test_validar_produto_nao_vendido(self):
        r = requests.post(f"{BASE}/importacao/validar", headers=S["h1"], json={"tmp_id": S["tmp"], "aba": S["aba"], "mapa": MAPA, "produto_id": S["lotB"]["id"]})
        assert r.status_code == 400

    def test_corretor_nao_importa_para_outro(self):
        r = requests.post(f"{BASE}/importacao/validar", headers=S["h1"], json={"tmp_id": S["tmp"], "aba": S["aba"], "mapa": MAPA, "produto_id": S["lotA"]["id"], "corretor_id": S["c2"]})
        assert r.status_code == 403

    def test_validar_resumo(self):
        r = requests.post(f"{BASE}/importacao/validar", headers=S["h1"], json={"tmp_id": S["tmp"], "aba": S["aba"], "mapa": MAPA, "produto_id": S["lotA"]["id"]})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["resumo"] == {"novos": 5, "existentes": 1, "erros": 4}, d["resumo"]
        st = {x["linha"]: x for x in d["linhas"]}
        assert st[2]["telefone"] == "61991234501" and st[2]["termometro"] == "quente" and st[2]["nome"] == f"TEST_IMP_A{SUF}"
        assert st[3]["telefone"] == "61991234502" and st[3]["telefone_e164"] == "+5561991234502"
        assert st[4]["telefone"] == "61991234503" and any("data inválida" in a for a in st[4]["avisos"])
        assert st[5]["motivo"] == "nome vazio"
        assert st[6]["motivo"] == "telefone inválido"
        assert "repetida" in st[7]["motivo"]
        assert st[8]["status"] == "existente" and st[8]["motivo"] == "Já existente"
        assert st[9]["status"] == "outro" and st[9]["motivo"] == "Lead já cadastrado no sistema"
        assert f"COR2{SUF}" not in str(st[9])
        assert st[10]["telefone"] == "61991234508" and st[11]["telefone"] == "6133334509"

    def test_confirmar(self):
        n_g = DB.notifications.count_documents({"user_id": S["g"]})
        r = requests.post(f"{BASE}/importacao/confirmar", headers=S["h1"], json={"tmp_id": S["tmp"], "aba": S["aba"], "mapa": MAPA, "produto_id": S["lotA"]["id"]})
        assert r.status_code == 200, r.text
        d = r.json(); S["iid"] = d["id"]; CREATED["importacoes"].append(d["id"])
        assert len(d["leads"]) == 5
        assert f"COR2{SUF}" not in str(d)
        crm = requests.get(f"{BASE}/config/meu-crm", headers=S["adm"])
        leads = list(DB.leads.find({"id": {"$in": d["leads"]}}, {"_id": 0}))
        etapas = {l["crm_etapa"] for l in leads}
        assert len(etapas) == 1
        a = next(l for l in leads if l["telefone"] == "61991234501")
        assert a["corretor_id"] == S["c1"] and a["origem"] == "Importação de planilha" and a["observacoes"][0]["texto"] == "obs A"
        assert a["termometro"]["valor"] == "quente" and a["created_at"].startswith("2026-10-15")
        S["leadA"] = a["id"]
        ex = DB.leads.find_one({"id": S["exist"]})
        assert DB.leads.count_documents({"telefone": "61991234506"}) == 1
        assert any("Planilha" in h.get("descricao", h.get("texto", str(h))) or "planilha" in str(h) for h in ex["historico"])
        assert DB.notifications.count_documents({"user_id": S["g"]}) > n_g, "gerente not notified for lead of other corretor"

    def test_relatorio_xlsx(self):
        r = requests.get(f"{BASE}/importacoes/{S['iid']}/relatorio", headers=S["h1"])
        assert r.status_code == 200 and "spreadsheet" in r.headers["content-type"]
        ws = load_workbook(io.BytesIO(r.content)).active
        vals = [[c for c in row] for row in ws.iter_rows(values_only=True)]
        assert vals[0][0] == "Linha" and len(vals) == 11
        assert f"COR2{SUF}" not in str(vals)
        r2 = requests.get(f"{BASE}/importacoes/{S['iid']}/relatorio", headers=S["h2"])
        assert r2.status_code == 403

    def test_termometro_permissoes(self):
        lid = S["leadA"]
        assert requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["h2"], json={"valor": "frio"}).status_code == 403
        assert requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["h1"], json={"valor": "xx"}).status_code == 400
        r = requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["h1"], json={"valor": "morno", "obs": "TEST obs"})
        assert r.status_code == 200 and r.json()["valor"] == "morno"
        assert requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["hg"], json={"valor": "frio"}).status_code == 200
        assert requests.put(f"{BASE}/leads/{lid}/termometro", headers=S["adm"], json={"valor": "quente"}).status_code == 200
        ld = DB.leads.find_one({"id": lid})
        assert [h["para"] for h in ld["termometro_hist"]] == ["quente", "morno", "frio", "quente"]
        assert any("Termômetro: Quente → Morno – TEST obs" in str(h) for h in ld["historico"])

    def test_termometro_relatorio(self):
        r = requests.get(f"{BASE}/termometro/relatorio", headers=S["h1"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["total"]["quente"] >= 1 and sum(d["total"].values()) == 6  # 5 imported + exist lead
        assert list(d["por_corretor"].keys()) == [f"TEST_IMP_COR1{SUF}"] or set(d["por_corretor"]) <= {f"TEST_IMP_COR1{SUF}", "-"}
        assert d["evolucao"].get("Quente → Morno") == 1

    def test_extracao_filtro_termometro(self):
        body = {"filtros": {"termometro": "quente"}, "colunas": ["nome", "termometro"], "page": 1, "limit": 500}
        r = requests.post(f"{BASE}/extracao/leads/preview", headers=S["adm"], json=body)
        assert r.status_code == 200, r.text
        nomes = [x["nome"] for x in r.json()["linhas"]]
        assert f"TEST_IMP_A{SUF}" in nomes and all(x["termometro"] == "Quente" for x in r.json()["linhas"])

    def test_extracao_nao_avaliado_respeita_escopo(self):
        body = {"filtros": {"termometro": "nao_avaliado"}, "colunas": ["nome", "corretor"], "page": 1, "limit": 2000}
        r = requests.post(f"{BASE}/extracao/leads/preview", headers=S["hg"], json=body)
        if r.status_code == 403:
            pytest.skip("gerente has no extracao.usar")
        assert r.status_code == 200, r.text
        nomes = [x["nome"] for x in r.json()["linhas"]]
        assert f"TEST_IMP_OUTRO{SUF}" not in nomes, "scope leak: nao_avaliado filter overrides the team $or scope"

    def test_desfazer(self):
        r = requests.post(f"{BASE}/importacoes/{S['iid']}/desfazer", headers=S["h1"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["removidos"] == 4 and d["mantidos"] == [f"TEST_IMP_A{SUF}"], d
        assert DB.leads.find_one({"id": S["leadA"]}) is not None
        assert DB.leads.find_one({"id": S["exist"]}) is not None
        assert requests.post(f"{BASE}/importacoes/{S['iid']}/desfazer", headers=S["h1"]).status_code == 400

    def test_gerente_importa_para_corretor(self):
        r = ler(S["hg"], "g.csv", csv_bytes([ROWS[0], [f"TEST_IMP_GG{SUF}", "61991234510", "", "", ""]]))
        tmp, aba = r.json()["tmp_id"], r.json()["abas"][0]["nome"]
        assert requests.post(f"{BASE}/importacao/validar", headers=S["hg"], json={"tmp_id": tmp, "aba": aba, "mapa": MAPA, "produto_id": S["lotA"]["id"], "corretor_id": S["c2"]}).status_code == 403
        cs = requests.get(f"{BASE}/importacao/corretores", headers=S["hg"]).json()
        assert S["c1"] in [c["id"] for c in cs] and S["c2"] not in [c["id"] for c in cs]
        r = requests.post(f"{BASE}/importacao/confirmar", headers=S["hg"], json={"tmp_id": tmp, "aba": aba, "mapa": MAPA, "produto_id": S["lotA"]["id"], "corretor_id": S["c1"]})
        assert r.status_code == 200, r.text
        CREATED["importacoes"].append(r.json()["id"])
        ld = DB.leads.find_one({"id": r.json()["leads"][0]})
        assert ld["corretor_id"] == S["c1"] and ld["created_by"] == S["g"]

    def test_100_leads_fu_distribuido(self):
        rows = [ROWS[0]] + [[f"TEST_IMP_M{i}{SUF}", f"619{80000000 + i:08d}", "", "", ""] for i in range(100)]
        r = ler(S["h2"], "m.csv", csv_bytes(rows))
        tmp, aba = r.json()["tmp_id"], r.json()["abas"][0]["nome"]
        r = requests.post(f"{BASE}/importacao/confirmar", headers=S["h2"], json={"tmp_id": tmp, "aba": aba, "mapa": MAPA, "produto_id": S["lotA"]["id"]})
        assert r.status_code == 200, r.text
        CREATED["importacoes"].append(r.json()["id"]); S["iid100"] = r.json()["id"]
        assert len(r.json()["leads"]) == 100
        lds = list(DB.leads.find({"id": {"$in": r.json()["leads"]}}, {"_id": 0, "fu_padrao": 1}))
        com = [l["fu_padrao"] for l in lds if l.get("fu_padrao")]
        if not com:
            pytest.skip("no active follow-up padrão sequence for this product/etapa")
        c = Counter(f["inicio"] for f in com)
        print("fu inicio distribution:", sorted(c.items()))
        assert max(c.values()) <= 20 and len(c) >= 5

    def test_desfazer_100(self):
        r = requests.post(f"{BASE}/importacoes/{S['iid100']}/desfazer", headers=S["h2"])
        assert r.status_code == 200 and r.json()["removidos"] == 100, r.text


class TestRoletaAusente:
    def _body(self, membros):
        return {"nome": f"TEST_ROL_{SUF}", "produto_id": S["lotB"]["id"], "status": "pausada", "membros": membros}

    def test_ausente_nao_atende_salva(self):
        # c1 is focado on lotA (does not sell lotB); inat is inactive
        r = requests.post(f"{BASE}/roletas", headers=S["adm"], json=self._body([{"user_id": S["c2"]}, {"user_id": S["c1"], "ausente": True}, {"user_id": S["inat"], "ausente": True}]))
        assert r.status_code == 200, r.text
        CREATED["roletas"].append(r.json()["id"]); S["rid"] = r.json()["id"]
        r2 = requests.put(f"{BASE}/roletas/{S['rid']}", headers=S["adm"], json=self._body([{"user_id": S["c2"]}, {"user_id": S["c1"], "ausente": True}, {"user_id": S["inat"], "ausente": True}]))
        assert r2.status_code == 200, r2.text

    def test_participante_nao_atende_409(self):
        r = requests.put(f"{BASE}/roletas/{S['rid']}", headers=S["adm"], json=self._body([{"user_id": S["c2"]}, {"user_id": S["c1"], "ausente": False}]))
        assert r.status_code == 409 and r.json()["detail"]["code"] == "produto_nao_atendido"

    def test_participante_inativo_400(self):
        r = requests.post(f"{BASE}/roletas", headers=S["adm"], json=self._body([{"user_id": S["c2"]}, {"user_id": S["inat"], "ausente": False}]))
        if r.ok:
            CREATED["roletas"].append(r.json()["id"])
        assert r.status_code == 400
