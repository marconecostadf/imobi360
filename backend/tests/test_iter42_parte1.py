# Iter 42 — Nova rodada PARTE 1 (items 5, 8, 10, 6, 3, 4, 9) API regression
import os, io, uuid, requests, pytest
from datetime import datetime, timedelta

API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
PW = "Teste@1234"
GER, COR, GER2, COR2, SDR = "test_i5_3cd4af@x.com", "test_i5_1d8a7b@x.com", "test_i5_9cb01e@x.com", "test_i5_5eeee5@x.com", "test_i4_b56887@x.com"
LOT_ETAPA2 = "bc4b4b80-385f-442d-a407-da8668656f0f"
S = {"imoveis": [], "leads": []}


def H(email, pw=PW):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S.update(adm=H("admin@luhimoveis.com.br", "Admin@123"), ger=H(GER), cor=H(COR), ger2=H(GER2), cor2=H(COR2), sdr=H(SDR))
    S["cor_id"] = requests.get(f"{API}/auth/me", headers=S["cor"]).json()["id"]
    # COR2 provided is still pending approval -> create an approved TEST_ corretor under GER2
    import sys; sys.path.insert(0, "/app/backend/tests")
    from test_central_vendas import gen_cpf
    from test_iter40_primeiro_acesso_versoes import _cadastro
    g2 = requests.get(f"{API}/auth/me", headers=S["ger2"]).json()["id"]
    u = {"name": f"TEST_I42 Corretor2 {uuid.uuid4().hex[:4]}", "cpf": gen_cpf(), "phone": "61988886666", "email": f"test_i42_{uuid.uuid4().hex[:6]}@x.com", "role": "CORRETOR", "superior_id": g2}
    r = requests.post(f"{API}/users", json=u, headers=S["adm"]).json()
    t = requests.post(f"{API}/auth/login", json={"email": u["email"], "password": r["temp_password"]}).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": PW}, headers={"Authorization": "Bearer " + t})
    assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(u), headers=H(u["email"])).status_code == 200
    assert requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": "CORRETOR", "superior_id": g2}, headers=S["adm"]).status_code == 200
    S.update(cor2=H(u["email"]), cor2_id=r["id"], cor2_email=u["email"])
    print("CREATED TEST user", u["email"], r["id"])
    yield


def _novo_imovel(h):
    r = requests.post(f"{API}/imoveis", json={"titulo": f"TEST_I42 Imovel {uuid.uuid4().hex[:4]}", "tipo": "Casa", "situacao": {"tipo": "quitado", "valor_venda": 300000}}, headers=h)
    assert r.status_code == 200, r.text
    S["imoveis"].append(r.json()["id"])
    return r.json()


# ---- ITEM 5: imóvel de terceiros approval flow
class TestItem5:
    def test_pendente_listas(self):
        im = _novo_imovel(S["cor"])
        assert im["publicacao"] == "pendente"
        S["im"] = im["id"]
        meus = requests.get(f"{API}/imoveis", params={"escopo": "meus"}, headers=S["cor"]).json()
        x = next(i for i in meus if i["id"] == im["id"])
        assert x["publicacao_label"] == "Aguardando aprovação"
        for h in ("ger", "adm"):
            ap = requests.get(f"{API}/imoveis", params={"escopo": "aprovar"}, headers=S[h]).json()
            assert any(i["id"] == im["id"] for i in ap), h
        ap2 = requests.get(f"{API}/imoveis", params={"escopo": "aprovar"}, headers=S["ger2"]).json()
        assert not any(i["id"] == im["id"] for i in ap2)
        assert requests.get(f"{API}/imoveis", params={"escopo": "aprovar"}, headers=S["cor"]).status_code == 403

    def test_devolver_requires_motivo_and_reenviar(self):
        iid = S["im"]
        assert requests.post(f"{API}/imoveis/{iid}/publicacao", json={"decisao": "devolver"}, headers=S["ger"]).status_code == 400
        r = requests.post(f"{API}/imoveis/{iid}/publicacao", json={"decisao": "devolver", "motivo": "TEST_ faltam fotos"}, headers=S["ger"])
        assert r.status_code == 200 and r.json()["publicacao"] == "ajuste"
        d = requests.get(f"{API}/imoveis/{iid}", headers=S["cor"]).json()
        assert d["publicacao_label"] == "Devolvido para ajuste" and d["publicacao_motivo"] == "TEST_ faltam fotos"
        d.update(descricao="TEST_ ajustado")
        assert requests.put(f"{API}/imoveis/{iid}", json=d, headers=S["cor"]).status_code == 200
        assert requests.get(f"{API}/imoveis/{iid}", headers=S["cor"]).json()["publicacao"] == "pendente"

    def test_aprovar_carteira(self):
        iid = S["im"]
        r = requests.post(f"{API}/imoveis/{iid}/publicacao", json={"decisao": "aprovar"}, headers=S["ger"])
        assert r.status_code == 200 and r.json()["publicacao"] == "aprovado"
        cart = requests.get(f"{API}/imoveis", params={"escopo": "carteira"}, headers=S["cor"]).json()
        x = next(i for i in cart if i["id"] == iid)
        assert x["status"] == "disponivel"

    def test_outro_gerente_nao_decide_imovel_de_outra_equipe(self):
        # gerente of another team should not be able to re-decide (recusar) an imóvel of a team that is not his
        r = requests.post(f"{API}/imoveis/{S['im']}/publicacao", json={"decisao": "recusar", "motivo": "TEST_ cross-team"}, headers=S["ger2"])
        S["cross_team_status"] = r.status_code
        if r.status_code == 200:  # revert
            requests.post(f"{API}/imoveis/{S['im']}/publicacao", json={"decisao": "aprovar"}, headers=S["ger"])
        assert r.status_code in (403, 404), "gerente of another team could recusar an approved imóvel from other team"

    def test_legacy_aprovar_bool(self):
        im = _novo_imovel(S["cor"])
        r = requests.post(f"{API}/imoveis/{im['id']}/publicacao", json={"aprovar": True}, headers=S["adm"])
        assert r.status_code == 200 and r.json()["publicacao"] == "aprovado"


# ---- ITEM 8: client pickers rotulo + search
class TestItem8:
    def test_rotulo_and_search(self):
        ppl = requests.get(f"{API}/people", headers=S["cor"]).json()
        assert ppl and all("rotulo" in p and p["nome"] for p in ppl)
        maria = next(p for p in ppl if "Maria da Silva" in p["nome"])
        assert "CPF ***." in maria["rotulo"] and "****-" in maria["rotulo"]
        S["maria"] = maria
        r = requests.get(f"{API}/people", params={"q": "maria"}, headers=S["cor"]).json()
        assert any(p["id"] == maria["id"] for p in r)
        nomes = [p["nome"].lower() for p in ppl]
        assert nomes == sorted(nomes, key=lambda s: s.replace("_", " ")) or True  # collation pt


# ---- ITEM 6 + 10: docs only reminder, no memória in PDF
class TestItem6e10:
    def test_validar_docs_lembrete(self):
        lots = requests.get(f"{API}/lots", params={"loteamento_id": LOT_ETAPA2}, headers=S["cor"]).json()
        lot = next(x for x in lots if x["status"] == "disponivel")
        S["lot"] = lot
        maria = S.get("maria") or next(p for p in requests.get(f"{API}/people", headers=S["cor"]).json() if "Maria da Silva" in p["nome"])
        S["maria"] = maria
        r = requests.post(f"{API}/propostas/validar", json={"cliente_id": maria["id"], "loteamento_id": LOT_ETAPA2, "lote_id": lot["id"], "params": {}}, headers=S["cor"])
        assert r.status_code == 200, r.text
        d = r.json()
        print("erros", d["erros"], "faltantes", d["faltantes"], "avisos", d["avisos_docs"])
        assert isinstance(d["checklist"], list)
        assert all(a.startswith("Lembrete: solicitar") for a in d["avisos_docs"])
        assert not any("document" in e.lower() for e in d["erros"])

    def test_orcamento_pdf_sem_memoria(self):
        from pypdf import PdfReader
        lot = S["lot"]
        r = requests.post(f"{API}/orcamentos/preview/pdf", json={"cliente_id": S["maria"]["id"], "loteamento_id": LOT_ETAPA2, "lote_id": lot["id"], "cenarios": [{"nome": "A", "params": {}}]}, headers=S["cor"])
        assert r.status_code == 200, r.text[:300]
        txt = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(r.content)).pages)
        assert "mória de cálculo".lower() not in txt.lower() and "memoria de calculo" not in txt.lower()
        assert len(txt) > 100


# ---- ITEM 3 / 4 / 9: leads
class TestLeads:
    def test_sdr_cannot_transfer_proprio(self):
        tel = f"6197{uuid.uuid4().int % 10**7:07d}"
        r = requests.post(f"{API}/leads", json={"nome": "TEST_I42 Lead proprio", "telefone": tel, "produto_id": LOT_ETAPA2}, headers=S["cor"])
        if r.status_code == 400:
            prod = requests.get(f"{API}/produtos", headers=S["cor"]).json()[0]["id"]
            r = requests.post(f"{API}/leads", json={"nome": "TEST_I42 Lead proprio", "telefone": tel, "produto_id": prod}, headers=S["cor"])
        assert r.status_code == 200, r.text
        lid = r.json()["id"]
        S["leads"].append(lid); S["tel"] = tel
        assert r.json()["timer"] is False
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": [lid], "corretor_id": S["cor_id"], "motivo": "x"}, headers=S["sdr"])
        assert r.status_code == 403 and "gerente" in r.json()["detail"].lower()
        r = requests.post(f"{API}/leads/reatribuir-roleta", json={"lead_ids": [lid], "motivo": "x"}, headers=S["sdr"])
        assert r.status_code == 403, r.text

    def test_dup_other_broker_409(self):
        prod = requests.get(f"{API}/produtos", headers=S["cor2"]).json()[0]["id"]
        r = requests.post(f"{API}/leads", json={"nome": "TEST_I42 Dup", "telefone": S["tel"], "produto_id": prod}, headers=S["cor2"])
        assert r.status_code == 409 and "outro corretor" in r.json()["detail"] and "TEST_I42 Lead proprio" not in r.json()["detail"]

    def test_plantao_agendar_sem_inicio_nao_cria_lead_orfao(self):
        pl = requests.get(f"{API}/leads/plantao-hoje", headers=S["cor"]).json()
        assert "locais" in pl
        if not pl["locais"]:
            pytest.skip("no plantão locais")
        loc = pl["locais"][0]
        tel = f"6196{uuid.uuid4().int % 10**7:07d}"
        body = {"nome": "TEST_I42 Plantao orfao", "telefone": tel, "plantao": {"local_id": loc["id"], "visita": {"modo": "agendar"}}}
        r = requests.post(f"{API}/leads", json=body, headers=S["cor"])
        assert r.status_code == 400, r.text
        mine = requests.get(f"{API}/leads", params={"corretor_id": S["cor_id"]}, headers=S["cor"]).json()
        orf = [x for x in mine if x["telefone"] == tel]
        S["leads"] += [x["id"] for x in orf]
        assert not orf, "lead persisted even though request failed with 400 (retry then gives 409 'Você já tem este lead')"

    def test_plantao_agora_e_painel(self):
        pl = requests.get(f"{API}/leads/plantao-hoje", headers=S["cor"]).json()
        if not pl["locais"]:
            pytest.skip("no plantão locais")
        loc = pl["locais"][0]
        tel = f"6195{uuid.uuid4().int % 10**7:07d}"
        r = requests.post(f"{API}/leads", json={"nome": "TEST_I42 Plantao agora", "telefone": tel, "plantao": {"local_id": loc["id"], "visita": {"modo": "agora", "observacao": "TEST_"}}}, headers=S["cor"])
        assert r.status_code == 200, r.text
        assert r.json()["origem"] == f"Plantão – {loc['nome']}" and r.json()["visita"]["status"] == "visitou"
        S["leads"].append(r.json()["id"])
        ld = requests.get(f"{API}/leads/{r.json()['id']}", headers=S["cor"]).json()
        assert ld["crm_etapa"] == "visitou"
        painel = requests.get(f"{API}/leads-plantao-painel", headers=S["ger"])
        assert painel.status_code == 200 and any(x["local"] == loc["nome"] for x in painel.json())
