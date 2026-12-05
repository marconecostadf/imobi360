"""Regressão ESCALAS VINCULADAS: escalas do mesmo produto vinculadas participam juntas da roleta, seguindo as regras da
Etapa 0 (presença com GPS, represamento, fora do horário); sem vínculo nada muda (banco isolado, envios bloqueados)."""
import asyncio, os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_sdr as sdr, roleta_plantao as rpl, roleta_escala as res, represados as rep, escala_vinculo as ev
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
DIA = HOJE.isoformat()
BOT, OUTRO = "99475aa1-0ad1-428f-8839-e565634a9fc1", "TEST_VE_outro_prod"
P = "TEST_VE_"
U = {k: f"{P}u{k}" for k in "ABCDEF"}
L = {n: f"{P}local{n}" for n in (1, 2, 3, 4)}
E = {n: f"{P}esc{n}" for n in (1, 2, 3, 4)}
ROL = f"{P}rol"
OK, FAIL = [], []
PER = [{"id": "pm", "nome": "manhã", "inicio": "08:00", "fim": "13:00", "vagas": 2}, {"id": "pt", "nome": "tarde", "inicio": "13:00", "fim": "18:00", "vagas": 2}]


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def em(h, m=0):
    return datetime.combine(HOJE, datetime.min.time()).replace(hour=h, minute=m, tzinfo=TZ)


class Body:
    def __init__(self, **k):
        self.__dict__.update({"tipo": "normal", "produto_id": BOT, "confirmar_escala": False, **k})


async def enviar(n):
    ld = {"id": f"{P}lead{n}", "nome": f"{P}LEAD {n}", "telefone": f"6191000{n:04d}", "produto": {"id": BOT, "nome": "Botânico"}, "status": "novo", "corretor_id": None,
          "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    m = await sdr.enviar_para_roleta(ld, await db.roletas.find_one({"id": ROL}, {"_id": 0}))
    return (m or {}).get("user_id"), await db.leads.find_one({"id": ld["id"]}, {"_id": 0})


async def plantao(local, per, ini, fim, k, presenca=True):
    esc = {L[1]: E[1], L[2]: E[2], L[3]: E[3], L[4]: E[4]}[local]
    await db.plantoes.insert_one({"id": f"{P}pl{local[-1]}{per}{k}", "escala_id": esc, "data": DIA, "local_id": local, "local_nome": f"{P}Stand {local[-1]}", "periodo_id": per,
                                  "inicio": ini, "fim": fim, "vaga": 1, "corretor_id": U[k], "corretor_nome": f"{P}{k}", "status": "ok",
                                  "presenca": {"em": core.iso(), "hora": ini, "atraso_min": 0, "via": "gps"} if presenca else None})


async def setup():
    for k, uid in U.items():
        await db.users.insert_one({"id": uid, "name": f"{P}{k}", "email": f"{uid}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "todos", "itens": []},
                                   "perfil_atendimento": ["Todos"], "created_at": core.iso()})
    await db.loteamentos.insert_one({"id": OUTRO, "nome": "TEST Outro Produto", "parent_id": None, "imobiliaria_id": "luh"})
    for n, prod in ((1, BOT), (2, BOT), (3, OUTRO), (4, BOT)):
        await db.plantao_locais.insert_one({"id": L[n], "nome": f"{P}Stand {n}", "tipo": "empreendimento", "empreendimento_id": prod, "dias": [0, 1, 2, 3, 4, 5, 6], "ativo": True,
                                            "periodos": PER, "lat": -15.78, "lng": -47.92, "raio_m": 300})
        await db.escalas.insert_one({"id": E[n], "nome": f"{P}Escala {n}", "status": "publicada", "inicio": (HOJE - timedelta(days=1)).isoformat(),
                                     "fim": (HOJE + timedelta(days=20)).isoformat(), "local_ids": [L[n]]})
    await db.loteamentos.update_one({"id": BOT}, {"$set": {"lat": -15.78, "lng": -47.92}})  # ponto do plantão = localização do produto (#21)
    await plantao(L[1], "pm", "08:00", "13:00", "A")
    await plantao(L[1], "pm", "08:00", "13:00", "B")
    await plantao(L[2], "pm", "08:00", "13:00", "C")
    await plantao(L[2], "pm", "08:00", "13:00", "D")
    await plantao(L[2], "pt", "13:00", "18:00", "E")
    await plantao(L[3], "pm", "08:00", "13:00", "F")  # outro produto: nunca entra


async def receptores(ns):
    return [(await enviar(n))[0] for n in ns]


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    try:
        await setup()
        v = await res.validar_montagem(Body(escala={"ativo": True, "locais": [L[1]], "participantes": "todos"}), adm, None)
        membros = [{"user_id": U[k], "nome": f"{P}{k}", "qtd": None, "ausente": False} for k in "AB"]
        await db.roletas.insert_one({"id": ROL, "nome": f"{P}Roleta", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": [0, 1, 2, 3, 4, 5, 6],
                                     "hora_ini": "00:00", "hora_fim": "23:59", "membros": membros, "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True,
                                     "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "atual": None, "ultimo": None, "historico": [], "escala": v})
        # sem vínculo: comportamento de hoje
        RELOGIO["t"] = em(10)
        r = await receptores(range(1, 5))
        chk("sem vínculo: 10h só os do local da roleta (A e B)", set(r) == {U["A"], U["B"]}, r)
        chk("sem vínculo: filtro de plantões igual ao de antes", await ev.filtro_plantoes([L[1]]) == {"local_id": {"$in": [L[1]]}})
        chk("sem vínculo: próxima troca sem a tarde do outro local", await res.proxima_troca(await db.roletas.find_one({"id": ROL}, {"_id": 0})) is None)
        # vincular
        try:
            await ev.vincular(E[1], ev.VincularIn(outra_id=E[3]), adm)
            chk("vincular produto diferente bloqueado", False, "vinculou")
        except HTTPException as e:
            chk("vincular produto diferente bloqueado", e.status_code == 400 and "mesmo produto" in e.detail, e.detail)
        await ev.vincular(E[1], ev.VincularIn(outra_id=E[2]), adm)
        e1, e2 = [await db.escalas.find_one({"id": x}, {"_id": 0}) for x in (E[1], E[2])]
        chk("vínculo gravado nos dois sentidos", E[2] in e1.get("vinculadas", []) and E[1] in e2.get("vinculadas", []), (e1.get("vinculadas"), e2.get("vinculadas")))
        lv = await ev.listar(E[1], adm)
        chk("lista: vinculada e candidata só do mesmo produto", [x["id"] for x in lv["vinculadas"]] == [E[2]] and E[3] not in [x["id"] for x in lv["candidatas"]] and E[4] in [x["id"] for x in lv["candidatas"]], lv)
        ver = await res.verificar(BOT, "Botânico", [L[1]])
        chk("crítica ao ligar: 'participam juntas'", "participam juntas" in ver["mensagem"] and ver["escalas_vinculadas"] == [f"{P}Escala 2"], ver.get("mensagem"))
        # vinculada: plantões do outro local entram, com as regras da Etapa 0
        r = await receptores(range(5, 13))
        chk("vinculada: 10h recebem A, B, C e D (dois locais juntos)", set(r) == {U["A"], U["B"], U["C"], U["D"]}, r)
        chk("vinculada: F (escala de outro produto) nunca recebe", U["F"] not in r, r)
        _, x = await enviar(13)
        chk("vinculada: lead no modo escala com o turno", (x.get("distribuicao") or {}).get("modo") == "escala" and x["periodo"]["modo"] == "escala", x.get("distribuicao"))
        q = await res.quem_recebe(ROL, "", "", adm)
        chk("quem recebe: inclui os da escala vinculada", {f"{P}C", f"{P}D"} <= {y["nome"] for y in q["recebem"]}, q["recebem"])
        pt = await res.proxima_troca(await db.roletas.find_one({"id": ROL}, {"_id": 0}))
        chk("próxima troca 13:00 vem da escala vinculada (entra E)", pt and pt.get("hora") == "13:00" and f"{P}E" in str(pt), pt)
        tu = await rpl.turno_atual({"locais": [L[1]]})
        chk("Roleta do Plantão: turno atual lê a escala vinculada", {e["user_id"] for e in tu["escalados"]} == {U[k] for k in "ABCD"}, tu and tu["escalados"])
        # Etapa 0: ninguém com presença → REPRESADO, mesmo com a vinculada
        await db.plantoes.update_many({"id": {"$regex": f"^{P}pl[12]pm"}}, {"$set": {"presenca": None}})
        m, x = await enviar(14)
        chk("Etapa 0 com vínculo: ninguém marcou presença → REPRESADO", m is None and x.get("represado"), (m, x.get("represado")))
        # presença por GPS de quem está no local VINCULADO libera o represado para ele
        r = await rpl.marcar_presenca(f"{P}pl2pmC", None, rpl.PresencaIn(lat=-15.7801, lng=-47.9201, precisao=10), {"id": U["C"], "name": f"{P}C", "role": "CORRETOR"})
        x = await db.leads.find_one({"id": f"{P}lead14"}, {"_id": 0})
        chk("GPS no local vinculado confirma e o represado vai na hora para C", r["presenca"]["via"] == "gps" and (x.get("oferta") or {}).get("corretor_id") == U["C"] and not x.get("represado"), (r.get("presenca"), x.get("oferta")))
        if rpl.PRESENCA_SO_COLETA:
            r = await rpl.marcar_presenca(f"{P}pl2pmD", None, rpl.PresencaIn(lat=-15.80, lng=-47.92), {"id": U["D"], "name": f"{P}D", "role": "CORRETOR"})
            chk("só coleta: GPS fora do raio do local vinculado confirma marcado fora do raio", r["presenca"]["via"] == "gps_coleta" and r["presenca"]["fora_raio"], r.get("presenca"))
        else:
            try:
                await rpl.marcar_presenca(f"{P}pl2pmD", None, rpl.PresencaIn(lat=-15.80, lng=-47.92), {"id": U["D"], "name": f"{P}D", "role": "CORRETOR"})
                chk("GPS fora do raio do local vinculado bloqueia", False, "marcou")
            except HTTPException as e:
                chk("GPS fora do raio do local vinculado bloqueia", e.status_code == 400 and "m do ponto do plantão" in e.detail["message"], e.detail)
        r = await receptores(range(15, 18))
        esp = {U["C"], U["D"]} if rpl.PRESENCA_SO_COLETA else {U["C"]}
        chk("Etapa 0 com vínculo: só quem marcou presença recebe", set(r) == esp, r)
        # fora do horário: ordem da roleta (igual a sem vínculo)
        RELOGIO["t"] = em(20)
        m, x = await enviar(18)
        chk("vinculada fora do horário: ordem da roleta, contador 'fora'", m in (U["A"], U["B"]) and (x.get("periodo") or {}).get("modo") == "fora", (m, x.get("periodo")))
        # cadeia: 2–4 vinculadas → a 4 também participa da roleta do local 1
        RELOGIO["t"] = em(10)
        await plantao(L[4], "pm", "08:00", "13:00", "F")
        await ev.vincular(E[2], ev.VincularIn(outra_id=E[4]), adm)
        tu = await rpl.turno_atual({"locais": [L[1]]})
        chk("vínculo em cadeia (1–2 e 2–4): escala 4 entra junto", U["F"] in {e["user_id"] for e in tu["escalados"]}, tu and tu["escalados"])
        # desfazer vínculo: volta exatamente ao de antes
        await ev.desvincular(E[1], E[2], adm)
        chk("desfazer vínculo: filtro volta ao de antes", await ev.filtro_plantoes([L[1]]) == {"local_id": {"$in": [L[1]]}})
        await db.plantoes.update_many({"id": {"$regex": f"^{P}pl1pm"}}, {"$set": {"presenca": {"em": core.iso(), "hora": "08:00", "atraso_min": 0, "via": "gps"}}})
        r = await receptores(range(20, 24))
        chk("desfazer vínculo: 10h de novo só A e B", set(r) == {U["A"], U["B"]}, r)
    finally:
        RELOGIO["t"] = None
        await db.loteamentos.update_one({"id": BOT}, {"$unset": {"lat": "", "lng": ""}})
        rx = {"$regex": f"^{P}"}
        print("limpeza:", {c: (await db[c].delete_many(q)).deleted_count for c, q in (
            ("leads", {"id": rx}), ("roletas", {"id": rx}), ("plantoes", {"id": rx}), ("escalas", {"id": rx}), ("plantao_locais", {"id": rx}),
            ("users", {"id": rx}), ("loteamentos", {"id": OUTRO}), ("notifications", {"user_id": rx}), ("escala_log", {"escala_id": rx}),
            ("represados_decisoes", {"roleta_id": ROL}))})
        print("OK", len(OK), OK)
        print("FALHAS", FAIL)
        print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())
