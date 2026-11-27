"""ETAPA 7 (dados TESTE; push capturado, nenhum real): central com prioridade, preferências de push, urgente não desliga, "só no resumo",
resumo diário às 8h com os números da equipe de teste e aviso de plantão às 18h da véspera e 2 horas antes. Apaga SOMENTE o que criou."""
import asyncio, sys
from datetime import datetime, timedelta
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import notif_central as nc
import routes_notif as rn
import plantao_avisos as pa
from tenant import LUH

PUSH = []


async def push_fake(uid, title, message, link=None, device_id=None):
    PUSH.append({"uid": uid, "title": title})
    return {"ok": 1, "aparelhos": 1, "erros": []}

core.entregar_push = push_fake
for m in list(sys.modules.values()):
    for n in ("send_email", "enviar_whatsapp", "send_whatsapp"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "notif")) and hasattr(m, n):
            setattr(m, n, push_fake)

db = core.db
OK, FAIL = [], []
IDS = {"users": [], "leads": [], "agenda": [], "plantoes": [], "escalas": [], "aval_tickets": [], "imoveis": [], "avaliacoes": []}
TZ = nc.TZ


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def user(uid, role, **x):
    u = {"id": uid, "name": f"TEST E7 {role} {uid[-2:]}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True,
         "notif_horario": {"inicio": "00:00", "fim": "23:59"}, **x}
    await db.users.insert_one(dict(u)); IDS["users"].append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def ins(col, doc):
    await db[col].insert_one(dict(doc)); IDS[col].append(doc["id"])


async def ultimo(uid, event):
    return await db.notifications.find_one({"user_id": uid, "event": event}, {"_id": 0}, sort=[("created_at", -1)])


async def push_status(uid, event):
    for _ in range(50):
        await asyncio.sleep(0.05)
        if not core._fila_lock.locked():
            await core.processar_fila_push()
            if not await db.push_fila.find_one({"user_id": uid, "status": {"$in": ["pendente", "enviando"]}}):
                break
    n = await ultimo(uid, event)
    return (n or {}).get("push_status"), n


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    orig_cand = pa._candidatos
    try:
        G = await user("TEST_E7_GER", "GERENTE")
        C = await user("TEST_E7_COR", "CORRETOR", superior_id=G["id"])
        GA = await user("TEST_E7_GADM", "GERENTE_ADM")
        D = await user("TEST_E7_DIR", "DIRETOR")
        # 1) classificação
        esperado = {"lead.atribuido": "urgente", "roleta.oferta": "urgente", "escala.aviso_plantao": "urgente", "escala.alterada": "urgente", "sessao.novo_acesso": "urgente",
                    "backup.falhou": "urgente", "crm.followup": "normal", "agenda.lembrete": "normal", "imovel.tenho_cliente": "normal", "lead.transferido": "normal",
                    "avaliacao.captacao": "normal", "avaliacao.descartada": "normal", "imovel.exclusividade_prazo": "normal", "chaves.atraso": "normal", "materiais.recebida": "normal",
                    "imovel.novo": "informativa", "imovel.exclusividade": "informativa", "versao.link": "informativa", "equipe.aniversario": "informativa",
                    "proposta.aprovacao": "urgente", "boleto.gerado": "normal"}
        errado = {e: nc.classificar(e)["prioridade"] for e, p in esperado.items() if nc.classificar(e)["prioridade"] != p}
        chk("prioridade correta por tipo (urgente/normal/informativa)", not errado, errado)
        chk("ticket até 5 dias = NORMAL; ATRASADO = URGENTE", nc.classificar("avaliacao.preco_estudar")["prioridade"] == "normal" and nc.classificar("avaliacao.preco_estudar", True, {"urgente": True})["chave"] == "ticket_atrasado")
        import re, glob
        eventos = set()
        for f in glob.glob("/app/backend/*.py"):
            t = open(f).read()
            eventos |= set(re.findall(r'notify\(\s*f?"([a-z_]+\.[a-z_0-9]+)"', t)) | set(re.findall(r'"event": "([a-z_]+\.[a-z_0-9]+)"', t))
        eventos = sorted(eventos)
        crit = {e: nc.classificar(e, True)["prioridade"] for e in ("avaliacao.convocacao", "agenda.lembrete_2h", "app.versao_obrigatoria")}
        chk("o que já era crítico continua URGENTE (convocação, visita em 2h, versão obrigatória)", nc.classificar("agenda.lembrete_2h")["prioridade"] == "urgente" and nc.classificar("app.versao_obrigatoria")["prioridade"] == "urgente" and set(crit.values()) == {"urgente"}, crit)
        sem = [e for e in eventos if nc.classificar(e)["prioridade"] not in ("urgente", "normal", "informativa")]
        chk(f"todos os {len(eventos)} tipos de notificação existentes classificados", eventos and not sem, sem)
        # 2) central: aparece com prioridade, filtros, lida
        await core.notify("imovel.novo", "TEST imóvel novo", "TEST", extra_users=[C["id"]], admins=False, chave="e7|novo")
        await core.notify("lead.atribuido", "TEST lead", "TEST", extra_users=[C["id"]], admins=False, chave="e7|lead")
        await core.notify("agenda.lembrete", "TEST agenda", "TEST", extra_users=[C["id"]], admins=False, chave="e7|ag")
        r = await rn.listar(user=C)
        pr = {n["event"]: n["prioridade"] for n in r["items"]}
        chk("notificações aparecem na central com a prioridade", pr.get("imovel.novo") == "informativa" and pr.get("lead.atribuido") == "urgente" and pr.get("agenda.lembrete") == "normal", pr)
        chk("filtro por prioridade", [n["event"] for n in (await rn.listar(prioridade="urgente", user=C))["items"]] == ["lead.atribuido"])
        chk("contador de não lidas", r["unread"] == 3, r["unread"])
        await rn.ler(r["items"][0]["id"], C)
        chk("marcar como lida + filtro não lidas", (await rn.listar(lidas="nao", user=C))["total"] == 2)
        await rn.ler_todas(C)
        chk("marcar todas como lidas", (await rn.listar(user=C))["unread"] == 0)
        # 3) preferências
        await nc.salvar_prefs(nc.PrefsCentralIn(push_off=["imovel_novo"]), C)
        await push_status(C["id"], "agenda.lembrete")
        PUSH.clear()
        await core.notify("imovel.novo", "TEST imóvel novo 2", "TEST", extra_users=[C["id"]], admins=False, chave="e7|novo2")
        st, n = await push_status(C["id"], "imovel.novo")
        chk("desligar push de informativa → não vai por push e continua na central", st == "desativado_pelo_usuario" and n["title"] == "TEST imóvel novo 2" and not PUSH, (st, PUSH))
        try:
            await nc.salvar_prefs(nc.PrefsCentralIn(push_off=["roleta_lead"]), C); e = ""
        except Exception as x:  # noqa: BLE001
            e = getattr(x, "detail", str(x))
        chk("tentar desligar URGENTE → não permite", "URGENTES" in e, e)
        await db.users.update_one({"id": C["id"]}, {"$set": {"notif_prefs.push_off": ["roleta_lead", "leads"]}})  # mesmo forçado no banco
        await core.notify("lead.atribuido", "TEST lead 2", "TEST", extra_users=[C["id"]], admins=False, chave="e7|lead2")
        st, _ = await push_status(C["id"], "lead.atribuido")
        chk("urgente sempre chega por push (mesmo com preferência forçada)", st == "entregue" and PUSH and PUSH[-1]["title"].startswith("URGENTE · "), (st, PUSH[-1:]))
        # 4) "só no resumo" do gerente
        chk("opção 'só no resumo' ligada por padrão para o gerente", (await nc.ver_prefs(G))["so_resumo"] is True and (await nc.ver_prefs(C))["gestor"] is False)
        await core.notify("agenda.lembrete", "TEST agenda equipe", "TEST", extra_users=[G["id"]], admins=False, chave="e7|ag-g")
        st1, _ = await push_status(G["id"], "agenda.lembrete")
        await core.notify("proposta.aprovacao", "TEST aprovação", "TEST", extra_users=[G["id"]], admins=False, chave="e7|prop-g")
        st2, _ = await push_status(G["id"], "proposta.aprovacao")
        await core.notify("escala.aviso_falhou", "TEST aviso falhou", "TEST", extra_users=[G["id"]], admins=False, chave="e7|falhou-g")
        st4, _ = await push_status(G["id"], "escala.aviso_falhou")
        chk("'só no resumo' NÃO corta o que pede ação do gerente (aviso de plantão não recebido)", st4 == "entregue", st4)
        await nc.salvar_prefs(nc.PrefsCentralIn(push_off=[], so_resumo=False), G)
        await core.notify("agenda.lembrete", "TEST agenda equipe 2", "TEST", extra_users=[G["id"]], admins=False, chave="e7|ag-g2")
        st3, _ = await push_status(G["id"], "agenda.lembrete")
        chk("'só no resumo' corta o push NORMAL do gerente (fica na central)", st1 == "so_no_resumo", st1)
        chk("urgente do gerente continua chegando", st2 == "entregue", st2)
        chk("desligando 'só no resumo' o push normal volta", st3 == "entregue", st3)
        await nc.salvar_prefs(nc.PrefsCentralIn(push_off=[], so_resumo=True), G)
        # 5) aviso de plantão 18h da véspera e 2 horas antes (só plantões TESTE)
        hoje = datetime.now(TZ).date()
        await ins("escalas", {"id": "TEST_E7_ESC", "status": "publicada", "nome": "TEST E7"})
        for pid, dia, ini in (("TEST_E7_PL_AM", hoje + timedelta(days=1), "09:00"), ("TEST_E7_PL_HJ", hoje, "14:00")):
            await ins("plantoes", {"id": pid, "escala_id": "TEST_E7_ESC", "data": dia.isoformat(), "inicio": ini, "fim": "18:00", "corretor_id": C["id"], "corretor_nome": C["name"],
                                   "local_id": "TEST_E7_LOCAL", "local_nome": "TEST Stand", "periodo_id": "TEST_E7_PER", "status": "escalado"})
        pa._candidatos = lambda q: orig_cand({**q, "id": {"$in": IDS["plantoes"]}})
        c = await pa._cfg()
        chk("configuração do aviso intacta (véspera 18:00, 2 horas antes)", c["vespera_hora"] == "18:00" and c["antes_h"] == 2 and c["vespera_ativo"] and c["antes_ativo"], c)
        at = lambda h, m: datetime(hoje.year, hoje.month, hoje.day, h, m, tzinfo=TZ)  # noqa: E731
        r1 = await pa.tick(at(11, 59))
        r2 = await pa.tick(at(12, 0))
        r3 = await pa.tick(at(17, 59))
        r4 = await pa.tick(at(18, 0))
        chk("2 horas antes: 11:59 nada, 12:00 avisa (plantão das 14:00)", not r1 and [x["tipo"] for x in r2] == ["antes"], (r1, r2))
        chk("véspera: 17:59 nada, 18:00 avisa", not r3 and [x["tipo"] for x in r4] == ["vespera"], (r3, r4))
        st, n = await push_status(C["id"], "escala.aviso_plantao")
        chk("aviso de plantão é URGENTE e chega por push mesmo fora da faixa/preferências", n["prioridade"] == "urgente" and st == "entregue", (n.get("prioridade"), st))
        # 6) resumo diário às 8h com os números da equipe de teste
        ontem = datetime.combine(hoje - timedelta(days=1), datetime.min.time(), TZ) + timedelta(hours=10)
        for lid, fu in (("TEST_E7_L1", False), ("TEST_E7_L2", True), ("TEST_E7_L3", False)):
            await ins("leads", {"id": lid, "nome": f"TEST Lead {lid[-1]}", "corretor_id": C["id"], "created_at": core.iso(ontem), "encerrado": None, "status": "novo",
                                "proximo_followup": core.iso(ontem) if lid == "TEST_E7_L3" else None})
            if fu:
                await db.crm_followups.insert_one({"id": f"{lid}_FU", "lead_id": lid, "corretor_id": C["id"], "em": core.iso(ontem)})
        await ins("agenda", {"id": "TEST_E7_AG", "corretor_id": C["id"], "status": "agendado", "tipo": "visita", "lead_nome": "TEST Lead 1", "inicio": core.iso(at(15, 0))})
        await ins("aval_tickets", {"id": "TEST_E7_TK", "numero": "T-1", "cliente": "TEST Cli", "corretor_id": C["id"], "status": "ABERTO", "aberto_em": core.iso(core.now() - timedelta(days=7))})
        await ins("imoveis", {"id": "TEST_E7_IM", "codigo": "TESTE-IMV-E7", "captador_id": C["id"], "autorizacao": {"exclusividade": True, "assinada": True, "excl_fim": (hoje + timedelta(days=20)).isoformat()},
                              "interessados": [{"id": "x", "corretor_id": C["id"], "corretor_nome": C["name"], "em": core.iso(ontem)}]})
        await ins("avaliacoes", {"id": "TEST_E7_AV", "corretor_id": C["id"], "proprietario": {"nome": "TEST Prop"}, "descarte": {"em": core.iso(core.now() - timedelta(days=55))}})
        chk("antes das 8h não envia", await nc.resumo_tick(at(7, 59), so_ids=[G["id"]]) == 0)
        PUSH.clear()
        chk("às 8h envia UM resumo", await nc.resumo_tick(at(8, 0), so_ids=[G["id"]]) == 1)
        chk("não repete no mesmo dia", await nc.resumo_tick(at(8, 5), so_ids=[G["id"]]) == 0)
        rs = await db.resumos_diarios.find_one({"user_id": G["id"]}, {"_id": 0})
        n = {x["chave"]: x["n"] for x in rs["itens"]}
        esper = {"leads_sem_contato": 2, "followups_vencidos": 1, "agendamentos": 1, "plantoes": 1, "tickets": 1, "exclusividades": 1, "descartadas": 1, "tenho_cliente": 1}
        chk("números corretos da equipe de teste", n == esper, n)
        chk("ticket atrasado indicado", "atrasados: 1" in next(x["titulo"] for x in rs["itens"] if x["chave"] == "tickets"))
        st, nn = await push_status(G["id"], "resumo.gerente")
        chk("um único push + item na central, link para a tela do resumo", st == "entregue" and nn["link"] == f"/resumo-diario/{rs['id']}" and len([p for p in PUSH if p["uid"] == G["id"]]) == 1, (st, PUSH))
        chk("tela do resumo abre com links por item", (await nc.ver_resumo(rs["id"], G))["itens"][0]["link"] == "/leads")
        chk("outro usuário não abre o resumo do gerente", "não encontrado" in str(await _erro(nc.ver_resumo(rs["id"], C))))
        chk("Gerente Adm. e Diretor também recebem o resumo (perfis correlatos)", await nc.resumo_tick(at(8, 0), so_ids=[GA["id"], D["id"]]) == 2)
        chk("corretor não recebe resumo", await nc.resumo_tick(at(8, 0), so_ids=[C["id"]]) == 0)
        reais = await db.bruto.notifications.count_documents({"chave": {"$regex": "^(e7\\||resumo\\|TEST_E7)"}, "user_id": {"$nin": IDS["users"]}})
        chk("nenhum aviso de teste foi para usuário real", reais == 0, reais)
    finally:
        pa._candidatos = orig_cand
        tenant.modo_teste.reset(t0)
        b = db.bruto
        for col in ("leads", "agenda", "plantoes", "escalas", "aval_tickets", "imoveis", "avaliacoes"):
            await b[col].delete_many({"id": {"$in": IDS[col]}})
        await b.crm_followups.delete_many({"id": {"$in": [f"{x}_FU" for x in IDS["leads"]]}})
        await b.plantao_avisos.delete_many({"plantao_id": {"$in": IDS["plantoes"]}})
        await b.resumos_diarios.delete_many({"user_id": {"$in": IDS["users"]}})
        await b.notifications.delete_many({"user_id": {"$in": IDS["users"]}})
        await b.push_fila.delete_many({"user_id": {"$in": IDS["users"]}})
        await b.users.delete_many({"id": {"$in": IDS["users"]}, "teste": True})
        await b.audit.delete_many({"user_id": {"$in": IDS["users"]}})
    print("OK", len(OK)); print("FALHAS", FAIL); print("push capturados (nenhum real):", len(PUSH))


async def _erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return getattr(e, "detail", str(e))

if __name__ == "__main__":
    asyncio.run(main())
