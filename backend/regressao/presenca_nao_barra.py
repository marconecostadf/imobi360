"""Regressão PRESENCA_NAO_BARRA = True (pedido de 07/12/2026): erro na crítica de localização do "Estou no plantão" não barra
o corretor. Fora do raio, localização bloqueada/sem sinal ou aparelho sem GPS: a presença é confirmada e os gerentes recebem
o erro e a localização com o link do Google Maps (banco isolado, envios bloqueados)."""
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
P = "TEST_PNB_"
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


def evs(n0, ev):
    return [x for x in ENV[n0:] if x["ev"] == ev]


async def main():
    tenant.definir(tenant.LUH)
    chk("rodada com PRESENCA_NAO_BARRA = True", rpl.PRESENCA_NAO_BARRA is True)
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    try:
        await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [f"{P}L"]})
        await db.plantao_locais.insert_one({"id": f"{P}L", "nome": f"{P}Stand", "tipo": "avulso", "empreendimento_id": None, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []})
        # fora do raio: confirma e avisa os gerentes com o erro e os links
        n0 = len(ENV)
        r, e = await marcar(1, await plantao(1), lat=sul(1312), lng=LNG, precisao=15)
        pr = (r or {}).get("presenca") or {}
        chk("fora do raio: presença CONFIRMADA (não barra)", pr.get("via") == "gps_coleta" and pr.get("fora_raio") is True and r.get("erro"), (r, e and e.detail))
        pl = await db.plantoes.find_one({"id": f"{P}pl1"}, {"_id": 0})
        chk("fora do raio: nada pendente", pl.get("presenca") and not pl.get("presenca_pendente"), pl)
        a = evs(n0, "roleta.presenca_erro")
        msg = a[0]["msg"] if a else ""
        chk("fora do raio: gerentes avisados uma vez com o erro", len(a) == 1 and a[0].get("extra_users") is not None and "FORA do raio de 100 m" in msg, a)
        chk("fora do raio: aviso traz a localização do corretor e o ponto com links do Google Maps",
            f"{sul(1312)}, {LNG}" in msg and msg.count("https://www.google.com/maps/search/?api=1&query=") == 2, msg)
        chk("fora do raio: sem 'não conseguiu marcar'", not evs(n0, "roleta.presenca_longe"), [x["ev"] for x in ENV[n0:]])
        # localização bloqueada: confirma e avisa o erro
        n0 = len(ENV)
        r, e = await marcar(2, await plantao(2), falhou=True, motivo="Localização bloqueada no aparelho.")
        pr = (r or {}).get("presenca") or {}
        chk("localização falhou: presença CONFIRMADA (sem aprovação)", pr.get("via") == "sem_gps" and not r.get("pendente"), (r, e and e.detail))
        a = evs(n0, "roleta.presenca_erro")
        chk("localização falhou: gerentes recebem o erro", a and "Localização bloqueada no aparelho." in a[0]["msg"] and "não informada" in a[0]["msg"], a)
        chk("localização falhou: sem pedido de aprovação", not evs(n0, "roleta.presenca_pendente"), [x["ev"] for x in ENV[n0:]])
        # aparelho sem coordenadas (sem falhou): também não barra
        r, e = await marcar(3, await plantao(3))
        chk("sem coordenadas: não barra e confirma", r and r["presenca"]["via"] == "sem_gps", e and e.detail)
        # dentro do raio: segue normal, sem aviso de erro
        n0 = len(ENV)
        r, e = await marcar(4, await plantao(4), lat=sul(30), lng=LNG, precisao=10)
        chk("dentro do raio: confirmada via gps, sem aviso de erro", r and r["presenca"]["via"] == "gps" and not r.get("erro") and not evs(n0, "roleta.presenca_erro"), (r, e and e.detail))
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        for c in ("plantoes", "escalas", "plantao_locais"):
            await db[c].delete_many({"id": rx})
        await db.acessos_sensiveis.delete_many({"registro_id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)
