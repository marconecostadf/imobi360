import asyncio, sys, uuid
sys.path.insert(0, "/app/backend")
from fastapi import HTTPException
from core import db, iso
import lead_exclusao as le

def ok(c, m): print(("PASS " if c else "FAIL ") + m)
T = "TESTE-EXC-"
async def setup(com_venda):
    n = T + uuid.uuid4().hex[:6]
    lid, cid, pid, lot_id, cor = n + "-lead", n + "-cli", n + "-prop", n + "-lot", n + "-cor"
    await db.users.insert_one({"id": cor, "name": n + " CORRETOR", "role": "CORRETOR", "active": True, "email": cor + "@t.com"})
    await db.leads.insert_one({"id": lid, "nome": n, "telefone": "61999990000", "corretor_id": cor, "corretor_nome": n + " CORRETOR", "cliente_id": cid if com_venda else None,
                               "historico": [{"descricao": "a"}, {"descricao": "b"}], "produto": {"id": "x", "nome": "Botânico"}, "status": "atribuido", "created_at": iso()})
    await db.agenda.insert_one({"id": n + "-ag", "lead_id": lid, "status": "agendado", "corretor_id": cor, "inicio": "2026-12-01T13:00:00+00:00", "tipo": "visita"})
    await db.crm_followups.insert_many([{"id": n + f"-fu{i}", "lead_id": lid} for i in range(3)])
    await db.solicitacoes.insert_one({"id": n + "-sol", "lead_id": lid})
    await db.orcamentos.insert_one({"id": n + "-orc", "lead_id": lid})
    await db.orc_links.insert_one({"id": n + "-ol", "orcamento_id": n + "-orc"})
    await db.notifications.insert_one({"id": n + "-nt", "link": f"/leads?lead={lid}", "body": "orçamento aberto"})
    if com_venda:
        await db.people.insert_one({"id": cid, "nome": n + " CLIENTE", "lead_id": lid, "tipos": ["cliente"]})
        await db.lots.insert_one({"id": lot_id, "status": "vendido", "reserva_id": n + "-res", "quadra": "Q1", "lote": "9"})
        await db.reservas.insert_one({"id": n + "-res", "proposta_id": pid, "lote_id": lot_id})
        await db.propostas.insert_one({"id": pid, "numero": 9999, "cliente_id": cid, "venda": True, "status": "vendida", "reserva_id": n + "-res", "corretor_id": cor,
                                       "loteamento": {"nome": "Botânico"}, "lote": {"id": lot_id, "quadra": "Q1", "lote": "9", "valor_final": 150000}, "created_at": iso()})
        await db.fin_parcelas.insert_many([{"id": n + "-p1", "venda_id": pid, "status": "pago", "valor": 1000}, {"id": n + "-p2", "venda_id": pid, "status": "boleto_gerado", "valor": 1000, "asaas_id": "pay_inexistente_teste"}])
        await db.comissoes.insert_many([{"id": n + "-c1", "venda_id": pid, "status": "paga", "valor": 500, "pessoa_nome": "Corretor X", "funcao": "corretor"}, {"id": n + "-c2", "venda_id": pid, "status": "prevista", "valor": 300, "lote_id": n + "-lp"}])
        await db.lotes.insert_one({"id": n + "-lp", "comissao_ids": [n + "-c2", "outra"]})
    return n, lid, cid, pid, lot_id, cor

async def restos(n):
    out = {}
    for c in ("leads", "agenda", "crm_followups", "solicitacoes", "orcamentos", "orc_links", "notifications", "propostas", "fin_parcelas", "comissoes", "reservas"):
        k = await db[c].count_documents({"$or": [{"id": {"$regex": "^" + n}}, {"lead_id": {"$regex": "^" + n}}]})
        if k: out[c] = k
    return out

async def m():
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0})
    ger = {"id": "x", "role": "GERENTE", "name": "g"}
    n, lid, *_ = await setup(False)
    try: await le.preview(le.PreviewIn(lead_ids=[lid]), user=ger); ok(False, "gerente vê preview")
    except HTTPException as e: ok(e.status_code == 403, "gerente bloqueado (403)")
    pv = (await le.preview(le.PreviewIn(lead_ids=[lid]), user=adm))[0]
    ok(pv["contagem"]["agenda"] == 1 and pv["contagem"]["orcamentos"] == 1 and not pv["tem_venda"], f"preview simples: {pv['contagem']}")
    try: await le.excluir(le.ExcluirIn(lead_ids=[lid], motivo=""), user=adm); ok(False, "sem motivo")
    except HTTPException: ok(True, "motivo obrigatório")
    await le.excluir(le.ExcluirIn(lead_ids=[lid], motivo="Teste"), user=adm)
    ok(not await restos(n), f"nada órfão (simples) {await restos(n)}")
    nt = await db.notifications.find_one({"message": {"$regex": f"O lead {n} foi excluído.*visita de 01/12/2026 10:00"}})
    ok(bool(nt), "corretor avisado da visita cancelada")
    lg = await db.leads_excluidos.find_one({"lead_id": lid}, {"_id": 0})
    ok(lg and lg["apagados"]["agenda"] == 1 and lg["motivo"] == "Teste", f"log: {lg and lg['apagados']}")
    # com venda
    n2, lid2, cid, pid, lot_id, cor = await setup(True)
    pv = (await le.preview(le.PreviewIn(lead_ids=[lid2]), user=adm))[0]
    ok(pv["tem_venda"] and pv["comissoes"]["pagas_valor"] == 500 and pv["boletos"]["qtd"] == 2, f"preview venda: boletos {pv['boletos']} comissões {pv['comissoes']['qtd']} paga {pv['comissoes']['pagas_valor']}")
    try: await le.excluir(le.ExcluirIn(lead_ids=[lid2], motivo="Teste", excluir_cliente=False), user=adm); ok(False, "sem EXCLUIR")
    except HTTPException as e: ok(e.status_code == 400 and await db.propostas.count_documents({"id": pid}) == 1, "sem digitar EXCLUIR não prossegue e nada muda")
    await le.excluir(le.ExcluirIn(lead_ids=[lid2], motivo="Outro", motivo_texto="venda de teste", excluir_cliente=False, confirmacao="EXCLUIR"), user=adm)
    ok(not await restos(n2), f"venda: nada órfão {await restos(n2)}")
    ok((await db.lots.find_one({"id": lot_id}))["status"] == "disponivel", "lote voltou a Disponível")
    ok((await db.lotes.find_one({"id": n2 + "-lp"}))["comissao_ids"] == ["outra"], "comissão retirada do lote de pagamento")
    p = await db.people.find_one({"id": cid})
    ok(p and "lead_id" not in p, "cliente mantido (Não) e vínculo removido")
    lg = await db.leads_excluidos.find_one({"lead_id": lid2}, {"_id": 0})
    ok(lg["venda"]["propostas"][0]["valor"] == 150000 and lg["venda"]["falhas_asaas"], f"log venda + tentativa Asaas: cancelados {lg['venda']['boletos_cancelados_asaas']} falhas {len(lg['venda']['falhas_asaas'])}")
    ok(bool(await db.notifications.find_one({"message": {"$regex": f"A venda do lead {n2}"}})), "Financeiro/gerente/corretor avisados")
    # limpeza
    for x in (n, n2):
        for c in ("leads_excluidos", "users", "people", "lots", "lotes", "audit"):
            await db[c].delete_many({"$or": [{"id": {"$regex": "^" + x}}, {"lead_id": {"$regex": "^" + x}}, {"entity_id": {"$regex": "^" + x}}]})
        await db.notifications.delete_many({"message": {"$regex": x}}); await db.activities.delete_many({"message": {"$regex": x}})
    print("cleanup ok", await restos(n), await restos(n2))
asyncio.run(m())
