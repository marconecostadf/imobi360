# Valor informado com o lote escolhido: salva, edita e vira proposta pelo mesmo valor. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/valor_informado_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import server, core, tenant, calc, clonar_acesso as ca, routes_comercial as rc, routes_propostas as rp  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


async def aviso(*a, **k):
    pass
rc.notify = aviso


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


async def main():
    await db.users.insert_many([{"id": "g1", "name": "g1", "role": "GERENTE", "active": True, "email": "g@x.com"}, {"id": "c1", "name": "c1", "role": "CORRETOR", "superior_id": "g1", "active": True, "email": "c@x.com"}])
    await db.loteamentos.insert_one({"id": "bot", "nome": "Botânico", "motor": "botanico", "organizacao": "Quadra", "regras": {**calc.DEFAULT_RULES["botanico"], "limite_desconto_corretor_pct": 2}})
    await db.lots.insert_one({"id": "L1", "loteamento_id": "bot", "quadra": "1", "lote": "1", "area": 250, "valor_tabela": 300000.0, "valor_final": 300000.0, "desconto_tabela": 0, "status": "disponivel"})
    await db.price_tables.insert_one({"id": "t1", "loteamento_id": "bot", "status": "publicada"})
    await db.people.insert_one({"id": "P1", "owner_id": "c1", "nome": "Cli", "tipo": "cliente", "tipos": ["cliente"]})
    u = await db.users.find_one({"id": "c1"}, {"_id": 0})
    c1 = {**u, "permissions": await ca.perms_efetivas(u)}
    corpo = lambda v: rc.OrcIn(cliente_id="P1", loteamento_id="bot", lote_id="L1", cenarios=[{"nome": "A", "params": {"entrada_tipo": "pct", "entrada_valor": 8, "valor_calculo": v}}])  # noqa: E731
    prop = lambda oid: rp._montar(rp.PropostaIn(orcamento_id=oid), c1)  # noqa: E731
    r = await rc.criar_orcamento(corpo(320000), c1)
    o = await db.orcamentos.find_one({"id": r["id"]})
    res = o["cenarios"][0]["resultado"]
    chk("salva com o lote e o valor informado", r["status"] == "valido" and o["lote_id"] == "L1" and not o["simulacao"] and res["valor_base"] == 320000, r)
    chk("linha VALOR DO LOTE do PDF com o valor informado", rc._simples(o, o["cenarios"][0])[0][1] == "R$ 320.000,00")
    m = await prop(r["id"])
    chk("proposta pelo mesmo valor", m["res"]["valor_final"] == res["valor_final"] and not [e for e in m["erros"] if "esconto" in e or "regras" in e], m["erros"])
    await rc.editar_orcamento(r["id"], corpo(280000), c1)
    o = await db.orcamentos.find_one({"id": r["id"]})
    chk("valor 20.000 abaixo vira pedido ao gerente", o["status"] == "aguardando_desconto" and o["desconto_pedido"]["valor"] == 20000 and o["desconto_pedido"]["valor_lote"] == 300000, o.get("desconto_pedido"))
    chk("histórico mostra o valor informado", "valor informado R$ 280.000,00 (lote R$ 300.000,00)" in str(o["historico"]), o["historico"])
    await db.orcamentos.update_one({"id": r["id"]}, {"$set": {"status": "valido"}})
    chk("aprovado: proposta segue", not [e for e in (await prop(r["id"]))["erros"] if "esconto" in e])
    await db.lots.update_one({"id": "L1"}, {"$set": {"valor_tabela": 330000.0, "valor_final": 330000.0}})
    chk("tabela subiu depois: diferença maior que a aprovada barra", any("esconto" in e for e in (await prop(r["id"]))["erros"]))
    print("OK", len(OK)); print("FALHAS", FAIL); sys.exit(1 if FAIL else 0)

asyncio.run(main())
