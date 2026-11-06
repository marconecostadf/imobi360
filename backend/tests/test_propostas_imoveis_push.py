import time
# Phase 4-6 suite: Propostas/contratos (validation, emission, PDFs, e-signature, approve/cancel), Imóveis de terceiros, Web Push, new permissions
# Run serially: pytest tests/test_propostas_imoveis_push.py -n 0
import base64
import io
import struct
import uuid
import zlib

import pytest
import requests

from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx

S = {}
SUF = uuid.uuid4().hex[:5]


def png_sig():
    # 120x40 PNG with random-ish noise so it is > 500 bytes
    import random
    w, h = 120, 40
    raw = b"".join(b"\x00" + bytes(random.randint(0, 255) for _ in range(w * 3)) for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    return "data:image/png;base64," + base64.b64encode(png).decode()


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


def _mk_user(admin, key, role, superior=None):
    u = {"name": f"TEST_P {key} {SUF}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_p{key}_{SUF}@x.com", "role": role}
    if superior:
        u["superior_id"] = superior
    r = requests.post(f"{API}/users", json=u, headers=admin)
    assert r.status_code == 200, r.text
    tp = r.json()["temp_password"]
    tok = login(u["email"], tp).json()["token"]
    assert requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@1234"}, headers=H(tok)).status_code == 200
    S[key] = {**u, "id": r.json()["id"], "h": H(login(u["email"], "Teste@1234").json()["token"])}


def _mk_lot(admin, key, motor, organizacao="Quadra"):
    r = requests.post(f"{API}/loteamentos", json={"nome": f"TEST_{key} {SUF}", "motor": motor, "organizacao": organizacao}, headers=admin)
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    rows = [["01", f"{i:02d}", 300, 200000 + i * 1000, 0, 200000 + i * 1000] for i in range(1, 6)]
    f = {"file": ("t.xlsx", xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"}, files=f, headers=admin)
    assert t.status_code == 200, t.text
    assert requests.post(f"{API}/tabelas/{t.json()['id']}/publicar", headers=admin).status_code == 200
    lots = requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=admin).json()
    S[key] = {"id": lid, "lots": {l["lote"]: l["id"] for l in lots}}


def cliente_completo(nome, label):
    return {"nome": nome, "doc_numero": gen_cpf(), "data_nascimento": "1985-03-02", "profissao": "Engenheiro", "whatsapp": "61988887777",
            "estado_civil": "Solteiro(a)", "email": f"delivered+{label}@resend.dev", "rg": "1234567", "orgao_expedidor": "SSP/DF",
            "nacionalidade": "Brasileira", "naturalidade_cidade": "Brasília", "renda": 10000, "motivo_compra": "Moradia",
            "endereco": {"cep": "70040010", "logradouro": "SBS Quadra 1", "bairro": "Asa Sul", "cidade": "Brasília", "uf": "DF"}}


# ---------- Setup ----------
class TestASetup:
    def test_users(self, admin):
        _mk_user(admin, "ger", "GERENTE")
        _mk_user(admin, "cor", "CORRETOR", S["ger"]["id"])
        _mk_user(admin, "cor2", "CORRETOR", S["ger"]["id"])
        _mk_user(admin, "sdr", "SDR", S["ger"]["id"])

    def test_loteamentos(self, admin):
        _mk_lot(admin, "bot", "botanico")
        _mk_lot(admin, "rv", "reserva_vale")
        _mk_lot(admin, "un", "unique")

    def test_clients(self):
        h = S["cor"]["h"]
        r = requests.post(f"{API}/people", json=cliente_completo(f"TEST_Cli Completo {SUF}", f"cli{SUF}"), headers=h)
        assert r.status_code == 200, r.text
        S["cli"] = r.json()["id"]
        r = requests.post(f"{API}/people", json={"nome": f"TEST_Cli Incompleto {SUF}", "doc_numero": gen_cpf()}, headers=h)
        assert r.status_code == 200, r.text
        S["cli_inc"] = r.json()["id"]


# ---------- Propostas: validation & emission ----------
class TestBPropostas:
    def test_validar_ok(self):
        r = requests.post(f"{API}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["01"]}, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["erros"] == [] and d["faltantes"] == [], d
        assert d["lote"] == "01/01"

    def test_validar_incompleto_e_emitir_bloqueado(self):
        body = {"cliente_id": S["cli_inc"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["01"]}
        d = requests.post(f"{API}/propostas/validar", json=body, headers=S["cor"]["h"]).json()
        assert "CEP" in d["faltantes"] and "profissao" in " ".join(d["faltantes"]) or "profissão" in " ".join(d["faltantes"]), d["faltantes"]
        r = requests.post(f"{API}/propostas", json=body, headers=S["cor"]["h"])
        assert r.status_code == 400 and "faltando" in r.json()["detail"]

    def test_emitir_botanico(self, admin):
        body = {"cliente_id": S["cli"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["01"], "observacoes": "TEST obs"}
        r = requests.post(f"{API}/propostas", json=body, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        S["p1"] = r.json()["id"]
        assert r.json()["envio"] == "em_andamento"
        for _ in range(30):
            envio = [e for e in requests.get(f"{API}/propostas/{r.json()['id']}", headers=S["cor"]["h"]).json()["envios"] if e["canal"] == "email"]
            if len(envio) >= 3:
                break
            time.sleep(2)
        print("envio:", envio)
        assert any(e["email"].startswith("delivered+") and e["ok"] for e in envio), envio
        d = requests.get(f"{API}/propostas/{S['p1']}", headers=S["cor"]["h"]).json()
        assert d["status"] == "emitida"
        assert [x["nome"] for x in d["documentos"]] == ["pre_contrato.pdf", "intermediacao_luh_imoveis.pdf"]
        for i in range(2):
            pdf = requests.get(f"{API}/propostas/{S['p1']}/doc/{i}", headers=S["cor"]["h"])
            assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        S["p1_pdf_len"] = len(requests.get(f"{API}/propostas/{S['p1']}/doc/0", headers=S["cor"]["h"]).content)
        assert {a["papel"] for a in d["assinaturas"]} == {"adquirente", "corretor"}
        S["p1_links"] = {a["papel"]: a["link"] for a in d["assinaturas"]}
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["bot"]["id"]}, headers=admin).json() if l["lote"] == "01")
        assert lot["status"] == "reservado" and lot["reserva_tipo"] == "contrato"
        res = [x for x in requests.get(f"{API}/reservas", headers=S["cor"]["h"]).json() if x.get("proposta_id") == S["p1"]]
        assert res and res[0]["tipo"] == "contrato" and res[0]["status"] == "ativa"

    def test_emitir_again_same_lot_blocked(self):
        body = {"cliente_id": S["cli"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["01"]}
        r = requests.post(f"{API}/propostas", json=body, headers=S["cor"]["h"])
        assert r.status_code == 400 and "contrato" in r.json()["detail"]

    def test_other_broker_reserved_lot_blocked(self):
        h2 = S["cor2"]["h"]
        c = requests.post(f"{API}/people", json=cliente_completo(f"TEST_Cli2 {SUF}", f"c2{SUF}"), headers=h2).json()["id"]
        S["cli2"] = c
        assert requests.post(f"{API}/reservas", json={"lote_id": S["bot"]["lots"]["05"], "cliente_id": c}, headers=h2).status_code == 200
        r = requests.post(f"{API}/propostas/validar", json={"cliente_id": S["cli"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["05"]}, headers=S["cor"]["h"])
        assert any("outro corretor" in e for e in r.json()["erros"]), r.json()

    def test_list_hides_tokens_and_scope(self):
        items = requests.get(f"{API}/propostas", headers=S["cor"]["h"]).json()
        assert any(p["id"] == S["p1"] for p in items)
        assert all("token" not in a for p in items for a in p["assinaturas"])
        assert all(p["id"] != S["p1"] for p in requests.get(f"{API}/propostas", headers=S["cor2"]["h"]).json())
        assert requests.get(f"{API}/propostas/{S['p1']}", headers=S["cor2"]["h"]).status_code == 404


# ---------- Signing ----------
class TestCAssinatura:
    def test_public_view(self):
        tok = S["p1_links"]["adquirente"].rsplit("/", 1)[1]
        S["tok_adq"], S["tok_cor"] = tok, S["p1_links"]["corretor"].rsplit("/", 1)[1]
        r = requests.get(f"{API}/public/assinatura/{tok}")
        assert r.status_code == 200
        d = r.json()
        assert d["eu"]["papel"] == "adquirente" and len(d["documentos"]) == 2
        assert requests.get(f"{API}/public/assinatura/{tok}/doc/0").content[:4] == b"%PDF"
        assert requests.get(f"{API}/public/assinatura/invalido123").status_code == 404

    def test_sign_validation(self):
        r = requests.post(f"{API}/public/assinatura/{S['tok_adq']}", json={"imagem": png_sig(), "aceite": False})
        assert r.status_code == 400

    def test_sign_all(self):
        for t in (S["tok_adq"], S["tok_cor"]):
            r = requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png_sig(), "aceite": True})
            assert r.status_code == 200, r.text
            if t == S["tok_adq"]:
                st = requests.get(f"{API}/propostas/{S['p1']}", headers=S["cor"]["h"]).json()
                assert st["status"] == "emitida" and any(a.get("signed_at") for a in st["assinaturas"] if a["papel"] == "adquirente")
        assert requests.post(f"{API}/public/assinatura/{S['tok_adq']}", json={"imagem": png_sig(), "aceite": True}).status_code == 400
        d = requests.get(f"{API}/propostas/{S['p1']}", headers=S["cor"]["h"]).json()
        assert d["status"] == "assinada"
        n = len(requests.get(f"{API}/propostas/{S['p1']}/doc/0", headers=S["cor"]["h"]).content)
        assert n > S["p1_pdf_len"], (n, S["p1_pdf_len"])


# ---------- Orçamento -> proposta ----------
class TestDOrcamento:
    def test_pending_discount_blocks(self):
        cen = [{"nome": "A", "params": {"desconto_tipo": "pct", "desconto_valor": 10}}]
        r = requests.post(f"{API}/orcamentos", json={"cliente_id": S["cli"], "loteamento_id": S["bot"]["id"], "lote_id": S["bot"]["lots"]["02"], "cenarios": cen}, headers=S["cor"]["h"])
        assert r.status_code == 200 and r.json()["status"] == "aguardando_desconto", r.text
        S["orc"] = r.json()["id"]
        v = requests.post(f"{API}/propostas/validar", json={"orcamento_id": S["orc"]}, headers=S["cor"]["h"]).json()
        assert any("aguarda aprovação" in e for e in v["erros"]), v
        assert requests.post(f"{API}/propostas", json={"orcamento_id": S["orc"]}, headers=S["cor"]["h"]).status_code == 400

    def test_after_approval_emits_with_conditions(self):
        assert requests.post(f"{API}/orcamentos/{S['orc']}/desconto", json={"aprovar": True}, headers=S["ger"]["h"]).status_code == 200
        r = requests.post(f"{API}/propostas", json={"orcamento_id": S["orc"]}, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        S["p2"] = r.json()["id"]
        d = requests.get(f"{API}/propostas/{S['p2']}", headers=S["cor"]["h"]).json()
        assert d["orcamento_id"] == S["orc"] and d["params"].get("desconto_valor") == 10
        assert d["resultado"]["desconto_total"] > 0


# ---------- Gerente approve / cancel ----------
class TestEDecisao:
    def test_corretor_cannot_approve(self):
        assert requests.post(f"{API}/propostas/{S['p1']}/aprovar", headers=S["cor"]["h"]).status_code == 403

    def test_aprovar_vendido(self, admin):
        assert requests.post(f"{API}/propostas/{S['p1']}/aprovar", headers=S["ger"]["h"]).status_code == 200
        assert requests.get(f"{API}/propostas/{S['p1']}", headers=S["cor"]["h"]).json()["status"] == "aprovada"
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["bot"]["id"]}, headers=admin).json() if l["lote"] == "01")
        assert lot["status"] == "vendido"
        assert requests.post(f"{API}/propostas/{S['p1']}/cancelar", json={"motivo": "x"}, headers=S["ger"]["h"]).status_code == 400

    def test_cancelar_disponivel(self, admin):
        assert requests.post(f"{API}/propostas/{S['p2']}/cancelar", json={"motivo": " "}, headers=S["ger"]["h"]).status_code == 400
        assert requests.post(f"{API}/propostas/{S['p2']}/cancelar", json={"motivo": "TEST desistência"}, headers=S["ger"]["h"]).status_code == 200
        d = requests.get(f"{API}/propostas/{S['p2']}", headers=S["cor"]["h"]).json()
        assert d["status"] == "cancelada" and d["motivo_cancelamento"] == "TEST desistência"
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["bot"]["id"]}, headers=admin).json() if l["lote"] == "02")
        assert lot["status"] == "disponivel"
        t = d["assinaturas"][0]["link"].rsplit("/", 1)[1]
        assert requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png_sig(), "aceite": True}).status_code == 400


# ---------- Other motors ----------
class TestFMotores:
    @pytest.mark.parametrize("key,docs", [("rv", ["proposta_de_compra.pdf", "intermediacao_luh_imoveis.pdf"]), ("un", ["ficha_fluxo_pagamento_urba.pdf", "intermediacao_luh_imoveis.pdf"])])
    def test_docs_by_motor(self, key, docs):
        body = {"cliente_id": S["cli"], "loteamento_id": S[key]["id"], "lote_id": S[key]["lots"]["03"]}
        v = requests.post(f"{API}/propostas/validar", json=body, headers=S["cor"]["h"]).json()
        print(key, "validar:", v.get("erros"), v.get("faltantes"))
        r = requests.post(f"{API}/propostas", json=body, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        d = requests.get(f"{API}/propostas/{r.json()['id']}", headers=S["cor"]["h"]).json()
        assert [x["nome"] for x in d["documentos"]] == docs
        assert requests.get(f"{API}/propostas/{d['id']}/doc/0", headers=S["cor"]["h"]).content[:4] == b"%PDF"


# ---------- Imóveis de terceiros ----------
class TestGImoveis:
    def _body(self, props):
        return {"titulo": f"TEST_Casa Cond {SUF}", "tipo": "Casa em condomínio", "dados": {"quartos": 3, "condominio": "TEST Cond"},
                "endereco": {"cep": "70040010", "bairro": "Asa Sul", "cidade": "Brasília", "uf": "DF", "logradouro": "Rua secreta 1"},
                "situacao": {"tipo": "agio", "valor_agio": 100000, "saldo_devedor": 250000},
                "proprietarios": props, "comissao": {"modo": "pct", "valor": 5}}

    def test_owner_pct_must_sum_100(self):
        o = requests.post(f"{API}/people", json={"nome": f"TEST_Prop A {SUF}", "doc_numero": gen_cpf()}, headers=S["cor"]["h"]).json()["id"]
        o2 = requests.post(f"{API}/people", json={"nome": f"TEST_Prop B {SUF}", "doc_numero": gen_cpf()}, headers=S["cor"]["h"]).json()["id"]
        S["owners"] = (o, o2)
        r = requests.post(f"{API}/imoveis", json=self._body([{"pessoa_id": o, "pct": 50}, {"pessoa_id": o2, "pct": 40}]), headers=S["cor"]["h"])
        assert r.status_code == 400 and "100" in r.json()["detail"]

    def test_create_pending(self):
        o, o2 = S["owners"]
        r = requests.post(f"{API}/imoveis", json=self._body([{"pessoa_id": o, "pct": 60}, {"pessoa_id": o2, "pct": 40}]), headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        assert r.json()["publicacao"] == "pendente"
        S["im"] = r.json()["id"]
        d = requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor"]["h"]).json()
        assert d["captador_id"] == S["cor"]["id"] and d["pode_editar"] is True
        cc = d["comissao_calc"]
        assert cc["valor_negocio"] == 350000 and cc["total"] == 17500
        assert (cc["captador"], cc["vendedor"], cc["imobiliaria"]) == (5250, 7000, 5250), cc

    def test_visibility_before_approval(self):
        assert requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor2"]["h"]).status_code == 404
        assert all(i["id"] != S["im"] for i in requests.get(f"{API}/imoveis", headers=S["cor2"]["h"]).json())
        assert requests.get(f"{API}/public/imoveis/{S['im']}").status_code == 404
        assert requests.get(f"{API}/imoveis/{S['im']}", headers=S["ger"]["h"]).status_code == 200

    def test_approve_and_visibility(self):
        assert requests.post(f"{API}/imoveis/{S['im']}/publicacao", json={"aprovar": True}, headers=S["cor"]["h"]).status_code == 403
        assert requests.post(f"{API}/imoveis/{S['im']}/publicacao", json={"aprovar": True}, headers=S["ger"]["h"]).status_code == 200
        d = requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor2"]["h"])
        assert d.status_code == 200 and d.json()["pode_editar"] is False
        assert requests.put(f"{API}/imoveis/{S['im']}", json=self._body([]), headers=S["cor2"]["h"]).status_code == 403

    def test_docs_and_photos(self):
        h = S["cor"]["h"]
        r = requests.post(f"{API}/imoveis/{S['im']}/documentos", data={"tipo": "Certidão de ônus", "validade": "2026-02-01"},
                          files={"file": ("onus.pdf", b"%PDF-1.4 test", "application/pdf")}, headers=h)
        assert r.status_code == 200, r.text
        assert requests.post(f"{API}/imoveis/{S['im']}/documentos", data={"tipo": "XYZ"}, files={"file": ("a.pdf", b"x", "application/pdf")}, headers=h).status_code == 400
        f1 = requests.post(f"{API}/imoveis/{S['im']}/fotos", files={"file": ("a.png", base64.b64decode(png_sig().split(",")[1]), "image/png")}, headers=h).json()["id"]
        f2 = requests.post(f"{API}/imoveis/{S['im']}/fotos", files={"file": ("b.png", base64.b64decode(png_sig().split(",")[1]), "image/png")}, headers=h).json()["id"]
        d = requests.get(f"{API}/imoveis/{S['im']}", headers=h).json()
        assert d["foto_principal_id"] == f1 and len(d["fotos"]) == 2 and d["documentos"][0]["validade"] == "2026-02-01"
        assert requests.put(f"{API}/imoveis/{S['im']}/foto-principal/{f2}", headers=h).status_code == 200
        assert requests.get(f"{API}/imoveis/{S['im']}", headers=h).json()["foto_principal_id"] == f2
        S["foto"] = f2

    def test_public_page(self):
        r = requests.get(f"{API}/public/imoveis/{S['im']}", params={"c": S["cor"]["id"]})
        assert r.status_code == 200
        d = r.json()
        assert d["valor_negocio"] == 350000 and "documentos" not in d["imovel"] and "proprietarios" not in d["imovel"]
        assert "logradouro" not in d["imovel"]["endereco"] and d["corretor"]["name"] == S["cor"]["name"]
        assert requests.get(f"{API}/public/files/{S['foto']}").status_code == 200

    def test_gestao_transfer(self):
        r = requests.post(f"{API}/imoveis/{S['im']}/gestao", json={"vendedor_id": S["cor2"]["id"], "comissao": {"captador_pct": 50, "vendedor_pct": 50, "imobiliaria_pct": 10}}, headers=S["ger"]["h"])
        assert r.status_code == 400
        r = requests.post(f"{API}/imoveis/{S['im']}/gestao", json={"captador_id": S["cor2"]["id"], "vendedor_id": S["cor2"]["id"]}, headers=S["ger"]["h"])
        assert r.status_code == 200
        d = requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor2"]["h"]).json()
        assert d["captador_id"] == S["cor2"]["id"] and d["comissao_calc"]["mesmo_corretor"] is True and d["pode_editar"] is True


# ---------- Push & permissions ----------
class TestHPushPerms:
    def test_push(self):
        h = S["cor"]["h"]
        k = requests.get(f"{API}/push/public-key", headers=h)
        assert k.status_code == 200 and len(k.json()["key"]) > 40
        assert requests.get(f"{API}/push/public-key").status_code == 401
        assert requests.post(f"{API}/push/test", headers=h).status_code == 400
        sub = {"endpoint": f"https://fcm.googleapis.com/fcm/send/TEST_{SUF}", "keys": {"p256dh": "BNcRdreALRFXTkOOUHK1EtK2wtaz5Ry4YfYCA_0QTpQtUbVlUls0VJXg7A8u-Ts1XbjhazAkj7I99e8QcYP7DkM", "auth": "tBHItJI5svbpez7KI4CCXg"}}
        assert requests.post(f"{API}/push/subscribe", json={"subscription": {}}, headers=h).status_code == 400
        assert requests.post(f"{API}/push/subscribe", json={"subscription": sub}, headers=h).status_code == 200
        r = requests.post(f"{API}/push/test", headers=h)
        assert r.status_code == 200 and r.json()["dispositivos"] == 1, r.text

    def test_permissions(self, admin):
        r = requests.get(f"{API}/settings/permissions", headers=admin).json()
        txt = str(r)
        for p in ("propostas.emitir", "propostas.aprovar", "imoveis.ver", "imoveis.editar", "imoveis.aprovar"):
            assert p in txt
        assert requests.get(f"{API}/imoveis", headers=S["sdr"]["h"]).status_code == 200
        assert requests.get(f"{API}/propostas", headers=S["sdr"]["h"]).status_code == 403
        assert requests.post(f"{API}/imoveis", json={"titulo": "x", "tipo": "Casa"}, headers=S["sdr"]["h"]).status_code == 403


class TestZCleanup:
    def test_deactivate(self, admin):
        for k in ("ger", "cor", "cor2", "sdr"):
            u = S.get(k)
            if u:
                body = {kk: u[kk] for kk in ("name", "cpf", "phone", "email", "role")}
                if u.get("superior_id"):
                    body["superior_id"] = u["superior_id"]
                requests.put(f"{API}/users/{u['id']}", json={**body, "active": False}, headers=admin)
