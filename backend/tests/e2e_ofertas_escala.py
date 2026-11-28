"""ESCALA – ofertas do corretor removido + exclusão pelos gerentes (só dados TESTE; avisos capturados). Apaga SOMENTE o que criou."""
import asyncio, sys
from datetime import date, timedelta
sys.path.insert(0, "/app/backend")
from starlette.requests import Request
import server  # noqa: F401
import core, tenant
import routes_escala as re_
import escala_ofertas as eo
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append((a, k))

re_.avisar = cap
core.notify = cap
db = core.db
OK, FAIL = [], []
U, LOC, ESC = [], [], []
REQ = lambda: Request({"type": "http", "headers": [], "client": ("203.0.113.1", 1)})  # noqa: E731


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), str(getattr(e, "detail", e)))
    return None


async def usuario(uid, role, sup=None):
    u = {"id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "produto": "imoveis", "escala_ativo": True, "superior_id": sup}
    await db.users.insert_one(dict(u)); U.append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def troca(tid):
    return await db.escala_trocas.find_one({"id": tid}, {"_id": 0})


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        A = await usuario("TEST_OF_ADM", "ADMIN")
        G = await usuario("TEST_OF_GER", "GERENTE")
        cs = [await usuario(f"TEST_OF_C{i}", "CORRETOR", G["id"]) for i in range(4)]
        lc = await re_.criar_local(re_.LocalIn(nome="TEST OF Stand", tipo="avulso", dias=[0, 1, 2, 3, 4, 5, 6], periodos=[{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}], ativo=True), A)
        LOC.append(lc["id"])
        ini = date.today() + timedelta(days=10)
        r = await re_.gerar(re_.GerarIn(nome="TEST OF Escala", inicio=ini.isoformat(), fim=(ini + timedelta(days=6)).isoformat(), local_ids=[lc["id"]], participantes=[c["id"] for c in cs]), REQ(), A)
        eid = r["id"] if "id" in r else r["escala"]["id"]; ESC.append(eid)
        await db.escalas.update_one({"id": eid}, {"$set": {"status": "publicada"}})
        ps = sorted(await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100), key=lambda p: p["data"])
        por = {}
        for p in ps:
            por.setdefault(p["corretor_id"], []).append(p)
        donos = [c for c in cs if por.get(c["id"])]
        C0, C1 = donos[0], next(c for c in cs if c["id"] != donos[0]["id"])
        p0 = por[C0["id"]][0]
        # 1) oferta → gerentes avisados (central, NORMAL, VER e EXCLUIR OFERTA)
        NOT.clear()
        t = await re_.pedir_troca(p0["id"], re_.TrocaIn(tipo="oferta"), C0)
        av = [k for a, k in NOT if a and a[0] == "escala.oferta_nova"]
        msg = next((a[2] for a, k in NOT if a and a[0] == "escala.oferta_nova"), "")
        chk("nova oferta avisa os gerentes na central (ações VER e EXCLUIR OFERTA)", av and G["id"] in av[0]["extra_users"] and av[0]["extra"]["acoes"] == ["ver", "excluir_oferta"] and "ofertou o plantão de" in msg, NOT)
        chk("tipo de aviso 'oferta de plantão' é NORMAL na central", any(c[0] == "oferta_plantao" and c[2] == "normal" for c in __import__("notif_central").CATALOGO))
        await re_.cancelar_troca(t["id"], C0) if hasattr(re_, "cancelar_troca") else await db.escala_trocas.update_one({"id": t["id"]}, {"$set": {"status": "cancelada"}})
        # cessão para C1 (interessado) e o gerente retira C0 do plantão
        t = await re_.pedir_troca(p0["id"], re_.TrocaIn(tipo="cessao", colega_id=C1["id"]), C0)
        t1 = await troca(t["id"])
        # 2) gerente retira C0 do plantão (edição manual) → oferta excluída, interessado avisado
        NOT.clear()
        await re_._set_corretor(await db.plantoes.find_one({"id": p0["id"]}, {"_id": 0}), next(c["id"] for c in cs if c["id"] not in (C0["id"], C1["id"])), A, "Gerente substituiu (TEST)", confirmar=True, motivo_quebra="TEST")
        t2 = await troca(t["id"])
        chk("corretor retirado do plantão → oferta excluída automaticamente", t2["status"] == "excluida" and "corretor removido da escala" in t2["excluida_motivo"], t2.get("status"))
        chk("registro mantido no histórico (quem ofertou, data, motivo)", t2["historico"] and t2["de_nome"] == C0["name"] and t2["excluida_em"])
        if t1.get("para_id"):
            chk("interessado avisado do cancelamento", any(C1["id"] in (a[0] or []) and "foi cancelada porque" in a[2] for a, k in NOT if len(a) > 2), NOT)
        lst = await re_.list_trocas(user=C1)
        chk("oferta excluída some da lista dos corretores", t["id"] not in [x["id"] for x in lst])
        chk("aceitar oferta excluída é recusado", (await erro(re_.responder_troca(t["id"], {"aceitar": True}, cs[2])) or (0,))[0] == 400)
        hist = await re_.list_trocas(historico=True, user=G)
        chk("gerência vê a oferta excluída no histórico", t["id"] in [x["id"] for x in hist])
        logs = await db.escala_logs.find({"plantao_id": p0["id"]}, {"_id": 0}).to_list(50) if "escala_logs" in await db.bruto.list_collection_names() else []
        # 3) gerente exclui oferta: motivo obrigatório; corretor avisado; plantão continua com ele
        pb = por[C0["id"]][1] if len(por[C0["id"]]) > 1 else next(p for p in ps if p["corretor_id"] and p["id"] != p0["id"])
        dono = next(c for c in cs if c["id"] == pb["corretor_id"])
        tb = await re_.pedir_troca(pb["id"], re_.TrocaIn(tipo="oferta"), dono)
        chk("excluir sem motivo → bloqueado", (await erro(eo.excluir_pelo_gerente(tb["id"], eo.ExcluirIn(motivo=""), G)))[0] == 400)
        chk("corretor não pode excluir oferta pela gerência", (await erro(eo.excluir_pelo_gerente(tb["id"], eo.ExcluirIn(motivo="x"), dono)))[0] == 403)
        NOT.clear()
        await eo.excluir_pelo_gerente(tb["id"], eo.ExcluirIn(motivo="Plantão estratégico"), G)
        tb2 = await troca(tb["id"]); pb2 = await db.plantoes.find_one({"id": pb["id"]}, {"_id": 0})
        chk("gerente exclui com motivo; plantão continua com o corretor", tb2["status"] == "excluida" and tb2["excluida_motivo"] == "Plantão estratégico" and pb2["corretor_id"] == dono["id"])
        chk("corretor avisado: 'Sua oferta do plantão de ... foi excluída por [gerente]. Motivo: ...'", any(dono["id"] in (a[0] or []) and f"foi excluída por {G['name']}. Motivo: Plantão estratégico" in a[2] for a, k in NOT if len(a) > 2), NOT)
        # troca já aprovada → mensagem
        await db.escala_trocas.update_one({"id": tb["id"]}, {"$set": {"status": "concluida"}})
        r = await erro(eo.excluir_pelo_gerente(tb["id"], eo.ExcluirIn(motivo="x"), G))
        chk("troca já aprovada → 'use a edição manual da escala'", r and "edição manual" in r[1], r)
        # 4) corretor inativado → ofertas excluídas
        pc = next(p for p in ps if p["corretor_id"] and p["id"] not in (p0["id"], pb["id"]))
        donoc = next(c for c in cs if c["id"] == pc["corretor_id"])
        tc = await re_.pedir_troca(pc["id"], re_.TrocaIn(tipo="oferta"), donoc)
        await db.users.update_one({"id": donoc["id"]}, {"$set": {"active": False}})
        await eo.limpar(A)
        chk("corretor inativado → ofertas excluídas", (await troca(tc["id"]))["status"] == "excluida")
        await db.users.update_one({"id": donoc["id"]}, {"$set": {"active": True}})
        # 5) órfã já existente (dado antigo inconsistente) → Admin vê a lista e confirma
        po = next(p for p in ps if p["corretor_id"] and p["corretor_id"] != C1["id"])
        await db.escala_trocas.insert_one({"id": "TEST_OF_ORFA", "tipo": "oferta", "plantao_id": po["id"], "plantao_desc": "TEST órfã", "de_id": C1["id"], "de_nome": C1["name"], "para_id": None,
                                           "status": "pendente", "created_at": core.iso(), "historico": []})
        lo = await eo.listar_orfas(A)
        chk("Admin vê a lista das ofertas órfãs antes de excluir", any(x["id"] == "TEST_OF_ORFA" for x in lo))
        chk("lista de órfãs só para o Administrador", (await erro(eo.listar_orfas(G)))[0] == 403)
        chk("listar não exclui nada", (await troca("TEST_OF_ORFA"))["status"] == "pendente")
        await eo.excluir_orfas(A)
        chk("Admin confirma → órfã excluída", (await troca("TEST_OF_ORFA"))["status"] == "excluida")
        # 6) troca/cessão também
        pd_ = next(p for p in ps if p["corretor_id"] and p["corretor_id"] != C0["id"] and p["id"] not in (pb["id"], pc["id"], po["id"]))
        dd = next(c for c in cs if c["id"] == pd_["corretor_id"])
        alvo = next(c for c in cs if c["id"] != dd["id"])
        tdd = await re_.pedir_troca(pd_["id"], re_.TrocaIn(tipo="cessao", colega_id=alvo["id"]), dd)
        await db.plantoes.delete_one({"id": pd_["id"]})
        await eo.limpar(A)
        chk("cessão de plantão que não existe mais (escala regerada) → excluída", (await troca(tdd["id"]))["status"] == "excluida")
    finally:
        b = db.bruto
        await b.escala_trocas.delete_many({"teste": True, "de_id": {"$in": U}})
        await b.escala_trocas.delete_many({"id": "TEST_OF_ORFA"})
        for col in ("plantoes", "escala_logs", "escala_snapshots", "escala_versoes"):
            await b[col].delete_many({"teste": True, "escala_id": {"$in": ESC}})
        await b.escalas.delete_many({"id": {"$in": ESC}, "nome": {"$regex": "^TEST"}})
        await b.plantao_locais.delete_many({"teste": True, "id": {"$in": LOC}})
        await b.notifications.delete_many({"teste": True, "user_id": {"$in": U}})
        await b.audit_logs.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())
