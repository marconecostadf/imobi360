"""Regressão ROTINA TEMPORÁRIA PRESENCA_SO_COLETA = True: "Estou no plantão" não critica distância nem internet, confirma
a presença e manda ao Gerente Administrativo/Administrador as coordenadas, o ponto, a distância e dentro/FORA do raio
(banco isolado, envios bloqueados)."""
import os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, roleta_plantao as rpl, represados as rep, routes_sdr as sdr
from fastapi import HTTPException

TZ = ZoneInfo("America/Sao_Paulo")
ENV = []


async def bloq(*a, **k):
    ENV.append({"ev": a[0] if a else "", "titulo": a[1] if len(a) > 1 else "", "msg": a[2] if len(a) > 2 else "", **k})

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
P = "TEST_SOC_"
LAT, LNG = -15.78, -47.92
GRAU = 111195.0
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def sul(m):
    return LAT - m / GRAU


async def plantao(n, local=f"{P}L"):
    await db.plantoes.insert_one({"id": f"{P}pl{n}", "escala_id": f"{P}esc", "data": HOJE.isoformat(), "local_id": local, "local_nome": f"{P}Stand", "periodo_id": "pm",
                                  "inicio": "08:00", "fim": "13:00", "vaga": 1, "corretor_id": f"{P}u{n}", "corretor_nome": f"{P}{n}", "status": "ok", "presenca": None})
    return {"id": f"{P}u{n}", "name": f"{P}{n}", "role": "CORRETOR"}


async def marcar(n, u, rede=None, **k):
    try:
        return await rpl.marcar_presenca(f"{P}pl{n}", None, rpl.PresencaIn(rede=rpl.RedeIn(**rede) if rede else None, **k), u), None
    except HTTPException as e:
        return None, e


def coords(n0):
    return [x for x in ENV[n0:] if x["ev"] == "roleta.presenca_coordenadas"]


async def main():
    tenant.definir(tenant.LUH)
    chk("rotina temporária ligada nesta rodada (PRESENCA_SO_COLETA = True)", rpl.PRESENCA_SO_COLETA is True)
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    try:
        await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [f"{P}L", f"{P}L0"]})
        await db.plantao_locais.insert_many([
            {"id": f"{P}L", "nome": f"{P}Stand", "tipo": "avulso", "empreendimento_id": None, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": [],
             "redes": [{"ip_publico": "1.1.1.1", "bssid": None, "ssid": None, "vezes": 3}]},
            {"id": f"{P}L0", "nome": f"{P}Sem ponto", "tipo": "avulso", "empreendimento_id": None, "ativo": True, "periodos": []}])
        # longe do ponto: confirma, marca FORA do raio e manda as coordenadas
        n0 = len(ENV)
        r, e = await marcar(1, await plantao(1), lat=sul(1312), lng=LNG, precisao=15, rede={"tipo": "wifi", "ssid": "Outra", "bssid": "11:22:33:44:55:66"})
        pr = (r or {}).get("presenca") or {}
        chk("longe do ponto: presença CONFIRMADA sem crítica (via gps_coleta, fora do raio)", pr.get("via") == "gps_coleta" and pr.get("fora_raio") is True and pr.get("distancia_m") == 1312, (pr, e and e.detail))
        pl = await db.plantoes.find_one({"id": f"{P}pl1"}, {"_id": 0})
        chk("longe do ponto: nada pendente, sem tentativa bloqueada", pl.get("presenca") and not pl.get("presenca_tentativa") and not pl.get("presenca_pendente"), pl)
        c = coords(n0)
        chk("coordenadas enviadas uma vez ao Gerente Administrativo/Administrador", len(c) == 1 and c[0].get("admins") is True and c[0].get("chave") == f"presenca_coord|{P}pl1", c)
        msg = c[0]["msg"] if c else ""
        chk("aviso traz coordenadas do corretor, ponto do plantão, distância, raio e FORA, com links de mapa",
            f"Coordenadas do corretor: {sul(1312)}, {LNG} (GPS ±15 m)" in msg and f"Ponto do plantão: {LAT}, {LNG}" in msg and "Distância: 1312 m (raio 100 m) – FORA do raio" in msg
            and msg.count("https://www.google.com/maps/search/?api=1&query=") == 2, msg)
        chk("aviso traz a internet só como registro", "Outra" in msg and "só registro" in msg, msg)
        chk("sem aviso de 'não conseguiu marcar' nem de rede", not [x for x in ENV[n0:] if x["ev"] in ("roleta.presenca_longe", "roleta.presenca_rede")], [x["ev"] for x in ENV[n0:]])
        chk("fora do raio: a internet não vira conhecida", "11:22:33:44:55:66" not in [x.get("bssid") for x in (await db.plantao_locais.find_one({"id": f"{P}L"}, {"_id": 0})).get("redes", [])])
        # perto do ponto: confirma como gps, dentro do raio, e também manda as coordenadas
        n0 = len(ENV)
        r, e = await marcar(2, await plantao(2), lat=sul(30), lng=LNG, precisao=10, rede={"tipo": "wifi", "bssid": "77:77:77:77:77:77"})
        pr = (r or {}).get("presenca") or {}
        chk("perto do ponto: confirmada via gps, dentro do raio", pr.get("via") == "gps" and pr.get("fora_raio") is False, (pr, e and e.detail))
        chk("perto do ponto: coordenadas também enviadas, marcadas 'dentro'", coords(n0) and "– dentro do raio" in coords(n0)[0]["msg"], coords(n0))
        chk("dentro do raio: internet registrada vira conhecida", "77:77:77:77:77:77" in [x.get("bssid") for x in (await db.plantao_locais.find_one({"id": f"{P}L"}, {"_id": 0})).get("redes", [])])
        # o que não muda
        r, e = await marcar(3, await plantao(3))
        chk("local com ponto e aparelho sem localização: continua pedindo para ativar", e and "Ative a localização" in e.detail, r)
        r, e = await marcar(4, await plantao(4, f"{P}L0"))
        chk("sem ponto cadastrado: igual a antes (marca e avisa para coletar)", r and r["presenca"]["via"] == "sem_localizacao_cadastrada", e and e.detail)
        r, e = await marcar(5, await plantao(5), falhou=True, motivo="sem sinal")
        chk("'a localização falhou' continua indo para aprovação do gerente", r and r.get("pendente"), e and e.detail)
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        for c in ("plantoes", "escalas", "plantao_locais"):
            await db[c].delete_many({"id": rx})
        await db.acessos_sensiveis.delete_many({"registro_id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)
