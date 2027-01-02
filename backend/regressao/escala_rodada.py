"""Regressão ESCALA/ROLETA – diagnóstico, edição manual com crítica, roleta × escala (troca de turno, substituição, troca, exclusão), quem recebe, avisos de plantão (banco isolado)."""
import asyncio, os, sys, copy
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res, routes_escala as rex, escala_ciclo as eci, plantao_avisos as pav
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append({"titulo": a[1] if len(a) > 1 else "", "msg": a[2] if len(a) > 2 else "", "para": k.get("extra_users"), "critico": k.get("critico")})

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "plantao")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)
RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, res, sdr, pav, rex):
    m.now = lambda: RELOGIO["t"] or _now()

db = core.db
TEN = "test_e2e_escala"
HOJE = datetime.now(TZ).date()
D1, D2 = HOJE + timedelta(days=1), HOJE + timedelta(days=2)
BOT, GAR = "TEST_PROD_BOT", "TEST_PROD_GAR"
P = "TEST_EA_"
U = {k: f"{P}{k}" for k in "ABCDEFGH"}
L1, L2, E1, E2, ROL = f"{P}botanico", f"{P}garden", f"{P}esc_bot", f"{P}esc_gar", f"{P}rol"
OK, FAIL, TAB4, TAB5 = [], [], [], []
NOME = lambda u: u.replace(P, "") if u else None  # noqa: E731


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def em(d, h, m=0):
    return datetime.combine(d, datetime.min.time()).replace(hour=h, minute=m, tzinfo=TZ)


async def setup():
    for k, uid in U.items():
        await db.users.insert_one({"id": uid, "name": f"{P}{k}", "email": f"{uid}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "todos", "itens": []},
                                   "perfil_atendimento": ["Todos"], "created_at": core.iso()})
    pers = [{"id": "pm", "nome": "manhã", "inicio": "08:00", "fim": "13:00", "vagas": 2}, {"id": "pt", "nome": "tarde", "inicio": "13:00", "fim": "18:00", "vagas": 2}]
    await db.plantao_locais.insert_one({"id": L1, "nome": "TEST Botânico Stand", "tipo": "empreendimento", "empreendimento_id": BOT, "dias": list(range(7)), "ativo": True, "prioridade": 2, "periodos": pers})
    await db.plantao_locais.insert_one({"id": L2, "nome": "TEST Garden Stand", "tipo": "empreendimento", "empreendimento_id": GAR, "dias": list(range(7)), "ativo": True, "prioridade": 1, "periodos": pers[:1]})
    for eid, lid, part in ((E1, L1, [U[k] for k in "ABCDFGH"]), (E2, L2, [U["E"]])):
        await db.escalas.insert_one({"id": eid, "nome": f"{P}{eid}", "status": "publicada", "inicio": HOJE.isoformat(), "fim": D2.isoformat(), "local_ids": [lid], "participantes": part,
                                     "regras": [{"tipo": "indisponivel", "corretor_id": U["G"], "data_inicio": D1.isoformat(), "data_fim": D1.isoformat()}] if eid == E1 else [], "excecoes": []})
    for d in (HOJE, D1, D2):
        for per, ini, fim, quem in (("pm", "08:00", "13:00", "AB"), ("pt", "13:00", "18:00", "CD")):
            for i, k in enumerate(quem):
                await db.plantoes.insert_one({"id": f"{P}pl{d}{per}{k}", "escala_id": E1, "data": d.isoformat(), "local_id": L1, "local_nome": "TEST Botânico Stand", "periodo_id": per, "periodo_nome": "manhã" if per == "pm" else "tarde",
                                              "inicio": ini, "fim": fim, "vaga": i + 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "escalado", "historico": [], "lembrete": False,
                                              "presenca": {"em": core.iso(), "hora": ini, "atraso_min": 0, "via": "gps"}})
        await db.plantoes.insert_one({"id": f"{P}pl{d}gE", "escala_id": E2, "data": d.isoformat(), "local_id": L2, "local_nome": "TEST Garden Stand", "periodo_id": "pm", "periodo_nome": "manhã", "inicio": "08:00", "fim": "13:00",
                                      "vaga": 1, "corretor_id": U["E"], "corretor_nome": f"{P}E", "status": "escalado", "historico": [], "lembrete": False})
    await db.roletas.insert_one({"id": ROL, "nome": "TEST Roleta Botânico", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": list(range(7)),
                                 "hora_ini": "00:00", "hora_fim": "23:59", "membros": [{"user_id": U[k], "nome": f"{P}{k}", "qtd": None, "ausente": False} for k in "ABCDEFGH"],
                                 "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": [],
                                 "escala": {"ativo": True, "locais": [L1], "participantes": "todos"}})


async def de_plantao(t):
    from local_exclusoes import excluido
    hm, out = t.strftime("%H:%M"), []
    async for p in db.plantoes.find({"escala_id": E1, "data": t.date().isoformat(), "inicio": {"$lte": hm}, "fim": {"$gt": hm}, "corretor_id": {"$nin": [None, ""]}}, {"_id": 0}):
        if not await excluido(p["data"], p["local_id"], p["periodo_id"]):
            out.append(p["corretor_id"])
    return sorted(out)


async def lead_em(t, rot, n):
    RELOGIO["t"] = t
    ld = {"id": f"{P}lead{n}", "nome": f"{P}LEAD {n}", "telefone": f"6190000{n:04d}", "produto": {"id": BOT, "nome": "Botânico"}, "status": "novo", "corretor_id": None,
          "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    r = await db.roletas.find_one({"id": ROL}, {"_id": 0})
    esc = await de_plantao(t)
    m = await sdr.enviar_para_roleta(ld, r)
    rec = (m or {}).get("user_id")
    TAB4.append({"momento": t.strftime("%d/%m %H:%M"), "situacao": rot, "de_plantao": [NOME(u) for u in esc], "recebeu": NOME(rec) or "ninguém (Aguardando distribuição)"})
    # regra nova: no turno só quem está de plantão (com presença); fora do turno, ordem normal da roleta entre os participantes
    chk(f"lead {t:%d/%m %H:%M} só p/ quem está de plantão" if esc else f"lead {t:%d/%m %H:%M} fora do turno → ordem da roleta", (rec in esc) if esc else rec in U.values(), (rec, esc))
    chk(f"lead {t:%d/%m %H:%M} nunca p/ E/F (outro local/folga)", not esc or rec not in (U["E"], U["F"]) or rec in esc, rec)
    return rec


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    tenant.definir(TEN)
    n = 0
    try:
        await setup()
        # ---------- ITEM 2: diagnóstico só com participantes
        body = rex.GerarIn(inicio=D1.isoformat(), fim=D1.isoformat(), local_ids=[L1], participantes=[U[k] for k in "ABCD"])
        dg = await rex.diagnostico_geracao(body, adm)
        nomes = {c["nome"] for c in dg["corretores"]}
        chk("diag: só participantes", nomes == {f"{P}{k}" for k in "ABCD"}, nomes)
        chk("diag: não participantes à parte com motivo", {f"{P}{k}" for k in "EFGH"} <= {c["nome"] for c in dg["nao_participantes"]} and all("não participa deste plantão" in c["motivo"] for c in dg["nao_participantes"]), dg["nao_participantes"])
        # ---------- ITEM 3: crítica de conflito na lista de substituição
        cand = await rex.substitutos(f"{P}pl{D1}pmB", adm)
        imp = {c["id"]: c for c in cand["impedidos"]}
        chk("subst: E (Garden, prioridade maior) impedido", U["E"] in imp, cand)
        chk("subst: G indisponível impedido c/ motivo", U["G"] in imp and "indisponível" in imp[U["G"]]["motivo"], imp.get(U["G"]))
        chk("subst: F/H disponíveis", {U["F"], U["H"]} <= {c["id"] for c in cand["disponiveis"] + cand["com_alerta"]}, cand)
        cg = await rex.substitutos(f"{P}pl{D1}gE", adm)
        alA = next((c for c in cg["com_alerta"] if c["id"] == U["A"]), None)
        chk("subst no Garden: A (Botânico, menor prioridade) com alerta e mensagem do plantão", alA and any("já está no plantão TEST Botânico Stand em" in a and "das 08:00 às 13:00" in a for a in alA["alertas"]), cg)
        try:
            await rex._set_corretor(await rex.get_pl(f"{P}pl{D1}pmB"), U["E"], adm, "teste", confirmar=False)
            chk("colocar E no Botânico bloqueado", False, "permitiu")
        except HTTPException as e:
            chk("colocar E no Botânico bloqueado", e.status_code in (400, 409), e.detail)
        # ---------- ITEM 4: prova da roleta ligada à escala
        for d, h, mi, rot in ((HOJE, 7, 59, "antes do plantão"), (HOJE, 8, 0, "início manhã"), (HOJE, 9, 30, "manhã"), (HOJE, 11, 0, "manhã"), (HOJE, 12, 59, "fim manhã"),
                              (HOJE, 13, 0, "troca de turno"), (HOJE, 13, 1, "tarde"), (HOJE, 15, 0, "tarde"), (HOJE, 17, 59, "fim tarde"), (HOJE, 18, 0, "fora do plantão"), (HOJE, 21, 0, "fora do plantão")):
            n += 1
            await lead_em(em(d, h, mi), rot, n)
        q = await res.quem_recebe(ROL, D1.isoformat(), "10:00", adm)
        chk("quem recebe (sim. amanhã 10h) = A,B", {x["nome"] for x in q["recebem"]} == {f"{P}A", f"{P}B"} and q["distribuiu"] is False, q)
        chk("quem recebe: E/F/C/D não recebem c/ motivo", {f"{P}{k}" for k in "CDEF"} <= {x["nome"] for x in q["nao_recebem"] if "não está de plantão" in x["motivo"]}, q["nao_recebem"])
        chk("quem recebe: próxima troca 13:00", (q["proxima_troca"] or {}).get("hora") == "13:00", q["proxima_troca"])
        QR = {"sim_amanha_10h": {"recebem": [x["nome"] for x in q["recebem"]], "nao": [f"{x['nome']}: {x['motivo']}" for x in q["nao_recebem"]], "proxima": q["proxima_troca"]}}
        n += 1
        await lead_em(em(D1, 10), "amanhã manhã (antes da substituição)", n)
        # substituição manual na escala PUBLICADA: A → H (alterações pendentes → salvar e atualizar)
        cp = await eci.editar(E1, adm)
        pa = await db.plantoes.find_one({"escala_id": cp["id"], "data": D1.isoformat(), "periodo_id": "pm", "corretor_id": U["A"]}, {"_id": 0})
        await rex._set_corretor(pa, U["H"], adm, "Gerente designou H", confirmar=False)
        n += 1
        await lead_em(em(D1, 10, 5), "pendente (ainda não salva) → vale a publicada", n)
        ap = await eci.aplicar(cp["id"], eci.AplicarIn(confirmar=True, motivo="teste"), adm)
        hist = (await db.plantoes.find_one({"escala_id": E1, "data": D1.isoformat(), "periodo_id": "pm", "corretor_id": U["H"]}, {"_id": 0}) or {}).get("historico") or []
        chk("histórico da substituição", any(h.get("de") or "H" in str(h) for h in hist), hist[-2:])
        chk("aplicar: avisados só os afetados", ap.get("avisados", 0) <= 2, ap)
        for mi in (10, 15, 20):
            n += 1
            r = await lead_em(em(D1, 10, mi), "após SUBSTITUIÇÃO A→H", n)
            chk("após substituição A não recebe", r != U["A"], r)
        # troca/cessão aprovada: D cede a tarde de amanhã para F
        t = {"id": f"{P}troca", "tipo": "cessao", "plantao_id": f"{P}pl{D1}ptD", "plantao_contra_id": None, "de_id": U["D"], "de_nome": f"{P}D", "para_id": U["F"], "plantao_desc": "teste",
             "plantao_contra_desc": None, "status": "aguardando_gerente"}
        await db.escala_trocas.insert_one(dict(t))
        await rex._concluir(t, adm)
        for mi in (0, 5, 10):
            n += 1
            r = await lead_em(em(D1, 14, mi), "após TROCA aprovada D→F", n)
            chk("após troca D não recebe", r != U["D"], r)
        await db.local_exclusoes.insert_one({"id": f"{P}exc", "local_id": L1, "modo": "data", "inicio": D2.isoformat(), "fim": D2.isoformat(), "turno": "dia", "motivo": "TEST feriado"})
        n += 1
        await lead_em(em(D2, 10), "dia com EXCLUSÃO de plantão", n)
        chk("exclusão: sem turno → quem recebe segue a ordem da roleta", "Fora do horário" in (await res.quem_recebe(ROL, D2.isoformat(), "10:00", adm))["modo"])
        # ---------- ITEM 5: avisos de plantão
        RELOGIO["t"] = None
        await db.plantoes.update_many({"escala_id": E1, "data": D1.isoformat()}, {"$unset": {"lembrete_em": ""}})
        await db.push_subs.insert_one({"user_id": U["B"], "endpoint": f"{P}endpoint"})  # B com push ativo; os demais sem aparelho (falha simulada)
        await db.users.update_one({"id": U["B"]}, {"$set": {"notif_horario": {"inicio": "09:00", "fim": "18:00"}}})
        n0 = len(ENV)
        v = await pav.tick(em(HOJE, 17, 59))
        chk("17:59 véspera ainda não", not v, v)
        v = await pav.tick(em(HOJE, 18, 0))
        TAB5.append(("hoje 18:00 (véspera)", v))
        chk("18:00 véspera p/ os 2 turnos de amanhã", {(x["corretor_id"], x["inicio"]) for x in v if x["tipo"] == "vespera" and x["escala_id"] == E1} ==
            {(U["H"], "08:00"), (U["B"], "08:00"), (U["C"], "13:00"), (U["F"], "13:00")}, [(x["corretor_nome"], x["inicio"]) for x in v])
        chk("texto da véspera", any(x["mensagem"].startswith("Lembrete: amanhã, ") and "você está de plantão no TEST Botânico Stand, das 08:00 às 13:00." in x["mensagem"] and "Colega(s) no turno" in x["mensagem"] for x in v), v[:1])
        chk("véspera crítico (fura a faixa)", all(e["critico"] for e in ENV[n0:] if e["titulo"] == "Plantão amanhã"))
        chk("sem duplicidade (18:05)", not await pav.tick(em(HOJE, 18, 5)))
        chk("falha simulada → Gerente avisado", any("não recebeu o aviso do plantão de" in e["msg"] and "verificar notificações" in e["msg"] for e in ENV[n0:]), ENV[n0:])
        chk("canal: B push+painel, demais painel/falhou", all((x["canal"] == "push + painel") == (x["corretor_id"] == U["B"]) for x in v))
        # depois da véspera: substitui B → G? (G indisponível amanhã) → usa A de volta na manhã
        pb = await db.plantoes.find_one({"escala_id": E1, "data": D1.isoformat(), "periodo_id": "pm", "corretor_id": U["B"]}, {"_id": 0})
        n1 = len(ENV)
        await rex._set_corretor(pb, U["A"], adm, "Gerente designou A", confirmar=True, motivo_quebra="teste")
        chk("alteração após véspera: avisa quem entrou e quem saiu", {U["A"], U["B"]} <= {u for e in ENV[n1:] for u in (e["para"] or [])}, ENV[n1:])
        v6 = await pav.tick(em(D1, 6, 0))
        TAB5.append(("amanhã 06:00 (2h antes do turno 08h)", v6))
        chk("06:00 aviso 2h antes do turno 08h: H e A (B saiu)", {x["corretor_id"] for x in v6 if x["escala_id"] == E1} == {U["H"], U["A"]}, [x["corretor_nome"] for x in v6])
        chk("texto 2h antes", all(x["mensagem"] == "Seu plantão no TEST Botânico Stand começa às 08:00 (em 2 horas)." for x in v6 if x["escala_id"] == E1), v6[:1])
        chk("Garden também (todos os turnos)", any(x["corretor_id"] == U["E"] for x in v6))
        chk("06:30 sem duplicidade", not await pav.tick(em(D1, 6, 30)))
        v11 = await pav.tick(em(D1, 11, 0))
        TAB5.append(("amanhã 11:00 (2h antes do turno 13h)", v11))
        chk("11:00 aviso 2h antes do turno 13h: C e F", {x["corretor_id"] for x in v11} == {U["C"], U["F"]}, [x["corretor_nome"] for x in v11])
        chk("dia com exclusão: nenhum aviso", not [x for x in (await pav.tick(em(D1, 18, 0))) if x["escala_id"] == E1], "enviou")
        lg = await pav.log(30, adm)
        chk("log consultável", len(lg) >= 8 and {"enviado", "falhou"} <= {x["status"] for x in lg}, [x["status"] for x in lg])
        # pipeline do push: aviso de plantão ignora a faixa do corretor (B 09–18h, aviso às 06h)
        chk("fila de push: aviso de plantão não é barrado pela faixa", 'it["event"] != "escala.aviso_plantao" and not it.get("qualquer_hora") and not await _faixa_ok' in open("/app/backend/core.py").read())
    finally:
        RELOGIO["t"] = None
        print("limpeza:", {c: (await db[c].delete_many(q)).deleted_count for c, q in (
            ("leads", {"id": {"$regex": f"^{P}"}}), ("roletas", {"id": ROL}), ("plantoes", {"$or": [{"id": {"$regex": f"^{P}"}}, {"escala_id": {"$regex": f"^{P}"}}, {"orig_id": {"$regex": f"^{P}"}}, {"corretor_id": {"$regex": f"^{P}"}}]}),
            ("escalas", {"$or": [{"id": {"$regex": f"^{P}"}}, {"origem_id": {"$regex": f"^{P}"}}]}), ("plantao_locais", {"id": {"$regex": f"^{P}"}}), ("users", {"id": {"$regex": f"^{P}"}}),
            ("local_exclusoes", {"id": {"$regex": f"^{P}"}}), ("escala_trocas", {"id": {"$regex": f"^{P}"}}), ("plantao_avisos", {"corretor_id": {"$regex": f"^{P}"}}),
            ("push_subs", {"user_id": {"$regex": f"^{P}"}}), ("notifications", {"user_id": {"$regex": f"^{P}"}}), ("audit", {}), ("activities", {}), ("escala_log", {}), ("escala_snapshots", {}))})
        tenant.definir(tenant.LUH)
    print("\n=== ITEM 4 – horário do lead × de plantão no local (escala) × quem recebeu ===")
    for x in TAB4:
        print(f"{x['momento']} | {x['situacao']:<45} | de plantão: {', '.join(x['de_plantao']) or '—':<8} | recebeu: {x['recebeu']}")
    print("Quem recebe agora (simulação):", QR if 'QR' in dir() else None)
    print("\n=== ITEM 5 – avisos (TESTE) ===")
    for rot, v in TAB5:
        for x in v:
            print(f"{rot} | {x['corretor_nome']} | {x['local_nome']} {x['data']} {x['inicio']} | {x['tipo']} | {x['canal']} | {x['status']}{' (' + x['erro'] + ')' if x.get('erro') else ''} | {x['mensagem']}")
    print("\nOK", len(OK))
    print("FALHAS", FAIL)
    print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())
