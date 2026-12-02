"""Regressão GPS DO PLANTÃO ("Estou no plantão"): tolerância pela precisão do GPS (até 100 m), mensagem com raio e precisão,
tentativa guardada, pedido ao gerente com a tentativa, coordenadas do empreendimento quando o local não tem, e a rota de
localização/raio do local (banco isolado, envios bloqueados)."""
import os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, roleta_plantao as rpl, routes_escala as RE, represados as rep, routes_sdr as sdr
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
P = "TEST_GPS_"
LAT, LNG = -15.78, -47.92
GRAU = 111195.0  # metros por grau de latitude
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def sul(m):
    return LAT - m / GRAU


async def plantao(n, local):
    await db.plantoes.insert_one({"id": f"{P}pl{n}", "escala_id": f"{P}esc", "data": HOJE.isoformat(), "local_id": local, "local_nome": f"{P}{local}", "periodo_id": "pm",
                                  "inicio": "08:00", "fim": "13:00", "vaga": 1, "corretor_id": f"{P}u{n}", "corretor_nome": f"{P}{n}", "status": "ok", "presenca": None})
    return {"id": f"{P}u{n}", "name": f"{P}{n}", "role": "CORRETOR"}


async def marcar(n, u, **k):
    try:
        return await rpl.marcar_presenca(f"{P}pl{n}", rpl.PresencaIn(**k), u), None
    except HTTPException as e:
        return None, e


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0, "password_hash": 0})
    adm["permissions"] = await core.role_perms(adm["role"])
    RELOGIO["t"] = datetime.combine(HOJE, datetime.min.time()).replace(hour=10, tzinfo=TZ)
    try:
        await db.escalas.insert_one({"id": f"{P}esc", "nome": f"{P}Escala", "status": "publicada", "inicio": HOJE.isoformat(), "fim": HOJE.isoformat(), "local_ids": []})
        await db.loteamentos.insert_many([{"id": f"{P}emp", "nome": "TEST Empreendimento GPS", "parent_id": None, "lat": LAT, "lng": LNG, "imobiliaria_id": "luh"},
                                          {"id": f"{P}emp0", "nome": "TEST Empreendimento sem GPS", "parent_id": None, "lat": None, "lng": None, "imobiliaria_id": "luh"}])
        await db.plantao_locais.insert_many([
            {"id": f"{P}L", "nome": f"{P}Stand", "tipo": "empreendimento", "empreendimento_id": f"{P}emp0", "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []},
            {"id": f"{P}LE", "nome": f"{P}Stand sem coord", "tipo": "empreendimento", "empreendimento_id": f"{P}emp", "lat": None, "lng": None, "raio_m": 100, "ativo": True, "periodos": []},
            {"id": f"{P}L0", "nome": f"{P}Stand nada", "tipo": "empreendimento", "empreendimento_id": f"{P}emp0", "ativo": True, "periodos": []}])
        # tolerância pela precisão
        u = await plantao(1, f"{P}L")
        r, e = await marcar(1, u, lat=sul(133), lng=LNG, precisao=40)
        chk("133 m com raio 100 e precisão ±40 m: aceita (círculo encosta no raio)", r and r["presenca"]["via"] == "gps" and r["presenca"]["raio_m"] == 100 and r["presenca"]["origem_coord"] == "local", (r, e and e.detail))
        u = await plantao(2, f"{P}L")
        r, e = await marcar(2, u, lat=sul(133), lng=LNG, precisao=20)
        chk("133 m com precisão ±20 m: bloqueia", e and e.status_code == 400, r)
        chk("mensagem mostra distância, raio e precisão", e and "Você está a 133 metros do" in e.detail and "raio permitido: 100 m" in e.detail and "±20 m" in e.detail, e and e.detail)
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        chk("tentativa fora do raio guardada (distância, precisão, coordenadas)", (pl.get("presenca_tentativa") or {}).get("distancia_m") == 133 and pl["presenca_tentativa"]["precisao_m"] == 20 and not pl.get("presenca"), pl.get("presenca_tentativa"))
        r, e = await marcar(2, u, falhou=True, motivo="estou no stand")
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        pp = pl.get("presenca_pendente") or {}
        chk("'Estou no local, mas a localização falhou': pendente com onde o corretor estava", r and r.get("pendente") and pp.get("distancia_m") == 133 and pp.get("lat") == sul(133) and not pl.get("presenca"), pp)
        await rpl.decidir_presenca(f"{P}pl2", rpl.DecPresIn(aprovar=True), adm)
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        chk("gerente aprova → presença confirmada", (pl.get("presenca") or {}).get("via") == "aprovada_gerente", pl.get("presenca"))
        u = await plantao(3, f"{P}L")
        r, e = await marcar(3, u, lat=sul(300), lng=LNG, precisao=300)
        chk("folga máxima de 100 m: 300 m com precisão ±300 m bloqueia", e and e.status_code == 400 and "±300 m" in e.detail, r)
        r, e = await marcar(3, u, lat=sul(195), lng=LNG, precisao=300)
        chk("195 m com precisão ±300 m (folga 100): aceita", r and r["presenca"]["via"] == "gps", e and e.detail)
        u = await plantao(4, f"{P}L")
        r, e = await marcar(4, u)
        chk("local com coordenadas e aparelho sem localização: pede para ativar", e and "Ative a localização" in e.detail, r)
        # coordenadas do empreendimento quando o local não tem
        u = await plantao(5, f"{P}LE")
        r, e = await marcar(5, u, lat=sul(1000), lng=LNG, precisao=10)
        chk("local sem coordenadas usa as do empreendimento (longe bloqueia)", e and e.status_code == 400 and "1000 metros" in e.detail, r)
        r, e = await marcar(5, u, lat=sul(30), lng=LNG, precisao=10)
        chk("local sem coordenadas: perto do empreendimento aceita", r and r["presenca"]["origem_coord"] == "empreendimento", e and e.detail)
        u = await plantao(6, f"{P}L0")
        r, e = await marcar(6, u)
        chk("sem coordenadas no local nem no empreendimento: igual a antes (marca e avisa)", r and r["presenca"]["via"] == "sem_localizacao_cadastrada", e and e.detail)
        # rota de localização / raio
        lc = await RE.atualizar_localizacao(f"{P}L0", RE.LocalizacaoIn(lat=-15.1234567, lng=-47.7654321, precisao=8.4), adm)
        chk("coletar localização de novo: grava (6 casas), precisão, quem e quando", lc["lat"] == -15.123457 and lc["lng"] == -47.765432 and lc["localizacao_precisao_m"] == 8 and lc["localizacao_por"] == adm["name"] and lc.get("localizacao_em"), lc)
        lc = await RE.atualizar_localizacao(f"{P}L0", RE.LocalizacaoIn(raio_m=99999), adm)
        chk("alterar raio: limite de 20 a 5000 m e histórico", lc["raio_m"] == 5000 and lc["lat"] == -15.123457 and len(lc.get("historico") or []) == 2 and "raio" in lc["historico"][-1]["descricao"], lc)
        for nome, body in (("só latitude", RE.LocalizacaoIn(lat=-15.0)), ("latitude inválida", RE.LocalizacaoIn(lat=-95.0, lng=-47.0)), ("nada para atualizar", RE.LocalizacaoIn())):
            try:
                await RE.atualizar_localizacao(f"{P}L0", body, adm)
                chk(f"localização: {nome} recusado", False, "aceitou")
            except HTTPException as e:
                chk(f"localização: {nome} recusado", e.status_code == 400, e.detail)
    finally:
        RELOGIO["t"] = None
        rx = {"$regex": f"^{P}"}
        for c in ("plantoes", "escalas", "plantao_locais", "loteamentos", "users", "leads"):
            await db[c].delete_many({"id": rx})
        print("OK", len(OK), OK)
        print("FALHAS", FAIL)
        print("envios bloqueados:", len(ENV))
