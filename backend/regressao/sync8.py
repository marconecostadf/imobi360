"""Regressão SINCRONIZAÇÃO 8: rede de internet na presença (IP público, Wi-Fi, redes conhecidas do local, aviso de
divergência com conferência no Google Maps, log de LGPD) e grade manual "Montar automático nos marcados": a construtora
manda os dias/turnos da semana que vem e só essas células são preenchidas (banco isolado, avisos bloqueados)."""
import os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, roleta_plantao as rpl, represados as rep, routes_sdr as sdr, escala_manual as EM, escala_ciclo
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append(a[0] if a else "")

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "represados")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)
RELOGIO = {"t": None}
_now = core.now
for m in (core, rpl, rep, sdr):
    m.now = lambda: RELOGIO["t"] or _now()

db = core.db
HOJE = datetime.now(TZ).date()
P = "TEST_S8_"
LAT, LNG = -15.78, -47.92
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


class Req:
    def __init__(self, ip):
        self.headers = {"x-forwarded-for": ip, "user-agent": "TESTE-UA"}
        self.client = None


async def plantao(n):
    await db.plantoes.insert_one({"id": f"{P}pl{n}", "escala_id": f"{P}esc", "data": HOJE.isoformat(), "local_id": f"{P}L", "local_nome": f"{P}Stand", "periodo_id": "pm",
                                  "inicio": "08:00", "fim": "13:00", "vaga": 1, "corretor_id": f"{P}u{n}", "corretor_nome": f"{P}{n}", "status": "ok", "presenca": None})
    return {"id": f"{P}u{n}", "name": f"{P}{n}", "role": "CORRETOR"}


async def marcar(n, u, ip, rede=None, **k):
    try:
        b = rpl.PresencaIn(lat=LAT, lng=LNG, precisao=10, rede=rpl.RedeIn(**rede) if rede else None, **k)
        return await rpl.marcar_presenca(f"{P}pl{n}", Req(ip), b, u), None
    except HTTPException as e:
        return None, e


async def redes():
    return (await db.plantao_locais.find_one({"id": f"{P}L"}, {"_id": 0})).get("redes") or []


async def presenca_rede(adm):
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [f"{P}L"]})
    await db.plantao_locais.insert_one({"id": f"{P}L", "nome": f"{P}Stand", "tipo": "avulso", "empreendimento_id": None, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []})
    WIFI = {"tipo": "wifi", "ssid": '"Plantao TESTE"', "bssid": "AA:BB:CC:DD:EE:01", "app": "android"}
    r, e = await marcar(1, await plantao(1), "200.10.10.1", WIFI)
    rd = (r or {}).get("presenca", {}).get("rede", {})
    chk("1ª presença: guarda IP público, Wi-Fi (SSID/BSSID), app e sem referência", rd.get("ip_publico") == "200.10.10.1" and rd.get("ssid") == "Plantao TESTE" and rd.get("bssid") == "aa:bb:cc:dd:ee:01"
        and rd.get("app") == "android" and rd["confere"]["status"] == "sem_referencia", (rd, e and e.detail))
    rs = await redes()
    chk("presença confirmada com GPS no raio: rede vira conhecida do local", len(rs) == 1 and rs[0]["bssid"] == "aa:bb:cc:dd:ee:01" and rs[0]["vezes"] == 1 and rs[0]["ultimo_corretor"] == f"{P}1", rs)
    lg = await db.acessos_sensiveis.find_one({"registro_id": f"{P}pl1"}, {"_id": 0})
    chk("LGPD: coleta de IP/rede/GPS registrada no log de acessos", lg and lg["acao"] == "coletou" and lg["registro_tipo"] == "presenca_plantao" and lg["ip"] == "200.10.10.1" and "localização GPS" in lg["dado"], lg)
    r, e = await marcar(2, await plantao(2), "200.10.10.1", {"tipo": "wifi", "bssid": "02:00:00:00:00:00", "app": "web"})
    rd = (r or {}).get("presenca", {}).get("rede", {})
    chk("mesmo IP público (sem BSSID válido): confere ok por IP", rd.get("bssid") is None and rd.get("confere") == {"status": "ok", "por": "ip"}, (rd, e and e.detail))
    r, e = await marcar(3, await plantao(3), "189.1.1.1", {**WIFI})
    chk("mesmo modem (BSSID) com outro IP: confere ok por BSSID", r and r["presenca"]["rede"]["confere"] == {"status": "ok", "por": "bssid"}, e and e.detail)
    u4 = await plantao(4)
    n0 = len(ENV)
    r, e = await marcar(4, u4, "177.7.7.7", {"tipo": "wifi", "ssid": "Outra rede", "bssid": "11:22:33:44:55:66"})
    chk("GPS ok mas internet diferente: pede conferir no Google Maps (409)", e and e.status_code == 409 and e.detail["code"] == "conferir_mapa" and e.detail["motivo"] == "rede_divergente"
        and "Outra rede" in e.detail["message"] and e.detail["mapa_voce"].endswith(f"{LAT},{LNG}"), e and e.detail)
    pl = await db.plantoes.find_one({"id": f"{P}pl4"}, {"_id": 0})
    chk("rede divergente: tentativa guardada, presença não confirmada", (pl.get("presenca_tentativa") or {}).get("rede_divergente") and not pl.get("presenca"), pl.get("presenca_tentativa"))
    r, e = await marcar(4, u4, "177.7.7.7", {"tipo": "wifi", "ssid": "Outra rede", "bssid": "11:22:33:44:55:66"}, mapa_conferido=True)
    chk("conferiu no mapa: presença confirmada marcada com rede divergente", r and r["presenca"]["rede_divergente"] and r["presenca"]["mapa_conferido"] and r["presenca"]["via"] == "gps", e and e.detail)
    chk("rede divergente: gerentes avisados", "roleta.presenca_rede" in ENV[n0:], ENV[n0:])
    chk("rede divergente não vira conhecida", "11:22:33:44:55:66" not in [x.get("bssid") for x in await redes()])
    r, e = await marcar(5, await plantao(5), "10.200.0.9", {"tipo": "celular"})
    chk("dados móveis (4G/5G): não confere nem aprende, confirma pelo GPS", r and r["presenca"]["rede"]["confere"]["status"] == "dados_moveis" and len(await redes()) == 2, (e and e.detail, await redes()))
    u6 = await plantao(6)
    await marcar(6, u6, "150.5.5.5", {"tipo": "wifi", "ssid": "Wifi novo", "bssid": "77:77:77:77:77:77"}, falhou=True, motivo="GPS sem sinal")
    await rpl.decidir_presenca(f"{P}pl6", rpl.DecPresIn(aprovar=True), adm)
    chk("gerente aprova a presença pendente: a internet do corretor passa a ser conhecida", "77:77:77:77:77:77" in [x.get("bssid") for x in await redes()], await redes())
    RELOGIO["t"] = None


async def grade_marcados(adm):
    seg = HOJE + timedelta(days=7 - HOJE.weekday())  # segunda da semana que vem
    dias = [(seg + timedelta(days=i)).isoformat() for i in range(7)]
    await db.plantao_locais.insert_one({"id": f"{P}GL", "nome": f"{P}Stand Construtora", "tipo": "avulso", "empreendimento_id": None, "dias": [0, 1, 2, 3, 4, 5, 6], "ativo": True, "prioridade": 99,
                                        "periodos": [{"id": "m", "nome": "Manhã", "inicio": "09:00", "fim": "13:00", "vagas": 1}, {"id": "t", "nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}],
                                        "qtd_corretores_dia": 2})
    cor = [f"{P}c{k}" for k in "XYZ"]
    await db.users.insert_many([{"id": c, "name": f"{P}{c[-1]}", "email": f"{c}@example.invalid", "role": "CORRETOR", "active": True, "produto": {"modo": "todos", "itens": []}} for c in cor])
    esc = await EM.criar_manual(EM.ManualIn(nome=f"{P}Semana", inicio=dias[0], fim=dias[-1], local_ids=[f"{P}GL"], participantes=cor), adm)
    eid = esc["id"]
    # gestor já colocou um corretor numa célula (fica como está) e marcou um dia sem plantão (--X--)
    await EM.colocar(eid, EM.ColocarIn(corretor_id=cor[2], celulas=[EM.Celula(data=dias[0], local_id=f"{P}GL", periodo_id="t")], confirmar=True, motivo="TESTE"), adm)
    await EM.marcar_sem(eid, EM.SemIn(celulas=[EM.Celula(data=dias[4], local_id=f"{P}GL", periodo_id="m")], motivo="TESTE"), adm)
    antes = {p["id"]: p for p in await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100)}
    # a construtora manda: seg manhã, qua tarde, sex manhã (já --X--) e sáb manhã+tarde; montar com X e Y
    marc = [(dias[0], "m"), (dias[2], "t"), (dias[4], "m"), (dias[5], "m"), (dias[5], "t")]
    try:
        await EM.completar(eid, EM.CompletarIn(celulas=[EM.Celula(data=d, local_id=f"{P}GL", periodo_id=pp) for d, pp in marc]), adm)
        chk("marcados sem escolher corretores: recusado", False, "montou")
    except HTTPException as e:
        chk("marcados sem escolher corretores: recusado", e.status_code == 400 and "Escolha os corretores" in e.detail, e.detail)
    try:
        await EM.completar(eid, EM.CompletarIn(celulas=[EM.Celula(data=dias[0], local_id=f"{P}GL", periodo_id="m")], corretores=[f"{P}inexistente"]), adm)
        chk("corretores escolhidos inativos: recusado", False, "montou")
    except HTTPException as e:
        chk("corretores escolhidos inativos: recusado", e.status_code == 400, e.detail)
    r = await EM.completar(eid, EM.CompletarIn(celulas=[EM.Celula(data=d, local_id=f"{P}GL", periodo_id=pp) for d, pp in marc], corretores=cor[:2]), adm)
    depois = {p["id"]: p for p in await db.plantoes.find({"escala_id": eid}, {"_id": 0}).to_list(100)}
    alvo = {(d, pp) for d, pp in marc if d != dias[4]}  # sex manhã está --X--
    mud = [p for k, p in depois.items() if p != antes.get(k)]
    chk("só as células marcadas (com vaga em aberto) foram preenchidas", r["preenchidas"] == 4 and {(p["data"], p["periodo_id"]) for p in mud} == alvo, (r["preenchidas"], sorted((p["data"], p["periodo_id"]) for p in mud)))
    chk("preenchidas só com os corretores escolhidos (X e Y)", all(p["corretor_id"] in cor[:2] for p in mud), [p["corretor_id"] for p in mud])
    chk("preenchidas marcadas como montagem automática nos marcados, com histórico", all(p["origem"] == "auto_selecao" and "dias/turnos marcados" in p["historico"][-1]["descricao"] for p in mud))
    chk("nada mais mudou (outras vagas, a já colocada e o --X--)", all(depois[k] == antes[k] for k in antes if (depois[k]["data"], depois[k]["periodo_id"]) not in alvo), "")
    vagos = sum(1 for p in depois.values() if not p.get("corretor_id"))
    chk("vagas não marcadas continuam em aberto", vagos == sum(1 for p in antes.values() if not p.get("corretor_id")) - 4, vagos)
    lg = await db.escala_log.find_one({"escala_id": eid, "descricao": {"$regex": "^Montagem automática"}}, {"_id": 0})
    chk("log da escala: montagem automática nos marcados", lg and "5 dia(s)/turno(s) marcados com 2 corretor(es): 4 vaga(s)" in lg["descricao"], lg)
    r = await EM.completar(eid, None, adm)
    chk("'Completar vagas em aberto' (sem marcar) continua igual: completa o resto", r["preenchidas"] >= 1 and all(p.get("origem") == "completar" for p in await db.plantoes.find({"escala_id": eid, "id": {"$nin": [p["id"] for p in mud]}, "corretor_id": {"$ne": None}, "origem": {"$ne": "manual"}}, {"_id": 0}).to_list(100) if p["corretor_id"] != cor[2]))
    return eid


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    eid = None
    try:
        await presenca_rede(adm)
        eid = await grade_marcados(adm)
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        for c in ("plantoes", "escalas", "plantao_locais", "users"):
            await db[c].delete_many({"id": rx})
        if eid:
            await db.plantoes.delete_many({"escala_id": eid})
            await db.escalas.delete_many({"id": eid})
            await db.escala_log.delete_many({"escala_id": eid})
        await db.acessos_sensiveis.delete_many({"registro_id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)
