# Redistribuição: o corretor anterior não é avisado e quem recebe não vê com quem o lead estava. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/origem_oculta_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta, timezone
import server, core, tenant, routes_crm as rc, routes_leads as rl, rodada_crm as rd, routes_sdr as rs, routes_meucrm as rm, routes_misc as rmi, routes_rodada2 as r2, lead_reentrada as rr, fu_efetividade as fe  # noqa: E401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []
def chk(n, c, i=""): (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))

PC = ["leads.ver", "notificacoes.ver", "pessoas.ver", "agenda.ver", "orcamento.criar"]
CARLA = {"id": "u1", "name": "Carla Souza", "role": "CORRETOR", "permissions": PC, "active": True, "imobiliaria_id": "luh"}
PEDRO = {"id": "u2", "name": "Pedro Lima", "role": "CORRETOR", "permissions": PC, "active": True, "imobiliaria_id": "luh"}
ADM = {"id": "adm", "name": "Admin", "role": "ADMIN", "permissions": ["leads.gerenciar", "leads.distribuir", "leads.transferir", "leads.ver", "notificacoes.ver", "pessoas.ver"], "active": True, "imobiliaria_id": "luh"}
T = lambda h: (datetime.now(timezone.utc) - timedelta(hours=h)).isoformat()  # noqa: E731
ROL = {"id": "r1", "nome": "Roleta P1", "status": "ativa"}


def lead(i, **k):
    return {"id": i, "nome": f"ANA {i}", "telefone": "5561999990000", "produto": {"id": "p1", "nome": "P1"}, "origem": "Instagram", "corretor_id": "u1", "corretor_nome": "Carla Souza", "status": "em_atendimento",
            "crm_etapa": "novo", "created_at": T(50), "atribuido_em": T(48), "cliente_id": f"c{i}",
            "historico": [{"data": T(50), "usuario": "Admin", "descricao": "Lead cadastrado"}, {"data": T(48), "usuario": "Admin", "descricao": "Atribuído a Carla Souza por Admin — Atribuição direta"},
                          {"data": T(47), "usuario": "Carla Souza", "descricao": "Recebido por Carla Souza (abriu o lead 1h após a atribuição)"},
                          {"data": T(46), "usuario": "Carla Souza", "descricao": "Contato por WhatsApp: pediu a tabela"}],
            "observacoes": [{"id": "o1", "data": T(46), "autor_id": "u1", "autor": "Carla Souza", "texto": "Cliente quer 2 quartos"}],
            "contatos": [{"id": "k1", "em": T(46), "por": "Carla Souza", "canal": "whatsapp"}],
            "passagens": [{"corretor_id": "u1", "nome": "Carla Souza", "roleta_id": "r1", "ofertado_em": T(49), "resolvido_em": T(48), "resultado": "aceito"}],
            "timer": {"inicio": T(48), "atribuido_em": T(48), "prazo_s": 3600, "modo": "corrido", "horario": {}, "aviso": True, "atendido_em": T(46), "vencido_em": None, "no_prazo": True}, **k}


async def roleta(pid): return dict(ROL)


async def enviar(ld, r, user=None):  # mesma gravação da roleta de verdade, ofertando ao Pedro
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"oferta": {"corretor_id": "u2", "nome": "Pedro Lima", "roleta_id": "r1", "em": T(0), "expira_em": T(-1)}},
                                                 "$push": {"passagens": {"corretor_id": "u2", "nome": "Pedro Lima", "roleta_id": "r1", "ofertado_em": T(0), "resultado": "pendente"},
                                                           "historico": {"$each": [rl.hist(user, "Enviado para a roleta Roleta P1"), {"data": core.iso(), "usuario": "Roleta", "descricao": "Roleta P1: ofertado a Pedro Lima"}]}}})
    return {"user_id": "u2", "nome": "Pedro Lima"}


async def aceitar(i):
    of = await rs.minhas_ofertas(PEDRO)
    chk(f"{i}: oferta da roleta não mostra a Carla", len(of) == 1 and "Carla" not in str(of), of)
    await rs.aceitar(i, PEDRO)


async def conferir(i, n0):
    novas = [x for x in await db.notifications.find({}, {"_id": 0}).to_list(999)][n0:]
    chk(f"{i}: Carla não recebe aviso", not [x for x in novas if x["user_id"] == "u1"], novas)
    chk(f"{i}: avisos do Pedro sem a Carla nem 'transferido'", not [x for x in novas if x["user_id"] == "u2" and ("Carla" in str(x) or "ransferid" in x["title"] + x["message"])], novas)
    d = await rl.lead_detail(i, PEDRO)
    chk(f"{i}: ficha do Pedro sem a Carla", "Carla" not in str(d) and "u1" not in str([d.get(k) for k in ("observacoes", "agendamentos", "contatos")]), d)
    chk(f"{i}: histórico não fala de transferência", not [h for h in d["historico"] if "ransfer" in h["descricao"] or "eatribu" in h["descricao"]], d["historico"])
    chk(f"{i}: conteúdo do atendimento continua", d["observacoes"][0]["texto"] == "Cliente quer 2 quartos" and any("pediu a tabela" in h["descricao"] for h in d["historico"]) and d["origem"] == "Instagram", d)
    for nome, r in (("lista", [rd.mascarar(await db.leads.find_one({"id": i}, {"_id": 0}), PEDRO)]), ("Meu CRM", (await rm.meu_crm(corretor_id=None, user=PEDRO))["leads"]),
                    ("cliente", await r2.lead_historico(f"c{i}", PEDRO)), ("contatos", await fe.contatos_lead(i, PEDRO)), ("Atividades", await rmi.activities(event=None, q=None, user=PEDRO))):
        chk(f"{i}: {nome} do Pedro sem a Carla", r is not None and "Carla" not in str(r), r)
    chk(f"{i}: Carla não vê nada em Atividades nem na ficha do cliente", i not in str(await rmi.activities(event=None, q=None, user=CARLA)) and not await r2.lead_historico(f"c{i}", CARLA))
    g = await rl.lead_detail(i, ADM)
    chk(f"{i}: gerência vê a origem", any("Carla Souza" in h["descricao"] for h in g["historico"]) and "Carla" in str(g.get("transferencias") or g.get("historico_superior") or g["historico"]), g)


async def main():
    async def vis(pid, user): return {"id": pid}
    r2._get_visible = vis
    rs.roleta_do_produto, rs.enviar_para_roleta = roleta, enviar
    await db.users.insert_many([dict(CARLA), dict(PEDRO), dict(ADM)])
    await db.loteamentos.insert_one({"id": "p1", "nome": "P1", "redistribuir_vencido": True})

    async def novo(i, **k):
        await db.leads.insert_one(lead(i, **k))
        await db.fu_contatos.insert_one({"id": f"f{i}", "lead_id": i, "em": T(46), "por": "Carla Souza", "por_id": "u1", "corretor_id": "u1", "corretor_nome": "Carla Souza"})
        await db.agenda.insert_one({"id": f"a{i}", "lead_id": i, "lead_nome": "ANA", "corretor_id": "u1", "corretor_nome": "Carla Souza", "inicio": T(20), "tipo": "visita", "status": "visitou", "status_por": "Carla Souza", "created_by": "x", "historico": [{"data": T(40), "usuario": "Carla Souza", "descricao": "Agendado"}]})
        return await db.notifications.count_documents({})
    n = await novo("DIRETA"); await rl.atribuir(rl.AtribuirIn(lead_ids=["DIRETA"], corretor_id="u2", motivo="férias da Carla"), ADM); await conferir("DIRETA", n)
    n = await novo("TRANSF"); await rd.transferir(rd.TransfIn(lead_ids=["TRANSF"], corretor_id="u2", motivo="ajuste"), ADM); await conferir("TRANSF", n)
    n = await novo("ROLETA"); await rc.reatribuir_roleta(rc.ReRoletaIn(lead_ids=["ROLETA"], motivo="x"), ADM); await aceitar("ROLETA"); await conferir("ROLETA", n)
    n = await novo("VENCIDO", status="atribuido", timer={**lead("x")["timer"], "atendido_em": None}); await rc.timer_tick(); await aceitar("VENCIDO"); await conferir("VENCIDO", n)
    n = await novo("INTERESSE")
    await rr.transferir(await db.leads.find_one({"id": "INTERESSE"}, {"_id": 0}), ADM, {"id": "p1", "nome": "P1"}, "Novo interesse"); await aceitar("INTERESSE"); await conferir("INTERESSE", n)
    # volta para a Carla: ela continua vendo o que ela mesma fez e não vê o Pedro
    n = await db.notifications.count_documents({})
    await rl.atribuir(rl.AtribuirIn(lead_ids=["DIRETA"], corretor_id="u1"), ADM)
    d = await rl.lead_detail("DIRETA", CARLA)
    chk("volta: Carla não vê o Pedro e vê o próprio atendimento", "Pedro" not in str(d) and d["observacoes"][0]["autor"] == "Carla Souza", d)
    chk("volta: Pedro não é avisado", not await db.notifications.find_one({"user_id": "u2", "message": {"$regex": "transferido"}}))
    # lead que nunca foi redistribuído não muda
    await db.leads.insert_one(lead("NOVO"))
    d = await rl.lead_detail("NOVO", CARLA)
    chk("lead sem redistribuição continua igual", len(d["historico"]) == 4 and d["passagens"] and not d.get("atendimento_anterior"), d)
    au = (await db.leads.find_one({"id": "TRANSF"}))["historico"]
    chk("banco guarda a transferência para a auditoria", any("Transferido de Carla Souza" in h["descricao"] for h in au), au)
    print("OK", len(OK)); [print("FALHOU", f[:1500]) for f in FAIL]
    return len(FAIL)
sys.exit(1 if asyncio.run(main()) else 0)
