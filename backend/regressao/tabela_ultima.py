"""Regressão TABELAS: lote fora da tabela publicada sai do espelho (reservado fica até a reserva acabar, vendido conta nos
totais, nada é apagado, volta se reaparecer) e só a última tabela de cada produto fica guardada (banco isolado, avisos bloqueados)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant
import routes_comercial as rc
import routes_loteamentos as rl
from fastapi import HTTPException

OK, FAIL = [], []
APAGADOS = []


async def bloq(*a, **k):
    return None

rc.notify = rl.notify = bloq
core.wipe_object = lambda path: APAGADOS.append(path)
db = core.db
P = "TEST_TU_"
L = f"{P}lt"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def it(l, v=100000.0):
    return {"quadra": "1", "lote": l, "area": 250, "valor_tabela": v, "desconto_tabela": 0, "valor_final": v}


async def arquivo(n):
    fid = f"{P}f{n}"
    await db.files.insert_one({"id": fid, "storage_path": f"teste/{fid}", "is_deleted": False, "nome": f"TESTE tabela {n}.xlsx"})
    return [{"id": fid, "nome": f"TESTE tabela {n}.xlsx"}]


async def rascunho(adm, n, lotes):
    return await rl._criar_rascunho(await rl.get_lot(L), [it(x) for x in lotes], await arquivo(n), "xlsx", "", adm)


async def espelho(adm):
    return {x["lote"]: x for x in await rl.list_lots(L, adm)}


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0}) or {"id": "TEST_REG_ADMIN", "name": "TEST Admin", "role": "ADMIN"}
    adm = {**adm, "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    await db.loteamentos.insert_one({"id": L, "nome": "TEST Loteamento Tabelas", "parent_id": None, "regras": {}, "imobiliaria_id": "luh"})
    v1 = await rascunho(adm, 1, ["1", "2", "3", "4"])
    await rl.publicar(v1["id"], adm)
    lots = await espelho(adm)
    await db.lots.update_one({"id": lots["3"]["id"]}, {"$set": {"status": "reservado", "reserva_id": f"{P}res3"}})
    await db.reservas.insert_one({"id": f"{P}res3", "lote_id": lots["3"]["id"], "loteamento_id": L, "loteamento_nome": "TEST", "quadra": "1", "lote": "3",
                                  "corretor_id": adm["id"], "corretor_name": adm["name"], "tipo": "simples", "status": "ativa", "historico": [],
                                  "created_at": core.iso(), "expires_at": "2999-01-01T00:00:00"})
    await db.lots.update_one({"id": lots["4"]["id"]}, {"$set": {"status": "vendido"}})
    ids = {k: v["id"] for k, v in lots.items()}

    # item 2: importar de novo descarta o rascunho anterior (e o arquivo dele); a vigente fica
    v2 = await rascunho(adm, 2, ["1"])
    v3 = await rascunho(adm, 3, ["1"])
    tabs = {t["id"]: t["status"] for t in await db.price_tables.find({"loteamento_id": L}, {"_id": 0}).to_list(50)}
    chk("importar de novo: rascunho anterior excluído", v2["id"] not in tabs, tabs)
    chk("importar de novo: vigente e novo rascunho ficam", tabs.get(v1["id"]) == "publicada" and tabs.get(v3["id"]) == "rascunho", tabs)
    f2 = await db.files.find_one({"id": f"{P}f2"}, {"_id": 0})
    chk("arquivo do rascunho excluído apagado", f2["is_deleted"] and f"teste/{P}f2" in APAGADOS, f2)

    # item 1: publicar só com o lote 1
    await rl.publicar(v3["id"], adm)
    tabs = {t["id"]: t["status"] for t in await db.price_tables.find({"loteamento_id": L}, {"_id": 0}).to_list(50)}
    chk("publicar: versão que estava vigente excluída, só a nova fica", tabs == {v3["id"]: "publicada"}, tabs)
    chk("publicar: arquivo da versão antiga apagado", (await db.files.find_one({"id": f"{P}f1"}, {"_id": 0}))["is_deleted"])
    esp = await espelho(adm)
    chk("lote que não veio na tabela sai do espelho", "2" not in esp, list(esp))
    chk("reservado fora da tabela continua até a reserva acabar", esp.get("3", {}).get("status") == "reservado", list(esp))
    chk("vendido fora da tabela sai do espelho", "4" not in esp, list(esp))
    st = await rl.stats_for(L)
    chk("totais: vendido fora da tabela continua contando", st["vendido"] == 1 and st["disponivel"] == 1 and st["reservado"] == 1, st)
    chk("nada é apagado (lotes continuam no banco)", await db.lots.count_documents({"loteamento_id": L}) == 4)
    try:
        await rc.reservar(rc.ReservaIn(lote_id=ids["2"]), adm)
        chk("lote fora da tabela não pode ser reservado", False, "reservou")
    except HTTPException as e:
        chk("lote fora da tabela não pode ser reservado", e.status_code == 400, e.detail)
    await rc.cancelar(f"{P}res3", rc.MotivoIn(motivo="teste"), adm)
    esp = await espelho(adm)
    chk("reserva acabou: o lote fora da tabela sai do espelho", "3" not in esp, list(esp))

    # lote volta se reaparecer na tabela
    v4 = await rascunho(adm, 4, ["1", "2"])
    await rl.publicar(v4["id"], adm)
    esp = await espelho(adm)
    chk("lote volta ao espelho quando reaparece na tabela", esp.get("2", {}).get("status") == "disponivel", esp.get("2"))
    chk("só a última tabela do produto guardada", await db.price_tables.count_documents({"loteamento_id": L}) == 1)

    for c in ("lots", "price_tables", "reservas", "files"):
        await db[c].delete_many({"id": {"$regex": f"^{P}"}} if c != "lots" and c != "price_tables" else {"loteamento_id": L})
    await db.loteamentos.delete_one({"id": L})
    print("OK", len(OK))
    print("FALHAS", FAIL)
