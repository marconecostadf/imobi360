"""Regressão RESERVA: "Marcar vendido" só com proposta emitida (banco isolado, avisos bloqueados)."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant
import routes_comercial as rc
from fastapi import HTTPException

OK, FAIL = [], []


async def bloq(*a, **k):
    return None

rc.notify = bloq
import routes_propostas as _rp
_rp.notify = bloq
db = core.db
P = "TEST_RV_"


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def main():
    tenant.definir(tenant.LUH)
    adm = await db.users.find_one({"email": os.environ["ADMIN_EMAIL"]}, {"_id": 0}) or {"id": "TEST_REG_ADMIN", "name": "TEST Admin", "role": "ADMIN"}
    adm = {**adm, "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    await db.lots.insert_one({"id": f"{P}lot", "loteamento_id": f"{P}ltm", "quadra": "1", "lote": "1", "status": "reservado", "reserva_id": f"{P}res"})
    await db.reservas.insert_one({"id": f"{P}res", "lote_id": f"{P}lot", "loteamento_id": f"{P}ltm", "loteamento_nome": "TEST", "organizacao": "Quadra", "quadra": "1", "lote": "1",
                                  "corretor_id": adm["id"], "corretor_name": adm["name"], "tipo": "simples", "status": "ativa", "expires_at": core.iso(), "historico": [], "created_at": core.iso()})

    async def vender():
        try:
            await rc.vender(f"{P}res", adm)
            return None
        except HTTPException as e:
            return e
    e = await vender()
    chk("sem proposta: 'Marcar vendido' bloqueado com mensagem", e and e.status_code == 400 and "proposta" in e.detail, e)
    await db.propostas.insert_one({"id": f"{P}prop", "numero": 9999, "reserva_id": f"{P}res", "status": "aguardando_aprovacao", "created_at": core.iso()})
    e = await vender()
    chk("proposta ainda em aprovação: continua bloqueado", e and e.status_code == 400, e)
    ls = await rc.list_reservas("ativa", adm)
    r = next((x for x in ls if x["id"] == f"{P}res"), {})
    chk("lista de reservas traz a proposta da reserva (botão no card)", (r.get("proposta") or {}).get("numero") == 9999, r.get("proposta"))
    await db.propostas.update_one({"id": f"{P}prop"}, {"$set": {"status": "emitida"}})
    e = await vender()
    lot = await db.lots.find_one({"id": f"{P}lot"}, {"_id": 0})
    chk("proposta emitida: marca vendido e o lote fica Vendido", e is None and lot["status"] == "vendido", e)
    # ---- item 5: cancelar lote reservado/vendido pelo espelho ----
    import routes_financeiro as rf
    DEL = []

    async def asaas_fake(metodo, path, *a, **k):
        DEL.append((metodo, path))
        return {}
    rf.asaas = asaas_fake
    ger = {"id": f"{P}ger", "name": "TEST Gerente", "role": "GERENTE", "permissions": core.DEFAULT_ROLE_PERMS["GERENTE"]}
    cor = {"id": f"{P}cor", "name": "TEST Corretor", "role": "CORRETOR", "permissions": core.DEFAULT_ROLE_PERMS["CORRETOR"]}

    async def canc(lid, u, motivo="cliente desistiu", conf=False):
        try:
            return await rc.cancelar_lote(lid, rc.CancelarLoteIn(motivo=motivo, confirmar_boletos=conf), u)
        except HTTPException as e:
            return e
    chk("cancelar pelo espelho: corretor não pode", getattr(await canc(f"{P}lot", cor), "status_code", 0) == 403)
    chk("cancelar pelo espelho: motivo obrigatório", getattr(await canc(f"{P}lot", ger, ""), "status_code", 0) == 400)
    # vendido com proposta emitida, boleto aberto e comissão prevista
    await db.propostas.update_one({"id": f"{P}prop"}, {"$set": {"lote": {"id": f"{P}lot"}, "corretor_id": cor["id"], "historico": []}})
    await db.fin_parcelas.insert_one({"id": f"{P}parc", "venda_id": f"{P}prop", "grupo": "imobiliaria", "n": 1, "qtd": 1, "valor": 100.0, "status": "boleto_gerado", "asaas_id": "pay_TEST", "historico": []})
    await db.comissoes.insert_one({"id": f"{P}com", "venda_id": f"{P}prop", "status": "prevista", "valor": 10.0, "historico": []})
    e = await canc(f"{P}lot", ger)
    chk("boleto não pago: pede confirmação antes (409)", getattr(e, "status_code", 0) == 409 and not DEL, e)
    r = await canc(f"{P}lot", ger, conf=True)
    lot = await db.lots.find_one({"id": f"{P}lot"}, {"_id": 0})
    pr = await db.propostas.find_one({"id": f"{P}prop"}, {"_id": 0})
    com = await db.comissoes.find_one({"id": f"{P}com"}, {"_id": 0})
    chk("venda cancelada: proposta Cancelada com motivo e lote Disponível", isinstance(r, dict) and pr["status"] == "cancelada" and pr["motivo_cancelamento"] == "cliente desistiu" and lot["status"] == "disponivel" and not lot.get("reserva_id"), (r, pr.get("status"), lot.get("status")))
    chk("boleto cancelado no Asaas só após confirmação", DEL == [("DELETE", "/payments/pay_TEST")], DEL)
    chk("comissão NÃO apagada nem cancelada: 'venda cancelada – revisar'", com and com["status"] == "prevista" and com.get("revisar") == "venda cancelada – revisar", com)
    chk("reserva encerrada e histórico no lote", (await db.reservas.find_one({"id": f"{P}res"}, {"_id": 0}))["status"] == "cancelada" and lot.get("historico"))
    # reservado sem proposta
    await db.lots.insert_one({"id": f"{P}lot2", "loteamento_id": f"{P}ltm", "quadra": "1", "lote": "2", "status": "reservado", "reserva_id": f"{P}res2"})
    await db.reservas.insert_one({"id": f"{P}res2", "lote_id": f"{P}lot2", "status": "ativa", "corretor_id": cor["id"], "historico": []})
    r = await canc(f"{P}lot2", ger)
    chk("reserva sem proposta: reserva cancelada e lote Disponível", isinstance(r, dict) and (await db.reservas.find_one({"id": f"{P}res2"}, {"_id": 0}))["status"] == "cancelada"
        and (await db.lots.find_one({"id": f"{P}lot2"}, {"_id": 0}))["status"] == "disponivel", r)
    # proposta Aprovada pela loteadora: só o Administrador
    await db.lots.update_one({"id": f"{P}lot2"}, {"$set": {"status": "vendido", "reserva_id": f"{P}res2"}})
    await db.reservas.update_one({"id": f"{P}res2"}, {"$set": {"status": "vendida"}})
    await db.propostas.insert_one({"id": f"{P}prop2", "numero": 9998, "reserva_id": f"{P}res2", "status": "aprovada", "lote": {"id": f"{P}lot2"}, "corretor_id": cor["id"], "historico": [], "created_at": core.iso()})
    chk("Aprovada pela loteadora: gerente não pode", getattr(await canc(f"{P}lot2", ger), "status_code", 0) == 403)
    r = await canc(f"{P}lot2", adm)
    chk("Aprovada pela loteadora: Administrador cancela", isinstance(r, dict) and (await db.propostas.find_one({"id": f"{P}prop2"}, {"_id": 0}))["status"] == "cancelada", r)
    chk("lote disponível não tem o que cancelar", getattr(await canc(f"{P}lot2", adm), "status_code", 0) == 400)
    await db.lots.delete_many({"id": f"{P}lot2"})
    await db.reservas.delete_many({"id": f"{P}res2"})
    await db.propostas.delete_many({"id": f"{P}prop2"})
    await db.fin_parcelas.delete_many({"id": f"{P}parc"})
    await db.comissoes.delete_many({"id": f"{P}com"})
    await db.lots.delete_many({"id": f"{P}lot"})
    await db.reservas.delete_many({"id": f"{P}res"})
    await db.propostas.delete_many({"id": f"{P}prop"})
    print("OK", len(OK))
    print("FALHAS", FAIL)
