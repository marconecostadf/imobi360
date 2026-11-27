"""E2E (imobiliária de TESTE isolada; envios bloqueados): crítica do "LIGAR À ESCALA" (hoje ou futura). Caso real do Unique: somente leitura."""
import asyncio, os, sys
from datetime import datetime, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, roleta_escala as res
from routes_sdr import produtos
from fastapi import HTTPException

ENV = []


async def bloq(*a, **k):
    ENV.append(a[1] if len(a) > 1 else "")
for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "escala", "notif", "plantao")) and hasattr(m, "notify"):
        m.notify = bloq

db = core.db
TZ = ZoneInfo("America/Sao_Paulo")
TEN, P = "test_ligar_escala", "TEST_LE_"
HOJE = datetime.now(TZ).date()
OK, FAIL, LOG = [], [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


def d(n):
    return (HOJE + timedelta(days=n)).isoformat()


async def ligar(pid, locais, rid=None):
    body = SimpleNamespace(escala={"ativo": True, "locais": locais, "participantes": "todos"}, tipo="normal", produto_id=pid, confirmar_escala=True)
    adm = {"role": "ADMIN", "permissions": [], "name": "teste"}
    return await res.validar_montagem(body, adm, None)


async def main():
    tenant.definir(tenant.LUH)
    prods = {p["id"]: p["nome"] for p in await produtos()}
    uni = next(l for l in await db.plantao_locais.find({}, {"_id": 0}).to_list(50) if "UNIQUE" in l["nome"].upper())
    PID = uni["empreendimento_id"]
    # caso REAL (somente leitura): roleta do Unique × escalas reais do preview
    real = await res.verificar(PID, prods.get(PID), [])
    LOG.append(("REAL preview – Unique (somente leitura)", real["ok"], real["mensagem"], real.get("aviso_inicio")))
    tenant.definir(TEN)
    try:
        await db.loteamentos.insert_one({"id": PID, "nome": prods.get(PID), "parent_id": None})
        for lid, nome, pid in ((f"{P}uni", "UNIQUE", PID), (f"{P}uni2", "UNIQUE Stand 2", PID)):
            await db.plantao_locais.insert_one({"id": lid, "nome": nome, "empreendimento_id": pid, "ativo": True, "periodos": [], "dias": list(range(7))})

        async def esc(eid, ini, fim, st, locais=(f"{P}uni",), **x):
            await db.escalas.insert_one({"id": f"{P}{eid}", "nome": f"Escala {eid}", "status": st, "inicio": ini, "fim": fim, "local_ids": list(locais), **x})

        async def limpa():
            await db.escalas.delete_many({"id": {"$regex": f"^{P}"}})

        async def caso(nome, locais=None, deve=True, hoje=None, extra=None):
            try:
                v = await ligar(PID, locais or []) if not hoje else None
                if hoje:
                    v = {"verificacao": await res.verificar(PID, prods.get(PID), locais or [], hoje=hoje)}
                    if not v["verificacao"]["ok"]:
                        raise HTTPException(400, {"message": v["verificacao"]["mensagem"]})
                vv = v["verificacao"]
                LOG.append((nome, True, vv["mensagem"], vv.get("aviso_inicio")))
                chk(nome, deve, vv["mensagem"])
                if extra:
                    extra(vv)
            except HTTPException as e:
                msg = e.detail["message"] if isinstance(e.detail, dict) else e.detail
                LOG.append((nome, False, msg, None))
                chk(nome, not deve, msg)
                if extra and not deve:
                    extra({"mensagem": msg})

        await esc("hoje", d(-3), d(20), "publicada")
        await caso("1) publicada cobrindo hoje → aceita e mostra a vinculada", extra=lambda v: chk("   mostra produto/local/período", "Escala vinculada: Escala hoje" in v["mensagem"] and "UNIQUE" in v["mensagem"] and not v.get("aviso_inicio"), v))
        await limpa()
        await esc("semana", d(7), d(13), "publicada")
        await caso("2) publicada só semana que vem → liga com aviso de início", extra=lambda v: chk("   aviso 'A escala começa em dd/mm'", v.get("aviso_inicio") == f"A escala começa em {(HOJE + timedelta(days=7)).strftime('%d/%m')}; até lá a roleta não distribui pela escala", v))
        await limpa()
        await esc("rasc", d(0), d(30), "rascunho")
        await caso("3) só rascunho → bloqueia com mensagem detalhada", deve=False, extra=lambda v: chk("   mensagem detalhada", v["mensagem"].startswith(f"Não encontrei escala publicada para {prods.get(PID)} / UNIQUE, UNIQUE Stand 2 em {HOJE.strftime('%d/%m/%Y')}") and "Escalas encontradas:" in v["mensagem"] and "(rascunho)" in v["mensagem"], v))
        await limpa()
        await esc("pend", d(-1), d(30), "publicada", copia_id=f"{P}copia")
        await esc("copia", d(-1), d(30), "alteracao", origem_id=f"{P}pend")
        await caso("4) publicada com alterações pendentes → aceita", extra=lambda v: chk("   vincula a publicada (não a cópia)", "Escala pend" in v["mensagem"], v))
        await limpa()
        await esc("loc1", d(-2), d(10), "publicada", (f"{P}uni",))
        await esc("loc2", d(-2), d(10), "publicada", (f"{P}uni2",))
        await caso("5) dois locais, cada um com sua escala → aceita", locais=[f"{P}uni", f"{P}uni2"])
        await limpa()
        t22 = datetime.combine(HOJE, datetime.min.time()).replace(hour=22, tzinfo=TZ)
        chk("6) 22h BRT: data usada é a de Brasília (UTC já virou o dia)", t22.astimezone(ZoneInfo("UTC")).date() != HOJE and t22.date() == HOJE)
        await esc("amanha", d(1), d(30), "publicada")
        await caso("6) ligar às 22h com escala que começa amanhã → aceita com aviso (sem virar o dia)", hoje=t22.date(),
                   extra=lambda v: chk("   aviso de início = amanhã", (v.get("aviso_inicio") or "").startswith(f"A escala começa em {(HOJE + timedelta(days=1)).strftime('%d/%m')}"), v))
        await limpa()
        await esc("dez", "2026-12-01", "2026-12-31", "publicada")
        await caso("7) cópia do caso real: Unique 01/12–31/12 consultada em 26/11 → aceita", hoje=datetime(2026, 11, 26, 10, tzinfo=TZ).date(),
                   extra=lambda v: chk("   aviso 'A escala começa em 01/12'", v.get("aviso_inicio") == "A escala começa em 01/12; até lá a roleta não distribui pela escala", v))
        await limpa()
        await caso("8) nenhuma escala → bloqueia", deve=False)
        # rotina diária: escala futura não gera aviso "sem escala"
        await esc("fut", d(5), d(30), "publicada")
        await db.roletas.insert_one({"id": f"{P}rol", "nome": "TEST Roleta Unique", "produto_id": PID, "produto_nome": prods.get(PID), "tipo": "normal", "status": "ativa", "membros": [],
                                     "pos": 0, "historico": [], "escala": {"ativo": True, "locais": [], "participantes": "todos"}})
        n0 = len(ENV)
        await res.escala_tick()
        chk("rotina diária: escala futura não avisa 'sem escala'", not [x for x in ENV[n0:] if "sem escala" in x], ENV[n0:])
    finally:
        for c in ("loteamentos", "plantao_locais", "escalas", "roletas"):
            await db[c].delete_many({})  # só a imobiliária de TESTE
        tenant.definir(tenant.LUH)
    for n, ok, msg, ai in LOG:
        print(f"{n:<80} | {'ACEITA' if ok else 'BLOQUEIA'} | {msg}{' | ' + ai if ai else ''}")
    print("\nOK", len(OK))
    print("FALHAS", FAIL)
    print("envios bloqueados:", len(ENV))

asyncio.run(main())
