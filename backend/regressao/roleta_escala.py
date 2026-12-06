"""Regressão ROLETA – "Ligar à escala" (banco isolado de regressão, envios bloqueados)."""
import asyncio, os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res, represados as rep
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append(a[1] if len(a) > 1 else str(k)[:60])

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "represados")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)

RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, res, sdr, rep):
    m.now = lambda: RELOGIO["t"] or _now()

db = core.db
HOJE = datetime.now(TZ).date()
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
P = "TEST_RE_"
U = {k: f"{P}u{k}" for k in "ABCDEF"}
LOCAL, ESC, ROL, RES = f"{P}local", f"{P}esc", f"{P}rol", f"{P}reserva"
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def em(h, m=0, d=0):
    return datetime.combine(HOJE + timedelta(days=d), datetime.min.time()).replace(hour=h, minute=m, tzinfo=TZ)


class Body:
    def __init__(self, **k):
        self.__dict__.update({"tipo": "normal", "produto_id": BOT, "confirmar_escala": False, **k})


async def lead(n):
    d = {"id": f"{P}lead{n}", "nome": f"{P}LEAD {n}", "telefone": f"6190000{n:04d}", "produto": {"id": BOT, "nome": "Botânico"}, "status": "novo", "corretor_id": None,
         "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(d))
    return d


async def enviar(n, rid=ROL):
    ld = await lead(n)
    r = await db.roletas.find_one({"id": rid}, {"_id": 0})
    m = await sdr.enviar_para_roleta(ld, r)
    x = await db.leads.find_one({"id": ld["id"]}, {"_id": 0})
    return (m or {}).get("user_id"), x


async def setup():
    for k, uid in U.items():
        await db.users.insert_one({"id": uid, "name": f"{P}{k}", "email": f"{uid}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "todos", "itens": []},
                                   "perfil_atendimento": ["Todos"], "created_at": core.iso()})
    await db.plantao_locais.insert_one({"id": LOCAL, "nome": f"{P}Botânico Stand", "tipo": "empreendimento", "empreendimento_id": BOT, "dias": [0, 1, 2, 3, 4, 5, 6], "ativo": True,
                                        "periodos": [{"id": "pm", "nome": "manhã", "inicio": "08:00", "fim": "13:00", "vagas": 2}, {"id": "pt", "nome": "tarde", "inicio": "13:00", "fim": "18:00", "vagas": 2}]})
    await db.roletas.insert_one({"id": RES, "nome": f"{P}Reserva", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00",
                                 "hora_fim": "23:59", "membros": [{"user_id": U["F"], "nome": f"{P}F", "qtd": None, "ausente": False}], "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila",
                                 "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": []})


async def plantoes(dia, escala_id=ESC, presenca=True):
    """Plantões do dia (por padrão todos com presença CONFIRMADA – regra nova: só recebe quem marcou "Estou no plantão")."""
    for per, ini, fim, quem in (("pm", "08:00", "13:00", "AB"), ("pt", "13:00", "18:00", "CD")):
        for i, k in enumerate(quem):
            await db.plantoes.insert_one({"id": f"{P}pl{dia}{per}{k}", "escala_id": escala_id, "data": dia, "local_id": LOCAL, "local_nome": f"{P}Botânico Stand", "periodo_id": per,
                                          "inicio": ini, "fim": fim, "vaga": i + 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "ok",
                                          "presenca": {"em": core.iso(), "hora": ini, "atraso_min": 0, "via": "gps"} if presenca else None})


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    cfg0 = await db.settings.find_one({"id": "roleta_escala_cfg"}, {"_id": 0})
    try:
        await setup()
        esc = {"ativo": True, "locais": [LOCAL], "participantes": "todos"}
        # 1) sem escala → bloqueia
        try:
            await res.validar_montagem(Body(escala=esc), adm, None); chk("sem escala bloqueia", False, "não bloqueou")
        except HTTPException as e:
            chk("sem escala bloqueia", e.detail["code"] == "escala_bloqueio" and "Não encontrei escala publicada para" in e.detail["message"] and e.detail["link"] == "/escala", e.detail)
        # 2) rascunho → bloqueia
        await db.escalas.insert_one({"id": ESC, "nome": f"{P}Escala Botânico", "status": "rascunho", "inicio": (HOJE - timedelta(days=1)).isoformat(), "fim": (HOJE + timedelta(days=4)).isoformat(), "local_ids": [LOCAL]})
        try:
            await res.validar_montagem(Body(escala=esc), adm, None); chk("rascunho bloqueia", False)
        except HTTPException as e:
            chk("rascunho bloqueia", "(rascunho)" in e.detail["message"], e.detail)
        # 3) publicada cobrindo hoje (termina em 4 dias) → liga, período + aviso de término
        await db.escalas.update_one({"id": ESC}, {"$set": {"status": "publicada"}})
        v = await res.validar_montagem(Body(escala=esc), adm, None)
        chk("publicada permite", v["ativo"] and v["verificacao"]["mensagem"].startswith("Escala vinculada"), v)
        chk("aviso término", "A escala termina em" in (v["verificacao"]["aviso_fim"] or ""), v)
        # local de outro produto → pede confirmação
        await db.plantao_locais.insert_one({"id": f"{P}local2", "nome": f"{P}Outro", "empreendimento_id": "outro", "periodos": []})
        try:
            await res.validar_montagem(Body(escala={**esc, "locais": [LOCAL, f"{P}local2"]}), adm, None); chk("outro produto pede confirmação", False)
        except HTTPException as e:
            chk("outro produto pede confirmação", e.status_code == 409 and "não é do produto" in e.detail["message"], e.detail)
        await plantoes(HOJE.isoformat())
        membros = [{"user_id": U[k], "nome": f"{P}{k}", "qtd": None, "ausente": False} for k in "ABC"]
        await db.roletas.insert_one({"id": ROL, "nome": f"{P}Roleta", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": [0, 1, 2, 3, 4, 5, 6],
                                     "hora_ini": "00:00", "hora_fim": "23:59", "membros": membros, "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True,
                                     "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "atual": None, "ultimo": None, "historico": [], "escala": v})
        # 4) 10h → só A e B; 13h → C e D (todos os escalados); escala não alterada
        antes = await db.plantoes.count_documents({"escala_id": ESC}), [p["corretor_id"] async for p in db.plantoes.find({"escala_id": ESC}, {"_id": 0}).sort("id", 1)]
        RELOGIO["t"] = em(10)
        r10 = [(await enviar(i))[0] for i in range(1, 5)]
        chk("10h só A e B", set(r10) == {U["A"], U["B"]}, r10)
        _, x = await enviar(5)
        chk("histórico com escala/turno", (x["distribuicao"] or {}).get("escala", {}).get("turno") == "08:00–13:00" and "plantão" in x["historico"][-1]["descricao"], x.get("distribuicao"))
        RELOGIO["t"] = em(13, 5)
        r13 = [(await enviar(i))[0] for i in range(6, 10)]
        chk("13h passa para C e D", set(r13) == {U["C"], U["D"]}, r13)
        st = await res.status.__wrapped__(ROL, adm) if hasattr(res.status, "__wrapped__") else await res.status(ROL, adm)
        chk("tela: turno/plantão/fora", st["turno"]["inicio"] == "13:00" and {d["nome"] for d in st["de_plantao"]} == {f"{P}C", f"{P}D"} and f"{P}A" in st["fora"], st)
        k = await __import__("roleta_painel").kanban(ROL, adm)
        chk("painel 'Fora – não está de plantão'", any(c["motivo"] == "Fora – não está de plantão neste local/turno" for c in k["colunas"]["fora"]), k["colunas"]["fora"])
        import routes_escala as RE
        ld = await RE._local_doc(RE.LocalIn(nome=f"{P}gps", tipo="avulso", dias=[0], periodos=[RE.Periodo(nome="Manhã", inicio="08:00", fim="13:00", vagas=1)], lat=-15.78, lng=-47.92, raio_m=5))
        chk("local de plantão grava latitude/longitude/raio (raio mínimo 20 m)", (ld.get("lat"), ld.get("lng"), ld.get("raio_m")) == (-15.78, -47.92, 20), ld)
        depois = await db.plantoes.count_documents({"escala_id": ESC}), [p["corretor_id"] async for p in db.plantoes.find({"escala_id": ESC}, {"_id": 0}).sort("id", 1)]
        chk("escala não alterada", antes == depois)
        # 5) troca aprovada (D → E no turno da tarde) → passa a mandar para E
        await db.plantoes.update_one({"id": f"{P}pl{HOJE.isoformat()}ptD"}, {"$set": {"corretor_id": U["E"], "corretor_nome": f"{P}E"}})
        r13b = [(await enviar(i))[0] for i in range(10, 14)]
        chk("troca → E recebe, D não", U["E"] in r13b and U["D"] not in r13b, r13b)
        # 6) somente os marcados (A, B, C) → tarde só C
        await db.roletas.update_one({"id": ROL}, {"$set": {"escala.participantes": "marcados"}})
        r13c = [(await enviar(i))[0] for i in range(14, 17)]
        chk("somente marcados → só C", set(r13c) == {U["C"]}, r13c)
        await db.roletas.update_one({"id": ROL}, {"$set": {"escala.participantes": "todos"}})
        # 7) FORA do horário da escala (20h) → ordem normal da roleta entre os participantes, com contador PRÓPRIO
        RELOGIO["t"] = em(20)
        fora = [await enviar(i) for i in (20, 21, 22)]
        chk("20h fora do horário → ordem da roleta A, B, C", [m for m, _ in fora] == [U["A"], U["B"], U["C"]], [m for m, _ in fora])
        chk("fora do horário: modo 'roleta' no log", all((x.get("distribuicao") or {}).get("modo") == "roleta" and "ordem da roleta" in x["historico"][-1]["descricao"] for _, x in fora), [x.get("distribuicao") for _, x in fora])
        chk("contador do lead: período 'fora' (dia da semana e hora)", all((x.get("periodo") or {}).get("modo") == "fora" and x["periodo"]["hora"] == 20 for _, x in fora), fora[0][1].get("periodo"))
        RELOGIO["t"] = em(13, 30)
        m, x = await enviar(19)
        chk("volta à escala: contador do plantão não foi afetado pelo de fora", m in (U["C"], U["E"]) and (x.get("distribuicao") or {}).get("modo") == "escala" and x["periodo"]["modo"] == "escala", (m, x.get("distribuicao")))
        # 8) REPRESAMENTO: turno em andamento e ninguém do plantão marcou presença
        RELOGIO["t"] = em(10)
        await db.plantoes.update_many({"escala_id": ESC, "periodo_id": "pm"}, {"$set": {"presenca": None}})
        n0 = len(ENV)
        m, x = await enviar(23)
        chk("10h sem presença → lead REPRESADO (ninguém recebe)", m is None and x.get("represado") and x.get("roleta_fila"), (m, x.get("represado")))
        chk("aviso imediato aos gerentes (represados)", any("represado" in str(e) for e in ENV[n0:]), ENV[n0:])
        q = await res.quem_recebe(ROL, "", "", adm)
        chk("quem recebe: modo REPRESADOS + presenças + nº represados", "REPRESADOS" in q["modo"] and q["represados"] == 1 and {p["nome"] for p in q["presencas"]} == {f"{P}A", f"{P}B"}, (q["modo"], q["represados"], q["presencas"]))
        await rep.processar_fila() if hasattr(rep, "processar_fila") else await sdr.processar_fila()
        chk("represado NÃO sai pela fila comum", (await db.leads.find_one({"id": f"{P}lead23"}, {"_id": 0}))["corretor_id"] in (None, "") and not (await db.leads.find_one({"id": f"{P}lead23"}, {"_id": 0})).get("oferta"))
        d = await rep.decidir(ROL, rep.DecisaoIn(acao="continuar"), adm)
        x = await db.leads.find_one({"id": f"{P}lead23"}, {"_id": 0})
        chk("CONTINUAR REPRESANDO: segue parado e a decisão fica registrada", x.get("represado") and d["distribuidos"] == 0 and await db.represados_decisoes.count_documents({"roleta_id": ROL, "acao": "continuar"}) == 1, d)
        d = await rep.decidir(ROL, rep.DecisaoIn(acao="liberar"), adm)
        x = await db.leads.find_one({"id": f"{P}lead23"}, {"_id": 0})
        chk("LIBERAR: distribui pela ordem da roleta sem os faltosos (A e B) → C", d["distribuidos"] == 1 and (x.get("oferta") or {}).get("corretor_id") == U["C"] and not x.get("represado") and (x.get("distribuicao") or {}).get("modo") == "liberacao", (d, x.get("oferta"), x.get("distribuicao")))
        chk("tempo represado gravado", isinstance(x.get("represado_min"), int))
        m, x = await enviar(24)
        chk("liberação vale para os próximos do turno (sem os faltosos)", m == U["C"], m)
        # 9) presença com GPS libera os represados na hora (distância conferida no raio do local)
        await db.roletas.update_one({"id": ROL}, {"$set": {"liberacao": None}})
        m, x = await enviar(25)
        chk("sem liberação de novo → represado", m is None and x.get("represado"), m)
        # plantão no produto: o ponto é a localização do PRODUTO (#21); o raio continua no local
        await db.loteamentos.update_one({"id": BOT}, {"$set": {"lat": -15.7801, "lng": -47.9292}})
        await db.plantao_locais.update_one({"id": LOCAL}, {"$set": {"raio_m": 300}})
        ua = {"id": U["A"], "name": f"{P}A", "role": "CORRETOR"}
        if rpl.PRESENCA_SO_COLETA:  # rotina temporária: não critica, confirma e manda as coordenadas
            r = await rpl.marcar_presenca(f"{P}pl{HOJE.isoformat()}pmA", None, rpl.PresencaIn(lat=-15.7901, lng=-47.9292), ua)
            x = await db.leads.find_one({"id": f"{P}lead25"}, {"_id": 0})
            chk("só coleta: GPS fora do raio CONFIRMA, marca fora do raio e o represado vai na hora para A", r["presenca"]["via"] == "gps_coleta" and r["presenca"]["fora_raio"]
                and r["presenca"]["distancia_m"] > 300 and (x.get("oferta") or {}).get("corretor_id") == U["A"] and not x.get("represado"), (r, x.get("oferta")))
        else:
            try:
                await rpl.marcar_presenca(f"{P}pl{HOJE.isoformat()}pmA", None, rpl.PresencaIn(lat=-15.7901, lng=-47.9292), ua)
                chk("GPS fora do raio bloqueia", False, "marcou")
            except HTTPException as e:
                chk("GPS fora do raio bloqueia com a distância", e.status_code == 400 and e.detail["code"] == "conferir_mapa" and e.detail["message"].startswith("Você está a ") and "m do ponto do plantão" in e.detail["message"] and "raio 300 m" in e.detail["message"], e.detail)
        r = await rpl.marcar_presenca(f"{P}pl{HOJE.isoformat()}pmB", None, rpl.PresencaIn(falhou=True, motivo="sem sinal"), {"id": U["B"], "name": f"{P}B", "role": "CORRETOR"})
        pb = await db.plantoes.find_one({"id": f"{P}pl{HOJE.isoformat()}pmB"}, {"_id": 0})
        chk("localização falhou → PENDENTE (não conta para a roleta)", r.get("pendente") and pb.get("presenca") is None and pb["presenca_pendente"]["motivo"] == "sem sinal", pb)
        if not rpl.PRESENCA_SO_COLETA:
          r = await rpl.marcar_presenca(f"{P}pl{HOJE.isoformat()}pmA", None, rpl.PresencaIn(lat=-15.7805, lng=-47.9290, precisao=12), ua)
          x = await db.leads.find_one({"id": f"{P}lead25"}, {"_id": 0})
          chk("GPS no raio confirma e o represado vai na hora para A", r["presenca"]["via"] == "gps" and r["presenca"]["distancia_m"] < 300 and (x.get("oferta") or {}).get("corretor_id") == U["A"] and not x.get("represado"), (r, x.get("oferta")))
        await rpl.decidir_presenca(f"{P}pl{HOJE.isoformat()}pmB", rpl.DecPresIn(aprovar=True), adm)
        pb = await db.plantoes.find_one({"id": f"{P}pl{HOJE.isoformat()}pmB"}, {"_id": 0})
        chk("gerente aprova a presença pendente → confirmada", (pb.get("presenca") or {}).get("via") == "aprovada_gerente" and not pb.get("presenca_pendente"), pb.get("presenca"))
        r10b = [(await enviar(i))[0] for i in (26, 27)]
        chk("com presença: só os presentes A e B recebem", set(r10b) == {U["A"], U["B"]}, r10b)
        # 10) dia com exclusão de plantão → sem turno: segue a ordem da roleta
        await db.local_exclusoes.insert_one({"id": f"{P}exc", "local_id": LOCAL, "modo": "data", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "turno": "dia", "motivo": "TEST feriado", "imobiliaria_id": "luh"})
        import local_exclusoes as lx
        exc = await lx.excluido(HOJE.isoformat(), LOCAL, "pm")
        m, x = await enviar(30)
        chk("exclusão → sem plantão: ordem da roleta", bool(exc) and m in (U["A"], U["B"], U["C"]) and (x.get("distribuicao") or {}).get("modo") == "roleta", (exc, m))
        await db.local_exclusoes.delete_one({"id": f"{P}exc"})
        # 8b) "MANTER VAGO" → célula "--X--": o plantão continua vago (sem corretor) para relatórios, roleta e trocas
        import escala_vagas as EV
        await db.escalas.insert_one({"id": f"{P}esc_rasc", "nome": f"{P}rasc", "status": "rascunho", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [LOCAL]})
        await db.plantoes.insert_one({"id": f"{P}plvago", "escala_id": f"{P}esc_rasc", "data": HOJE.isoformat(), "local_id": LOCAL, "local_nome": f"{P}Botânico Stand", "periodo_id": "am",
                                      "periodo_nome": "Manhã", "inicio": "08:00", "fim": "13:00", "vaga": 9, "corretor_id": None, "corretor_nome": None, "status": "vago", "historico": []})
        pv = await EV.manter_vago(f"{P}plvago", EV.VagoIn(motivo="sem corretor disponível"), adm)
        chk("manter vago: plantão continua VAGO (sem corretor) e confirmado", pv["status"] == "vago" and not pv["corretor_id"] and pv["vago_confirmado"] and pv["motivo_vago"] == "sem corretor disponível", pv)
        await db.plantoes.insert_one({**pv, "id": f"{P}plvago2", "escala_id": ESC})
        RELOGIO["t"] = em(10)
        q = await res.quem_recebe(ROL, None, None, adm)
        chk("manter vago (--X--): roleta ligada não trata a vaga como corretor", all(x.get("nome") and x["nome"] != "--X--" for x in q["recebem"] + q["nao_recebem"]), q["recebem"])
        await db.plantoes.delete_many({"id": {"$in": [f"{P}plvago", f"{P}plvago2"]}})
        await db.escalas.delete_one({"id": f"{P}esc_rasc"})
        # 9) fim do período sem nova escala → aviso "sem escala para hoje" + aguardando
        await db.escalas.update_one({"id": ESC}, {"$set": {"fim": (HOJE - timedelta(days=1)).isoformat()}})
        await db.plantoes.delete_many({"escala_id": ESC})
        n0 = len(ENV)
        await res.escala_tick()
        chk("tick: sem escala para hoje", any("sem escala para hoje" in str(e) for e in ENV[n0:]), ENV[n0:])
        m, x = await enviar(40)
        chk("sem escala → ordem da roleta", m in (U["A"], U["B"], U["C"]), m)
        # 10) desligado → igual a hoje (sequencial A,B,C,A,B,C)
        RELOGIO["t"] = None
        await db.roletas.update_one({"id": ROL}, {"$set": {"escala": {}, "membros": membros, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "atual": None, "ultimo": None}})
        seq = [(await enviar(i))[0] for i in range(50, 56)]
        chk("desligado = sequencial de sempre", seq == [U[k] for k in "ABCABC"], seq)
    finally:
        RELOGIO["t"] = None
        ids = [f"{P}lead{i}" for i in range(0, 60)]
        print("limpeza:", {c: (await db[c].delete_many(q)).deleted_count for c, q in (
            ("leads", {"id": {"$in": ids}}), ("roletas", {"id": {"$in": [ROL, RES]}}), ("plantoes", {"id": {"$regex": f"^{P}"}}), ("escalas", {"id": ESC}),
            ("plantao_locais", {"id": {"$regex": f"^{P}"}}), ("users", {"id": {"$regex": f"^{P}"}}), ("local_exclusoes", {"id": {"$regex": f"^{P}"}}),
            ("notifications", {"user_id": {"$regex": f"^{P}"}}), ("audit", {"entity_id": {"$in": ids + [ROL, RES]}}), ("represados_decisoes", {"roleta_id": ROL}))})
        await db.loteamentos.update_one({"id": BOT}, {"$unset": {"lat": "", "lng": ""}})
        if cfg0:
            await db.settings.replace_one({"id": "roleta_escala_cfg"}, cfg0)
        else:
            await db.settings.delete_one({"id": "roleta_escala_cfg"})
        print("OK", len(OK), OK)
        print("FALHAS", FAIL)
        print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())
