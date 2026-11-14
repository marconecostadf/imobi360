# ETAPA 2 e2e (Asaas SANDBOX): proposta → aprovação = venda → parcelas/comissões → boletos → pagamento → lote
import sys, uuid, time, requests, pytest
sys.path.insert(0, "/app/backend/tests")
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx
from test_propostas_imoveis_push import cliente_completo

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    h = H(login(**ADMIN).json()["token"])
    suf = uuid.uuid4().hex[:4]
    S.update(h=h, suf=suf)

    def mk(key, role, sup=None):
        u = {"name": f"TEST_E2 {key} {suf}", "cpf": gen_cpf(), "phone": "61988887777", "email": f"test_e2{key}_{suf}@x.com", "role": role, **({"superior_id": sup} if sup else {})}
        r = requests.post(f"{API}/users", json=u, headers=h).json()
        tk = login(u["email"], r["temp_password"]).json()["token"]
        requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "Teste@1234"}, headers=H(tk))
        S[key] = r["id"]
        from test_iter40_primeiro_acesso_versoes import _cadastro
        hk = H(login(u["email"], "Teste@1234").json()["token"])
        assert requests.post(f"{API}/me/completar-cadastro", json=_cadastro(u), headers=hk).status_code == 200
        assert requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": role, "superior_id": sup}, headers=h).status_code == 200
        return H(login(u["email"], "Teste@1234").json()["token"])
    S["hg"] = mk("ger", "GERENTE")
    S["hc"] = mk("cor", "CORRETOR", S["ger"])
    lid = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_E2 Botanico {suf}", "motor": "botanico", "organizacao": "Quadra"}, headers=h).json()["id"]
    t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"}, files={"file": ("t.xlsx", xlsx([["01", f"{i:02d}", 300, 200000 + i * 1000, 0, 200000 + i * 1000] for i in range(1, 6)]), "application/octet-stream")}, headers=h).json()
    requests.post(f"{API}/tabelas/{t['id']}/publicar", headers=h)
    S["lid"] = lid
    S["lots"] = {l["lote"]: l["id"] for l in requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=h).json()}
    r = requests.put(f"{API}/loteamentos/{lid}/regras-comissao", json={"regras": {"corretor": {"tipo": "pct", "valor": 2.5, "base": "desconto"}, "gerente": {"tipo": "pct", "valor": 0.5, "base": "desconto"}}}, headers=h)
    assert r.status_code == 200, r.text
    S["cli"] = requests.post(f"{API}/people", json=cliente_completo(f"TEST_E2 Cliente {suf}", f"e2{suf}"), headers=S["hc"]).json()["id"]
    import os
    from pymongo import MongoClient
    from dotenv import load_dotenv
    load_dotenv("/app/backend/.env")
    MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]].people.update_one({"id": S["cli"]}, {"$set": {"documentos": [
        {"id": uuid.uuid4().hex, "tipo": t, "filename": "x.pdf"} for t in ("RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Certidão de nascimento")]}})
    yield


def test_regra_acima_da_imobiliaria_bloqueia():
    r = requests.put(f"{API}/loteamentos/{S['lid']}/regras-comissao", json={"regras": {"corretor": {"tipo": "pct", "valor": 4, "base": "desconto"}, "gerente": {"tipo": "pct", "valor": 1, "base": "desconto"}}}, headers=S["h"])
    assert r.status_code == 400


def test_parcelas_imob_soma_diferente_bloqueia():
    v = requests.post(f"{API}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": S["lid"], "lote_id": S["lots"]["01"], "params": {}}, headers=S["hc"]).json()
    parte = next(p for p in v["resultado"]["entrada"]["partes"] if "Intermedia" in p["nome"])
    S["parte"] = parte["valor"]
    ps = [{"valor": round(parte["valor"] / 2, 2), "vencimento": "2026-12-10"}, {"valor": round(parte["valor"] / 2, 2) - 100, "vencimento": "2027-01-10"}]
    v = requests.post(f"{API}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": S["lid"], "lote_id": S["lots"]["01"], "params": {"parcelas_imob": ps}}, headers=S["hc"]).json()
    assert any("difere" in e and "100,00" in e for e in v["erros"]), v["erros"]


def test_corretor_envia_para_aprovacao():
    half = round(S["parte"] / 2, 2)
    ps = [{"valor": half, "vencimento": "2026-12-10"}, {"valor": round(S["parte"] - half, 2), "vencimento": "2027-01-10"}]
    r = requests.post(f"{API}/propostas", json={"cliente_id": S["cli"], "loteamento_id": S["lid"], "lote_id": S["lots"]["01"], "params": {"parcelas_imob": ps}}, headers=S["hc"])
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "aguardando_aprovacao"
    S["pid"] = r.json()["id"]
    lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["lid"]}, headers=S["h"]).json() if l["id"] == S["lots"]["01"])
    assert lot["status"] == "reservado"
    assert requests.post(f"{API}/propostas/{S['pid']}/decisao", json={"acao": "aprovar"}, headers=S["hc"]).status_code == 403


def test_gerente_devolve_corretor_reenvia():
    r = requests.post(f"{API}/propostas/{S['pid']}/decisao", json={"acao": "devolver", "motivo": "Ajustar obs"}, headers=S["hg"])
    assert r.status_code == 200, r.text
    p = requests.get(f"{API}/propostas/{S['pid']}", headers=S["hc"]).json()
    assert p["status"] == "em_ajuste" and p["motivo_ajuste"] == "Ajustar obs"
    r = requests.put(f"{API}/propostas/{S['pid']}", json={"cliente_id": S["cli"], "observacoes": "ok", "params": p["params"]}, headers=S["hc"])
    assert r.status_code == 200, r.text


def test_gerente_aprova_gera_parcelas_e_comissoes():
    r = requests.post(f"{API}/propostas/{S['pid']}/decisao", json={"acao": "aprovar"}, headers=S["hg"])
    assert r.status_code == 200, r.text
    bol = requests.get(f"{API}/boletos-a-gerar", params={"status": "aguardando_boleto"}, headers=S["h"]).json()
    mine = [b for b in bol if b["venda_id"] == S["pid"]]
    assert len(mine) == 2 and all(not b.get("asaas_id") for b in mine)
    S["parc"] = [b["id"] for b in mine]
    c = requests.get(f"{API}/comissoes", params={"venda": ""}, headers=S["h"]).json()["items"]
    mc = [x for x in c if x["venda_id"] == S["pid"]]
    assert {x["funcao"] for x in mc} == {"corretor", "gerente"} and all(x["status"] == "prevista" for x in mc)
    v = requests.get(f"{API}/propostas/{S['pid']}", headers=S["h"]).json()
    base = v["resultado"]["valor_final"]
    tot = {f: round(sum(x["valor"] for x in mc if x["funcao"] == f), 2) for f in ("corretor", "gerente")}
    assert abs(tot["corretor"] - round(base * 0.025, 2)) < 0.02 and abs(tot["gerente"] - round(base * 0.005, 2)) < 0.02
    mv = requests.get(f"{API}/minhas-vendas", headers=S["hc"]).json()
    assert any(vv["id"] == S["pid"] for g in mv for vv in g["vendas"])


def test_boletos_solicitar_aprovar_gerar_asaas():
    assert requests.post(f"{API}/boletos/solicitar", json={"parcela_ids": S["parc"]}, headers=S["hc"]).status_code == 403
    r = requests.post(f"{API}/boletos/solicitar", json={"parcela_ids": S["parc"][:1]}, headers=S["h"])
    assert r.status_code == 200, r.text
    r = requests.post(f"{API}/boletos/decidir", json={"parcela_ids": S["parc"][:1], "acao": "aprovar"}, headers=S["hg"])
    assert r.status_code == 200, r.text
    assert r.json()["gerados"] == 1, r.text
    v = requests.get(f"{API}/vendas/{S['pid']}", headers=S["hc"]).json()
    pc = next(p for p in v["parcelas"] if p["id"] == S["parc"][0])
    assert pc["status"] == "boleto_gerado" and pc["asaas_id"] and (pc["bank_slip_url"] or pc["invoice_url"])
    other = next(p for p in v["parcelas"] if p["id"] == S["parc"][1])
    assert other["status"] == "aguardando_boleto"
    assert requests.get(f"{API}/parcelas/{S['parc'][1]}/pix", headers=S["hc"]).status_code == 400
    px = requests.get(f"{API}/parcelas/{S['parc'][0]}/pix", headers=S["hc"])
    assert (px.status_code == 200 and px.json()["copia_cola"]) or (px.status_code == 400 and "chave Pix" in px.text), px.text
    S["pix_conta"] = px.status_code == 200
    lj = requests.get(f"{API}/parcelas/{S['parc'][0]}/linha-digitavel", headers=S["hc"])
    assert lj.status_code == 200 and lj.json()["linha"], lj.text
    assert requests.post(f"{API}/parcelas/{S['parc'][0]}/envio", json={"canal": "whatsapp"}, headers=S["hc"]).status_code == 200


def test_pagamento_sem_webhook_sincroniza_libera_e_lote():
    r = requests.post(f"{API}/parcelas/{S['parc'][0]}/simular-pagamento", headers=S["h"])
    assert r.status_code == 200, r.text
    time.sleep(2)
    r = requests.post(f"{API}/integracoes/asaas/sincronizar", headers=S["h"])
    assert r.status_code == 200 and r.json()["baixas"] >= 1, r.text
    c = [x for x in requests.get(f"{API}/comissoes", headers=S["h"]).json()["items"] if x["parcela_id"] == S["parc"][0]]
    assert c and all(x["status"] == "liberada" and x["data_prevista"] for x in c)
    ext = requests.get(f"{API}/meu-extrato", headers=S["hc"]).json()
    assert ext["por_status"].get("liberada", 0) > 0
    pv = requests.get(f"{API}/lotes/preview", params={"data": c[0]["data_prevista"]}, headers=S["h"]).json()
    ids = [i["id"] for p in pv["pessoas"] for i in p["itens"] if i["venda_id"] == S["pid"]]
    assert len(ids) == 2
    r = requests.post(f"{API}/lotes", json={"data": pv["data"], "comissao_ids": ids, "revisado": True}, headers=S["h"])
    assert r.status_code == 200, r.text
    S["lote"] = r.json()["id"]
    assert requests.post(f"{API}/lotes/{S['lote']}/aprovar", headers=S["h"]).status_code == 200
    r = requests.post(f"{API}/lotes/{S['lote']}/pagar-manual", data={"pessoa_id": ""}, files={"comprovante": ("c.pdf", b"%PDF-1.4 teste", "application/pdf")}, headers=S["h"])
    assert r.status_code == 200, r.text
    lt = next(l for l in requests.get(f"{API}/lotes", headers=S["h"]).json() if l["id"] == S["lote"])
    assert lt["status"] == "pago"
    ext = requests.get(f"{API}/meu-extrato", headers=S["hc"]).json()
    assert ext["por_status"].get("paga", 0) > 0


def test_webhook_token_e_idempotencia():
    assert requests.post(f"{API}/webhooks/asaas", json={"id": "x", "event": "PAYMENT_RECEIVED"}, headers={"asaas-access-token": "errado"}).status_code == 401
    tok = requests.get(f"{API}/integracoes", headers=S["h"]).json()["webhook_token"]
    ev = {"id": f"evt_{S['suf']}", "event": "PAYMENT_OVERDUE", "payment": {"id": "pay_inexistente"}}
    for _ in range(2):
        assert requests.post(f"{API}/webhooks/asaas", json=ev, headers={"asaas-access-token": tok}).status_code == 200
    log = requests.get(f"{API}/integracoes/log", headers=S["h"]).json()
    assert any(l["resultado"] == "duplicado (ignorado)" for l in log[:5])


def test_gerente_recusa_outra_proposta_libera_lote():
    r = requests.post(f"{API}/propostas", json={"cliente_id": S["cli"], "loteamento_id": S["lid"], "lote_id": S["lots"]["02"], "params": {}}, headers=S["hc"])
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    assert requests.post(f"{API}/propostas/{pid}/decisao", json={"acao": "recusar", "motivo": "Sem crédito"}, headers=S["hg"]).status_code == 200
    lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["lid"]}, headers=S["h"]).json() if l["id"] == S["lots"]["02"])
    assert lot["status"] == "disponivel"
