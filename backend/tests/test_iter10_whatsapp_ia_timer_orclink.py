# Iteration 10: Lead via WhatsApp (IA), attendance timer, trackable quote link (/o/{token})
# Run serially: pytest tests/test_iter10_whatsapp_ia_timer_orclink.py -n 0
import io
import os
import sys
import time
import uuid
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_iter9_sdr_roleta_solicitacao import mk, lg, ADMIN, H, API, DB, BOTANICO, UNIQUE, gen_cpf  # noqa: E402

TAG = uuid.uuid4().hex[:5]
S = {}
TEL = f"6198{uuid.uuid4().int % 10**7:07d}"
CONVERSA = f"""[10/01/2026 09:12] TESTE Mariana {TAG}: Oi, boa tarde! Vi o anúncio de vocês no Instagram sobre o Residencial Horizontal Botânico
[10/01/2026 09:13] Corretor LUH: Olá! Tudo bem? Qual seu nome completo?
[10/01/2026 09:14] TESTE Mariana {TAG}: Sou TESTE Mariana Souza {TAG}. Meu whats é ({TEL[:2]}) {TEL[2:7]}-{TEL[7:]} e email teste.mariana.{TAG}@example.com
[10/01/2026 09:15] TESTE Mariana {TAG}: Tenho uns 50 mil de entrada e queria parcela até 2.500 por mês, é pra morar. Quero comprar nos próximos 3 meses.
[10/01/2026 09:16] Corretor LUH: Perfeito! Podemos agendar uma visita?
[10/01/2026 09:17] TESTE Mariana {TAG}: Pode ser sábado 17/01/2026 às 10h da manhã."""
DEF_CFG = {"ia_whatsapp_ativo": True, "timer_min_padrao": 120, "timer_por_produto": {}, "timer_por_roleta": {}, "timer_modo": "corrido",
           "horario": {"dias": [1, 2, 3, 4, 5, 6], "hora_ini": "08:00", "hora_fim": "18:00"}, "aviso_pct": 20, "orc_reabertura_h": 24, "orc_nao_aberto_h": 24}
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


def notifs(h, title):
    n = requests.get(f"{API}/notifications", headers=h).json()
    items = n["items"] if isinstance(n, dict) else n
    return [x for x in items if x["title"] == title]


@pytest.fixture(scope="module")
def admin():
    r = lg(ADMIN["email"], ADMIN["password"])
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return H(r.json()["token"])


@pytest.fixture(scope="module")
def team(admin):
    g = mk(admin, "GERENTE")
    S.update(ger=g, A=mk(g["h"], "CORRETOR"), B=mk(g["h"], "CORRETOR"), sdr=mk(g["h"], "SDR"))
    yield S
    for rid in S.get("roletas", []):
        requests.delete(f"{API}/roletas/{rid}", headers=admin)
    requests.put(f"{API}/config/leads", json=DEF_CFG, headers=admin)


# ---------- IA WhatsApp ----------
class TestWhatsAppIA:
    def test_extrair_texto(self, team):
        r = requests.post(f"{API}/leads/whatsapp/extrair", data={"texto": CONVERSA}, headers=team["A"]["h"], timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        c = d["campos"]
        S["ext"] = d
        assert TAG in c["nome"], c
        assert c["telefone"] == "55" + TEL, c
        assert c["email"].lower() == f"teste.mariana.{TAG}@example.com"
        assert c["produto_id"] == BOTANICO, c
        assert "instagram" in (c.get("origem") or "").lower(), c
        assert c.get("resumo")
        assert (c.get("proximo_passo_data") or "").startswith("2026-01-17"), c
        assert d["anexos"] and d["anexos"][0]["nome"] == "conversa_whatsapp.txt"
        assert d["duplicado"] is None
        print("campos:", c)

    def test_salvar_lead_corretor(self, team):
        c = S["ext"]["campos"]
        info = {k: c.get(k, "") for k in ("faixa_valor", "entrada_disponivel", "parcela_desejada", "forma_pagamento", "prazo_compra", "finalidade")}
        r = requests.post(f"{API}/leads", json={"nome": c["nome"], "telefone": c["telefone"], "email": c["email"], "produto_id": c["produto_id"], "origem": c["origem"],
                                                "info_comercial": info, "observacao": c["resumo"], "anexos": S["ext"]["anexos"], "origem_ia": True}, headers=team["A"]["h"])
        assert r.status_code == 200, r.text
        lid = r.json()["id"]
        S["lead_ia"] = lid
        assert r.json()["corretor_id"] == team["A"]["id"]
        ld = requests.get(f"{API}/leads/{lid}", headers=team["A"]["h"]).json()
        assert ld["telefone"] == TEL and ld["status"] == "atribuido" and ld["origem_ia"] is True
        assert ld["timer"] and ld["timer"]["prazo_s"] == 120 * 60 and ld["timer"]["atendido_em"] is None
        assert ld["observacoes"][0]["texto"].startswith("[IA · WhatsApp]")
        assert "criado por IA" in ld["historico"][0]["descricao"]
        assert ld["info_comercial"].get("finalidade")
        assert len(ld["anexos"]) == 1
        f = requests.get(f"{API}/files/{ld['anexos'][0]['file_id']}", headers=team["A"]["h"])
        assert f.status_code == 200 and TAG.encode() in f.content
        # other corretor cannot download
        assert requests.get(f"{API}/files/{ld['anexos'][0]['file_id']}", headers=team["B"]["h"]).status_code == 404
        lst = requests.get(f"{API}/leads", headers=team["A"]["h"]).json()
        x = next(y for y in lst if y["id"] == lid)
        assert 0 < x["timer_restante_s"] <= 7200 and x["timer_total_s"] == 7200

    def test_duplicado_e_merge(self, team):
        r = requests.post(f"{API}/leads/whatsapp/extrair", data={"texto": CONVERSA + "\n[10/01/2026 10:00] TESTE Mariana: Esqueci, posso pagar 10% de entrada."},
                          headers=team["A"]["h"], timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["duplicado"] and d["duplicado"]["id"] == S["lead_ia"] and d["duplicado"]["visivel"] is True, d["duplicado"]
        r = requests.post(f"{API}/leads/{S['lead_ia']}/whatsapp-merge", json={"resumo": "TESTE novo resumo", "info_comercial": {"forma_pagamento": "TESTE 10%"},
                                                                         "anexos": d["anexos"]}, headers=team["A"]["h"])
        assert r.status_code == 200, r.text
        ld = requests.get(f"{API}/leads/{S['lead_ia']}", headers=team["A"]["h"]).json()
        assert any(o["texto"] == "[IA · WhatsApp] TESTE novo resumo" for o in ld["observacoes"])
        assert ld["info_comercial"]["forma_pagamento"] == "TESTE 10%" and len(ld["anexos"]) == 2

    def test_txt_and_zip_upload(self, team):
        txt = CONVERSA.encode()
        r = requests.post(f"{API}/leads/whatsapp/extrair", files=[("files", ("Conversa.txt", txt, "text/plain"))], headers=team["sdr"]["h"], timeout=120)
        assert r.status_code == 200, r.text
        assert r.json()["campos"]["telefone"] == "55" + TEL
        dup = r.json()["duplicado"]
        print("sdr dup:", dup)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("WhatsApp Chat with Mariana.txt", CONVERSA)
        r = requests.post(f"{API}/leads/whatsapp/extrair", files=[("files", ("chat.zip", buf.getvalue(), "application/zip"))], headers=team["A"]["h"], timeout=120)
        assert r.status_code == 200, r.text
        assert TAG in r.json()["conversa"]
        r = requests.post(f"{API}/leads/whatsapp/extrair", files=[("files", ("x.pdf", b"%PDF", "application/pdf"))], headers=team["A"]["h"])
        assert r.status_code == 400

    def test_toggle_off(self, team, admin):
        assert requests.put(f"{API}/config/leads", json={**DEF_CFG, "ia_whatsapp_ativo": False}, headers=admin).status_code == 200
        r = requests.post(f"{API}/leads/whatsapp/extrair", data={"texto": "oi"}, headers=team["A"]["h"])
        assert r.status_code == 403
        assert requests.put(f"{API}/config/leads", json=DEF_CFG, headers=team["A"]["h"]).status_code == 403
        assert requests.put(f"{API}/config/leads", json=DEF_CFG, headers=admin).status_code == 200


# ---------- Timer ----------
class TestTimer:
    def test_vencimento_e_aviso(self, team, admin):
        assert requests.put(f"{API}/config/leads", json={**DEF_CFG, "timer_min_padrao": 1}, headers=admin).status_code == 200
        ids = []
        for i in range(2):
            r = requests.post(f"{API}/leads", json={"nome": f"TESTE Timer {TAG} {i}", "telefone": f"6197{uuid.uuid4().int % 10**6:06d}{i}", "produto_id": BOTANICO, "origem": "teste"}, headers=team["sdr"]["h"])
            assert r.status_code == 200, r.text
            assert r.json()["roleta"] is None
            ids.append(r.json()["id"])
        S["tv"], S["ta"] = ids
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": ids, "corretor_id": team["A"]["id"]}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        ld = DB.leads.find_one({"id": S["tv"]})
        assert ld["timer"]["prazo_s"] == 60 and ld["status"] == "atribuido"
        # aviso lead: long timer at 10% remaining
        DB.leads.update_one({"id": S["ta"]}, {"$set": {"timer.prazo_s": 100000, "timer.inicio": (datetime.now(timezone.utc) - timedelta(seconds=90000)).isoformat()}})
        assert requests.put(f"{API}/config/leads", json=DEF_CFG, headers=admin).status_code == 200
        for _ in range(30):
            time.sleep(5)
            if DB.leads.find_one({"id": S["tv"]})["status"] == "vencido" and DB.leads.find_one({"id": S["ta"]})["timer"].get("aviso"):
                break
        v = DB.leads.find_one({"id": S["tv"]})
        assert v["status"] == "vencido" and v["timer"]["vencido_em"], v.get("timer")
        assert any(e["resultado"] == "vencido" for e in v["timer_eventos"])
        assert DB.leads.find_one({"id": S["ta"]})["timer"]["aviso"] is True
        assert any(f"TESTE Timer {TAG} 0" in n["message"] for n in notifs(team["ger"]["h"], "Lead vencido"))
        assert any(f"TESTE Timer {TAG} 0" in n["message"] for n in notifs(team["sdr"]["h"], "Lead vencido"))
        assert any(f"TESTE Timer {TAG} 1" in n["message"] for n in notifs(team["A"]["h"], "Atenda o lead agora"))
        assert requests.get(f"{API}/leads?status=vencido", headers=team["A"]["h"]).status_code == 200

    def test_contato_para_timer(self, team):
        r = requests.post(f"{API}/leads/{S['ta']}/contato", json={"tipo": "whatsapp"}, headers=team["A"]["h"])
        assert r.status_code == 200
        ld = DB.leads.find_one({"id": S["ta"]})
        assert ld["timer"]["atendido_em"] and ld["status"] == "em_atendimento" and ld["timer"]["no_prazo"] is True
        assert requests.post(f"{API}/leads/{S['ta']}/contato", json={"tipo": "xx"}, headers=team["A"]["h"]).status_code == 400
        tl = [x["id"] for x in requests.get(f"{API}/leads?status=timer", headers=team["sdr"]["h"]).json()]
        assert S["ta"] not in tl and S["tv"] not in tl
        # observação on IA lead stops its timer too
        assert requests.post(f"{API}/leads/{S['lead_ia']}/observacoes", json={"texto": "TESTE obs"}, headers=team["A"]["h"]).status_code == 200
        assert DB.leads.find_one({"id": S["lead_ia"]})["timer"]["atendido_em"]

    def test_reatribuir_com_motivo(self, team):
        r = requests.post(f"{API}/leads/atribuir", json={"lead_ids": [S["tv"]], "corretor_id": team["B"]["id"], "motivo": "TESTE vencido"}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        ld = DB.leads.find_one({"id": S["tv"]})
        assert ld["corretor_id"] == team["B"]["id"] and ld["status"] == "atribuido"
        assert ld["timer"]["vencido_em"] is None and ld["timer"]["prazo_s"] == 7200
        assert ld["transferencias"][-1]["motivo"] == "TESTE vencido"
        assert not any(f"TESTE Timer {TAG} 0" in n["message"] for n in notifs(team["A"]["h"], "Lead transferido"))  # quem perde o lead não é avisado
        assert requests.get(f"{API}/leads/{S['tv']}", headers=team["A"]["h"]).status_code == 404
        assert S["tv"] in [x["id"] for x in requests.get(f"{API}/leads?status=timer", headers=team["sdr"]["h"]).json()]

    def test_reatribuir_roleta(self, team):
        r = requests.post(f"{API}/leads/reatribuir-roleta", json={"lead_ids": [S["tv"]]}, headers=team["sdr"]["h"])
        assert r.status_code == 400 and "roleta" in r.text.lower()
        r = requests.post(f"{API}/roletas", json={"nome": f"TESTE Roleta {TAG}", "produto_id": BOTANICO, "qtd_padrao": 1, "prazo_aceite_min": 15,
                                                  "membros": [{"user_id": team["A"]["id"]}], "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00", "hora_fim": "23:59",
                                                  "status": "ativa", "fora_horario": "fila", "perde_vez": True}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        S.setdefault("roletas", []).append(r.json()["id"])
        r = requests.post(f"{API}/leads/reatribuir-roleta", json={"lead_ids": [S["tv"]], "motivo": "TESTE roleta"}, headers=team["sdr"]["h"])
        assert r.status_code == 200, r.text
        assert r.json()["reatribuidos"][0]["ofertado_a"] == team["A"]["name"]
        ld = DB.leads.find_one({"id": S["tv"]})
        assert ld["corretor_id"] is None and ld["oferta"]["corretor_id"] == team["A"]["id"]
        assert not any(f"TESTE Timer {TAG} 0" in n["message"] for n in notifs(team["B"]["h"], "Lead transferido"))  # quem perde o lead não é avisado
        assert requests.post(f"{API}/leads/{S['tv']}/aceitar", headers=team["A"]["h"]).status_code == 200
        ld = DB.leads.find_one({"id": S["tv"]})
        assert ld["timer"] and ld["timer"]["atendido_em"] is None and ld["corretor_id"] == team["A"]["id"]
        for rid in S.pop("roletas"):
            requests.delete(f"{API}/roletas/{rid}", headers=team["sdr"]["h"])

    def test_perdido_nao_vira_vencido(self, team):
        # BUG found in iter10: status change to perdido doesn't stop the timer; timer_tick overwrites status to 'vencido'
        r = requests.post(f"{API}/leads", json={"nome": f"TESTE Perdido {TAG}", "telefone": f"6196{uuid.uuid4().int % 10**7:07d}", "produto_id": BOTANICO, "origem": "teste"}, headers=team["sdr"]["h"])
        lid = r.json()["id"]
        assert requests.post(f"{API}/leads/atribuir", json={"lead_ids": [lid], "corretor_id": team["A"]["id"]}, headers=team["sdr"]["h"]).status_code == 200
        assert requests.post(f"{API}/leads/{lid}/status", json={"status": "perdido", "motivo": "TESTE"}, headers=team["A"]["h"]).status_code == 200
        DB.leads.update_one({"id": lid}, {"$set": {"timer.inicio": (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()}})
        time.sleep(70)
        assert DB.leads.find_one({"id": lid})["status"] == "perdido"

    def test_painel(self, team):
        r = requests.get(f"{API}/leads-timer-painel", headers=team["ger"]["h"])
        assert r.status_code == 200, r.text
        rows = {x["corretor_id"]: x for x in r.json()}
        a, b = rows[team["A"]["id"]], rows[team["B"]["id"]]
        print(a, b)
        assert a["vencidos"] >= 1 and a["no_prazo"] >= 2 and a["reatribuidos"] >= 1 and a["em_andamento"] >= 1
        assert b["reatribuidos"] >= 1
        assert requests.get(f"{API}/leads-timer-painel", headers=team["A"]["h"]).status_code == 403


# ---------- Orçamento link ----------
class TestOrcLink:
    def test_criar_orc_e_link(self, team):
        A = team["A"]
        r = requests.post(f"{API}/people", json={"nome": f"TESTE Cliente {TAG}", "doc_numero": gen_cpf(), "whatsapp": "61987654321"}, headers=A["h"])
        assert r.status_code == 200, r.text
        cid = r.json()["id"]
        lot = DB.lots.find_one({"loteamento_id": UNIQUE, "status": "disponivel"})
        r = requests.post(f"{API}/orcamentos", json={"cliente_id": cid, "loteamento_id": UNIQUE, "lote_id": lot["id"],
                                                     "cenarios": [{"nome": "C1", "params": {"data_base": "2026-11-06", "dia_vencimento": 25}}]}, headers=A["h"])
        assert r.status_code == 200, r.text
        S["oid"] = r.json()["id"]
        assert requests.post(f"{API}/orcamentos/{S['oid']}/links", json={"canal": "email", "destino": "semarroba"}, headers=A["h"]).status_code == 400
        assert requests.post(f"{API}/orcamentos/{S['oid']}/links", json={"canal": "fax"}, headers=A["h"]).status_code == 400
        r = requests.post(f"{API}/orcamentos/{S['oid']}/links", json={"canal": "whatsapp", "destino": "5561987654321"}, headers=A["h"])
        assert r.status_code == 200, r.text
        S["tok"] = r.json()["token"]
        assert r.json()["url"].endswith(f"/o/{S['tok']}")
        assert requests.post(f"{API}/orcamentos/{S['oid']}/links", json={"canal": "link"}, headers=team["B"]["h"]).status_code == 404
        lst = requests.get(f"{API}/orcamentos", headers=A["h"]).json()
        o = next(x for x in lst if x["id"] == S["oid"])
        print("orc list item envio:", {k: o.get(k) for k in ("envio", "envio_status")})

    def test_public_info_pdf(self):
        r = requests.get(f"{API}/public/orc/{S['tok']}")
        assert r.status_code == 200
        d = r.json()
        assert d["vencido"] is False and d["cliente"] == "TESTE" and d["corretor"]["nome"]
        pdf = requests.get(f"{API}/public/orc/{S['tok']}/pdf")
        assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
        assert requests.get(f"{API}/public/orc/naoexiste").status_code == 404

    def test_bot_e_remetente(self, team):
        for ua in ("WhatsApp/2.23.20.0 A", "facebookexternalhit/1.1", "TelegramBot (like TwitterBot)", "Slackbot-LinkExpanding 1.0", ""):
            r = requests.post(f"{API}/public/orc/{S['tok']}/aberto", headers={"User-Agent": ua})
            assert r.json()["contado"] is False, ua
        r = requests.post(f"{API}/public/orc/{S['tok']}/aberto", headers={**UA, **team["A"]["h"]})
        assert r.json() == {"contado": False, "motivo": "remetente"}
        assert DB.orc_links.find_one({"token": S["tok"]})["qtd"] == 0

    def test_abertura_notifica(self, team):
        r = requests.post(f"{API}/public/orc/{S['tok']}/aberto", headers=UA)
        assert r.json()["contado"] is True
        ns = [n for n in notifs(team["A"]["h"], "Simulação aberta") if f"TESTE Cliente {TAG}" in n["message"]]
        assert len(ns) == 1 and ns[0]["telefone"] == "5561987654321", ns
        r = requests.post(f"{API}/public/orc/{S['tok']}/aberto", headers=UA)
        assert r.json()["contado"] is True
        assert len([n for n in notifs(team["A"]["h"], "Simulação aberta") if f"TESTE Cliente {TAG}" in n["message"]]) == 1
        ln = requests.get(f"{API}/orcamentos/{S['oid']}/links", headers=team["A"]["h"]).json()[0]
        assert ln["qtd"] == 2 and ln["primeira"] and ln["ultima"] and len(ln["aberturas"]) == 2
        p = requests.get(f"{API}/orc-links-painel", headers=team["ger"]["h"]).json()
        row = next(x for x in p["por_corretor"] if x["nome"] == team["A"]["name"])
        assert row["enviados"] == 1 and row["abertos"] == 1 and row["taxa"] == 100.0

    def test_vencido(self, team):
        DB.orcamentos.update_one({"id": S["oid"]}, {"$set": {"validade": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()}})
        d = requests.get(f"{API}/public/orc/{S['tok']}").json()
        assert d["vencido"] is True and "cliente" not in d and d["corretor"]["nome"]
        assert requests.get(f"{API}/public/orc/{S['tok']}/pdf").status_code == 410
        assert requests.post(f"{API}/public/orc/{S['tok']}/aberto", headers=UA).json()["contado"] is False
        assert requests.post(f"{API}/orcamentos/{S['oid']}/links", json={"canal": "link"}, headers=team["A"]["h"]).status_code == 400
