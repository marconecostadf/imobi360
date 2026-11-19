# Iter71: Contrato de intermediação (modelo editável) em Unique / Reserva (Mirante do Vale) / padrão (Vale do Sol E1) + assinatura via link (WhatsApp).
# Requires: python3 tests/iter70_setup.py ; python3 tests/iter71_snapshot.py save. Cleanup: python3 tests/iter71_snapshot.py restore ; python3 tests/iter70_cleanup.py
import io, json, os, asyncio, re, base64, struct, zlib
import pytest, requests
from pypdf import PdfReader
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
UNI = "8ccbd960-8fcf-470c-a704-a48252529b7e"
MIR = "70277624-f6e4-4a4b-b547-4fb64b764fa2"
VDS = "2d4975fc-84ef-4a11-b881-d081faa54c46"
S = json.load(open("/tmp/iter70.json"))
ST = {}
DIV_MSG = "divisão da intermediação (cadastre em Comissão / Intermediação do produto)"


def tok(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def dbrun(fn):
    async def w():
        db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
        return await fn(db)
    return asyncio.run(w())


def pdf_text(b):
    r = PdfReader(io.BytesIO(b))
    return len(r.pages), [re.sub(r"\s+", " ", p.extract_text() or "") for p in r.pages]


def png():
    w, h = 200, 80
    raw = b"".join(b"\x00" + bytes((x * 7 + y * 13) % 256 for x in range(w * 3)) for y in range(h))
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    b = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(b).decode()


@pytest.fixture(scope="module")
def adm():
    return tok("admin@luhimoveis.com.br", "Admin@123")


@pytest.fixture(scope="module")
def cor():
    return tok(S["cor"]["email"], "Teste@1234")


def gen(h, pid, tipo, forcar=True):
    return requests.get(f"{API}/propostas/{pid}/precontrato", params={"tipo": tipo, "forcar": str(forcar).lower()}, headers=h)


def criar(h, lid, cli, key):
    lots = requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=h).json()
    lot = next(l for l in lots if l["status"] == "disponivel")
    b = {"cliente_id": cli, "loteamento_id": lid, "lote_id": lot["id"], "params": {}}
    v = requests.post(f"{API}/propostas/validar", json=b, headers=h).json()
    assert v["erros"] == [] and v["faltantes"] == [], v
    b["plano_id"] = v["plano_id"]
    r = requests.post(f"{API}/propostas", json=b, headers=h)
    assert r.status_code == 200, r.text
    ST[key] = r.json()["id"]
    ST[key + "_partes"] = {p["nome"]: p["valor"] for p in v["resultado"]["entrada"]["partes"]}
    json.dump(ST, open("/tmp/iter71_props.json", "w"))
    assert r.json()["status"] == "aguardando_aprovacao"


class TestIntermediacaoProdutos:
    # Unique
    def test_01_create_unique(self, cor):
        criar(cor, UNI, S["cli_cj"], "U")
        assert "Comissão imobiliária" in ST["U_partes"]

    def test_02_precontrato_tipo_only_botanico(self, cor):
        for t in ("precontrato", "ambos"):
            r = gen(cor, ST["U"], t)
            assert r.status_code == 400, (t, r.status_code)
            assert "Botânico" in r.json()["detail"]

    def test_03_unique_sem_divisao_409(self, cor):
        r = gen(cor, ST["U"], "intermediacao", False)
        assert r.status_code == 409, r.text
        print("U faltando:", r.json()["detail"]["faltando"])
        assert DIV_MSG in r.json()["detail"]["faltando"]

    def test_04_unique_pdf_forcar(self, cor):
        r = gen(cor, ST["U"], "intermediacao")
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        n, t = pdf_text(r.content)
        open("/tmp/i71_U_int.txt", "w").write("\n=====\n".join(t))
        assert n == 2 and "PÁGINA 001" in t[0] and "PÁGINA 002" in t[1]
        tot = f"{ST['U_partes']['Comissão imobiliária']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        assert f"TOTAL DA INTERMEDIAÇÃO: R$ {tot}" in t[0]
        assert "CONDOMÍNIO UNIQUE" in t[0].upper()
        ST["U_tot"] = tot

    def test_05_unique_sem_divisao_imob_prints_total(self, cor):
        # spec: imob prints total value, corretor '-'
        t = pdf_text(gen(cor, ST["U"], "intermediacao").content)[1][0]
        g = requests.get(f"{API}/propostas/{ST['U']}/divisao", headers=cor).json()
        print("divisao U:", g)
        assert g["corretor"] == "-"
        assert g["imobiliaria"] == f"R$ {ST['U_tot']}", f"imobiliária should be total, got {g['imobiliaria']}"

    def test_06_unique_com_divisao(self, adm, cor):
        dbrun(lambda db: db.loteamentos.update_one({"id": UNI}, {"$set": {"regras_comissao.corretor": {"tipo": "pct", "valor": 2, "base": "desconto"}}}))
        g = requests.get(f"{API}/propostas/{ST['U']}/divisao", headers=cor).json()
        tot = ST["U_partes"]["Comissão imobiliária"]
        c = round(tot * 2 / 5, 2)
        exp_c = "R$ " + f"{c:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        exp_i = "R$ " + f"{round(tot - c, 2):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        print("divisao U c/ regra:", g, exp_c, exp_i)
        assert g["corretor"] == exp_c and g["imobiliaria"] == exp_i and g["faltando"] is not None
        assert DIV_MSG not in g["faltando"]
        t = pdf_text(gen(cor, ST["U"], "intermediacao").content)[1][0]
        assert exp_c in t and exp_i in t
        ST["U_c"] = c

    def test_07_unique_aprovar_docs(self, adm):
        r = requests.post(f"{API}/propostas/{ST['U']}/decisao", json={"acao": "aprovar"}, headers=adm)
        assert r.status_code == 200, r.text
        p = requests.get(f"{API}/propostas/{ST['U']}", headers=adm).json()
        nomes = [d["nome"] for d in p["documentos"]]
        print("U docs:", nomes, "comissao_totais:", p.get("comissao_totais"))
        ST["U_docs"] = nomes
        ST["U_links"] = {a["papel"]: a["link"] for a in p["assinaturas"]}
        assert nomes == ["ficha_fluxo_pagamento_urba.pdf", "contrato_intermediacao.pdf"]
        assert not any("intermediacao_luh" in n or n.endswith(".docx") for n in nomes)

    def test_08_unique_comissao_corretor_matches_contract(self, adm):
        p = requests.get(f"{API}/propostas/{ST['U']}", headers=adm).json()
        v = (p.get("comissao_totais") or {}).get("corretor", {}).get("valor")
        print("financeiro corretor:", v, "contrato:", ST["U_c"])
        assert v == ST["U_c"], f"financeiro corretor {v} != contrato {ST['U_c']}"

    def test_09_stored_pdf_intermediacao(self, adm):
        p = requests.get(f"{API}/propostas/{ST['U']}", headers=adm).json()
        idx = [d["nome"] for d in p["documentos"]].index("contrato_intermediacao.pdf")
        r = requests.get(f"{API}/propostas/{ST['U']}/doc/{idx}", headers=adm)
        n, t = pdf_text(r.content)
        assert r.status_code == 200 and n == 2 and "PÁGINA 001" in t[0]

    # Reserva (Mirante do Vale)
    def test_10_create_mirante(self, cor):
        criar(cor, MIR, S["cli_sol"], "R")
        assert "LUH IMÓVEIS" in ST["R_partes"]

    def test_11_mirante_409_and_pdf(self, cor):
        assert gen(cor, ST["R"], "precontrato").status_code == 400
        r = gen(cor, ST["R"], "intermediacao", False)
        assert r.status_code == 409 and DIV_MSG in r.json()["detail"]["faltando"], r.text
        n, t = pdf_text(gen(cor, ST["R"], "intermediacao").content)
        open("/tmp/i71_R_int.txt", "w").write("\n=====\n".join(t))
        tot = f"{ST['R_partes']['LUH IMÓVEIS']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        assert n == 2 and f"TOTAL DA INTERMEDIAÇÃO: R$ {tot}" in t[0]

    def test_12_mirante_aprovar_docs(self, adm):
        r = requests.post(f"{API}/propostas/{ST['R']}/decisao", json={"acao": "aprovar"}, headers=adm)
        assert r.status_code == 200, r.text
        p = requests.get(f"{API}/propostas/{ST['R']}", headers=adm).json()
        nomes = [d["nome"] for d in p["documentos"]]
        print("R docs:", nomes)
        ST["R_links"] = {a["papel"]: a["link"] for a in p["assinaturas"]}
        assert nomes[-1] == "contrato_intermediacao.pdf"
        assert "proposta_de_compra.pdf" in nomes or any(n.endswith(".pdf") and n != "contrato_intermediacao.pdf" for n in nomes)

    # padrão
    def test_13_padrao(self, cor, adm):
        criar(cor, VDS, S["cli_sol"], "P")
        r = gen(cor, ST["P"], "intermediacao")
        assert r.status_code == 400 and "R$ 0,00" in r.text, r.text  # sem parte da imobiliária: não há contrato
        r = requests.post(f"{API}/propostas/{ST['P']}/decisao", json={"acao": "aprovar"}, headers=adm)
        assert r.status_code == 200, r.text
        p = requests.get(f"{API}/propostas/{ST['P']}", headers=adm).json()
        assert "contrato_intermediacao.pdf" not in [d["nome"] for d in p["documentos"]]

    # WhatsApp + public signing
    def test_14_registro_envio(self, cor):
        r = requests.post(f"{API}/propostas/{ST['U']}/registro-envio", json={"canal": "whatsapp"}, headers=cor)
        assert r.status_code == 200 and r.json()["ok"]
        p = requests.get(f"{API}/propostas/{ST['U']}", headers=cor).json()
        assert any(e["canal"] == "whatsapp" and e.get("por") == S["cor"]["name"] for e in p["envios"])
        assert "conjuge" in ST["U_links"] and ST["U_links"]["conjuge"] != ST["U_links"]["adquirente"]
        assert "/assinar/" in ST["U_links"]["adquirente"]

    def test_15_public_page_lists_docs(self):
        t = ST["U_links"]["adquirente"].rsplit("/", 1)[1]
        r = requests.get(f"{API}/public/assinatura/{t}")
        assert r.status_code == 200, r.text
        assert r.json()["documentos"] == ST["U_docs"]
        d = requests.get(f"{API}/public/assinatura/{t}/doc/1")
        ST["U_pages_before"] = pdf_text(d.content)[0]

    def test_16_sign_and_registry(self):
        t = ST["U_links"]["adquirente"].rsplit("/", 1)[1]
        assert requests.post(f"{API}/public/assinatura/{t}", json={"imagem": "data:image/jpeg;base64,xx", "aceite": True}).status_code == 400
        r = requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png(), "aceite": True})
        assert r.status_code == 200, r.text
        assert requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png(), "aceite": True}).status_code == 400
        j = requests.get(f"{API}/public/assinatura/{t}").json()
        assert j["eu"]["signed_at"]
        n, txt = pdf_text(requests.get(f"{API}/public/assinatura/{t}/doc/1").content)
        print("pages before/after", ST["U_pages_before"], n, txt[-1][:300])
        assert n > ST["U_pages_before"]
        n0, _ = pdf_text(requests.get(f"{API}/public/assinatura/{t}/doc/0").content)
        assert n0 >= 1

    def test_17_conjuge_token_sign(self):
        t = ST["U_links"]["conjuge"].rsplit("/", 1)[1]
        j = requests.get(f"{API}/public/assinatura/{t}").json()
        assert j["eu"]["papel"] == "conjuge"
        assert requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png(), "aceite": True}).status_code == 200
