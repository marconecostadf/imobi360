import asyncio, sys, uuid
sys.path.insert(0, "/app/backend")
from core import db, iso
import routes_leads as rl, lead_reentrada as lr

UNI, BOT = "8ccbd960-8fcf-470c-a704-a48252529b7e", "99475aa1-0ad1-428f-8839-e565634a9fc1"
def ok(c, m): print(("PASS " if c else "FAIL ") + m)
T = "TESTE-REENT-"

async def m():
    n = T + uuid.uuid4().hex[:5]
    A, B, G = n + "-A", n + "-B", n + "-G"
    await db.users.insert_many([
        {"id": G, "name": n + " GER", "role": "GERENTE", "active": True, "email": G + "@t.com"},
        {"id": A, "name": n + " CORA", "role": "CORRETOR", "active": True, "superior_id": G, "produto": {"modo": "focado", "itens": [BOT]}, "email": A + "@t.com"},
        {"id": B, "name": n + " CORB", "role": "CORRETOR", "active": True, "superior_id": G, "produto": {"modo": "todos", "itens": []}, "email": B + "@t.com"}])
    rid = n + "-rol"
    await db.roletas.insert_one({"id": rid, "nome": n + " Roleta Unique", "tipo": "normal", "produto_id": UNI, "status": "ativa", "dias": [0,1,2,3,4,5,6], "hora_ini": "00:00", "hora_fim": "23:59",
                                 "membros": [{"user_id": A, "nome": "A"}, {"user_id": B, "nome": "B"}], "qtd_padrao": 1, "forma": "sequencial", "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "prazo_aceite_min": 15})
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0})
    adm["permissions"] = ["leads.gerenciar", "leads.distribuir", "leads.cadastrar"]
    async def lead(tel, cor, prod, **kw):
        lid = n + "-" + tel[-4:]
        await db.leads.insert_one({"id": lid, "nome": n + tel[-4:], "telefone": tel, "email": "", "corretor_id": cor, "corretor_nome": n + (" CORA" if cor == A else " CORB"), "status": "atribuido",
                                   "produto": {"id": prod, "nome": "Botânico" if prod == BOT else "Unique"}, "historico": [], "created_at": iso(), **kw})
        return lid
    async def entra(tel, prod):
        return await rl.create_lead(rl.LeadIn(nome="X", telefone=tel, produto_id=prod, origem="SITE"), user=adm)
    # 3.1 mesmo produto
    l1 = await lead("61900000001", A, BOT)
    r = await entra("61900000001", BOT)
    d = await db.leads.find_one({"id": l1})
    ok(r["reentrada"] and r["regra"] == "mesmo_produto" and d["reentrada"] and await db.leads.count_documents({"telefone": "61900000001"}) == 1, f"3.1 mesmo produto: não duplica, card vermelho ({r['regra']})")
    await db.leads.update_one({"id": l1}, {"$set": {"_x": 1}})
    from routes_meucrm import _set
    await _set(l1, adm, {"crm_etapa": "contato"}, "mov")
    ok((await db.leads.find_one({"id": l1})).get("reentrada") is None, "3.1 card volta ao normal após movimentar")
    # 3.2 sem agendamento
    l2 = await lead("61900000002", A, BOT)
    r = await entra("61900000002", UNI)
    d = await db.leads.find_one({"id": l2})
    ok(r["regra"] == "transferido" and (d.get("oferta") or {}).get("corretor_id") == B and d["produto"]["id"] == UNI and d["interesses_anteriores"][0]["id"] == BOT and "transferido" in (d.get("selo") or ""),
       f"3.2 transferido para B pela roleta do produto, produto → Unique, interesse anterior guardado ({(d.get('oferta') or {}).get('nome')})")
    ok((await db.roletas.find_one({"id": rid}))["volta"] == {}, "3.2 transferência não conta vez na rodada")
    # 3.2 com agendamento
    l3 = await lead("61900000003", A, BOT)
    await db.agenda.insert_one({"id": n + "-ag", "lead_id": l3, "status": "agendado", "inicio": "2099-01-01T13:00:00+00:00", "tipo": "visita", "corretor_id": A})
    r = await entra("61900000003", UNI)
    d = await db.leads.find_one({"id": l3})
    ok(r["regra"] == "transferencia_pendente" and d["corretor_id"] == A and d["transferencia_pendente"], "3.2 com visita: não transfere, transferência pendente")
    await lr.decidir(l3, lr.DecisaoIn(opcao="transferir_manter"), user={**adm, "role": "ADMIN"})
    d = await db.leads.find_one({"id": l3}); ag = await db.agenda.find_one({"id": n + "-ag"})
    ok((d.get("oferta") or {}).get("corretor_id") == B and ag["status"] == "agendado" and ag["corretor_id"] == B, "opção b: transfere e agendamento passa para B")
    # 3.3 vende os dois
    l4 = await lead("61900000004", B, BOT)
    r = await entra("61900000004", UNI)
    d = await db.leads.find_one({"id": l4})
    ok(r["regra"] == "vende_os_dois" and d["corretor_id"] == B and d["produto"]["id"] == UNI and d["reentrada"], "3.3 continua com B, produto atualizado e card vermelho")
    # 3.4 encerrado
    l5 = await lead("61900000005", A, BOT, encerrado={"motivo": "x"}, status="perdido")
    r = await entra("61900000005", UNI)
    d = await db.leads.find_one({"id": l5})
    ok(r["regra"] == "reativado" and d.get("selo") == "Lead reativado" and d.get("oferta"), f"3.4 reativado e distribuído ({(d.get('oferta') or {}).get('nome')})")
    # limpeza
    ids = [l1, l2, l3, l4, l5]
    for c, q in (("leads", {"id": {"$in": ids}}), ("agenda", {"lead_id": {"$in": ids}}), ("roletas", {"id": rid}), ("users", {"id": {"$in": [A, B, G]}}), ("audit", {"entity_id": {"$in": ids}})):
        await db[c].delete_many(q)
    for c in ("notifications", "activities", "push_fila"):
        await db[c].delete_many({"$or": [{"message": {"$regex": n}}, {"link": {"$regex": n}}]})
    print("cleanup ok")
asyncio.run(m())
