"""ITENS 2 e 3 (só dados TESTE; avisos capturados): Interesses no lead/kanban e Flyers + Mensagens padrão. Apaga SOMENTE o que criou."""
import asyncio, io, sys
from datetime import date, timedelta
sys.path.insert(0, "/app/backend")
from PIL import Image
from starlette.datastructures import UploadFile, Headers
import server  # noqa: F401
import core, tenant
import routes_leads as rl
import routes_leads_edit as rle
import routes_loteamentos as rlo
import rodada_import as ri
import interesses as it
import flyers as fy
import painel_diretor as pd
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append(a)

for m in (rl, rle, rlo, ri, core):
    if hasattr(m, "notify"):
        setattr(m, "notify", cap)
db = core.db
OK, FAIL = [], []
U, LEADS, LOT, FILES = [], [], [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), getattr(e, "detail", str(e)))
    return None


async def usuario(uid, role, sup=None):
    u = {"superior_id": sup, "id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "produto": {"modo": "todos"}}
    await db.users.insert_one(dict(u)); U.append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


def png():
    b = io.BytesIO(); Image.new("RGBA", (2400, 1200), (200, 30, 30, 255)).save(b, "PNG"); return b.getvalue()


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    roleta_antes = await db.bruto.roletas.find({}, {"_id": 0}).to_list(500)
    try:
        G = await usuario("TEST_I23_GER", "GERENTE")
        C = await usuario("TEST_I23_COR", "CORRETOR", "TEST_I23_GER")
        C2 = await usuario("TEST_I23_COR2", "CORRETOR", "TEST_I23_GER")
        A = await usuario("TEST_I23_ADM", "ADMIN")
        ints = await it.listar(A)
        nomes = {i["nome"] for i in ints}
        prods = await rl.produtos()
        chk("cadastro com os produtos atuais + MCMV e OUTROS", all(p["nome"] in nomes for p in prods) and {"MCMV", "OUTROS"} <= nomes, nomes)
        # produto TESTE → interesse criado; desativado → interesse desativado
        lot = await rlo.create_loteamento(rlo.LoteamentoIn(nome="TEST I23 Produto"), A); LOT.append(lot["id"])
        ints = await it.listar(A)
        ip = next((i for i in ints if i.get("produto_id") == lot["id"]), None)
        chk("produto novo → interesse criado automaticamente", ip and ip["ativo"])
        await db.loteamentos.update_one({"id": lot["id"]}, {"$set": {"desativado": True}})
        ints = await it.listar(A)
        chk("produto desativado → interesse desativado", not next(i for i in ints if i["id"] == ip["id"])["ativo"])
        mcmv = next(i for i in ints if i["nome"] == "MCMV")
        bot = next(i for i in ints if "Botânico" in i["nome"] and i.get("produto_id"))
        # lead com interesse MCMV (criação manual)
        r = await rl.create_lead(rl.LeadIn(nome="TEST I23 Lead", telefone="61999990001", produto_id=next(p["id"] for p in prods if p["id"] == "imoveis"), interesse_id=mcmv["id"]), C)
        LEADS.append(r["id"])
        ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0})
        chk("lead criado com interesse MCMV", ld["interesse"]["id"] == mcmv["id"], ld.get("interesse"))
        prod0 = dict(ld["produto"])
        res = await it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=bot["id"]), C)
        ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0})
        chk("mudar interesse MCMV → Botânico na ficha", ld["interesse"]["id"] == bot["id"])
        chk("histórico registra interesse anterior → novo, quem e quando", any("Interesse: MCMV →" in h["descricao"] and h["usuario"] == C["name"] and h.get("data") for h in ld["historico"]))
        chk("mudar interesse NÃO altera o produto", ld["produto"] == prod0)
        chk("produto preenchido → sem sugestão", res["sugerir_produto"] is None)
        await db.leads.update_one({"id": r["id"]}, {"$set": {"produto": {"id": None, "nome": None}, "interesse": it.selo(mcmv)}})
        res = await it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=bot["id"]), C)
        chk("lead sem produto: sugere preencher o produto do interesse", (res["sugerir_produto"] or {}).get("id") == bot["produto_id"], res)
        await db.leads.update_one({"id": r["id"]}, {"$set": {"produto": prod0}})
        chk("corretor de outro lead não consegue mudar", (await erro(it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=mcmv["id"]), C2)))[0] in (403, 404))
        chk("gerente consegue mudar", await erro(it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=mcmv["id"]), G)) is None)
        # produto mudou: interesse acompanha só se ligado ao produto anterior
        await it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=next(i for i in ints if i.get("produto_id") == "imoveis")["id"]), G)
        await rle.editar(r["id"], rle.EditIn(produto_id=bot["produto_id"]), G)
        ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0})
        chk("produto alterado: interesse ligado ao produto anterior acompanha", ld["interesse"]["id"] == bot["id"], ld["interesse"])
        await it.mudar_do_lead(r["id"], it.LeadIntIn(interesse_id=mcmv["id"]), G)
        await rle.editar(r["id"], rle.EditIn(produto_id="imoveis"), G)
        ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0})
        chk("produto alterado: interesse MCMV (não produto) não é mexido", ld["interesse"]["id"] == mcmv["id"])
        # leads existentes sem interesse
        for k, p in (("A", bot["produto_id"]), ("B", None)):
            lid = f"TEST_I23_OLD{k}"
            await db.leads.insert_one({"id": lid, "nome": "TEST antigo", "telefone": "61999990009", "produto": {"id": p, "nome": "x"}, "corretor_id": C["id"], "crm_etapa": "novo", "historico": [], "created_at": core.iso()}); LEADS.append(lid)
        await it.sincronizar()
        a = await db.leads.find_one({"id": "TEST_I23_OLDA"}, {"_id": 0}); b = await db.leads.find_one({"id": "TEST_I23_OLDB"}, {"_id": 0})
        chk("leads existentes: interesse do seu produto", a["interesse"]["id"] == bot["id"])
        chk("leads sem produto: OUTROS", b["interesse"]["nome"] == "OUTROS")
        # excluir interesse com leads → só desativar
        chk("excluir interesse com leads → recusado (só desativar)", (await erro(it.excluir(mcmv["id"], G)))[0] == 409)
        chk("corretor não cadastra interesse", "interesses.gerenciar" not in C["permissions"] and "interesses.gerenciar" in G["permissions"])
        # importação
        for v, ok in (("mcmv", True), ("Residencial Horizontal Botanico", True), ("xyz", False)):
            body = ri.ImportIn(tmp_id="", aba="", mapa={}, produto_id="")
            out = await ri._processar([{"linha": 2, "nome": "TEST IMP", "telefone": "61999990002", "data": "", "anotacao": "", "termometro": "", "interesse": v}], body, {"pais": "55", "ddd": "61", "nove": True}, C)
            x = out[0]
            chk(f"importação: interesse {v!r} {'reconhecido' if ok else 'marcado para correção'}", bool(x.get("interesse")) == ok and (ok or any(e["campo"] == "interesse" for e in x["erros"])), x.get("erros"))
        # painel do diretor: filtro interesse
        pr = await pd.calcular(A, so_teste=True, interesse=mcmv["id"])
        chk("Painel do Diretor aceita o filtro Interesse", isinstance(pr, dict))
        # ---------- ITEM 3 ----------
        up = lambda: UploadFile(file=io.BytesIO(png()), filename="t.png", headers=Headers({"content-type": "image/png"}))  # noqa: E731
        fe = await fy.subir_flyer(up(), "TEST Flyer empresa", "empresa", bot["id"], "", G); FILES.append(fe["file_id"])
        chk("flyer otimizado (≤1600px, JPEG)", max(fe["largura"], fe["altura"]) <= 1600 and fe["tamanho"] < fe["tamanho_original"], fe)
        chk("corretor não sobe flyer da empresa", (await erro(fy.subir_flyer(up(), "x", "empresa", "", "", C)))[0] == 403)
        fm = await fy.subir_flyer(up(), "TEST Meu flyer", "meu", "", "", C); FILES.append(fm["file_id"])
        ontem = (date.today() - timedelta(days=1)).isoformat()
        fv = await fy.subir_flyer(up(), "TEST vencido", "empresa", "", (date.today() + timedelta(days=1)).isoformat(), G); FILES.append(fv["file_id"])
        await db.flyers.update_one({"id": fv["id"]}, {"$set": {"validade": ontem}})
        lc = [x["id"] for x in await fy.listar_flyers(user=C)]
        lc2 = [x["id"] for x in await fy.listar_flyers(user=C2)]
        chk("flyer da empresa aparece para todos", fe["id"] in lc and fe["id"] in lc2)
        chk("meu flyer: só o dono vê", fm["id"] in lc and fm["id"] not in lc2)
        chk("flyer vencido sai da lista de escolha", fv["id"] not in lc and fv["id"] in [x["id"] for x in await fy.listar_flyers(estado="vencidos", user=C)])
        chk("galeria filtrada pelo interesse do lead", [x["id"] for x in await fy.listar_flyers(interesse_id=bot["id"], user=C)] == [fe["id"]])
        me = await fy.criar_msg(fy.MsgIn(titulo="🔥 TEST ÚLTIMAS UNIDADES", texto="Olá {nome_cliente}, aqui é {nome_corretor}", interesse_id=bot["id"], escopo="empresa"), G)
        mf = await fy.criar_msg(fy.MsgIn(titulo="TEST minha frase", texto="oi", escopo="meu"), C)
        chk("corretor não cria mensagem da empresa", (await erro(fy.criar_msg(fy.MsgIn(titulo="x", texto="y", escopo="empresa"), C)))[0] == 403)
        l1 = [m["id"] for m in await fy.listar_msgs(user=C)]; l2 = [m["id"] for m in await fy.listar_msgs(user=C2)]
        chk("mensagem da empresa para todos; minha frase só para o dono", me["id"] in l1 and me["id"] in l2 and mf["id"] in l1 and mf["id"] not in l2)
        chk("exemplos de mensagens padrão marcados TESTE", sum(1 for m in await fy.listar_msgs(user=C) if m.get("exemplo") and m["titulo"].startswith("[TESTE]")) >= 3)
        chk("minha frase: corretor edita e exclui", await erro(fy.editar_msg(mf["id"], fy.MsgIn(titulo="TEST minha frase 2", texto="oi 2"), C)) is None and await erro(fy.excluir_msg(mf["id"], C)) is None)
        chk("corretor não edita mensagem da empresa", (await erro(fy.editar_msg(me["id"], fy.MsgIn(titulo="x", texto="y"), C)))[0] == 404)
        await db.leads.update_one({"id": r["id"]}, {"$set": {"corretor_id": C["id"], "crm_etapa": "novo"}})
        e = await fy.registrar_envio(r["id"], fy.EnvioIn(flyer_id=fe["id"], mensagem_id=me["id"], titulo=me["titulo"], texto="*x*\n\nOlá", plataforma="android"), C)
        ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0})
        chk("histórico do lead com flyer e mensagem", any(f'flyer "{fe["titulo"]}"' in h["descricao"] and me["titulo"] in h["descricao"] for h in ld["historico"]))
        chk("envio registrado com canal, data/hora e corretor", e["canal"] == "whatsapp" and e["em"] and e["por_id"] == C["id"])
        await db.fu_contatos.insert_one({"id": "TEST_I23_FC", "lead_id": r["id"], "efetivo": True, "em": core.iso(), "corretor_id": C["id"]})
        await db.leads.update_one({"id": r["id"]}, {"$set": {"crm_etapa": "em_atendimento", "crm_etapa_em": core.iso()}})
        mt = await fy.metricas(user=A)
        pf = next((x for x in mt["por_flyer"] if x["id"] == fe["id"]), {})
        pm = next((x for x in mt["por_mensagem"] if x["id"] == me["id"]), {})
        chk("métricas por flyer e por mensagem (responderam/avançaram em 7 dias)", pf.get("envios") == 1 and pf.get("responderam") == 1 and pf.get("avancaram") == 1 and pm.get("envios") == 1, (pf, pm))
        chk("métricas: corretor sem acesso; Supervisor+ com acesso", "followup.metricas_flyer" not in C["permissions"] and "followup.metricas_flyer" in (await core.role_perms("SUPERVISOR")))
        chk("roleta inalterada", await db.bruto.roletas.find({}, {"_id": 0}).to_list(500) == roleta_antes)
    finally:
        b = db.bruto
        for f in FILES:
            await core.purge_file(f, "teste")
        await b.files.delete_many({"id": {"$in": FILES}})
        await b.flyers.delete_many({"teste": True, "owner_id": {"$in": U}})
        await b.mensagens_padrao.delete_many({"teste": True})
        await b.fu_envios.delete_many({"teste": True, "por_id": {"$in": U}})
        await b.fu_contatos.delete_many({"id": "TEST_I23_FC"})
        await b.leads.delete_many({"id": {"$in": LEADS}, "teste": True})
        await b.interesses.delete_many({"teste": True})
        await b.loteamentos.delete_many({"id": {"$in": LOT}, "teste": True})
        await b.audit_logs.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())
