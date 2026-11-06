# Iteration 3: Urba Plano Fácil calc, Word/Excel docs content, numero uniqueness, intermediação template, imóveis edge cases, notifications
# Run serially: pytest tests/test_iter3_docs_calc_imoveis.py -n 0
import io
import os
import sys
import uuid

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_central_vendas import API, ADMIN, gen_cpf, login, H, xlsx  # noqa: E402
from test_propostas_imoveis_push import png_sig, cliente_completo  # noqa: E402

S = {}
SUF = uuid.uuid4().hex[:5]


def pdf_text(b):
    from pypdf import PdfReader
    return " ".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(b)).pages)


@pytest.fixture(scope="module")
def admin():
    r = login(**ADMIN)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


def _mk_user(admin, key, role, superior=None):
    u = {"name": f"TEST_I3 {key} {SUF}", "cpf": gen_cpf(), "phone": "61999990000", "email": f"test_i3{key}_{SUF}@x.com", "role": role}
    if superior:
        u["superior_id"] = superior
    r = requests.post(f"{API}/users", json=u, headers=admin)
    assert r.status_code == 200, r.text
    tp = r.json()["temp_password"]
    tok = login(u["email"], tp).json()["token"]
    requests.post(f"{API}/auth/change-password", json={"current_password": tp, "new_password": "Teste@1234"}, headers=H(tok))
    S[key] = {**u, "id": r.json()["id"], "h": H(login(u["email"], "Teste@1234").json()["token"])}


def _mk_lot(admin, key, motor, nome=None, rows=None):
    r = requests.post(f"{API}/loteamentos", json={"nome": nome or f"TEST_I3 {key} {SUF}", "motor": motor, "organizacao": "Quadra"}, headers=admin)
    assert r.status_code == 200, r.text
    lid = r.json()["id"]
    rows = rows or [["01", f"{i:02d}", 300, 200000 + i * 1000, 0, 200000 + i * 1000] for i in range(1, 6)]
    t = requests.post(f"{API}/tabelas/importar", data={"loteamento_id": lid, "metodo": "planilha"},
                      files={"file": ("t.xlsx", xlsx(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, headers=admin)
    assert t.status_code == 200, t.text
    assert requests.post(f"{API}/tabelas/{t.json()['id']}/publicar", headers=admin).status_code == 200
    lots = requests.get(f"{API}/lots", params={"loteamento_id": lid}, headers=admin).json()
    S.setdefault("lotids", []).append(lid)
    S[key] = {"id": lid, "lots": {l["lote"]: l["id"] for l in lots}}


class TestASetup:
    def test_setup(self, admin):
        _mk_user(admin, "ger", "GERENTE")
        _mk_user(admin, "cor", "CORRETOR", S["ger"]["id"])
        _mk_user(admin, "cor2", "CORRETOR", S["ger"]["id"])
        _mk_lot(admin, "bot", "botanico")
        _mk_lot(admin, "rv", "reserva_vale", nome=f"TEST_I3 Reserva do Vale Mirante {SUF}")
        _mk_lot(admin, "un", "unique", rows=[["01", "01", 300, 199990, 0, 199990], ["01", "02", 300, 199990, 0, 199990]])
        r = requests.post(f"{API}/people", json=cliente_completo(f"TEST_I3 Fulano Beltrano {SUF}", f"i3{SUF}"), headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        S["cli"] = r.json()["id"]
        S["cpf"] = requests.get(f"{API}/people/{S['cli']}", headers=S["cor"]["h"]).json()["doc_numero"]


# Urba (unique) Plano Fácil caso 3
class TestBCalcUrba:
    def test_plano_facil_caso3(self):
        p = {"entrada_tipo": "pct", "entrada_valor": 8, "entrada_parcelas": 2, "plano_facil": True, "dia_vencimento": 25, "data_base": "2026-11-06"}
        r = requests.post(f"{API}/calc", json={"loteamento_id": S["un"]["id"], "lote_id": S["un"]["lots"]["01"], "params": p}, headers=S["cor"]["h"])
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["erros"] == [], d["erros"]
        pf = next(x for x in d["planos"] if x["id"] == "plano_facil")
        print("PF:", pf["financiamento"], pf["series"])
        ent = [x for x in d["entrada"]["partes"] if x["nome"] == "Parcelas de entrada"][0]
        assert [q["valor"] for q in ent["parcelas"]] == [499.98, 499.98]
        s_pf, s_m = pf["series"]
        assert (s_pf["qtd"], s_pf["valor"], s_pf["inicio"]) == (24, 1299, "25/02/2027"), s_pf
        assert (s_m["qtd"], s_m["valor"], s_m["inicio"]) == (156, 1836.11, "25/02/2029"), s_m
        fin = round(pf["financiamento"] + 24 * 1299, 2)
        assert abs(fin - 151814.86) < 0.02 or abs(pf["financiamento"] - 151814.86) < 0.02, pf["financiamento"]


# Document generation (Word/Excel via LibreOffice) + client data in PDFs
class TestCDocs:
    def _emit(self, key, lote):
        body = {"cliente_id": S["cli"], "loteamento_id": S[key]["id"], "lote_id": S[key]["lots"][lote]}
        r = requests.post(f"{API}/propostas", json=body, headers=S["cor"]["h"], timeout=180)
        assert r.status_code == 200, r.text
        return r.json()

    def test_botanico_docs_content(self, admin):
        j = self._emit("bot", "01")
        S["pb"], S["nb"] = j["id"], j["numero"]
        d = requests.get(f"{API}/propostas/{j['id']}", headers=S["cor"]["h"]).json()
        assert [x["nome"] for x in d["documentos"]] == ["pre_contrato.pdf", "intermediacao_luh_imoveis.pdf"]
        for i in range(2):
            b = requests.get(f"{API}/propostas/{j['id']}/doc/{i}", headers=S["cor"]["h"], timeout=120).content
            assert b[:4] == b"%PDF"
            t = pdf_text(b).upper()
            assert "FULANO BELTRANO" in t, (i, t[:400])
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["bot"]["id"]}, headers=admin).json() if l["lote"] == "01")
        assert lot["status"] == "reservado" and lot["reserva_tipo"] == "contrato"
        S["pb_links"] = {a["papel"]: a["link"].rsplit("/", 1)[1] for a in d["assinaturas"]}

    def test_rv_docs(self):
        j = self._emit("rv", "02")
        S["prv"] = j["id"]
        d = requests.get(f"{API}/propostas/{j['id']}", headers=S["cor"]["h"]).json()
        assert [x["nome"] for x in d["documentos"]] == ["proposta_de_compra.pdf", "intermediacao_luh_imoveis.pdf"]
        b = requests.get(f"{API}/propostas/{j['id']}/doc/0", headers=S["cor"]["h"], timeout=120).content
        assert b[:4] == b"%PDF" and "FULANO" in pdf_text(b).upper()

    def test_unique_docs_and_seq(self):
        j = self._emit("un", "02")
        S["pun"] = j["id"]
        d = requests.get(f"{API}/propostas/{j['id']}", headers=S["cor"]["h"]).json()
        assert [x["nome"] for x in d["documentos"]] == ["ficha_fluxo_pagamento_urba.pdf", "intermediacao_luh_imoveis.pdf"]
        assert j["numero"] > S["nb"]
        nums = [p["numero"] for p in requests.get(f"{API}/propostas", headers=admin_h()).json()]
        assert len(nums) == len(set(nums)), "duplicated proposal numbers"

    def test_gerente_email_internal_link(self):
        d = requests.get(f"{API}/propostas/{S['pb']}", headers=S["cor"]["h"]).json()
        print("envios:", d["envios"])
        assert any(e["email"] == S["ger"]["email"] for e in d["envios"])


def admin_h():
    return H(login(**ADMIN).json()["token"])


# Signing + approval/cancel flows, signing blocked when finalized, reenviar / whatsapp registro
class TestDSign:
    def test_public_view_and_sign(self):
        t = S["pb_links"]["adquirente"]
        v = requests.get(f"{API}/public/assinatura/{t}", timeout=120).json()
        assert v["documentos"] == ["pre_contrato.pdf", "intermediacao_luh_imoveis.pdf"]
        assert requests.post(f"{API}/public/assinatura/{t}", json={"imagem": png_sig(), "aceite": True}).status_code == 200
        v = requests.get(f"{API}/public/assinatura/{t}", timeout=120).json()
        assert v["eu"]["signed_at"] and sum(1 for a in v["assinaturas"] if a["signed_at"]) == 1

    def test_reenviar_whatsapp(self):
        r = requests.post(f"{API}/propostas/{S['pb']}/registro-envio", json={"canal": "whatsapp"}, headers=S["cor"]["h"])
        assert r.status_code == 200
        r = requests.post(f"{API}/propostas/{S['pb']}/reenviar", headers=S["cor"]["h"], timeout=120)
        assert r.status_code == 200 and isinstance(r.json()["envio"], list)
        d = requests.get(f"{API}/propostas/{S['pb']}", headers=S["cor"]["h"]).json()
        assert any(e["canal"] == "whatsapp" for e in d["envios"])

    def test_approve_blocks_signing(self, admin):
        assert requests.post(f"{API}/propostas/{S['pb']}/aprovar", headers=S["ger"]["h"]).status_code == 200
        r = requests.post(f"{API}/public/assinatura/{S['pb_links']['corretor']}", json={"imagem": png_sig(), "aceite": True})
        assert r.status_code == 400
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["bot"]["id"]}, headers=admin).json() if l["lote"] == "01")
        assert lot["status"] == "vendido"

    def test_cancel_libera(self, admin):
        assert requests.post(f"{API}/propostas/{S['prv']}/cancelar", json={"motivo": "TEST motivo"}, headers=S["ger"]["h"]).status_code == 200
        lot = next(l for l in requests.get(f"{API}/lots", params={"loteamento_id": S["rv"]["id"]}, headers=admin).json() if l["lote"] == "02")
        assert lot["status"] == "disponivel"


# Admin intermediação template
class TestEModelo:
    def test_reject_non_docx(self, admin):
        r = requests.post(f"{API}/settings/modelo-intermediacao", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}, headers=admin)
        assert r.status_code == 400

    def test_corretor_forbidden(self):
        r = requests.post(f"{API}/settings/modelo-intermediacao", files={"file": ("a.docx", b"x", "application/octet-stream")}, headers=S["cor"]["h"])
        assert r.status_code == 403

    def test_delete_ok(self, admin):
        # Only delete if no custom template currently configured (avoid touching user data)
        cur = requests.get(f"{API}/settings/modelo_intermediacao", headers=admin)
        print("current modelo:", cur.status_code, cur.text[:200])
        if cur.status_code == 200 and (cur.json() or {}).get("file_id"):
            pytest.skip("custom template configured; not deleting user data")
        assert requests.delete(f"{API}/settings/modelo-intermediacao", headers=admin).status_code == 200


# Imóveis edge cases
class TestFImoveis:
    def _body(self, props, **kw):
        b = {"titulo": f"TEST_I3 Casa {SUF}", "tipo": "Casa", "endereco": {"cidade": "Brasília", "uf": "DF"},
             "situacao": {"tipo": "quitado", "valor_venda": 500000}, "proprietarios": props, "comissao": {"modo": "fixa", "valor": 20000}}
        b.update(kw)
        return b

    def test_create_quitado_fixa(self):
        o = requests.post(f"{API}/people", json={"nome": f"TEST_I3 Prop {SUF}", "doc_numero": gen_cpf()}, headers=S["cor"]["h"]).json()["id"]
        S["own"] = o
        r = requests.post(f"{API}/imoveis", json=self._body([{"pessoa_id": o, "pct": 100}]), headers=S["cor"]["h"])
        assert r.status_code == 200 and r.json()["publicacao"] == "pendente", r.text
        S["im"] = r.json()["id"]
        r2 = requests.post(f"{API}/imoveis", json=self._body([{"pessoa_id": o, "pct": 100}], titulo=f"TEST_I3 Outro {SUF}"), headers=S["cor"]["h"])
        S["im2"] = r2.json()["id"]
        cc = requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor"]["h"]).json()["comissao_calc"]
        assert cc["valor_negocio"] == 500000 and cc["total"] == 20000 and cc["captador"] + cc["vendedor"] + cc["imobiliaria"] == 20000

    def test_recusado_volta_pendente(self):
        assert requests.post(f"{API}/imoveis/{S['im']}/publicacao", json={"aprovar": False, "motivo": "fotos"}, headers=S["ger"]["h"]).status_code == 200
        assert requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor"]["h"]).json()["publicacao"] == "recusado"
        assert requests.put(f"{API}/imoveis/{S['im']}", json=self._body([{"pessoa_id": S["own"], "pct": 100}]), headers=S["cor"]["h"]).status_code == 200
        assert requests.get(f"{API}/imoveis/{S['im']}", headers=S["cor"]["h"]).json()["publicacao"] == "pendente"

    def test_foto_principal_other_imovel_403(self):
        h = S["cor"]["h"]
        f_other = requests.post(f"{API}/imoveis/{S['im2']}/fotos", files={"file": ("a.png", b"\x89PNG" + b"0" * 600, "image/png")}, headers=h).json()["id"]
        assert requests.put(f"{API}/imoveis/{S['im']}/foto-principal/{f_other}", headers=h).status_code == 403

    def test_gestao_only_manager(self):
        assert requests.post(f"{API}/imoveis/{S['im']}/gestao", json={"captador_id": S["cor2"]["id"]}, headers=S["cor"]["h"]).status_code == 403

    def test_notifications_publicacao(self):
        n = requests.get(f"{API}/notifications", headers=S["ger"]["h"]).json()
        items = n if isinstance(n, list) else n.get("items", [])
        assert any("aprova" in (x.get("title", "") + x.get("message", "")).lower() for x in items), str(n)[:300]

    def test_push_endpoints(self):
        h = S["cor"]["h"]
        assert requests.get(f"{API}/push/public-key", headers=h).status_code == 200
        r = requests.post(f"{API}/push/test", headers=h)
        assert r.status_code in (200, 400)


class TestZCleanup:
    def test_cleanup(self, admin):
        from pymongo import MongoClient
        env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
        db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
        pids = [S.get(k) for k in ("pb", "prv", "pun") if S.get(k)]
        db.propostas.delete_many({"id": {"$in": pids}})
        db.imoveis.delete_many({"id": {"$in": [S.get("im"), S.get("im2")]}})
        lids = S.get("lotids", [])
        db.reservas.delete_many({"loteamento_id": {"$in": lids}})
        db.lots.delete_many({"loteamento_id": {"$in": lids}})
        db.price_tables.delete_many({"loteamento_id": {"$in": lids}})
        db.loteamentos.delete_many({"id": {"$in": lids}})
        db.people.delete_many({"id": {"$in": [S.get("cli"), S.get("own")]}})
        for k in ("ger", "cor", "cor2"):
            if S.get(k):
                db.users.update_one({"id": S[k]["id"]}, {"$set": {"active": False}})
