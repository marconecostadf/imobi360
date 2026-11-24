"""E2E (dados de TESTE, em processo, envios bloqueados): roleta comum com "Ligar à escala". Apaga tudo no fim."""
import asyncio, os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append(a[1] if len(a) > 1 else str(k)[:60])

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)

RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, res, sdr):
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


async def plantoes(dia, escala_id=ESC):
    for per, ini, fim, quem in (("pm", "08:00", "13:00", "AB"), ("pt", "13:00", "18:00", "CD")):
        for i, k in enumerate(quem):
            await db.plantoes.insert_one({"id": f"{P}pl{dia}{per}{k}", "escala_id": escala_id, "data": dia, "local_id": LOCAL, "local_nome": f"{P}Botânico Stand", "periodo_id": per,
                                          "inicio": ini, "fim": fim, "vaga": i + 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "ok"})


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
            chk("sem escala bloqueia", e.detail["code"] == "escala_bloqueio" and "Não existe escala publicada para o produto" in e.detail["message"] and e.detail["link"] == "/escala", e.detail)
        # 2) rascunho → bloqueia
        await db.escalas.insert_one({"id": ESC, "nome": f"{P}Escala Botânico", "status": "rascunho", "inicio": (HOJE - timedelta(days=1)).isoformat(), "fim": (HOJE + timedelta(days=4)).isoformat(), "local_ids": [LOCAL]})
        try:
            await res.validar_montagem(Body(escala=esc), adm, None); chk("rascunho bloqueia", False)
        except HTTPException as e:
            chk("rascunho bloqueia", "está em rascunho – publique para ligar a roleta" in e.detail["message"], e.detail)
        # 3) publicada cobrindo hoje (termina em 4 dias) → liga, período + aviso de término
        await db.escalas.update_one({"id": ESC}, {"$set": {"status": "publicada"}})
        v = await res.validar_montagem(Body(escala=esc), adm, None)
        chk("publicada permite", v["ativo"] and v["verificacao"]["mensagem"].startswith("Escala encontrada"), v)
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
        chk("painel 'Fora – não está de plantão'", any(c["motivo"] == "Fora – não está de plantão" for c in k["colunas"]["fora"]), k["colunas"]["fora"])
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
        # 7) 20h fora do plantão → Aguardando distribuição + aviso; outras opções
        RELOGIO["t"] = em(20)
        n0 = len(ENV)
        m, x = await enviar(20)
        chk("20h aguardando + aviso", m is None and x.get("roleta_fila") and len(ENV) > n0, (m, x.get("roleta_fila"), ENV[n0:]))
        await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {"fora": "todos"}}, upsert=True)
        m, x = await enviar(21)
        chk("fora=todos → participantes da roleta", m in (U["A"], U["B"], U["C"]), m)
        await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {"fora": "reserva", "reserva_id": RES}})
        m, x = await enviar(22)
        chk("fora=reserva → roleta reserva", m == U["F"], m)
        await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {"fora": "aguardar", "reserva_id": None}})
        # 8) dia com exclusão de plantão → fora do plantão
        RELOGIO["t"] = em(10)
        await db.local_exclusoes.insert_one({"id": f"{P}exc", "local_id": LOCAL, "modo": "data", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "turno": "dia", "motivo": "TEST feriado", "imobiliaria_id": "luh"})
        import local_exclusoes as lx
        exc = await lx.excluido(HOJE.isoformat(), LOCAL, "pm")
        m, x = await enviar(30)
        chk("exclusão → fora do plantão", bool(exc) and m is None and x.get("roleta_fila"), (exc, m))
        await db.local_exclusoes.delete_one({"id": f"{P}exc"})
        # 9) fim do período sem nova escala → aviso "sem escala para hoje" + aguardando
        await db.escalas.update_one({"id": ESC}, {"$set": {"fim": (HOJE - timedelta(days=1)).isoformat()}})
        await db.plantoes.delete_many({"escala_id": ESC})
        n0 = len(ENV)
        await res.escala_tick()
        chk("tick: sem escala para hoje", any("sem escala para hoje" in str(e) for e in ENV[n0:]), ENV[n0:])
        m, x = await enviar(40)
        chk("sem escala → aguardando", m is None and x.get("roleta_fila"), m)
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
            ("notifications", {"user_id": {"$regex": f"^{P}"}}), ("audit", {"entity_id": {"$in": ids + [ROL, RES]}}))})
        if cfg0:
            await db.settings.replace_one({"id": "roleta_escala_cfg"}, cfg0)
        else:
            await db.settings.delete_one({"id": "roleta_escala_cfg"})
        print("OK", len(OK), OK)
        print("FALHAS", FAIL)
        print("envios bloqueados:", len(ENV))

asyncio.run(main())
