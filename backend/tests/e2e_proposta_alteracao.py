"""PROPOSTA – alterar/versões/excluir/cancelar (só dados TESTE; Asaas, e-mails e avisos SIMULADOS/capturados). Apaga SOMENTE o que criou."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import routes_propostas as rp
import routes_financeiro as rf
import proposta_alteracao as pa
from tenant import LUH

NOT, ASAAS = [], []


async def cap(*a, **k):
    NOT.append((a, k))


async def asaas_fake(method, path, **kw):
    ASAAS.append((method, path))
    return {}


async def docs_fake(p):
    return [(f"Proposta {p['numero']}.pdf", b"%PDF-1.4 TESTE")]


async def store_fake(data, name, ct, folder, owner):
    return {"id": "TESTFILE-" + core.new_id()}


async def nada(*a, **k):
    return None

for m in (rp, pa, rf, core):
    if hasattr(m, "notify"):
        m.notify = cap
rf.asaas = asaas_fake
rp._docs, rp.store_file, rp._enviar = docs_fake, store_fake, nada
db = core.db
OK, FAIL = [], []
U, LOTS, PROPS, PEOPLE = [], [], [], []
BOT, UNI = "99475aa1-0ad1-428f-8839-e565634a9fc1", "8ccbd960-8fcf-470c-a704-a48252529b7e"


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return (getattr(e, "status_code", None), getattr(e, "detail", str(e)))
    return None


async def usuario(uid, role, sup=None):
    u = {"id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "superior_id": sup}
    await db.users.insert_one(dict(u)); U.append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def lote_teste(lid, n):
    base = await db.bruto.lots.find_one({"loteamento_id": lid, "status": "disponivel"}, {"_id": 0})
    x = {**base, "id": f"TEST_PA_LOT_{n}", "quadra": "TT", "lote": str(n), "status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}
    x.pop("imobiliaria_id", None)
    await db.lots.insert_one(dict(x)); LOTS.append(x["id"])
    return x


async def proposta(C, G, lid, lot, cli, params):
    m = await rp._montar(rp.PropostaIn(cliente_id=cli["id"], loteamento_id=lid, lote_id=lot["id"], params=params), C)
    assert not m["erros"], m["erros"]
    l, lt = m["l"], m["lot"]
    pid, rid = "TEST_PA_" + core.new_id()[:8], core.new_id()
    p = {"id": pid, "numero": await core.proximo_numero("propostas"), "status": "aguardando_aprovacao", "cliente_id": cli["id"], "cliente": m["cli"],
         "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao", "proprietaria", "loteadora", "endereco")},
         "lote": {k: lt.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")}, "params": m["params"], "plano_id": m["plano_id"], "resultado": m["res"],
         "observacoes": "", "corretor_id": C["id"], "corretor": {"id": C["id"], "name": C["name"]}, "gerente": {"id": G["id"], "name": G["name"]}, "empresa": {},
         "assinaturas": [{"papel": "adquirente", "rotulo": "Adquirente", "nome": cli["nome"], "token": core.new_id()}], "envios": [], "created_at": core.iso(), "venda": False,
         "docs_pendentes": [], "historico": [], "documentos": [], "reserva_id": rid}
    await db.lots.update_one({"id": lt["id"]}, {"$set": {"status": "reservado", "reserva_id": rid, "reserva_tipo": "aprovacao", "reserva_corretor_id": C["id"]}})
    await db.reservas.insert_one({"id": rid, "lote_id": lt["id"], "loteamento_id": lid, "quadra": lt["quadra"], "lote": lt["lote"], "corretor_id": C["id"], "cliente_id": cli["id"],
                                  "tipo": "aprovacao", "status": "ativa", "proposta_id": pid, "created_at": core.iso(), "historico": []})
    await db.propostas.insert_one(dict(p)); PROPS.append(pid)
    return pid


async def get(pid):
    return await db.propostas.find_one({"id": pid}, {"_id": 0})


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        A = await usuario("TEST_PA_ADM", "ADMIN")
        G = await usuario("TEST_PA_GER", "GERENTE")
        C = await usuario("TEST_PA_COR", "CORRETOR", G["id"])
        C2 = await usuario("TEST_PA_COR2", "CORRETOR", G["id"])
        cli = {"id": "TEST_PA_CLI", "nome": "TESTE CLIENTE PROPOSTA", "owner_id": C["id"], "doc_numero": "00000000191", "data_nascimento": "1990-01-01", "historico": []}
        await db.people.insert_one(dict(cli)); PEOPLE.append(cli["id"])
        l1, l2, l3, lu = await lote_teste(BOT, 1), await lote_teste(BOT, 2), await lote_teste(BOT, 3), await lote_teste(UNI, 4)
        base = {"entrada_tipo": "pct", "entrada_valor": "8"}
        # ---- 1) proposta aprovada pela loteadora → Editar entrada com motivo → volta para aprovação, v2
        pid = await proposta(C, G, BOT, l1, cli, base)
        await rp.decisao(pid, rp.DecisaoIn(acao="aprovar"), G)
        p = await get(pid)
        chk("aprovação do gerente gera parcelas e documentos (emitida)", p["status"] == "emitida" and p["documentos"] and await db.fin_parcelas.count_documents({"venda_id": pid}))
        pcs = await db.fin_parcelas.find({"venda_id": pid, "grupo": "imobiliaria"}, {"_id": 0}).sort("n", 1).to_list(50)
        await db.fin_parcelas.update_one({"id": pcs[0]["id"]}, {"$set": {"status": "pago", "pago_em": core.iso()}})
        if len(pcs) > 1:
            await db.fin_parcelas.update_one({"id": pcs[1]["id"]}, {"$set": {"status": "boleto_gerado", "asaas_id": "TEST_PAY_1"}})
        valor_pago = pcs[0]["valor"]
        await rp.aprovar(pid, G)
        chk("aprovada pela loteadora → lote vendido", (await get(pid))["status"] == "aprovada" and (await db.lots.find_one({"id": l1["id"]}))["status"] == "vendido")
        r = await erro(pa.alterar(pid, pa.AlterarIn(motivo="TEST", params={"entrada_valor": "10"}), G))
        chk("aprovada pela loteadora: gerente bloqueado ('somente pelo Administrador')", r and r[0] == 400 and "Administrador" in str(r[1]), r)
        chk("aprovada pela loteadora: corretor bloqueado", (await erro(pa.alterar(pid, pa.AlterarIn(motivo="TEST", params={"entrada_valor": "10"}), C)))[0] == 400)
        chk("editar sem motivo → não permite", (await erro(pa.alterar(pid, pa.AlterarIn(motivo=" ", params={"entrada_valor": "10"}), A)))[0] == 400)
        pv = await pa.alterar(pid, pa.AlterarIn(motivo="cliente aumentou a entrada", params={"entrada_valor": "10"}, previa=True), A)
        chk("prévia: lista boleto não pago (cancelar e gerar novamente) e valor pago", (len(pcs) < 2 or pv["cobrancas"]["abertos"]) and pv["cobrancas"]["valor_pago"] == valor_pago, pv["cobrancas"])
        ref = await rp._montar(rp.PropostaIn(cliente_id=cli["id"], loteamento_id=BOT, lote_id=l1["id"], params={**p["params"], "entrada_valor": "10"}), A, reenvio=True, propria=p)
        chk("cálculo da nova versão = regras atuais (Botânico)", pv["resultado"]["valor_final"] == ref["res"]["valor_final"] and pv["resultado"]["entrada"]["total"] == ref["res"]["entrada"]["total"] and pv["resultado"]["saldo"] == ref["res"]["saldo"])
        NOT.clear(); ASAAS.clear()
        r = await pa.alterar(pid, pa.AlterarIn(motivo="cliente aumentou a entrada", motivo_tipo="valor de entrada", params={"entrada_valor": "10"}), A)
        p = await get(pid)
        chk("alterada → volta para 'Aguardando aprovação', versão v2", p["status"] == "aguardando_aprovacao" and p["versao"] == 2 and r["versao"] == 2)
        chk("comparação antes × depois com a entrada", any(d["campo"] == "Entrada (total)" for d in p["alteracoes"][-1]["diff"]) and p["alteracoes"][-1]["usuario"] == A["name"] and p["alteracoes"][-1]["motivo"])
        chk("PDF da versão anterior marcado 'SUBSTITUÍDO – versão 1'", p["versoes"][0]["documentos"] and all(d["substituido"] == "SUBSTITUÍDO – versão 1" for d in p["versoes"][0]["documentos"]) and p["documentos"] == [])
        chk("aviso ao Gerente/Diretor/responsável e ao corretor", any("foi ALTERADA por" in a[2] and "voltou para aprovação. Motivo:" in a[2] and G["id"] in k["extra_users"] for a, k in NOT)
            and any(C["id"] in k["extra_users"] and "Sua proposta" in a[1] for a, k in NOT), NOT)
        chk("nenhuma cobrança cancelada sem confirmação", ASAAS == [])
        chk("lote volta a reservado para a proposta", (await db.lots.find_one({"id": l1["id"]}))["status"] == "reservado")
        chk("aprovação anterior perdida (assinaturas zeradas)", not p.get("aprovada_por") and all(not a.get("signed_at") for a in p["assinaturas"]))
        # ---- aprovar v2 → parcelas novas com valor pago abatido; boleto afetado pode ser cancelado com confirmação
        await rp.decisao(pid, rp.DecisaoIn(acao="aprovar"), G)
        p = await get(pid)
        novas = await db.fin_parcelas.find({"venda_id": pid, "versao_substituida": {"$ne": True}, "grupo": "imobiliaria"}, {"_id": 0}).to_list(50)
        chk("v2 aprovada: status emitida e parcelas novas geradas", p["status"] == "emitida" and novas)
        chk("valor pago na v1 mantido e abatido na v2", round(sum(x.get("abatido") or 0 for x in novas), 2) == valor_pago and await db.fin_parcelas.find_one({"id": pcs[0]["id"], "status": "pago"}), [x.get("abatido") for x in novas])
        if len(pcs) > 1:
            ac = await pa.acoes(pid, C)
            chk("boleto afetado aparece para 'Cancelar e gerar novamente'", ac["afetados"] == 1)
            chk("cancelar boleto sem confirmação → recusado", (await erro(pa.cancelar_cobrancas(pid, pa.BoletosIn(ids=[pcs[1]["id"]]), C)))[0] == 400)
            await pa.cancelar_cobrancas(pid, pa.BoletosIn(ids=[pcs[1]["id"]], confirmar=True), C)
            chk("com confirmação → boleto cancelado no Asaas", ASAAS == [("DELETE", "/payments/TEST_PAY_1")], ASAAS)
        await rp.aprovar(pid, G)
        await pa.alterar(pid, pa.AlterarIn(motivo="mudança de data", params={"dia_vencimento": 18}), A)
        p = await get(pid)
        chk("editar de novo → v3 e volta para aprovação", p["versao"] == 3 and p["status"] == "aguardando_aprovacao" and len(p["versoes"]) == 2)
        # ---- 2) proposta ainda não aprovada → editar mantém status
        pid2 = await proposta(C, G, BOT, l2, cli, base)
        await pa.alterar(pid2, pa.AlterarIn(motivo="correção", params={"entrada_valor": "12"}), C)
        p2 = await get(pid2)
        chk("não aprovada: continua no mesmo status, com nova versão", p2["status"] == "aguardando_aprovacao" and p2["versao"] == 2)
        chk("corretor não altera proposta de outro corretor", (await erro(pa.alterar(pid2, pa.AlterarIn(motivo="x", params={"entrada_valor": "9"}), C2)))[0] in (403, 404))
        # trava
        await pa.iniciar(pid2, C)
        chk("duas pessoas ao mesmo tempo → a segunda é bloqueada", (await erro(pa.iniciar(pid2, G)))[0] == 409)
        await pa.liberar(pid2, C)
        chk("após liberar, outra pessoa consegue", await erro(pa.iniciar(pid2, G)) is None)
        await pa.liberar(pid2, G)
        # ---- 3) excluir
        chk("excluir sem motivo → não permite", (await erro(pa.excluir(pid2, pa.ExcluirIn(motivo=""), C)))[0] == 400)
        await pa.excluir(pid2, pa.ExcluirIn(motivo="cliente desistiu"), C)
        lst = [x["id"] for x in await rp.listar(user=C)]
        cl = await db.people.find_one({"id": cli["id"]}, {"_id": 0})
        chk("excluída some da lista, fica no histórico do cliente e o lote volta a disponível",
            pid2 not in lst and any("EXCLUÍDA" in h["descricao"] and "cliente desistiu" in h["descricao"] for h in cl["historico"]) and (await db.lots.find_one({"id": l2["id"]}))["status"] == "disponivel")
        # excluir com boleto não pago
        pid3 = await proposta(C, G, BOT, l3, cli, base)
        await rp.decisao(pid3, rp.DecisaoIn(acao="aprovar"), G)
        x3 = await db.fin_parcelas.find_one({"venda_id": pid3, "grupo": "imobiliaria"}, {"_id": 0})
        await db.fin_parcelas.update_one({"id": x3["id"]}, {"$set": {"status": "boleto_gerado", "asaas_id": "TEST_PAY_3"}})
        ASAAS.clear()
        r = await erro(pa.excluir(pid3, pa.ExcluirIn(motivo="teste"), C))
        chk("excluir com boleto não pago → lista os boletos e pede confirmação", r and r[0] == 409 and r[1]["boletos"] and ASAAS == [], r)
        await pa.excluir(pid3, pa.ExcluirIn(motivo="teste", confirmar_boletos=True), C)
        chk("com confirmação → boleto cancelado e proposta excluída", ASAAS == [("DELETE", "/payments/TEST_PAY_3")] and (await get(pid3))["excluida"])
        # ---- 4) aprovada/paga → excluir bloqueado; gerente cancela
        await rp.decisao(pid, rp.DecisaoIn(acao="aprovar"), G)
        await rp.aprovar(pid, G)
        chk("aprovada → excluir bloqueado com a dica", (await erro(pa.excluir(pid, pa.ExcluirIn(motivo="x"), G)))[1] == pa.MSG_EXCL and not (await pa.acoes(pid, G))["excluir"])
        chk("corretor não pode cancelar proposta", (await erro(rp.cancelar(pid, rp.CancelarIn(motivo="x"), C)))[0] == 403)
        NOT.clear()
        await rp.cancelar(pid, rp.CancelarIn(motivo="distrato TEST", confirmar_boletos=True), G)
        p = await get(pid)
        chk("gerente cancela aprovada → Cancelada, lote liberado, corretor avisado", p["status"] == "cancelada" and (await db.lots.find_one({"id": l1["id"]}))["status"] == "disponivel"
            and any(C["id"] in k.get("extra_users", []) for a, k in NOT))
        chk("cancelada → não pode ser alterada", (await erro(pa.alterar(pid, pa.AlterarIn(motivo="x", params={"entrada_valor": "9"}), A)))[0] == 400)
        # ---- 5) Unique
        pu = await proposta(C, G, UNI, lu, cli, {"entrada_tipo": "pct", "entrada_valor": ""})
        pvu = await pa.alterar(pu, pa.AlterarIn(motivo="TEST", params={"entrada_valor": "10"}, previa=True), C)
        refu = await rp._montar(rp.PropostaIn(cliente_id=cli["id"], loteamento_id=UNI, lote_id=lu["id"], params={**(await get(pu))["params"], "entrada_valor": "10"}), C, reenvio=True, propria=await get(pu))
        chk("cálculo da nova versão = regras atuais (Unique: Ato Urba/Imob)", pvu["resultado"]["entrada"] == refu["res"]["entrada"] and pvu["resultado"]["valor_final"] == refu["res"]["valor_final"])
        chk("histórico da proposta registra alterações e exclusão", any("ALTERADA" in h["acao"] for h in p["historico"]) and any(h["acao"] == "EXCLUÍDA" for h in (await get(pid2))["historico"]))
    finally:
        b = db.bruto
        await b.fin_parcelas.delete_many({"venda_id": {"$in": PROPS}})
        await b.comissoes.delete_many({"venda_id": {"$in": PROPS}})
        await b.reservas.delete_many({"proposta_id": {"$in": PROPS}})
        await b.propostas.delete_many({"id": {"$in": PROPS}})
        await b.lots.delete_many({"id": {"$in": LOTS}, "teste": True})
        await b.people.delete_many({"id": {"$in": PEOPLE}, "teste": True})
        await b.notifications.delete_many({"teste": True, "user_id": {"$in": U}})
        await b.audit_logs.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT), "| chamadas Asaas SIMULADAS:", len(ASAAS))

asyncio.run(main())
