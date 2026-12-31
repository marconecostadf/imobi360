# Desconto especial do Unique: quem não é autorizado pede ao gerente; o gerente libera a pessoa da equipe dele. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/desconto_especial_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from fastapi import HTTPException
import server, core, tenant, calc, clonar_acesso as ca, routes_comercial as rc  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL, AV = [], [], []


async def aviso(*a, **k):
    AV.append((a, k))
rc.notify = aviso


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


async def erro(co):
    try:
        await co
    except HTTPException as e:
        return e.status_code


async def como(uid):
    u = await db.users.find_one({"id": uid}, {"_id": 0})
    return {**u, "permissions": await ca.perms_efetivas(u)}


async def main():
    D = core.DEFAULT_ROLE_PERMS
    chk("nenhum corretor, supervisor ou diretor nasce liberado", not any("desconto.especial" in D[r] for r in ("CORRETOR", "SUPERVISOR", "SDR", "DIRETOR")))
    U = lambda i, r, s=None: {"id": i, "name": i, "role": r, "superior_id": s, "active": True, "email": f"{i}@x.com"}  # noqa: E731
    await db.users.insert_many([U("g1", "GERENTE"), U("g2", "GERENTE"), U("s1", "SUPERVISOR", "g1"), U("c1", "CORRETOR", "s1"), U("c3", "CORRETOR", "g2")])
    await db.loteamentos.insert_one({"id": "uq", "nome": "Unique", "motor": "unique", "organizacao": "Quadra", "regras": calc.DEFAULT_RULES["unique"]})
    await db.people.insert_one({"id": "P1", "owner_id": "c1", "nome": "Cli", "tipo": "cliente", "tipos": ["cliente"]})

    async def salvar(v):
        p = {"entrada_tipo": "pct", "entrada_valor": 2, "entrada_parcelas": 2, "desconto_especial": True, "desconto_especial_tipo": "valor", "desconto_especial_valor": v}
        r = await rc.criar_orcamento(rc.OrcIn(cliente_id="P1", loteamento_id="uq", valor_simulacao=200000, cenarios=[rc.Cenario(nome=f"x{v}", params=p)]), await como("c1"))
        return await db.orcamentos.find_one({"id": r["id"]}, {"_id": 0})
    o = await salvar("5000")
    chk("não autorizado: vira pedido ao gerente", o["status"] == "aguardando_desconto" and "Desconto especial de R$ 5.000,00" in o["desconto_pedido"]["criticas"][0], o["status"])
    chk("o gerente recebe o aviso", len(AV) == 1 and AV[0][1]["extra_users"] == ["g1"], AV)
    lig = lambda uid, v, quem: ca.liberar_desconto_especial(uid, ca.AutorizarIn(ligado=v), quem)  # noqa: E731
    chk("gerente só mexe na própria equipe e não em si mesmo", await erro(lig("c3", True, await como("g1"))) == 403 and await erro(lig("g1", True, await como("g1"))) == 403)
    await lig("c1", True, await como("g1"))
    u = await como("c1")
    chk("liberado só no desconto especial", "desconto.especial" in u["permissions"] and "orcamento.autorizar" not in u["permissions"])
    AV.clear()
    o = await salvar("6000")
    chk("autorizado: salva liberada, sem pedido, com registro no histórico", o["status"] == "valido" and not o.get("desconto_pedido") and not AV and "Desconto especial de R$ 6.000,00" in o["historico"][0]["descricao"], (o["status"], o["historico"], AV))
    await lig("c1", False, await como("g1"))
    chk("desligado: volta a pedir", (await salvar("7000"))["status"] == "aguardando_desconto")
    print("OK", len(OK))
    print("FALHAS", FAIL)
    sys.exit(bool(FAIL))

asyncio.run(main())
