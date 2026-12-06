"""Regressão ORÇAMENTOS: exclusão automática LÓGICA (5 dias após vencer ou quando vira venda) – banco isolado."""
import os, sys
from datetime import timedelta
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, orc_limpeza as OL
import routes_comercial as rc
from fastapi import HTTPException

db = core.db
OK, FAIL = [], []
P = "TEST_ORCX_"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0}) or {"id": "TEST_REG_ADMIN", "name": "TEST Admin"}
    adm = {**adm, "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    d = lambda dias: core.iso(core.now() + timedelta(days=dias))  # noqa: E731
    base = {"corretor_id": adm["id"], "status": "valido", "historico": [], "created_at": core.iso(), "lote_id": None, "tabela_id": None, "loteamento_id": None}
    orcs = {"venc6": d(-6), "venc3": d(-3), "valido": d(5), "venc6_ajuste": d(-6), "venda": d(10), "venda_ajuste": d(10)}
    for k, v in orcs.items():
        await db.orcamentos.insert_one({**base, "id": P + k, "numero": k, "validade": v, "public_token": P + "tok_" + k})
    await db.propostas.insert_many([{"id": P + "p1", "orcamento_id": P + "venc6_ajuste", "status": "em_ajuste"},
                                    {"id": P + "p2", "orcamento_id": P + "venda", "status": "emitida", "venda": True},
                                    {"id": P + "p3", "orcamento_id": P + "venda_ajuste", "status": "emitida", "venda": True},
                                    {"id": P + "p4", "orcamento_id": P + "venda_ajuste", "status": "aguardando_aprovacao"}])
    r = await OL.limpar()
    st = {k: bool((await db.orcamentos.find_one({"id": P + k}, {"_id": 0, "excluido": 1}) or {}).get("excluido")) for k in orcs}
    chk("vencido há 6 dias: excluído", st["venc6"], st)
    chk("vencido há 3 dias: continua (prazo de 5 dias)", not st["venc3"], st)
    chk("válido: continua", not st["valido"], st)
    chk("vencido mas com proposta EM AJUSTE: continua", not st["venc6_ajuste"], st)
    chk("virou venda: excluído", st["venda"], st)
    chk("virou venda mas outra proposta em aprovação usa: continua", not st["venda_ajuste"], st)
    chk("contagem da 1ª execução: 1 vencido + 1 venda", r == {"vencidos": 1, "venda": 1}, r)
    chk("exclusão LÓGICA: registro continua no banco, com motivo e histórico", await db.orcamentos.count_documents({"id": {"$in": [P + k for k in orcs]}}) == 6
        and (await db.orcamentos.find_one({"id": P + "venc6"}, {"_id": 0}))["excluido_motivo"] == "vencido")
    ls = await rc.list_orc(adm)
    ids = {o["id"] for o in ls} if isinstance(ls, list) else {o["id"] for o in ls.get("itens", [])}
    chk("lista de orçamentos não mostra os excluídos", P + "venc6" not in ids and P + "venda" not in ids and P + "valido" in ids, sorted(i for i in ids if i.startswith(P)))
    try:
        await rc.orc_pdf_publico(P + "tok_venc6")
        chk("link/PDF público do excluído: indisponível", False)
    except HTTPException as e:
        chk("link/PDF público do excluído: indisponível", e.status_code in (404, 410), e.status_code)
    chk("2ª execução não repete", await OL.limpar() == {"vencidos": 0, "venda": 0})
    await db.orcamentos.delete_many({"id": {"$regex": f"^{P}"}})
    await db.propostas.delete_many({"id": {"$regex": f"^{P}"}})
    print("OK", len(OK))
    print("FALHAS", FAIL)
