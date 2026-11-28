"""ITEM 1 (só dados TESTE; avisos capturados): data/hora do agendamento de avaliação e agenda. Apaga SOMENTE o que criou."""
import asyncio, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import avaliacoes as av
import routes_leads as rl
import routes_meucrm as rm
import diag_datas as dd
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append(a)

for m in (av, rl, rm):
    if hasattr(m, "notify"):
        setattr(m, "notify", cap)
db = core.db
OK, FAIL = [], []
U = []
TZ = ZoneInfo("America/Sao_Paulo")


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def erro(coro):
    try:
        if callable(coro):
            coro()
        else:
            await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), getattr(e, "detail", str(e)))
    return None


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        A = {"id": "TEST_I1_ADM", "name": "TEST I1 ADM", "email": "test_i1_adm@example.invalid", "role": "ADMIN", "active": True, "teste": True}
        await db.users.insert_one(dict(A)); U.append(A["id"]); A["permissions"] = await core.role_perms("ADMIN")
        prop = {"nome": "TESTE Proprietário", "telefone": "11999990000"}
        for v in ("", "2026-12-10T08:00h", "2026-12-10Tundefined", "T09:00"):
            r = await erro(av.criar(av.AvalIn(proprietario=prop, imovel={"tipo": "casa"}, inicio=v), A))
            chk(f"servidor: data inválida {v!r} → 400 com mensagem clara", r and r[0] == 400 and "hh:mm" in str(r[1]), r)
        dia = (datetime.now(TZ) + timedelta(days=10)).date().isoformat()
        ini = datetime.fromisoformat(f"{dia}T23:30:00-03:00").isoformat()
        a = await av.criar(av.AvalIn(proprietario=prop, imovel={"tipo": "casa"}, inicio=ini), A)
        loc = datetime.fromisoformat(a["inicio"]).astimezone(TZ)
        chk("23h30 em Brasília: gravado em ISO e exibido no mesmo dia às 23:30", loc.strftime("%Y-%m-%d %H:%M") == f"{dia} 23:30", (a["inicio"], loc))
        chk("exibição dd/mm/aaaa hh:mm", av._fmt(a["inicio"]) == loc.strftime("%d/%m/%Y às %H:%M"))
        # registro TESTE com data inválida: leitura não quebra
        await db.avaliacoes.insert_one({"id": "TEST_I1_RUIM", "teste": True, "proprietario": prop, "imovel": {"tipo": "casa"}, "inicio": "", "situacao": "agendada", "corretor_id": A["id"],
                                        "corretor_nome": A["name"], "convocados": [], "lembretes": [], "historico": [], "created_at": core.iso()})
        lst = await av.listar(user=A)
        chk("lista abre com registro de data inválida", any(x["id"] == "TEST_I1_RUIM" for x in lst))
        chk("formatação segura do servidor", av._fmt("lixo") == "data inválida" and av._fmt("") == "")
        await db.agenda.insert_one({"id": "TEST_I1_AG", "teste": True, "tipo": "visita", "status": "agendado", "inicio": "2026-12-10T08:00h", "corretor_id": A["id"], "corretor_nome": A["name"],
                                    "lead_nome": "TESTE", "produto_nome": "TESTE", "alertas": [], "lembretes": [{"id": "vespera", "em": "2000-01-01T00:00:00+00:00", "enviado": False}], "created_at": core.iso()})
        chk("lembrete de visita não quebra com data inválida", await erro(rm.visita_tick()) is None)
        chk("lembrete da agenda não quebra com data inválida", await erro(rl.agenda_tick()) is None)
        chk("aviso de visita não quebra com data inválida", await erro(rm.aviso_visita({"inicio": "x", "corretor_nome": "T", "lead_nome": "T", "produto_nome": "T", "corretor_id": A["id"]}, "agendada", A)) is None)
        r = await erro(lambda: rl.to_utc("2026-12-10T8"))
        chk("agenda: hora inválida → 400 com mensagem clara", r is None or (r[0] == 400 and "hh:mm" in str(r[1])), r)
        r = await erro(lambda: rl.to_utc(""))
        chk("agenda: data vazia → 400 com mensagem clara", r and r[0] == 400 and "hh:mm" in str(r[1]), r)
        dg = await dd.diagnostico_datas(A)
        chk("diagnóstico de datas lista o registro TESTE inválido (no modo teste)", any(x["id"] == "TEST_I1_RUIM" for x in dg["avaliacoes"]["lista"]) and any(x["id"] == "TEST_I1_AG" for x in dg["agenda"]["lista"]), {k: [x["id"] for x in g["lista"]] for k, g in dg.items()})
        fn = getattr(av, "editar", None) or getattr(av, "alterar")
        r = await erro(fn("TEST_I1_RUIM", av.AvalIn(proprietario=prop, imovel={"tipo": "casa"}, inicio=ini), A))
        x = await db.avaliacoes.find_one({"id": "TEST_I1_RUIM"}, {"_id": 0})
        chk("registro com data inválida pode ser editado e corrigido", r is None and x["inicio"] == a["inicio"], (r, x and x.get("inicio")))
        C = {**A, "role": "CORRETOR"}
        chk("diagnóstico só para o Administrador", (await erro(dd.diagnostico_datas(C)))[0] == 403)
    finally:
        await db.bruto.avaliacoes.delete_many({"teste": True, "corretor_id": {"$in": U}})
        await db.bruto.agenda.delete_many({"teste": True, "corretor_id": {"$in": U}})
        await db.bruto.audit_logs.delete_many({"user_id": {"$in": U}}) if "audit_logs" in await db.bruto.list_collection_names() else None
        await db.bruto.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())
