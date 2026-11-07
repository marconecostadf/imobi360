import os, sys, json, asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
from motor.motor_asyncio import AsyncIOMotorClient
from calc import calcular, DEFAULT_RULES, COMMON_RULES

db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
DATA = "2026-11-06"


async def regras(motor):
    l = await db.loteamentos.find_one({"motor": motor}, {"_id": 0})
    r = dict(l["regras"])
    for k, v in {**COMMON_RULES, **DEFAULT_RULES[motor]}.items():
        r.setdefault(k, v)
    return l, r


def show(nome, res, plano):
    pl = next(x for x in res["planos"] if x["id"] == plano)
    e = res["entrada"]
    print(f"\n=== {nome} ===")
    for m in res["memoria"]:
        print("  ", m)
    print("   ->", {"urba": e.get("urba"), "desconto": res["desconto_total"], "valor_final": res["valor_final"], "comissao": e.get("comissao"),
                    "ato": e.get("ato"), "saldo": res["saldo"], "series": [(s["qtd"], s["valor"]) for s in pl["series"]], "erros": res["erros"]})


async def main():
    _, ru = await regras("unique")
    lot = lambda v: {"valor_tabela": v, "valor_final": v}
    base = {"data_base": DATA, "dia_vencimento": 25}
    show("Caso 1", calcular("unique", lot(299990), ru, {**base, "entrada_valor": 8, "prazo": 180}), "180")
    show("Caso 1-A", calcular("unique", lot(299990), ru, {**base, "entrada_valor": 8, "prazo": 180, "urba_avista": False}), "180")
    show("Caso 2", calcular("unique", lot(299990), ru, {**base, "entrada_valor": 10, "prazo": 180}), "180")
    show("Caso 3", calcular("unique", lot(210390), ru, {**base, "entrada_valor": 15, "entrada_parcelas": 2, "plano_facil": True}), "plano_facil")
    for motor in ("botanico", "reserva_vale"):
        l, r = await regras(motor)
        q = {"loteamento_id": l["id"]} if motor == "botanico" else {"loteamento_id": {"$in": [x["id"] async for x in db.loteamentos.find({"motor": motor, "id": {"$ne": l["id"]}})]}}
        lt = await db.lots.find_one({**q, "valor_tabela": {"$gt": 0}}, {"_id": 0}, sort=[("quadra", 1), ("lote", 1)])
        if not lt:
            continue
        ll = await db.loteamentos.find_one({"id": lt["loteamento_id"]}, {"_id": 0})
        rr = dict(ll["regras"]); [rr.setdefault(k, v) for k, v in {**COMMON_RULES, **DEFAULT_RULES[motor]}.items()]
        res = calcular(motor, lt, rr, {"data_base": DATA})
        print(f"\n=== {ll['nome']} Q{lt['quadra']} L{lt['lote']} ===")
        print("   ", json.dumps({"valor_final": res["valor_final"], "entrada": res["entrada"].get("total"), "saldo": res["saldo"],
                              "planos": [(p["id"], [(s["qtd"], s["valor"]) for s in p["series"]]) for p in res["planos"]]}, ensure_ascii=False))

asyncio.run(main())
