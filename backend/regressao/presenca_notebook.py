"""Regressão "Estou no plantão" pelo notebook (pedido de 15/12/2026): a presença é conferida pela INTERNET do local (IP público).
Mesma internet → confirmada; outra internet ou local sem internet conhecida → confirmada sem barrar e gerentes avisados;
o gerente marca "Esta é a internet do plantão"; IPv6 confere pela rede (/64); celular segue pelo GPS (banco isolado, envios bloqueados)."""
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
P = "TEST_PNOTE_"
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


class Req:
    def __init__(self, ip, ua):
        self.headers, self.client = {"x-forwarded-for": ip, "user-agent": ua}, None


NB = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130 Safari/537.36"
CEL = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/130 Mobile Safari/537.36"


async def marcar(n, u, ip, ua, rede=None, **k):
    try:
        return await rpl.marcar_presenca(f"{P}pl{n}", Req(ip, ua), rpl.PresencaIn(rede=rpl.RedeIn(**rede) if rede else None, **k), u), None
    except HTTPException as e:
        return None, e


def evs(n0, ev):
    return [x for x in ENV[n0:] if x["ev"] == ev]


async def main():
    tenant.definir(tenant.LUH)
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    try:
        await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": [f"{P}L"]})
        await db.plantao_locais.insert_one({"id": f"{P}L", "nome": f"{P}Stand", "tipo": "avulso", "empreendimento_id": None, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []})
        n0 = len(ENV)
        r, e = await marcar(1, await plantao(1), "200.1.1.1", NB, rede={"app": "web", "aparelho": "computador"})
        pr = (r or {}).get("presenca") or {}
        chk("notebook, local sem internet conhecida: confirma sem barrar", pr.get("via") == "rede_nao_confere" and "ainda não tem internet" in (r.get("erro") or ""), (r, e and e.detail))
        chk("notebook sem referência: gerentes avisados", len(evs(n0, "roleta.presenca_erro")) == 1, [x["ev"] for x in ENV[n0:]])
        await rpl.usar_rede(f"{P}pl1", {"id": "TEST_REG_ADMIN", "name": "Gerente"})
        loc = await db.plantao_locais.find_one({"id": f"{P}L"}, {"_id": 0})
        chk("Esta é a internet do plantão: rede aprendida", [x.get("ip_publico") for x in loc.get("redes") or []] == ["200.1.1.1"], loc.get("redes"))
        n0 = len(ENV)
        r, e = await marcar(2, await plantao(2), "200.1.1.1", NB)
        chk("notebook na internet do plantão (pelo navegador): confirmada sem aviso", r and r["presenca"]["via"] == "rede" and r.get("rede_ok") and not evs(n0, "roleta.presenca_erro"), (r, e and e.detail))
        n0 = len(ENV)
        r, e = await marcar(3, await plantao(3), "189.9.9.9", NB, rede={"aparelho": "computador"}, lat=sul(800), lng=LNG, precisao=500)
        a = evs(n0, "roleta.presenca_erro")
        chk("notebook em outra internet: confirma e avisa com a internet do plantão e a posição", r and r["presenca"]["via"] == "rede_nao_confere" and a and "200.1.1.1" in a[0]["msg"] and "google.com/maps" in a[0]["msg"], (r, a))
        r, e = await marcar(6, await plantao(6), "200.1.1.77", NB)
        chk("IPv4: mesmo início (3 primeiros números), último diferente: confere", r and r["presenca"]["via"] == "rede", (r, e and e.detail))
        r, e = await marcar(7, await plantao(7), "200.1.2.1", NB)
        chk("IPv4: 3º número diferente: não confere", r and r["presenca"]["via"] == "rede_nao_confere", (r, e and e.detail))
        await db.plantao_locais.update_one({"id": f"{P}L"}, {"$set": {"redes": [{"ip_publico": "2804:14c:1:2:aaaa::1", "bssid": None}]}})
        r, e = await marcar(4, await plantao(4), "2804:14c:1:2:bbbb:cccc::9", NB)
        chk("IPv6 na mesma rede (/64): confere", r and r["presenca"]["via"] == "rede", (r, e and e.detail))
        r, e = await marcar(5, await plantao(5), "200.1.1.1", CEL, rede={"aparelho": "celular"}, lat=sul(10), lng=LNG, precisao=10)
        chk("celular segue pelo GPS", r and r["presenca"]["via"] == "gps", (r, e and e.detail))
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        for c in ("plantoes", "escalas", "plantao_locais"):
            await db[c].delete_many({"id": rx})
        await db.acessos_sensiveis.delete_many({"registro_id": rx})
        print("OK", len(OK))
        print("FALHAS", FAIL)
