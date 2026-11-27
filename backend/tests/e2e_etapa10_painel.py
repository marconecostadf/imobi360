"""ETAPA 10 (só dados TESTE; nenhum aviso): leads TESTE em todas as etapas do funil → números e taxas conferidos com o esperado,
filtros, clique abre a lista certa, Gerente só a equipe, exportações, e TESTE fora dos números reais. Apaga SOMENTE o que criou."""
import asyncio, sys
from datetime import timedelta
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import painel_diretor as pd
from tenant import LUH

db = core.db
OK, FAIL = [], []
IDS = {c: [] for c in ("users", "leads", "crm_followups", "agenda", "orcamentos", "propostas", "avaliacoes", "imoveis")}
TABELA = []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def ins(col, d):
    d = {"teste": True, **d}
    await db[col].insert_one(dict(d)); IDS[col].append(d["id"])
    return d


async def user(uid, role, **x):
    u = await ins("users", {"id": uid, "name": f"TEST E10 {uid[-3:]}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, **x})
    u["permissions"] = await core.role_perms(role)
    return u


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return getattr(e, "detail", str(e))


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        adm_real = await db.bruto.users.find_one({"role": "ADMIN", "teste": {"$ne": True}}, {"_id": 0, "password_hash": 0})
        adm_real["permissions"] = []
        base_real = pd._limpo(await pd.calcular(adm_real))
        A = await user("TEST_E10_ADM", "ADMIN")
        G1 = await user("TEST_E10_G1", "GERENTE")
        G2 = await user("TEST_E10_G2", "GERENTE")
        D = await user("TEST_E10_DIR", "DIRETOR")
        GA = await user("TEST_E10_GA", "GERENTE_ADM")
        C1 = await user("TEST_E10_C1", "CORRETOR", superior_id=G1["id"])
        C2 = await user("TEST_E10_C2", "CORRETOR", superior_id=G1["id"])
        C3 = await user("TEST_E10_C3", "CORRETOR", superior_id=G2["id"])
        b0 = core.now() - timedelta(days=5)
        h = lambda horas: core.iso(b0 + timedelta(hours=horas))  # noqa: E731
        # (lead, corretor, origem, até onde vai, canal do follow-up)
        plano = [("L1", C1, "Roleta", "recebido", None), ("L2", C1, "Meta", "contato", "whatsapp"), ("L3", C1, "Indicação", "agendamento", "ligacao"),
                 ("L4", C2, "Plantão", "visita", "whatsapp"), ("L5", C2, "Meta", "orcamento", "ligacao"), ("L6", C2, "Roleta", "proposta", "whatsapp"),
                 ("L7", C3, "Importação", "venda", "ligacao"), ("L9", C1, "Meta", "no_show", "whatsapp")]
        for nome, c, org, ate, canal in plano:
            lid = f"TEST_E10_{nome}"
            await ins("leads", {"id": lid, "nome": f"TEST Lead {nome}", "corretor_id": c["id"], "corretor_nome": c["name"], "origem": org, "created_at": h(0), "status": "em_atendimento",
                                "encerrado": None, **({"roleta": {"sdr_id": "x"}} if org == "Roleta" else {}), **({"produto": {"id": "TEST_PROD", "nome": "TEST Produto"}} if nome in ("L6", "L7") else {}),
                                **({"proximo_followup": h(-24)} if nome == "L2" else {}), **({"cliente_id": "TEST_CLI6"} if nome == "L6" else {})})
            if canal:
                await ins("crm_followups", {"id": f"{lid}_FU", "lead_id": lid, "corretor_id": c["id"], "canal": canal, "em": h(1)})
            if ate in ("agendamento", "visita", "orcamento", "proposta", "venda", "no_show"):
                st = "agendado" if ate == "agendamento" else "no_show" if ate == "no_show" else "visitou"
                await ins("agenda", {"id": f"{lid}_AG", "lead_id": lid, "corretor_id": c["id"], "status": st, "created_at": h(2), "inicio": h(20), "plantao": nome == "L4",
                                     **({"realizado_em": h(24)} if st == "visitou" else {})})
            if ate in ("orcamento", "proposta", "venda"):
                await ins("orcamentos", {"id": f"{lid}_ORC", "numero": f"TEST-E10-{nome}", "lead_id": lid, "corretor_id": c["id"], "created_at": h(48)})
            if ate in ("proposta", "venda"):
                await ins("propostas", {"id": f"{lid}_PR", "numero": f"TEST-E10-{nome}", "status": "emitida" if ate == "venda" else "aguardando_aprovacao", "created_at": h(72), "venda": ate == "venda",
                                        **({"venda_em": h(96), "orcamento_id": f"{lid}_ORC"} if ate == "venda" else {"cliente_id": "TEST_CLI6"})})
        await ins("leads", {"id": "TEST_E10_L8", "nome": "TEST Lead L8 (fora do período)", "corretor_id": C3["id"], "corretor_nome": C3["name"], "origem": "Meta", "created_at": core.iso(core.now() - timedelta(days=60)), "status": "novo"})
        await ins("imoveis", {"id": "TEST_E10_IM", "status": "vendido"})
        await ins("avaliacoes", {"id": "TEST_E10_AV1", "corretor_id": C1["id"], "created_at": h(0), "imovel_id": "TEST_E10_IM", "captacao_aprovada": {"em": h(5)}})
        await ins("avaliacoes", {"id": "TEST_E10_AV2", "corretor_id": C1["id"], "created_at": h(0)})
        de = (core.now() - timedelta(days=30)).date().isoformat()
        r = await pd.calcular(A, de=de, so_teste=True)
        esperado = {"recebido": (8, None), "contato": (7, 87.5), "agendamento": (6, 85.7), "visita": (4, 66.7), "orcamento": (3, 75.0), "proposta": (2, 66.7), "venda": (1, 50.0)}
        for f in r["funil"]:
            n, tx = esperado[f["etapa"]]
            okk = f["n"] == n and (f["etapa"] == "recebido" or f["taxa"] == tx)
            TABELA.append((f["label"], n, f["n"], "—" if tx is None else tx, "—" if f["etapa"] == "recebido" else f["taxa"], "OK" if okk else "DIFERENTE"))
            chk(f"funil {f['label']}: esperado {n} ({tx}%)", okk, (f["n"], f["taxa"]))
        ind = {"sem_contato": (1, r["sem_contato"]), "followups_vencidos": (1, r["followups_vencidos"]), "por_roleta": (2, r["por_roleta"]), "por_plantao": (1, r["por_plantao"]),
               "compareceu": (4, r["comparecimento"]["compareceu"]), "nao_compareceu": (1, r["comparecimento"]["nao_compareceu"]), "taxa_comparecimento": (80.0, r["comparecimento"]["taxa"]),
               "avaliacoes→captacoes→vendidos": ((2, 1, 1), (r["avaliacoes"]["avaliacoes"], r["avaliacoes"]["captacoes"], r["avaliacoes"]["vendidos"]))}
        can = {e["canal"]: e["efetividade"] for e in r["efetividade_canal"]}
        ind["efetividade WhatsApp"] = (75.0, can.get("WhatsApp")); ind["efetividade Ligação"] = (100.0, can.get("Ligação"))
        for k, (e, v) in ind.items():
            TABELA.append((k, e, v, "", "", "OK" if e == v else "DIFERENTE"))
            chk(f"indicador {k}", e == v, (e, v))
        chk("tempos médios calculados entre todas as etapas", all(t["dias"] is not None for t in r["tempos"]), r["tempos"])
        chk("tempo recebido→contato = 1 hora; visita→orçamento = 1 dia", r["tempos"][0]["horas"] == 1.0 and r["tempos"][3]["dias"] == 1.0, r["tempos"])
        rk = [x["corretor_id"] for x in r["ranking"]]
        chk("ranking por conversão (não por volume): C3 (1 lead, 1 venda) antes de C1 (4 leads)", rk[0] == C3["id"] and rk.index(C2["id"]) < rk.index(C1["id"]), rk)
        # filtros
        f1 = lambda rr: rr["funil"][0]["n"]  # noqa: E731
        chk("filtro corretor (C2 → 3 leads)", f1(await pd.calcular(A, de=de, corretor=C2["id"], so_teste=True)) == 3)
        chk("filtro origem (Meta → L2, L5, L9 = 3 leads)", f1(await pd.calcular(A, de=de, origem="Meta", so_teste=True)) == 3)
        chk("filtro produto (2 leads)", f1(await pd.calcular(A, de=de, produto="TEST_PROD", so_teste=True)) == 2)
        chk("filtro equipe/gerente (G2 → 1 lead, 1 venda)", [x["n"] for x in (await pd.calcular(A, de=de, gerente=G2["id"], so_teste=True))["funil"]][::6] == [1, 1])
        chk("filtro período (sem data → inclui L8 de 60 dias)", f1(await pd.calcular(A, so_teste=True)) == 9)
        # clique abre a lista certa
        lv = await pd.lista("visita", de=de, so_teste=True, user=A)
        chk("clique em Visita realizada abre os 4 leads certos", {x["id"] for x in lv} == {f"TEST_E10_{n}" for n in ("L4", "L5", "L6", "L7")}, [x["id"] for x in lv])
        chk("clique em Leads sem contato abre o L1", [x["id"] for x in await pd.lista("sem_contato", de=de, so_teste=True, user=A)] == ["TEST_E10_L1"])
        # acesso
        g = await pd.calcular(G1, de=de, so_teste=True)
        chk("Gerente vê só a equipe (7 leads, 0 vendas)", g["escopo"] == "equipe" and f1(g) == 7 and g["funil"][-1]["n"] == 0, [x["n"] for x in g["funil"]])
        chk("Gerente não abre corretor de outra equipe", "fora da sua equipe" in str(await erro(pd.calcular(G1, de=de, corretor=C3["id"], so_teste=True))))
        chk("lista do Gerente não traz lead de outra equipe", "TEST_E10_L7" not in [x["id"] for x in await pd.lista("visita", de=de, so_teste=True, user=G1)])
        rd, rga = await pd.calcular(D, de=de, so_teste=True), await pd.calcular(GA, de=de, so_teste=True)
        chk("Diretor e Gerente Adm. com a mesma visão geral", rd["escopo"] == rga["escopo"] == "empresa" and [x["n"] for x in rd["funil"]] == [x["n"] for x in rga["funil"]] == [8, 7, 6, 4, 3, 2, 1])
        chk("data inválida → erro claro (400)", "Data inválida" in str(await erro(pd.calcular(A, ate="abc", so_teste=True))))
        chk("gerente inexistente no filtro → 400", "Gerente não encontrado" in str(await erro(pd.calcular(A, gerente=C1["id"], so_teste=True))))
        hoje_sp = core.now().astimezone(pd.TZ).date().isoformat()
        chk("filtro até hoje (dia de São Paulo) inclui os leads de hoje", f1(await pd.calcular(A, ate=hoje_sp, so_teste=True)) == 9)
        chk("Corretor sem acesso", "somente" in str(await erro(pd.calcular(C1))))
        # exportações
        x = await pd.exportar("xlsx", de=de, user=A)
        p = await pd.exportar("pdf", de=de, user=A)
        chk("exportar Excel e PDF", x.body[:2] == b"PK" and p.body[:4] == b"%PDF")
        from openpyxl import load_workbook
        import io
        ws = load_workbook(io.BytesIO(x.body)).active
        chk("Excel com o funil (números reais, sem TESTE)", ws["A2"].value == "FUNIL" and ws["A3"].value == "Lead recebido" and ws["B3"].value == base_real["funil"][0]["n"], (ws["A3"].value, ws["B3"].value))
        # TESTE fora dos números reais
        real = pd._limpo(await pd.calcular(adm_real))
        chk("números REAIS não mudam com os leads TESTE", [f["n"] for f in real["funil"]] == [f["n"] for f in base_real["funil"]] and real["sem_contato"] == base_real["sem_contato"], ([f["n"] for f in real["funil"]], [f["n"] for f in base_real["funil"]]))
        chk("conferência com TESTE só para Administrador/usuário TESTE", "somente Administrador" in str(await erro(pd.calcular({**adm_real, "role": "DIRETOR"}, so_teste=True))))
    finally:
        tenant.modo_teste.reset(t0)
        for col, ids in IDS.items():
            await db.bruto[col].delete_many({"id": {"$in": ids}, "teste": True})
    print("OK", len(OK)); print("FALHAS", FAIL)
    print("\nETAPA | ESPERADO | MOSTRADO | TAXA ESPERADA | TAXA MOSTRADA | RESULTADO")
    for t in TABELA:
        print(" | ".join(str(c) for c in t))

if __name__ == "__main__":
    asyncio.run(main())
