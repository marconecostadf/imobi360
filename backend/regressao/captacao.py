"""Regressão CAPTAÇÃO (Etapa 1): entrada comum, duplicidade, mapeamento de origem e Triagem SDR (banco isolado, envios bloqueados)."""
import os, sys
from datetime import timedelta
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, captacao as cap
from fastapi import HTTPException
from starlette.requests import Request

AV = []


async def bloq(event, title, message, actor_id=None, extra_users=None, **k):
    AV.append({"ev": event, "msg": message, "para": set(extra_users or [])})

for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "server", "escala", "notif", "fcm", "lead", "represados", "captacao")):
        for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
            if hasattr(m, n):
                setattr(m, n, bloq)

db = core.db
BOT = "99475aa1-0ad1-428f-8839-e565634a9fc1"
P = "TEST_CAP_"
U = {k: f"{P}{k}" for k in ("GER", "SDR1", "SDR2", "A")}
OK, FAIL = [], []


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


def usr(k, role):
    return {"id": U[k], "name": f"{P}{k}", "role": role, "permissions": core.DEFAULT_ROLE_PERMS[role], "imobiliaria_id": "luh"}


def avisos(ev, desde):
    return [a for a in AV[desde:] if a["ev"] == ev]


async def erro(coro):
    try:
        await coro
    except HTTPException as e:
        return e
    return None


async def main():
    tenant.definir(tenant.LUH)
    roles = {"GER": "GERENTE", "SDR1": "SDR", "SDR2": "SDR", "A": "CORRETOR"}
    for k, uid in U.items():
        await db.users.insert_one({"id": uid, "name": f"{P}{k}", "email": f"{uid.lower()}@example.invalid", "role": roles[k], "active": True, "produto": {"modo": "todos", "itens": []},
                                   "perfil_atendimento": ["Todos"], "created_at": core.iso(), "imobiliaria_id": "luh"})
    await db.roletas.insert_one({"id": f"{P}rol", "nome": f"{P}Roleta Botânico", "produto_id": BOT, "produto_nome": "Botânico", "tipo": "normal", "status": "ativa", "dias": list(range(7)),
                                 "hora_ini": "00:00", "hora_fim": "23:59", "membros": [{"user_id": U["A"], "nome": f"{P}A", "qtd": None, "ausente": False}],
                                 "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": []})
    await cap.garantir_origens()
    adm = {"id": "TEST_REG_ADMIN", "name": "TEST Administrador regressão", "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"], "imobiliaria_id": "luh"}
    sdr1, sdr2, ger = usr("SDR1", "SDR"), usr("SDR2", "SDR"), usr("GER", "GERENTE")
    chk("perfis: SDR atua na triagem sem criar mapeamento; gerente cria pela triagem", "triagem.atuar" in sdr1["permissions"] and "triagem.mapear" not in sdr1["permissions"] and "triagem.mapear" in ger["permissions"])
    chk("perfis: Integrações da captação só Gerente Adm/Diretor/Admin", all("captacao.integracoes" in core.DEFAULT_ROLE_PERMS[r] for r in ("ADMIN", "GERENTE_ADM", "DIRETOR")) and "captacao.integracoes" not in core.DEFAULT_ROLE_PERMS["GERENTE"])
    # 1) mapeamento → roleta, com origem em destaque no aviso
    await cap.criar_map(cap.MapIn(canal="lead_ads", tipo="formulario", chave="BF-BOT", nome="Black Friday Botânico", produto_id=BOT), adm)
    chk("mapeamento repetido bloqueado", getattr(await erro(cap.criar_map(cap.MapIn(canal="lead_ads", tipo="formulario", chave="bf-bot", produto_id=BOT), adm)), "status_code", 0) == 409)
    n0 = len(AV)
    r1 = await cap.entrada("lead_ads", {"nome": "Cliente Um", "telefone": "+55 (61) 99999-0001", "formulario": {"id": "BF-BOT", "nome": "Black Friday"}, "respostas": {"horario": "manhã"}})
    l1 = await db.leads.find_one({"id": r1["lead_id"]}, {"_id": 0})
    chk("formulário mapeado → produto Botânico e roleta", l1["produto"]["id"] == BOT and r1.get("ofertado_a") == f"{P}A", r1)
    chk("origem 'Anúncio Meta – Formulário' + formulário e respostas gravados", l1["origem"] == "Anúncio Meta – Formulário" and l1["captacao"]["formulario"]["id"] == "BF-BOT" and l1["captacao"]["respostas"]["horario"] == "manhã", l1.get("captacao"))
    chk("LGPD: primeiro contato (data e canal) registrado", (l1.get("primeiro_contato") or {}).get("canal") == "Anúncio Meta – Formulário")
    of = avisos("roleta.oferta", n0)
    chk("corretor sorteado avisado (URGENTE) com a origem em destaque", of and U["A"] in of[0]["para"] and of[0]["msg"].startswith("[Anúncio Meta – Formulário]"), of)
    # 2) duplicidade pelo telefone (outro formato) → não cria outro e avisa o responsável
    await db.leads.update_one({"id": l1["id"]}, {"$set": {"corretor_id": U["A"], "corretor_nome": f"{P}A", "oferta": None, "status": "atribuido"}})
    n0 = len(AV)
    r2 = await cap.entrada("direct", {"nome": "Cliente Um", "telefone": "61999990001", "mensagem": "Oi de novo"})
    chk("duplicado pelo telefone: não cria outro lead", r2.get("duplicado") and r2["lead_id"] == l1["id"] and await db.leads.count_documents({"telefone": {"$regex": "999990001$"}}) == 1, r2)
    v = avisos("lead.voltou", n0)
    chk("duplicado: corretor responsável avisado 'voltou a fazer contato pelo [canal]'", v and v[0]["para"] == {U["A"]} and "voltou a fazer contato pelo Instagram – Direct" in v[0]["msg"], v)
    chk("duplicado: nova mensagem registrada no lead existente", len((await db.leads.find_one({"id": l1["id"]}, {"_id": 0}))["contatos"]) == 2)
    # 3) sem mapeamento / Direct orgânico / número central → Triagem SDR, SDRs avisados
    n0 = len(AV)
    t_form = await cap.entrada("lead_ads", {"nome": "Cliente Form", "telefone": "61988880002", "formulario": {"id": "FORM-X", "nome": "Formulário X"}})
    t_dir = await cap.entrada("direct", {"instagram": {"id": "ig123", "usuario": "maria.silva"}, "mensagem": "Quanto custa?"})
    t_cen = await cap.entrada("central", {"nome": "Cliente Central", "telefone": "61977770003", "mensagem": "Bom dia"})
    chk("formulário sem mapeamento → Triagem SDR", t_form.get("triagem"), t_form)
    chk("Direct orgânico → Triagem SDR (sem telefone)", t_dir.get("triagem") and (await db.leads.find_one({"id": t_dir["lead_id"]}, {"_id": 0}))["sem_telefone"], t_dir)
    chk("número central sem código → Triagem SDR", t_cen.get("triagem"), t_cen)
    tv = avisos("triagem.nova", n0)
    chk("todos os SDRs ativos avisados (e não os gerentes)", len(tv) == 3 and all(a["para"] == {U["SDR1"], U["SDR2"]} for a in tv), tv)
    chk("aviso da triagem com nome/usuário e canal", "@maria.silva" in tv[1]["msg"] and "Instagram – Direct" in tv[1]["msg"], tv[1]["msg"])
    chk("Direct: mesma pessoa de novo → mesmo lead", (await cap.entrada("direct", {"instagram": {"id": "ig123", "usuario": "maria.silva"}, "mensagem": "Oi?"})).get("lead_id") == t_dir["lead_id"])
    chk("lead na triagem NÃO foi para a roleta", not (await db.leads.find_one({"id": t_form["lead_id"]}, {"_id": 0})).get("roleta"))
    f = await cap.fila(sdr1)
    chk("fila da triagem: contador", f["quantidade"] == 3 and not f["sem_sdr"], f["quantidade"])
    # 4) primeiro SDR que abre fica com a triagem
    await cap.abrir(t_dir["lead_id"], sdr1)
    e = await erro(cap.abrir(t_dir["lead_id"], sdr2))
    chk("2º SDR vê 'em triagem por [SDR]'", e and e.status_code == 409 and f"{P}SDR1" in e.detail, getattr(e, "detail", e))
    chk("2º SDR não consegue agir no lead do 1º", getattr(await erro(cap.acao(t_dir["lead_id"], cap.AcaoIn(acao="atender"), sdr2)), "status_code", 0) == 409)
    await cap.acao(t_dir["lead_id"], cap.AcaoIn(acao="atender"), sdr1)
    ld = await db.leads.find_one({"id": t_dir["lead_id"]}, {"_id": 0})
    chk("ATENDER: lead fica com o SDR", ld["corretor_id"] == U["SDR1"] and ld["triagem"]["destino"] == "atender" and ld["status"] == "atribuido", ld.get("triagem"))
    # 5) definir produto e enviar para a roleta + criar mapeamento (SDR sem permissão não cria)
    await cap.abrir(t_form["lead_id"], sdr2)
    chk("SDR sem permissão não cria mapeamento", getattr(await erro(cap.acao(t_form["lead_id"], cap.AcaoIn(acao="roleta", produto_id=BOT, criar_mapeamento=True), sdr2)), "status_code", 0) == 403)
    rr = await cap.acao(t_form["lead_id"], cap.AcaoIn(acao="roleta", produto_id=BOT, criar_mapeamento=True), ger)
    ld = await db.leads.find_one({"id": t_form["lead_id"]}, {"_id": 0})
    chk("DEFINIR PRODUTO E ENVIAR PARA A ROLETA (gerente também age)", rr.get("roleta") == f"{P}Roleta Botânico" and ld["produto"]["id"] == BOT and ld["triagem"]["destino"] == "roleta", rr)
    chk("mapeamento criado pela triagem", (rr.get("mapeamento") or {}).get("chave") == "form-x")
    nx = await cap.entrada("lead_ads", {"nome": "Cliente Form 2", "telefone": "61988880009", "formulario": {"id": "FORM-X"}})
    chk("próximo lead da mesma origem vai direto para a roleta", not nx.get("triagem") and nx.get("roleta") == f"{P}Roleta Botânico", nx)
    # 6) encaminhar para corretor
    await cap.abrir(t_cen["lead_id"], sdr1)
    chk("encaminhar exige produto quando o lead não tem", getattr(await erro(cap.acao(t_cen["lead_id"], cap.AcaoIn(acao="corretor", corretor_id=U["A"]), sdr1)), "status_code", 0) == 400)
    n0 = len(AV)
    await cap.acao(t_cen["lead_id"], cap.AcaoIn(acao="corretor", corretor_id=U["A"], produto_id=BOT), sdr1)
    ld = await db.leads.find_one({"id": t_cen["lead_id"]}, {"_id": 0})
    chk("ENCAMINHAR PARA CORRETOR: lead com o corretor e corretor avisado", ld["corretor_id"] == U["A"] and ld["triagem"]["destino"] == "corretor" and any(U["A"] in a["para"] for a in AV[n0:]), ld.get("triagem"))
    # 7) descartar com motivo obrigatório
    d1 = await cap.entrada("central", {"nome": "Spam", "telefone": "61966660004"})
    chk("DESCARTAR sem motivo bloqueado", getattr(await erro(cap.acao(d1["lead_id"], cap.AcaoIn(acao="descartar"), sdr1)), "status_code", 0) == 400)
    await cap.acao(d1["lead_id"], cap.AcaoIn(acao="descartar", motivo="Spam"), sdr1)
    ld = await db.leads.find_one({"id": d1["lead_id"]}, {"_id": 0})
    chk("DESCARTAR com motivo: encerrado e registrado", ld["status"] == "perdido" and ld["triagem"]["status"] == "descartada" and ld["motivo_perda"] == "Spam")
    # 8) 15 min sem ação → gerentes avisados (uma vez)
    t8 = await cap.entrada("central", {"nome": "Demora", "telefone": "61955550005"})
    await db.leads.update_one({"id": t8["lead_id"]}, {"$set": {"triagem.desde": core.iso(core.now() - timedelta(minutes=16))}})
    n0 = len(AV)
    await cap.triagem_tick()
    await cap.triagem_tick()
    at = avisos("triagem.atrasada", n0)
    chk("15 min sem ação do SDR → gerentes avisados uma vez", len(at) == 1 and U["GER"] in at[0]["para"] and U["SDR1"] not in at[0]["para"], at)
    # 9) sem SDR ativo → gerentes avisados na hora
    await db.users.update_many({"role": "SDR"}, {"$set": {"active": False}})
    n0 = len(AV)
    t9 = await cap.entrada("direct", {"instagram": {"id": "ig999", "usuario": "joao"}})
    tv = avisos("triagem.nova", n0)
    chk("sem SDR ativo → gerentes avisados na hora", tv and U["GER"] in tv[0]["para"] and "TEST_REG_ADMIN" in tv[0]["para"], tv)
    chk("fila mostra 'sem SDR'", (await cap.fila(ger))["sem_sdr"] and (await db.leads.find_one({"id": t9["lead_id"]}, {"_id": 0}))["triagem"]["gerentes_avisados_em"])
    # 10) métricas da triagem
    mt = await cap.metricas(30, adm)
    chk("métricas da triagem: quantidade e destinos", mt["destinos"].get("atender") == 1 and mt["destinos"].get("roleta") == 1 and mt["destinos"].get("corretor") == 1 and mt["destinos"].get("descartado") == 1, mt)
    # 11) webhook oficial: verificação e assinatura
    tok = (await cap.cfg())["verify_token"]
    req = lambda q: Request({"type": "http", "method": "GET", "query_string": q.encode(), "headers": []})  # noqa: E731
    ok = await cap.meta_verificar(req(f"hub.mode=subscribe&hub.verify_token={tok}&hub.challenge=4242"))
    chk("webhook: verificação da Meta devolve o challenge", ok.body == b"4242")
    chk("webhook: token errado recusado", getattr(await erro(cap.meta_verificar(req("hub.mode=subscribe&hub.verify_token=x&hub.challenge=1"))), "status_code", 0) == 403)

    async def corpo():
        return {"type": "http.request", "body": b'{"object":"page"}', "more_body": False}
    rq = Request({"type": "http", "method": "POST", "query_string": b"", "headers": [(b"x-hub-signature-256", b"sha256=errada")]}, corpo)
    chk("webhook: assinatura inválida recusada", getattr(await erro(cap.meta_receber(rq)), "status_code", 0) == 401)
    # 12) trava da triagem: liberar e vencimento
    t12 = await cap.entrada("central", {"nome": "Trava", "telefone": "61944440006"})
    await cap.abrir(t12["lead_id"], sdr1)
    await cap.liberar(t12["lead_id"], sdr1)
    await cap.abrir(t12["lead_id"], sdr2)
    chk("liberar: outro SDR pode abrir", (await db.leads.find_one({"id": t12["lead_id"]}, {"_id": 0}))["triagem"]["por_id"] == U["SDR2"])
    await db.leads.update_one({"id": t12["lead_id"]}, {"$set": {"triagem.aberta_em": core.iso(core.now() - timedelta(minutes=16))}})
    await cap.abrir(t12["lead_id"], sdr1)
    chk("trava vencida (sem ação no prazo): volta a ficar disponível", (await db.leads.find_one({"id": t12["lead_id"]}, {"_id": 0}))["triagem"]["por_id"] == U["SDR1"])
    # 13) simulação (modo TESTE) nunca mexe na roleta real nem em lead real
    r0 = await db.roletas.find_one({"id": f"{P}rol"}, {"_id": 0, "pos": 1, "na_vez": 1, "rodada": 1})
    tk = tenant.modo_teste.set(True)
    try:
        sim = await cap.entrada("lead_ads", {"nome": "Sim", "telefone": "61999990001", "formulario": {"id": "BF-BOT"}})
    finally:
        tenant.modo_teste.reset(tk)
    chk("simulação: não reaproveita lead real com o mesmo telefone", not sim.get("duplicado") and sim["lead_id"] != l1["id"], sim)
    chk("simulação: roleta real não distribui nem anda", "simulação" in (sim.get("roleta") or "") and await db.roletas.find_one({"id": f"{P}rol"}, {"_id": 0, "pos": 1, "na_vez": 1, "rodada": 1}) == r0, sim)
    # 14) ETAPA 2 – links de contato do WhatsApp
    import captacao_links as CL
    await db.users.update_many({"role": "SDR"}, {"$set": {"active": True}})
    await db.users.update_one({"id": U["A"]}, {"$set": {"phone": "61981110000"}})
    await cap.salvar_cfg(cap.CfgIn(triagem_min=15, numero_central="(61) 3333-4444"), adm)
    lk = await CL.criar(CL.LinkIn(nome="Bio Instagram Botânico", produto_id=BOT), adm)
    chk("link: mensagem padrão com o produto e URL /contato/<slug>", lk["mensagem"] == f"Olá! Quero saber mais sobre o {lk['produto_nome']}." and lk["produto_nome"] and lk["url"].endswith(f"/contato/{lk['slug']}"), lk)
    await CL.pub_ver(lk["slug"])
    e = await erro(CL.pub_enviar(lk["slug"], CL.ContatoIn(nome="Cli Link", whatsapp="61 97777-1111")))
    chk("link: sem aceite da LGPD não envia", getattr(e, "status_code", 0) == 400 and "LGPD" in e.detail, e)
    r = await CL.pub_enviar(lk["slug"], CL.ContatoIn(nome="Cli Link", whatsapp="61 97777-1111", lgpd=True))
    ld = await db.leads.find_one({"telefone": "61977771111"}, {"_id": 0})
    chk("link com produto: lead criado (origem Link de contato + campanha) e roleta", ld and ld["origem"] == "WhatsApp – Link de contato" and ld["captacao"]["link"]["nome"] == "Bio Instagram Botânico" and (ld.get("oferta") or {}).get("corretor_id") == U["A"], ld and ld.get("oferta"))
    chk("link: abre o WhatsApp do CORRETOR SORTEADO com a mensagem pronta", r["destino"] == "corretor" and r["whatsapp"].startswith("https://wa.me/5561981110000?text=Ol%C3%A1"), r)
    r2 = await CL.pub_enviar(lk["slug"], CL.ContatoIn(nome="Cli Link", whatsapp="+55 61 97777-1111", lgpd=True))
    chk("link: telefone já existente não duplica e abre o responsável", await db.leads.count_documents({"telefone": "61977771111"}) == 1 and r2["destino"] == "corretor", r2)
    lk2 = await CL.criar(CL.LinkIn(nome="Panfleto geral"), adm)
    r3 = await CL.pub_enviar(lk2["slug"], CL.ContatoIn(nome="Cli Triagem", whatsapp="61966662222", lgpd=True))
    ld3 = await db.leads.find_one({"telefone": "61966662222"}, {"_id": 0})
    chk("link sem produto → Triagem SDR e WhatsApp do NÚMERO CENTRAL", ld3["status"] == "triagem" and r3["destino"] == "central" and r3["whatsapp"].startswith("https://wa.me/556133334444"), r3)
    await db.roletas.update_one({"id": f"{P}rol"}, {"$set": {"membros": []}})
    r4 = await CL.pub_enviar(lk["slug"], CL.ContatoIn(nome="Cli Fila", whatsapp="61955553333", lgpd=True))
    chk("link: sem corretor disponível → número central", r4["destino"] == "central", r4)
    x = await db.links_contato.find_one({"id": lk["id"]}, {"_id": 0})
    chk("link: contadores de acessos e de leads (duplicado não conta)", x["acessos"] == 1 and x["leads"] == 2, (x["acessos"], x["leads"]))
    await CL.editar(lk["id"], CL.LinkIn(nome="Bio", produto_id=BOT, ativo=False), adm)
    chk("link inativo: página indisponível", getattr(await erro(CL.pub_ver(lk["slug"])), "status_code", 0) == 404)
    chk("QR code gerado (PNG)", CL._qr("https://x/contato/abc")[:4] == b"\x89PNG")
    print(f"avisos capturados (nenhum enviado): {len(AV)}")
    print("OK", len(OK))
    print("FALHAS", FAIL)
