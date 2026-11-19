# Iter70: Pré-contrato Botânico (frente/verso) + Contrato de Corretagem 001/002, modelos editáveis com versões, divisão, dados automáticos.
# Requires: python3 tests/iter70_setup.py (state /tmp/iter70.json). Cleanup: python3 tests/iter70_cleanup.py
import io, json, os, asyncio, re
import pytest, requests
from pypdf import PdfReader
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
LID = "99475aa1-0ad1-428f-8839-e565634a9fc1"
LOT_A = "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
S = json.load(open("/tmp/iter70.json"))
ST = {}


def tok(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


def dbrun(coro_fn):
    async def w():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        return await coro_fn(db)
    return asyncio.run(w())


def pdf_text(b):
    r = PdfReader(io.BytesIO(b))
    return len(r.pages), [p.extract_text() for p in r.pages]


def norm(s):
    return re.sub(r"\s+", " ", s)


@pytest.fixture(scope="module")
def adm():
    return tok("admin@luhimoveis.com.br", "Admin@123")[0]


@pytest.fixture(scope="module")
def cor():
    return tok(S["cor"]["email"], "Teste@1234")[0]


@pytest.fixture(scope="module")
def ger():
    return tok(S["ger"]["email"], "Teste@1234")


def gen(h, pid, tipo, forcar=True):
    return requests.get(f"{API}/propostas/{pid}/precontrato", params={"tipo": tipo, "forcar": str(forcar).lower()}, headers=h)


class TestPreContrato:
    # --- create propostas (corretor -> aguardando_aprovacao, no e-mail) ---
    def test_01_create_proposta_conjuge(self, cor):
        lots = requests.get(f"{API}/lots", params={"loteamento_id": LID}, headers=cor).json()
        disp = [l for l in lots if l["status"] == "disponivel"]
        b = {"cliente_id": S["cli_cj"], "loteamento_id": LID, "lote_id": LOT_A, "params": {"parc_loteadora_qtd": 3, "parc_inter_qtd": 3}, "plano_id": "anual"}
        v = requests.post(f"{API}/propostas/validar", json=b, headers=cor).json()
        assert v["erros"] == [] and v["faltantes"] == [], v
        r = requests.post(f"{API}/propostas", json=b, headers=cor)
        assert r.status_code == 200, r.text
        ST["A"] = r.json()["id"]
        ST["lotB"] = next(l["id"] for l in disp if l["id"] != LOT_A)
        json.dump(ST, open("/tmp/iter70_props.json", "w"))
        assert r.json()["status"] == "aguardando_aprovacao"

    def test_02_faltando_409(self, cor):
        r = gen(cor, ST["A"], "ambos", False)
        assert r.status_code == 409, r.text
        d = r.json()["detail"]
        print("faltando:", d["faltando"])
        assert d["code"] == "dados_faltando"
        for x in ("CNPJ da imobiliária", "e-mail da imobiliária", "coligada do produto", "dimensões do lote", "confrontações do lote"):
            assert x in d["faltando"]
        assert "CPF do corretor" not in d["faltando"]
        assert d["message"].startswith("Dados faltando no documento: ")

    def test_03_corretor_cpf_missing(self, cor):
        dbrun(lambda db: db.users.update_one({"id": S["cor"]["id"]}, {"$unset": {"cpf": ""}}))
        try:
            r = gen(cor, ST["A"], "ambos", False)
            # proposta.corretor snapshot still has cpf; check documented behaviour
            print("faltando sem cpf (user):", r.json()["detail"]["faltando"] if r.status_code == 409 else r.status_code)
            ST["cpf_missing_detected"] = r.status_code == 409 and "CPF do corretor" in r.json()["detail"]["faltando"]
        finally:
            dbrun(lambda db: db.users.update_one({"id": S["cor"]["id"]}, {"$set": {"cpf": S["cor"]["cpf"]}}))
        # also: proposta snapshot without cpf
        dbrun(lambda db: db.propostas.update_one({"id": ST["A"]}, {"$unset": {"corretor.cpf": ""}}))
        dbrun(lambda db: db.users.update_one({"id": S["cor"]["id"]}, {"$unset": {"cpf": ""}}))
        try:
            r = gen(cor, ST["A"], "intermediacao", False)
            assert r.status_code == 409 and "CPF do corretor" in r.json()["detail"]["faltando"], r.text
            r = gen(cor, ST["A"], "intermediacao", True)
            n, t = pdf_text(r.content)
            assert "CPF: -" in norm(t[0])
        finally:
            dbrun(lambda db: db.users.update_one({"id": S["cor"]["id"]}, {"$set": {"cpf": S["cor"]["cpf"]}}))
            dbrun(lambda db: db.propostas.update_one({"id": ST["A"]}, {"$set": {"corretor.cpf": S["cor"]["cpf"]}}))

    def test_04_precontrato_pdf(self, cor):
        r = gen(cor, ST["A"], "precontrato")
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        n, t = pdf_text(r.content)
        assert n == 2
        f, v = norm(t[0]), norm(t[1])
        open("/tmp/i70_A_pre.txt", "w").write(f + "\n=====\n" + v)
        for s in ("PRÉ-CONTRATO", "VISTO APROVAÇÃO VENDA:", "TOTAL GRUPOCAP R$ 7.964,51", "TOTAL IMOBILIÁRIA R$ 10.240,09", "Informações do Adquirente", "Forma de pagamento - Entrada GRUPOCAP",
                  "Forma de pagamento - Comissão IMOBILIÁRIA", "Parcela 4 - -", "Parcela 6 - -", "RESIDENCIAL HORIZONTAL BOTÂNICO", "VALPARAÍSO DE GOIÁS", "INCC a. a.", "Anuais:", "18",
                  "TEST_I70 CONJUGE", "Comunhão parcial de bens", "Instagram", "R$ 18.204,60 (dezoito mil"):
            assert s in f, s
        for bad in ("Pendente", "Aguardando", "aguardando"):
            assert bad not in f and bad not in v
        assert "Cláusulas" in v and "Testemunhas" in v and "DATA:" in v

    def test_05_clauses_literal(self, cor):
        from precontrato_textos import CLAUSULAS
        r = gen(cor, ST["A"], "precontrato")
        v = norm(pdf_text(r.content)[1][1]).replace("- ", "")
        miss = []
        for t, x in CLAUSULAS:
            frag = norm(f"{t} {x}")
            # PDF extraction may hyphen/linebreak; compare words without spaces
            if frag.replace(" ", "") not in v.replace(" ", ""):
                miss.append(t)
        assert not miss, f"clauses not literal: {miss}"
        assert len(CLAUSULAS) == 14

    def test_06_intermediacao_pdf(self, cor):
        r = gen(cor, ST["A"], "intermediacao")
        n, t = pdf_text(r.content)
        assert n == 2
        p1, p2 = norm(t[0]), norm(t[1])
        open("/tmp/i70_A_int.txt", "w").write(p1 + "\n=====\n" + p2)
        assert "PÁGINA 001" in p1 and "PÁGINA 002" in p2
        assert "CONTRATO DE PRESTAÇÃO DE SERVIÇOS DE CORRETAGEM DE IMÓVEIS" in p1
        assert "TOTAL DA INTERMEDIAÇÃO: R$ 10.240,09" in p1
        assert "dez mil, duzentos e quarenta reais e nove centavos" in p1
        assert "R$ 5.688,94" in p1 and "R$ 4.551,15" in p1  # 10240.09*2.5/4.5 ; remainder
        cj = re.sub(r"\D", "", S["cj_cpf"]); cpf = S["cli_cj_cpf"]
        assert f"{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}" in p1
        assert f"{cj[:3]}.{cj[3:6]}.{cj[6:9]}-{cj[9:]}" in p1 and "e do(a) TEST_I70 CONJUGE" in p1
        assert "PIX" in p1 and "8 - -" in p1 and "4 - -" in p1
        assert "RESIDENCIAL HORIZONTAL BOTÂNICO-VALPARAÍSO DE GOIÁS/GO" in p1
        assert "Foro da Comarca de Valparaíso de Goiás, Estado de Goiás" in p2
        assert "CÔNJUGE / 2ºPROPONENTE" in p2 and "– PROPONENTE" in p2 and "Valparaíso de Goiás/GO," in p2
        for bad in ("Pendente", "Aguardando"):
            assert bad not in p1 + p2

    def test_07_ambos_4_pages(self, cor):
        r = gen(cor, ST["A"], "ambos")
        n, t = pdf_text(r.content)
        assert n == 4 and "VISTO APROVAÇÃO" in t[0] and "Cláusulas" in t[1] and "001" in t[2] and "002" in t[3]
        assert "pre_contrato_e_intermediacao" in r.headers.get("content-disposition", "")

    def test_08_invalid_tipo(self, cor):
        assert gen(cor, ST["A"], "xxx").status_code == 400

    def test_09_divisao_unit(self):
        import sys; sys.path.insert(0, "/app/backend")
        from docs_precontrato import divisao
        d = divisao(6223.07, {"corretor": {"valor": 2.5}}, {"intermediacao_pct": 4.5})
        assert d["corretor"] == 3457.26 and d["imobiliaria"] == 2765.81

    # --- proposta sem cônjuge e sem anuais ---
    def test_10_proposta_sem_conjuge(self, cor):
        b = {"cliente_id": S["cli_sol"], "loteamento_id": LID, "lote_id": ST["lotB"], "params": {"parc_loteadora_qtd": 3, "parc_inter_qtd": 3}, "plano_id": "60"}
        r = requests.post(f"{API}/propostas", json=b, headers=cor)
        assert r.status_code == 200, r.text
        ST["B"] = r.json()["id"]
        json.dump(ST, open("/tmp/iter70_props.json", "w"))

    # --- modelos ---
    def test_11_modelos_get(self, cor):
        r = requests.get(f"{API}/modelos-doc", headers=cor)
        assert r.status_code == 200
        d = r.json()
        ids = {m["id"]: m for m in d["modelos"]}
        assert set(ids) == {"precontrato_botanico_verso", "contrato_corretagem"}
        assert set(ids["contrato_corretagem"]["secoes"]) == {"pagina1", "declaracao", "pagina2"}
        assert "imob_nome" in d["campos"]
        ST["v_verso"] = ids["precontrato_botanico_verso"]["versao"]; ST["v_cor"] = ids["contrato_corretagem"]["versao"]
        ST["verso_html"] = ids["precontrato_botanico_verso"]["secoes"]["verso"]

    def test_12_modelos_perms(self, cor, ger):
        body = {"secoes": {"verso": ST["verso_html"] + "<p>X</p>"}}
        assert requests.put(f"{API}/modelos-doc/precontrato_botanico_verso", json=body, headers=cor).status_code == 403
        assert requests.put(f"{API}/modelos-doc/precontrato_botanico_verso", json=body, headers=ger[0]).status_code == 403
        assert requests.post(f"{API}/modelos-doc/precontrato_botanico_verso/restaurar/1", headers=ger[0]).status_code == 403

    def test_13_gerente_granted(self, ger):
        perms = list(ger[1]["permissions"]) + ["modelos_doc.editar"]
        dbrun(lambda db: db.users.update_one({"id": S["ger"]["id"]}, {"$set": {"permissoes_proprias": perms}}))
        h, _ = tok(S["ger"]["email"], "Teste@1234")
        same = requests.put(f"{API}/modelos-doc/precontrato_botanico_verso", json={"secoes": {"verso": ST["verso_html"]}}, headers=h)
        assert same.status_code == 200 and same.json()["versao"] == ST["v_verso"]  # unchanged → no new version

    def test_14_edit_creates_version_old_proposta_keeps_text(self, adm, cor):
        # A already generated (modelos_versao stored). Edit verso & corretagem.
        new = ST["verso_html"].replace("Fica convencionado que a comissão", "TESTEPALAVRA Fica convencionado que a comissão")
        r = requests.put(f"{API}/modelos-doc/precontrato_botanico_verso", json={"secoes": {"verso": new}}, headers=adm)
        assert r.status_code == 200 and r.json()["versao"] == ST["v_verso"] + 1
        m = requests.get(f"{API}/modelos-doc", headers=adm).json()["modelos"]
        mv = next(x for x in m if x["id"] == "precontrato_botanico_verso")
        assert mv["versao"] == ST["v_verso"] + 1 and mv["historico"][0]["por"] and "TESTEPALAVRA" in mv["secoes"]["verso"]
        # old proposta A → old text
        vA = pdf_text(gen(cor, ST["A"], "precontrato").content)[1][1]
        assert "TESTEPALAVRA" not in vA
        # new proposta B (first generation now) → new text
        vB = pdf_text(gen(cor, ST["B"], "precontrato").content)[1][1]
        assert "TESTEPALAVRA" in vB

    def test_15_sanitize_and_field_chip(self, adm):
        html = '<p style="text-align:center" onclick="x()">A <span class="campo-chip" contenteditable="false" data-campo="corretor_nome">[nome do corretor]</span> <script>alert(1)</script><a href="x">L</a></p>'
        r = requests.post(f"{API}/modelos-doc/precontrato_botanico_verso/preview", json={"secoes": {"verso": html}}, headers=adm)
        assert r.status_code == 200 and r.content[:4] == b"%PDF"
        t = norm(pdf_text(r.content)[1][0])
        assert "[nome do corretor]" in t and "alert" not in t

    def test_16_preview_corretagem(self, adm):
        r = requests.post(f"{API}/modelos-doc/contrato_corretagem/preview", json={"secoes": {}}, headers=adm)
        assert r.status_code == 200 and pdf_text(r.content)[0] == 2

    def test_17_restore(self, adm, cor):
        r = requests.post(f"{API}/modelos-doc/precontrato_botanico_verso/restaurar/{ST['v_verso']}", headers=adm)
        assert r.status_code == 200 and r.json()["versao"] == ST["v_verso"] + 2
        m = requests.get(f"{API}/modelos-doc", headers=adm).json()["modelos"]
        mv = next(x for x in m if x["id"] == "precontrato_botanico_verso")
        assert "TESTEPALAVRA" not in mv["secoes"]["verso"] and mv["historico"][0]["restaurada_de"] == ST["v_verso"]
        assert requests.post(f"{API}/modelos-doc/precontrato_botanico_verso/restaurar/999", headers=adm).status_code == 404
        # B keeps the version it was generated with (TESTEPALAVRA)
        assert "TESTEPALAVRA" in pdf_text(gen(cor, ST["B"], "precontrato").content)[1][1]

    def test_18_sem_conjuge_docs(self, cor):
        n, t = pdf_text(gen(cor, ST["B"], "ambos").content)
        assert n == 4
        f, p1, p2 = norm(t[0]), norm(t[2]), norm(t[3])
        open("/tmp/i70_B.txt", "w").write("\n=====\n".join(norm(x) for x in t))
        assert "Cônjuge/2º Comprador: -" in f and "Regime de casamento: -" in f
        assert re.search(r"Anuais: - - - -", f), "anuais row should be '-'"
        assert "e do(a)" not in p1
        assert "CÔNJUGE / 2ºPROPONENTE" not in p2

    # --- divisão ---
    def test_19_divisao(self, adm, cor):
        g = requests.get(f"{API}/propostas/{ST['A']}/divisao", headers=cor).json()
        assert g["total"] == "R$ 10.240,09" and g["corretor"] == "R$ 5.688,94" and g["imobiliaria"] == "R$ 4.551,15" and g["excecao"] is None
        assert requests.put(f"{API}/propostas/{ST['A']}/divisao", json={"corretor": 6000, "motivo": "x"}, headers=cor).status_code == 403
        assert requests.put(f"{API}/propostas/{ST['A']}/divisao", json={"corretor": 6000, "motivo": " "}, headers=adm).status_code == 400
        assert requests.put(f"{API}/propostas/{ST['A']}/divisao", json={"corretor": 99999, "motivo": "x"}, headers=adm).status_code == 400
        r = requests.put(f"{API}/propostas/{ST['A']}/divisao", json={"corretor": 6144.05, "motivo": "TEST motivo 60%"}, headers=adm)
        assert r.status_code == 200 and r.json()["corretor"] == 6144.05 and r.json()["imobiliaria"] == 4096.04
        g = requests.get(f"{API}/propostas/{ST['A']}/divisao", headers=adm).json()
        assert g["excecao"]["motivo"] == "TEST motivo 60%" and g["corretor"] == "R$ 6.144,05"
        p = requests.get(f"{API}/propostas/{ST['A']}", headers=adm).json()
        assert any("divisão da intermediação ajustada" in h["acao"] for h in p["historico"])
        p1 = norm(pdf_text(gen(cor, ST["A"], "intermediacao").content)[1][0])
        assert "R$ 6.144,05" in p1 and "R$ 4.096,04" in p1

    # --- dados automáticos ---
    def test_20_company_and_loteamento_changes(self, adm, cor):
        requests.put(f"{API}/settings/company", json={"razao_social": "TEST_IMOB NOVA", "cnpj": "11222333000181", "email": "test_imob@x.com"}, headers=adm).raise_for_status()
        lt = requests.get(f"{API}/loteamentos/{LID}", headers=adm).json()
        r = requests.put(f"{API}/loteamentos/{LID}", json={"nome": lt["nome"], "motor": lt["motor"], "organizacao": lt["organizacao"], "parent_id": lt.get("parent_id"),
                                                           "cidade": "TEST Cidade", "coligada": "TEST Coligada"}, headers=adm)
        assert r.status_code == 200, r.text
        n, t = pdf_text(gen(cor, ST["A"], "ambos").content)
        f, v, p1, p2 = [norm(x) for x in t]
        assert "TEST CIDADE" in f and "TEST COLIGADA" in f
        assert "TEST_IMOB NOVA" in v and "11.222.333/0001-81" in v
        assert "TEST_IMOB NOVA" in p1 and "CNPJ/MF 11.222.333/0001-81" in p1 and "test_imob@x.com" in p1 and "TEST_IMOB NOVA" in p2
        assert "TEST Cidade/GO" in p2
        r = gen(cor, ST["A"], "ambos", False)
        fal = r.json()["detail"]["faltando"] if r.status_code == 409 else []
        assert "CNPJ da imobiliária" not in fal and "coligada do produto" not in fal

    # --- approval: gerar_venda uses same divisão; documentos = new pdfs ---
    def test_21_approve_uses_divisao(self, adm):
        r = requests.post(f"{API}/propostas/{ST['A']}/decisao", json={"acao": "aprovar"}, headers=adm)
        assert r.status_code == 200, r.text
        p = requests.get(f"{API}/propostas/{ST['A']}", headers=adm).json()
        assert [d["nome"] for d in p["documentos"]] == ["pre_contrato.pdf", "contrato_intermediacao.pdf"]
        assert p["comissao_totais"]["corretor"]["valor"] == 6144.05
        coms = dbrun(lambda db: db.comissoes.find({"venda_id": ST["A"], "funcao": "corretor"}, {"_id": 0, "valor": 1}).to_list(20))
        assert round(sum(c["valor"] for c in coms), 2) == 6144.05
