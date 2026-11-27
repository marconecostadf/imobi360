"""Dados de TESTE (Etapa 2): marca automática na sessão de teste, exclusão das listas/contagens/agregações reais, notificação só para usuários TESTE, apagar só marcados."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
from tenant import LUH

db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def main():
    tenant.definir(LUH)
    reais_antes = {c: await db.bruto[c].count_documents({}) for c in ("users", "leads", "pessoas", "roletas", "plantao_locais", "notifications")}
    tk = tenant.modo_teste.set(True)
    await db.leads.insert_one({"id": "TEST_DT_L1", "nome": "TEST DT Lead", "status": "novo"})
    await db.users.insert_one({"id": "TEST_DT_U1", "name": "TEST DT Corretor", "email": "test_dt_u1@example.invalid", "role": "CORRETOR", "active": True})
    tenant.modo_teste.reset(tk)
    raw = await db.bruto.leads.find_one({"id": "TEST_DT_L1"})
    chk("sessão de teste: registro nasce com teste=True", raw and raw.get("teste") is True, raw)
    chk("lista real (find) não mostra TESTE", not [x for x in await db.leads.find({}, {"_id": 0, "id": 1}).to_list(5000) if x["id"] == "TEST_DT_L1"])
    chk("contagem real não conta TESTE", await db.leads.count_documents({"id": "TEST_DT_L1"}) == 0)
    chk("agregação/relatório real não soma TESTE", not await db.leads.aggregate([{"$match": {"id": "TEST_DT_L1"}}]).to_list(5))
    chk("distinct real sem TESTE", "TEST_DT_L1" not in await db.leads.distinct("id"))
    chk("lista de usuários real sem usuário TESTE", "TEST_DT_U1" not in [u["id"] for u in await db.users.find({}, {"_id": 0, "id": 1}).to_list(5000)])
    chk("acesso direto por id continua (abrir o registro/login do usuário TESTE)", bool(await db.users.find_one({"email": "test_dt_u1@example.invalid"})))
    tv = tenant.ver_teste.set(True)
    chk("com 'mostrar dados de teste' aparece", await db.leads.count_documents({"id": "TEST_DT_L1"}) == 1)
    tenant.ver_teste.reset(tv)
    adm = await db.bruto.users.find_one({"role": "ADMIN", "imobiliaria_id": LUH}, {"_id": 0, "id": 1})
    n0 = await db.bruto.notifications.count_documents({"user_id": {"$in": [adm["id"], "TEST_DT_U1"]}, "event": "teste.dt"})
    tk = tenant.modo_teste.set(True)
    await core.notify("teste.dt", "TEST aviso", "TEST", extra_users=["TEST_DT_U1", adm["id"]], admins=False)
    tenant.modo_teste.reset(tk)
    ns = await db.bruto.notifications.find({"event": "teste.dt"}, {"_id": 0, "user_id": 1}).to_list(10)
    chk("sessão de teste não notifica usuário real (só o TESTE)", [n["user_id"] for n in ns] == ["TEST_DT_U1"] and n0 == 0, ns)
    tk = tenant.modo_teste.set(True)
    ok_mail, msg = await core.send_email(to="real@example.invalid", subject="TEST", html="x")
    tenant.modo_teste.reset(tk)
    chk("sessão de teste: e-mail real não sai", ok_mail is False and "TESTE" in msg, msg)
    chk("busca de UM por outro critério (ex.: escolher registro) ignora TESTE", not await db.leads.find_one({"nome": "TEST DT Lead"}))
    import dados_teste as dt
    u = {"id": adm["id"], "name": "TEST runner", "role": "ADMIN"}
    pv = await dt.apagar(dt.ApagarIn(colecoes=None, confirmar=False), u)
    chk("prévia lista só marcados (lead, usuário e a atividade gerada na sessão de teste)", {g["colecao"] for g in pv["previa"]} == {"leads", "users", "activities"} and pv["total"] == 3, pv)
    r = await dt.apagar(dt.ApagarIn(colecoes=None, confirmar=True), u)
    chk("apagar remove só os marcados", r["total"] == 3, r)
    await db.bruto.notifications.delete_many({"event": "teste.dt"})
    await db.bruto.dados_teste_log.delete_many({"por": "TEST runner"})
    await db.bruto.audit.delete_many({"user_name": "TEST runner"})
    reais = {c: await db.bruto[c].count_documents({}) for c in reais_antes}
    chk("dados reais intactos (contagens iguais)", reais == reais_antes, (reais_antes, reais))
    print("OK", len(OK)); print("FALHAS", FAIL)

if __name__ == "__main__":
    asyncio.run(main())
