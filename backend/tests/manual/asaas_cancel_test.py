import asyncio, sys, uuid
from datetime import date, timedelta
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv; load_dotenv("/app/backend/.env")
from core import db, iso
import lead_exclusao as le
from routes_financeiro import asaas

def ok(c, m): print(("PASS " if c else "FAIL ") + m)

async def m():
    n = "TESTE-ASAAS-" + uuid.uuid4().hex[:5]
    cust = await asaas("POST", "/customers", json={"name": n, "cpfCnpj": "52998224725"})
    pay = await asaas("POST", "/payments", json={"customer": cust["id"], "billingType": "BOLETO", "value": 10.0, "dueDate": (date.today() + timedelta(days=5)).isoformat(), "description": n})
    ok(pay.get("id") and pay.get("status") == "PENDING", f"cobrança sandbox criada {pay.get('id')} ({pay.get('status')})")
    lid, cid, pid = n + "-lead", n + "-cli", n + "-prop"
    await db.leads.insert_one({"id": lid, "nome": n, "telefone": "61999990000", "cliente_id": cid, "produto": {"id": "x", "nome": "X"}, "status": "convertido", "created_at": iso()})
    await db.people.insert_one({"id": cid, "nome": n, "lead_id": lid})
    await db.propostas.insert_one({"id": pid, "numero": 1, "cliente_id": cid, "venda": True, "loteamento": {"nome": "X"}, "lote": {"quadra": "1", "lote": "1", "valor_final": 10}})
    await db.fin_parcelas.insert_one({"id": n + "-p", "venda_id": pid, "status": "boleto_gerado", "valor": 10, "asaas_id": pay["id"]})
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0})
    await le.excluir(le.ExcluirIn(lead_ids=[lid], motivo="Teste", excluir_cliente=True, confirmacao="EXCLUIR"), user=adm)
    lg = await db.leads_excluidos.find_one({"lead_id": lid}, {"_id": 0})
    ok(lg["venda"]["boletos_cancelados_asaas"] == [pay["id"]] and not lg["venda"]["falhas_asaas"], f"boleto cancelado no Asaas pela exclusão: {lg['venda']['boletos_cancelados_asaas']}")
    try:
        p2 = await asaas("GET", f"/payments/{pay['id']}")
        ok(p2.get("deleted") is True, f"Asaas confirma a cobrança removida (deleted={p2.get('deleted')})")
    except Exception as e:
        ok("não encontrad" in str(getattr(e, "detail", e)).lower() or "404" in str(e), f"Asaas não encontra mais a cobrança ({getattr(e, 'detail', e)})")
    await asaas("DELETE", f"/customers/{cust['id']}")
    await db.leads_excluidos.delete_many({"lead_id": lid}); await db.audit.delete_many({"entity_id": lid})
    for c in ("notifications", "activities", "push_fila"):
        await db[c].delete_many({"$or": [{"message": {"$regex": n}}, {"link": {"$regex": n}}]})
    print("cleanup ok", await db.people.count_documents({"id": cid}), await db.propostas.count_documents({"id": pid}))
asyncio.run(m())
