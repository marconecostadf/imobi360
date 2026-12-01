"""Regressão PREÇO DO MÊS: reserva com valor antigo que cai por prazo ou é cancelada volta com o preço da tabela publicada,
sem o marcador "antes R$ ..." no espelho (banco isolado, avisos bloqueados)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant
import routes_comercial as rc

OK, FAIL = [], []


async def bloq(*a, **k):
    return None

rc.notify = bloq
db = core.db
P = "TEST_PM_"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0}) or {"id": "TEST_REG_ADMIN", "name": "TEST Admin", "role": "ADMIN"}
    adm = {**adm, "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    it = lambda q, l, v: {"quadra": q, "lote": l, "area": 250, "valor_tabela": v, "desconto_tabela": 0, "valor_final": v}  # noqa: E731
    await db.price_tables.insert_many([
        {"id": f"{P}t1", "loteamento_id": f"{P}ltm", "status": "substituida", "published_at": "2026-11-01", "items": [it("1", "1", 100000.0), it("1", "2", 100000.0)]},
        {"id": f"{P}t2", "loteamento_id": f"{P}ltm", "status": "publicada", "published_at": "2026-12-01", "items": [it("1", "1", 110000.0), it("1", "2", 115000.0)]}])
    antigo = {"loteamento_id": f"{P}ltm", "area": 250, "valor_tabela": 100000.0, "desconto_tabela": 0, "valor_final": 100000.0, "tabela_id": f"{P}t1",
              "preco_anterior": 95000.0, "preco_tabela_id": f"{P}t2", "status": "reservado"}
    await db.lots.insert_many([{"id": f"{P}lot1", "quadra": "1", "lote": "1", "reserva_id": f"{P}res1", **antigo},
                               {"id": f"{P}lot2", "quadra": "1", "lote": "2", "reserva_id": f"{P}res2", **antigo}])
    base = {"loteamento_id": f"{P}ltm", "loteamento_nome": "TEST", "organizacao": "Quadra", "quadra": "1", "corretor_id": adm["id"], "corretor_name": adm["name"],
            "tipo": "simples", "status": "ativa", "historico": [], "created_at": core.iso()}
    await db.reservas.insert_many([{**base, "id": f"{P}res1", "lote_id": f"{P}lot1", "lote": "1", "expires_at": "2000-01-01T00:00:00"},
                                   {**base, "id": f"{P}res2", "lote_id": f"{P}lot2", "lote": "2", "expires_at": "2999-01-01T00:00:00"}])
    # reserva vencida: o mesmo passo do job de reservas
    await rc._liberar(await db.reservas.find_one({"id": f"{P}res1"}, {"_id": 0}))
    l1 = await db.lots.find_one({"id": f"{P}lot1"}, {"_id": 0})
    chk("reserva caiu por prazo: lote Disponível com o preço do mês", l1["status"] == "disponivel" and l1["valor_final"] == 110000.0 and l1["tabela_id"] == f"{P}t2", l1)
    chk("reserva caiu por prazo: sem 'antes R$' no espelho", "preco_anterior" not in l1 and "preco_tabela_id" not in l1, l1)
    await rc.cancelar(f"{P}res2", rc.MotivoIn(motivo="teste"), adm)
    l2 = await db.lots.find_one({"id": f"{P}lot2"}, {"_id": 0})
    chk("reserva cancelada: lote Disponível com o preço do mês", l2["status"] == "disponivel" and l2["valor_final"] == 115000.0, l2)
    chk("reserva cancelada: sem 'antes R$' no espelho", "preco_anterior" not in l2, l2)
    await db.price_tables.delete_many({"id": {"$in": [f"{P}t1", f"{P}t2"]}})
    await db.lots.delete_many({"id": {"$in": [f"{P}lot1", f"{P}lot2"]}})
    await db.reservas.delete_many({"id": {"$in": [f"{P}res1", f"{P}res2"]}})
    print("OK", len(OK))
    print("FALHAS", FAIL)
