"""ETAPA 5 (dados TESTE; notificações capturadas, nenhuma real): ticket "Preço a estudar" (dias 0, 5, 6 simulados), descarte (dias 53 e 60), retornar, aprovar como captação.
Apaga SOMENTE os registros TESTE que ele mesmo criou."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import avaliacoes as av
import avaliacao_ficha as fi
import aval_tickets as tk
from tenant import LUH

NOT = []


async def cap(event, title, message, **k):
    NOT.append({"event": event, "title": title, "msg": message, "para": set(k.get("extra_users") or []), "critico": k.get("critico"), "chave": k.get("chave")})

for m in (core, av, fi, tk):
    m.notify = cap
for m in list(sys.modules.values()):
    for n in ("send_email", "send_push", "entregar_push", "enfileirar_push"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "notif", "fcm")) and hasattr(m, n):
            setattr(m, n, cap)

db = core.db
OK, FAIL = [], []
IDS = {"users": [], "avaliacoes": [], "imoveis": []}


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def user(uid, role, **x):
    u = {"id": uid, "name": f"TEST E5 {role}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, **x}
    await db.users.insert_one(dict(u)); IDS["users"].append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def ficha_concluida(cor, nome, estudar=True):
    a = await av.criar(av.AvalIn(proprietario={"nome": nome, "telefone": "61999990055"}, imovel={"tipo": "casa"}, inicio=core.iso(core.now() + core.timedelta(days=1))), cor)
    IDS["avaliacoes"].append(a["id"])
    dados = {"tipo": "Casa", "conservacao": "Bom", "fachada": [{"uid": "x", "fid": None}], "endereco": {"rua": "TEST Rua", "bairro": "Centro", "cidade": "Brasília", "uf": "DF"},
             "area_construida": "150", "area_total": "300", "preco_pretendido": "500.000", "preco_estudar": estudar, "preco_avaliacao": "" if estudar else "450.000", "obs": "TEST"}
    await fi.concluir(a["id"], fi.FichaIn(dados=dados, rev=1), cor)
    return a


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        G = await user("TEST_E5_GER", "GERENTE")
        C = await user("TEST_E5_COR", "CORRETOR", superior_id=G["id"])
        GA = await user("TEST_E5_GADM", "GERENTE_ADM")
        D = await user("TEST_E5_DIR", "DIRETOR")
        chk("Diretor e Gerente Adm. têm a mesma permissão de decidir", "avaliacoes.tickets" in GA["permissions"] and "avaliacoes.tickets" in D["permissions"] and "avaliacoes.tickets" in G["permissions"] and "avaliacoes.tickets" not in C["permissions"])
        a = await ficha_concluida(C, "TEST Cliente Ticket")
        t = await db.aval_tickets.find_one({"avaliacao_id": a["id"]}, {"_id": 0})
        chk("concluir com PREÇO A ESTUDAR abre ticket com número e dados", t and t["status"] == "ABERTO" and t["numero"].startswith("T") and t["cliente"] == "TEST Cliente Ticket" and t["tipo"] == "Casa" and t["preco_pretendido"] == "500.000", t)
        ab = NOT[-1]
        chk("abertura notifica Gerente, Gerente Adm. e Diretor (correlatos)", {G["id"], GA["id"], D["id"]} <= ab["para"] and C["id"] not in ab["para"], ab)
        await fi.concluir(a["id"], fi.FichaIn(dados={**(await fi.ver(a["id"], C))["dados"], "_reabrir": True}, rev=2), C)
        chk("não abre ticket duplicado", await db.aval_tickets.count_documents({"avaliacao_id": a["id"]}) == 1)
        base = core.now().astimezone(tk.TZ).replace(hour=9, minute=5, second=0, microsecond=0)
        n0 = len(NOT)
        await tk.aval_tickets_tick(base.replace(hour=8, minute=0), so_avaliacoes=IDS["avaliacoes"])
        chk("antes do horário configurado (09:00) não notifica", len(NOT) == n0)
        n0 = len(NOT)
        for dia in (1, 5):
            await tk.aval_tickets_tick(base + core.timedelta(days=dia), so_avaliacoes=IDS["avaliacoes"])
            await tk.aval_tickets_tick(base + core.timedelta(days=dia, minutes=30))  # 2ª passada no mesmo dia: não repete
        normais = NOT[n0:]
        chk("1 notificação por dia (dias 1 e 5), não urgente até o 5º dia", len(normais) == 2 and all(not x["critico"] for x in normais) and "há 5 dias" in normais[1]["msg"], [x["msg"] for x in normais])
        n0 = len(NOT)
        await tk.aval_tickets_tick(base + core.timedelta(days=6), so_avaliacoes=IDS["avaliacoes"])
        u6 = NOT[n0:]
        chk("dia 6: notificação URGENTE (não desligável) para os 3 perfis", len(u6) == 1 and u6[0]["critico"] is True and u6[0]["title"].startswith("URGENTE – ATRASADO") and {G["id"], GA["id"], D["id"]} <= u6[0]["para"], u6)
        chk("mensagem com cliente, dias e número", "TEST Cliente Ticket" in u6[0]["msg"] and "há 6 dias" in u6[0]["msg"] and t["numero"] in u6[0]["msg"], u6[0]["msg"])
        h = (await db.aval_tickets.find_one({"id": t["id"]}, {"_id": 0}))["historico"]
        chk("histórico registra cada notificação", sum("Notificação" in x["descricao"] for x in h) == 4, [x["descricao"] for x in h])
        cfg = await tk.cfg()
        chk("cores pelo tempo aberto (verde/amarelo/vermelho)", tk._cor(1, cfg) == "verde" and tk._cor(4, cfg) == "amarelo" and tk._cor(6, cfg) == "vermelho")
        lst = await tk.listar("ABERTO", None, None, None, C)
        chk("Gerente vê os tickets da sua equipe; Diretor e Gerente Adm. veem todos", t["id"] in [x["id"] for x in await tk.listar("ABERTO", None, None, None, G)] and t["id"] in [x["id"] for x in await tk.listar("ABERTO", None, None, None, GA)] and t["id"] in [x["id"] for x in await tk.listar("ABERTO", None, None, None, D)])
        chk("corretor vê o próprio ticket", [x["id"] for x in lst] == [t["id"]])
        await tk.comentar(t["id"], tk.ComIn(texto="TEST comentário"), G)
        try:
            await tk.descartar(a["id"], tk.DescIn(motivo="Cliente desistiu"), C); chk("corretor não decide", False)
        except core.HTTPException as e:
            chk("corretor não pode descartar/aprovar", e.status_code == 403)
        try:
            await tk.descartar(a["id"], tk.DescIn(motivo="Outro", obs=""), D); chk("motivo obrigatório", False)
        except core.HTTPException as e:
            chk("descarte exige motivo (Outro exige descrição)", e.status_code == 400)
        await tk.descartar(a["id"], tk.DescIn(motivo="Cliente desistiu", obs="TEST"), D)
        t2 = await db.aval_tickets.find_one({"id": t["id"]}, {"_id": 0})
        chk("Diretor resolve: ticket RESOLVIDO com quem/quando e motivo", t2["status"] == "RESOLVIDO" and t2["resolvido_por"] == D["name"] and t2["resolucao"] == "descartada")
        n0 = len(NOT)
        await tk.aval_tickets_tick(base + core.timedelta(days=7), so_avaliacoes=IDS["avaliacoes"])
        chk("ticket resolvido para de notificar", not [x for x in NOT[n0:] if x["event"] == "avaliacao.preco_estudar"])
        chk("descartada sai da lista principal", a["id"] not in [x["id"] for x in await av.listar(None, None, None, None, False, D)])
        ds = await tk.descartadas(D)
        chk("aba Descartadas mostra dias para exclusão (60)", any(x["id"] == a["id"] and x["dias_para_exclusao"] == 60 for x in ds), ds)
        await tk.retornar(a["id"], GA)
        chk("RETORNAR (Gerente Adm.) recupera a avaliação completa", a["id"] in [x["id"] for x in await av.listar(None, None, None, None, False, C)] and (await fi.ver(a["id"], D))["status"] == "concluida")
        await tk.descartar(a["id"], tk.DescIn(motivo="Preço fora da realidade"), G)
        d0 = core.now().astimezone(tk.TZ).replace(hour=10)
        n0 = len(NOT)
        await tk.aval_tickets_tick(d0 + core.timedelta(days=52), so_avaliacoes=IDS["avaliacoes"])
        chk("dia 52: ainda sem aviso de exclusão", not [x for x in NOT[n0:] if x["event"] == "avaliacao.exclusao_proxima"])
        await tk.aval_tickets_tick(d0 + core.timedelta(days=53), so_avaliacoes=IDS["avaliacoes"])
        await tk.aval_tickets_tick(d0 + core.timedelta(days=54), so_avaliacoes=IDS["avaliacoes"])
        av53 = [x for x in NOT[n0:] if x["event"] == "avaliacao.exclusao_proxima"]
        chk("dia 53: Gerente avisado 1 vez (7 dias antes)", len(av53) == 1 and av53[0]["para"] == {G["id"]} and "7 dias" in av53[0]["msg"], av53)
        await tk.aval_tickets_tick(d0 + core.timedelta(days=59), so_avaliacoes=IDS["avaliacoes"])
        chk("dia 59: ainda existe", bool(await db.avaliacoes.find_one({"id": a["id"]})))
        await tk.aval_tickets_tick(d0 + core.timedelta(days=60), so_avaliacoes=IDS["avaliacoes"])
        chk("dia 60: exclusão definitiva (avaliação, ficha, ticket)", not await db.avaliacoes.find_one({"id": a["id"]}) and not await db.aval_fichas.find_one({"avaliacao_id": a["id"]}) and not await db.aval_tickets.find_one({"avaliacao_id": a["id"]}))
        mi = await db.aval_excluidas.find_one({"avaliacao_id": a["id"]}, {"_id": 0})
        chk("registro mínimo mantido (descartada em … por …, apagada em …)", mi and "descartada em" in mi["registro"] and "Preço fora da realidade" in mi["registro"] and "apagada em" in mi["registro"], mi)
        b = await ficha_concluida(C, "TEST Cliente Captação")
        r = await tk.aprovar(b["id"], tk.CapIn(preco="470.000", obs="TEST ok"), GA)
        IDS["imoveis"].append(r["imovel_id"])
        im = await db.imoveis.find_one({"id": r["imovel_id"]}, {"_id": 0})
        chk("APROVAR COMO CAPTAÇÃO cria imóvel 'Aguardando autorização' com os dados da ficha", im and im["status"] == "aguardando_autorizacao" and im["situacao"]["valor_venda"] == 470000 and im["captador_id"] == C["id"] and im["endereco"]["bairro"] == "Centro", im)
        chk("imóvel nasce TESTE", im.get("teste") is True)
        chk("preço gravado na avaliação e ticket fechado", (await fi.ver(b["id"], GA))["dados"]["preco_avaliacao"] == "470.000" and (await db.aval_tickets.find_one({"avaliacao_id": b["id"]}))["status"] == "RESOLVIDO")
        chk("corretor avisado da aprovação", any(x["event"] == "avaliacao.captacao" and x["para"] == {C["id"]} for x in NOT))
        chk("aba Aprovadas lista", b["id"] in [x["id"] for x in await tk.aprovadas(GA)])
        c = await ficha_concluida(C, "TEST Sem ticket", estudar=False)
        chk("sem Preço a estudar: não abre ticket, mas pode decidir", not await db.aval_tickets.find_one({"avaliacao_id": c["id"]}))
        await tk.descartar(c["id"], tk.DescIn(motivo="Imóvel fora do perfil"), G)
        chk("descarte direto de avaliação concluída sem ticket", bool((await db.avaliacoes.find_one({"id": c["id"]}))["descarte"]))
    finally:
        tenant.modo_teste.reset(t0)
        # apaga SOMENTE o que este teste criou
        for aid in IDS["avaliacoes"]:
            for col in ("aval_fichas", "aval_tickets", "agenda", "aval_excluidas"):
                await db.bruto[col].delete_many({"avaliacao_id": aid})
            await db.bruto.avaliacoes.delete_many({"id": aid})
        await db.bruto.imoveis.delete_many({"id": {"$in": IDS["imoveis"]}, "teste": True})
        await db.bruto.users.delete_many({"id": {"$in": IDS["users"]}, "teste": True})
        await db.bruto.audit.delete_many({"user_id": {"$in": IDS["users"]}})
    print("OK", len(OK)); print("FALHAS", FAIL); print("notificações capturadas (nenhuma real):", len(NOT))

if __name__ == "__main__":
    asyncio.run(main())
