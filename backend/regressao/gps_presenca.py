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
        return await rpl.marcar_presenca(f"{P}pl{n}", None, rpl.PresencaIn(**k), u), None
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
            {"id": f"{P}L", "nome": f"{P}Ação avulsa", "tipo": "avulso", "empreendimento_id": None, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []},
            {"id": f"{P}LP", "nome": f"{P}Stand produto", "tipo": "empreendimento", "empreendimento_id": f"{P}emp", "lat": sul(5000), "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []},
            {"id": f"{P}LPP", "nome": f"{P}Ação de rua", "tipo": "empreendimento", "empreendimento_id": f"{P}emp0", "ponto_proprio": True, "lat": LAT, "lng": LNG, "raio_m": 100, "ativo": True, "periodos": []},
            {"id": f"{P}L0", "nome": f"{P}Stand nada", "tipo": "empreendimento", "empreendimento_id": f"{P}emp0", "ativo": True, "periodos": []},
            {"id": f"{P}LA", "nome": f"{P}Avulso sem ponto", "tipo": "avulso", "empreendimento_id": None, "ativo": True, "periodos": []}])
        # tolerância pela precisão (#14) – local avulso usa o ponto próprio
        u = await plantao(1, f"{P}L")
        r, e = await marcar(1, u, lat=sul(133), lng=LNG, precisao=40)
        chk("133 m com raio 100 e precisão ±40 m: aceita (círculo encosta no raio)", r and r["presenca"]["via"] == "gps" and r["presenca"]["raio_m"] == 100 and r["presenca"]["origem_coord"] == "local", (r, e and e.detail))
        u = await plantao(2, f"{P}L")
        n0 = len(ENV)
        r, e = await marcar(2, u, lat=sul(133), lng=LNG, precisao=20)
        chk("133 m com precisão ±20 m: bloqueia", e and e.status_code == 400, r)
        chk("mensagem curta com distância, raio e precisão", e and e.detail["message"].startswith("Você está a 133 m do ponto do plantão (raio 100 m, GPS ±20 m). Abra o Google Maps") and e.detail["motivo"] == "gps_longe"
            and e.detail["mapa_ponto"] == f"https://www.google.com/maps/search/?api=1&query={LAT},{LNG}" and e.detail["mapa_voce"].endswith(f"{sul(133)},{LNG}"), e and e.detail)
        chk("fora do raio: gerente avisado", "roleta.presenca_longe" in ENV[n0:], ENV[n0:])
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        tt = pl.get("presenca_tentativa") or {}
        chk("tentativa guardada com o ponto usado", tt.get("distancia_m") == 133 and tt["precisao_m"] == 20 and (tt.get("ponto") or {}).get("origem") == "local" and "ponto do local" in tt["ponto"]["descricao"] and not pl.get("presenca"), tt)
        r, e = await marcar(2, u, falhou=True, motivo="estou no stand")
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        pp = pl.get("presenca_pendente") or {}
        chk("'Estou no local, mas a localização falhou': pendente com onde o corretor estava", r and r.get("pendente") and pp.get("distancia_m") == 133 and pp.get("lat") == sul(133) and not pl.get("presenca"), pp)
        await rpl.decidir_presenca(f"{P}pl2", rpl.DecPresIn(aprovar=True), adm)
        pl = await db.plantoes.find_one({"id": f"{P}pl2"}, {"_id": 0})
        chk("gerente aprova → presença confirmada", (pl.get("presenca") or {}).get("via") == "aprovada_gerente", pl.get("presenca"))
        u = await plantao(3, f"{P}L")
        r, e = await marcar(3, u, lat=sul(300), lng=LNG, precisao=300)
        chk("folga máxima de 100 m: 300 m com precisão ±300 m bloqueia", e and e.status_code == 400 and "GPS ±300 m" in e.detail["message"], r)
        r, e = await marcar(3, u, lat=sul(195), lng=LNG, precisao=300)
        chk("195 m com precisão ±300 m (folga 100): aceita", r and r["presenca"]["via"] == "gps", e and e.detail)
        u = await plantao(4, f"{P}L")
        r, e = await marcar(4, u)
        chk("local com ponto e aparelho sem localização: pede para ativar", e and "Ative a localização" in e.detail, r)
        # plantão no produto: SEMPRE a localização do produto (o ponto antigo do local é ignorado)
        u = await plantao(5, f"{P}LP")
        r, e = await marcar(5, u, lat=sul(30), lng=LNG, precisao=10)
        chk("plantão no produto: ponto antigo do local ignorado, vale o do produto", r and r["presenca"]["origem_coord"] == "empreendimento" and r["presenca"]["distancia_m"] == 30, e and e.detail)
        chk("corretor vê qual ponto foi usado", r and "localização do produto" in r["presenca"]["ponto"]["descricao"], r and r["presenca"].get("ponto"))
        u = await plantao(6, f"{P}LP")
        r, e = await marcar(6, u, lat=sul(1000), lng=LNG, precisao=10)
        chk("plantão no produto: longe do produto bloqueia", e and e.status_code == 400 and "1000 m do ponto" in e.detail["message"], r)
        # gerente corrige o ponto: grava no PRODUTO (com histórico) e confirma a presença
        cp = await rpl.corrigir_ponto(f"{P}pl6", adm)
        emp = await db.loteamentos.find_one({"id": f"{P}emp"}, {"_id": 0})
        pl = await db.plantoes.find_one({"id": f"{P}pl6"}, {"_id": 0})
        chk("corrigir ponto (produto): localização do produto = onde o corretor estava, com histórico", emp["lat"] == round(sul(1000), 6) and cp["lat"] == emp["lat"]
            and (emp.get("historico_localizacao") or [{}])[-1].get("de") == [LAT, LNG] and "GPS de" in emp["historico_localizacao"][-1]["origem"], emp.get("historico_localizacao"))
        chk("corrigir ponto: presença confirmada", (pl.get("presenca") or {}).get("via") == "aprovada_gerente" and pl["presenca"]["motivo"] == "ponto do plantão corrigido pelo gerente", pl.get("presenca"))
        loc = await db.plantao_locais.find_one({"id": f"{P}LP"}, {"_id": 0})
        chk("corrigir ponto (produto): ponto antigo do local não é mexido", loc["lat"] == sul(5000))
        u = await plantao(7, f"{P}L")
        await marcar(7, u, lat=sul(2000), lng=LNG, precisao=5)
        await rpl.corrigir_ponto(f"{P}pl7", adm)
        loc = await db.plantao_locais.find_one({"id": f"{P}L"}, {"_id": 0})
        chk("corrigir ponto (avulso): grava no próprio local, com histórico", loc["lat"] == round(sul(2000), 6) and "Corrigiu o ponto" in (loc.get("historico") or [{}])[-1].get("descricao", ""), loc.get("historico"))
        u = await plantao(8, f"{P}L")
        try:
            await rpl.corrigir_ponto(f"{P}pl8", adm)
            chk("corrigir ponto sem tentativa com GPS: recusado", False, "corrigiu")
        except HTTPException as e:
            chk("corrigir ponto sem tentativa com GPS: recusado", e.status_code == 404, e.detail)
        # "Plantão fora do produto" (ação de rua): ponto próprio
        u = await plantao(9, f"{P}LPP")
        r, e = await marcar(9, u, lat=sul(20), lng=LNG, precisao=5)
        chk("plantão fora do produto: usa o ponto próprio", r and r["presenca"]["origem_coord"] == "local", e and e.detail)
        u = await plantao(10, f"{P}L0")
        n0 = len(ENV)
        r, e = await marcar(10, u)
        chk("produto sem localização: marca e avisa para coletar no produto", r and r["presenca"]["via"] == "sem_localizacao_cadastrada" and "roleta.local_sem_gps" in ENV[n0:], e and e.detail)
        # cadastro do local
        per = [RE.Periodo(nome="Manhã", inicio="08:00", fim="13:00", vagas=1)]
        d1 = await RE._local_doc(RE.LocalIn(nome=f"{P}x1", tipo="empreendimento", empreendimento_id=f"{P}emp", dias=[0], periodos=per, lat=-15.1, lng=-47.1))
        d2 = await RE._local_doc(RE.LocalIn(nome=f"{P}x2", tipo="empreendimento", empreendimento_id=f"{P}emp", dias=[0], periodos=per, lat=-15.1, lng=-47.1, ponto_proprio=True))
        d3 = await RE._local_doc(RE.LocalIn(nome=f"{P}x3", tipo="avulso", dias=[0], periodos=per, lat=-15.1, lng=-47.1))
        chk("cadastro: local do produto não grava ponto próprio; fora do produto e avulso gravam", d1["lat"] is None and not d1["ponto_proprio"] and d2["lat"] == -15.1 and d2["ponto_proprio"] and d3["lat"] == -15.1, (d1["lat"], d2["lat"], d3["lat"]))
        ls = {x["id"]: x for x in await RE.list_locais(adm)}
        chk("Escala → Locais mostra a localização do produto (só leitura)", ls[f"{P}LP"].get("ponto_produto", {}).get("lat") == round(sul(1000), 6) and "ponto_produto" not in ls[f"{P}LPP"], ls[f"{P}LP"].get("ponto_produto"))
        try:
            await RE.atualizar_localizacao(f"{P}LP", RE.LocalizacaoIn(lat=-15.0, lng=-47.0), adm)
            chk("local do produto: coleta de ponto próprio recusada", False, "aceitou")
        except HTTPException as e:
            chk("local do produto: coleta de ponto próprio recusada", e.status_code == 400 and "tela do produto" in e.detail, e.detail)
        lc = await RE.atualizar_localizacao(f"{P}LP", RE.LocalizacaoIn(raio_m=250), adm)
        chk("local do produto: raio continua editável", lc["raio_m"] == 250)
        # rota de localização / raio (local avulso)
        lc = await RE.atualizar_localizacao(f"{P}LA", RE.LocalizacaoIn(lat=-15.1234567, lng=-47.7654321, precisao=8.4), adm)
        chk("coletar localização de novo: grava (6 casas), precisão, quem e quando", lc["lat"] == -15.123457 and lc["lng"] == -47.765432 and lc["localizacao_precisao_m"] == 8 and lc["localizacao_por"] == adm["name"] and lc.get("localizacao_em"), lc)
        lc = await RE.atualizar_localizacao(f"{P}LA", RE.LocalizacaoIn(raio_m=99999), adm)
        chk("alterar raio: limite de 20 a 5000 m e histórico", lc["raio_m"] == 5000 and lc["lat"] == -15.123457 and len(lc.get("historico") or []) == 2 and "raio" in lc["historico"][-1]["descricao"], lc)
        for nome, body in (("só latitude", RE.LocalizacaoIn(lat=-15.0)), ("latitude inválida", RE.LocalizacaoIn(lat=-95.0, lng=-47.0)), ("nada para atualizar", RE.LocalizacaoIn())):
            try:
                await RE.atualizar_localizacao(f"{P}LA", body, adm)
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
