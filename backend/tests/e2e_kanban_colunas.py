"""E2E (imobiliária de TESTE isolada; envios bloqueados): ordem pessoal do kanban e APAGAR COLUNA."""
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, kanban_colunas as kc
from routes_meucrm import crm_cfg
from fastapi import HTTPException

db = core.db
TEN, P = "test_kanban_col", "TEST_KC_"
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def u(role, n):
    uid = f"{P}{role}{n}"
    await db.users.insert_one({"id": uid, "name": f"{P}{role}{n}", "email": f"{uid}@example.invalid", "role": role, "active": True})
    return {"id": uid, "name": f"{P}{role}{n}", "role": role, "permissions": await core.role_perms(role)}


async def main():
    tenant.definir(TEN)
    try:
        base = (await crm_cfg())["colunas"]
        cols = base + [{"id": "tst_col", "nome": "TEST Coluna extra"}, {"id": "tst_vazia", "nome": "TEST Vazia"}]
        await db.settings.update_one({"id": "crm_cfg"}, {"$set": {"colunas": cols}}, upsert=True)
        c1, c2 = await u("CORRETOR", 1), await u("CORRETOR", 2)
        ga, sup, ger, dire, adm = await u("GERENTE_ADM", 1), await u("SUPERVISOR", 1), await u("GERENTE", 1), await u("DIRETOR", 1), await u("ADMIN", 1)
        for i, cor in enumerate((c1, c2, c1)):
            await db.leads.insert_one({"id": f"{P}lead{i}", "nome": f"{P}L{i}", "corretor_id": cor["id"], "crm_etapa": "tst_col", "historico": [], "status": "novo"})
        # ordem pessoal
        ordem = [c["id"] for c in reversed(cols)]
        await kc.salvar_ordem(kc.OrdemIn(ordem=ordem), c1)
        chk("ordem pessoal salva no corretor 1", (await kc.minha_ordem(c1))["ordem"] == ordem)
        chk("corretor 2 não é afetado", (await kc.minha_ordem(c2))["ordem"] == [])
        chk("colunas cadastradas inalteradas", [c["id"] for c in (await crm_cfg())["colunas"]] == [c["id"] for c in cols])
        chk("leads inalterados ao reordenar", await db.leads.count_documents({"crm_etapa": "tst_col"}) == 3)
        await kc.salvar_ordem(kc.OrdemIn(ordem=[]), c1)
        chk("restaurar ordem padrão", (await kc.minha_ordem(c1))["ordem"] == [])
        await kc.salvar_ordem(kc.OrdemIn(ordem=ordem), c1)
        # permissão de apagar
        for x, pode in ((c1, False), (sup, False), (ger, False), (ga, True), (dire, True), (adm, True)):
            chk(f"apagar coluna: {x['role']} {'tem' if pode else 'não tem'} a opção", ("crm.colunas_apagar" in x["permissions"]) == pode or x["role"] == "ADMIN" and pode)
        # protegidas
        for cid in [c["id"] for c in base]:
            pv = await kc.previa(cid, ga)
            if cid in ("novo", "vendido", "proposta") or any(w in pv["nome"].lower() for w in ("descart", "perdid", "encerr", "vend", "convert", "proposta")):
                try:
                    await kc.apagar(cid, kc.ApagarIn(destino="tst_vazia", confirmar=True), ga)
                    chk(f"protegida {pv['nome']} não apaga", False)
                except HTTPException as e:
                    chk(f"protegida {pv['nome']} não apaga, com motivo", e.status_code == 400 and "não pode ser apagada" in e.detail, e.detail)
        # com leads → exige destino e confirmação
        pv = await kc.previa("tst_col", ga)
        chk("prévia mostra quantidade de leads (todos os corretores)", pv["leads"] == 3 and not pv["motivo_protegida"], pv)
        try:
            await kc.apagar("tst_col", kc.ApagarIn(), ga)
            chk("sem destino → recusa", False)
        except HTTPException as e:
            chk("sem destino → recusa", e.status_code == 400 and "destino" in e.detail, e.detail)
        try:
            await kc.apagar("tst_col", kc.ApagarIn(destino="tst_vazia"), ga)
            chk("pede confirmação", False)
        except HTTPException as e:
            chk("pede confirmação com texto", e.status_code == 409 and e.detail["message"] == "Apagar a coluna TEST Coluna extra? 3 leads serão movidos para TEST Vazia. Essa coluna deixa de aparecer para todos os usuários.", e.detail)
        r = await kc.apagar("tst_col", kc.ApagarIn(destino="tst_vazia", confirmar=True), ga)
        chk("apagou e moveu 3", r["movidos"] == 3)
        lds = await db.leads.find({"id": {"$regex": f"^{P}"}}, {"_id": 0}).to_list(10)
        chk("leads na coluna destino com histórico", all(x["crm_etapa"] == "tst_vazia" and any("Movido de TEST Coluna extra para TEST Vazia por exclusão da coluna" in str(h) for h in x["historico"]) for x in lds), lds[0]["historico"])
        cfg = await crm_cfg()
        chk("coluna sumiu para todos", "tst_col" not in [c["id"] for c in cfg["colunas"]])
        chk("removida da ordem pessoal", "tst_col" not in (await kc.minha_ordem(c1))["ordem"])
        chk("registro com nome da coluna apagada", any(x["nome"] == "TEST Coluna extra" and x["leads_movidos"] == 3 and x["por"] == ga["name"] for x in cfg.get("colunas_apagadas", [])))
        chk("log de auditoria", await db.audit.count_documents({"action": "crm.coluna_apagada"}) >= 1)
    finally:
        for c in ("leads", "users", "settings", "audit"):
            await db[c].delete_many({})
        tenant.definir(tenant.LUH)
    print("OK", len(OK)); [print("  ✓", o) for o in OK]
    print("FALHAS", FAIL)

asyncio.run(main())
