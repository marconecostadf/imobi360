"""E2E (imobiliária de TESTE isolada): busca de cliente no kanban por nome/telefone, com a visibilidade do kanban."""
import asyncio, os, sys, time
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, kanban_colunas as kc

db = core.db
TEN, P = "test_kanban_busca", "TEST_KB_"
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def u(role, n, sup=None):
    uid = f"{P}{role}{n}"
    await db.users.insert_one({"id": uid, "name": uid, "email": f"{uid}@example.invalid", "role": role, "active": True, "superior_id": sup})
    return {"id": uid, "name": uid, "role": role, "permissions": await core.role_perms(role)}


async def lead(n, nome, tel, cor, **x):
    await db.leads.insert_one({"id": f"{P}L{n}", "nome": nome, "telefone": tel, "corretor_id": cor["id"], "crm_etapa": "novo", "status": "novo", "encerrado": None, "historico": [], "created_at": core.iso(), **x})


async def ids(q, user, corr=None):
    return {x["id"] for x in (await kc.buscar_cliente(q, corr, user))["leads"]}


async def main():
    tenant.definir(TEN)
    try:
        ger = await u("GERENTE", 1)
        c1, c2 = await u("CORRETOR", 1, ger["id"]), await u("CORRETOR", 2, ger["id"])
        await lead(1, "José da Silva Prado", "+5562999998888", c1, telefones=["+5561988887777"], apelido="Zé Prado")
        await lead(2, "Maria Souza", "+5562933334444", c2)
        for i in range(3, 2503):
            await db.leads.insert_one({"id": f"{P}M{i}", "nome": f"{P}Massa {i}", "telefone": f"+55629{i:08d}", "corretor_id": c1["id"], "crm_etapa": "novo", "status": "novo", "encerrado": None, "historico": [], "created_at": "2020-01-01"})
        L1, L2 = f"{P}L1", f"{P}L2"
        for q in ("jose silva", "silv", "José da Silva", "SILVA jose", "prado zé"):
            chk(f"nome '{q}' encontra", L1 in await ids(q, c1))
        chk("apelido 'ze prado'", L1 in await ids("ze prado", c1))
        for q in ("62999998888", "(62) 99999-8888", "+55 62 99999-8888", "99998888", "6299998888", "8888"):
            chk(f"telefone '{q}' encontra", L1 in await ids(q, c1))
        chk("segundo telefone '61 98888-7777'", L1 in await ids("61 98888-7777", c1))
        chk("corretor não encontra cliente de outro corretor", L2 not in await ids("maria", c1) and L2 in await ids("maria", c2))
        chk("gerente encontra os da equipe", {L1, L2} <= await ids("a", ger) | await ids("silva", ger) | await ids("souza", ger))
        chk("gerente com filtro de corretor", await ids("souza", ger, c1["id"]) == set())
        t = time.time()
        r = await kc.buscar_cliente("massa 2499", None, c1)
        dt = time.time() - t
        chk("2.500 cards: encontra lead não carregado (fora dos 3.000 mais recentes?)", any(x["id"] == f"{P}M2499" for x in r["leads"]), r["total"])
        chk(f"resposta rápida ({dt:.2f}s ≤ 1s)", dt <= 1, dt)
        b = (await kc.buscar_cliente("8888", None, c1))["leads"][0]["busca"]
        chk("destaque do telefone", b["campo"] == "telefone" and b["trecho"].endswith("8888"), b)
        chk("sem resultado", (await kc.buscar_cliente("xyzxyz", None, c1))["total"] == 0)
    finally:
        for c in ("leads", "users"):
            await db[c].delete_many({})
        tenant.definir(tenant.LUH)
    print("OK", len(OK)); [print("  ✓", o) for o in OK]
    print("FALHAS", FAIL)

asyncio.run(main())
