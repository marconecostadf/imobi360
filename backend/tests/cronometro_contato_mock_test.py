# Cronômetro do lead: WhatsApp/ligar do corretor dono para a contagem, também em lead antigo reatribuído ou transferido. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/cronometro_contato_mock_test.py
import os, re, sys
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(RAIZ, "backend"))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta, timezone
import server, core, tenant, routes_crm as rc, routes_leads as rl, rodada_crm as rd, roleta_plantao as rp, flyers, cadencia  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver", "orcamento.criar"], "active": True}
PEDRO = {"id": "u2", "name": "Pedro", "role": "CORRETOR", "permissions": ["leads.ver", "orcamento.criar"], "active": True}
ADM = {"id": "adm", "name": "Admin", "role": "ADMIN", "permissions": ["leads.gerenciar", "leads.distribuir", "leads.transferir"], "active": True}
ANTES = (datetime.now(timezone.utc) - timedelta(days=20)).isoformat()


def antigo(i, **k):
    """Lead que já existia: foi da Carla, já atendido, com cadência/situação de CRM em andamento."""
    return {"id": i, "nome": f"Ana {i}", "telefone": "5561999990000", "produto": {"id": "p1", "nome": "P1"}, "corretor_id": "u1", "corretor_nome": "Carla", "status": "em_atendimento",
            "crm_etapa": "novo", "created_at": ANTES, "historico": [], "timer": {"inicio": ANTES, "atribuido_em": ANTES, "prazo_s": 3600, "modo": "corrido", "horario": {}, "aviso": True,
            "atendido_em": ANTES, "vencido_em": None, "no_prazo": True}, **k}


async def ler(i):
    return await db.leads.find_one({"id": i}, {"_id": 0})


def parado(ld):
    return bool(ld["timer"]["atendido_em"]) and "timer_restante_s" not in rc.enriquecer(dict(ld)) and ld["status"] == "em_atendimento"


async def main():
    await db.users.insert_many([dict(CARLA), dict(PEDRO), dict(ADM)])
    await db.loteamentos.insert_one({"id": "p1", "nome": "P1"})

    async def reatribuir(i, **k):
        await db.leads.insert_one(antigo(i, **k))
        await rl.atribuir(rl.AtribuirIn(lead_ids=[i], corretor_id="u2"), ADM)

    async def transferir(i, **k):
        await db.leads.insert_one(antigo(i, **k))
        await rd.transferir(rd.TransfIn(lead_ids=[i], corretor_id="u2", motivo="teste"), ADM)

    async def plantao(i, **k):
        await db.leads.insert_one(antigo(i, **k))
        await rp.atribuir_unico(await ler(i), {"nome": "R", "produto_nome": "P1"}, {"user_id": "u2", "nome": "Pedro"})

    for nome, f in (("reatribuir", reatribuir), ("transferir", transferir), ("plantao", plantao)):
        for etapa in ("atendido", "vencido"):
            for tipo in ("whatsapp", "ligacao"):
                i = f"{nome}-{etapa}-{tipo}"
                tm = {} if etapa == "atendido" else {"status": "vencido", "timer": {**antigo("x")["timer"], "atendido_em": None, "vencido_em": ANTES}}
                await f(i, **tm)
                ld = await ler(i)
                chk(f"{i}: recomeça a contar com o novo corretor", ld["corretor_id"] == "u2" and rc.enriquecer(dict(ld)).get("timer_restante_s", 0) > 0, ld["timer"])
                await rc.registrar_contato(i, rc.ContatoIn(tipo=tipo), ADM)
                chk(f"{i}: clique do gerente não para", not (await ler(i))["timer"]["atendido_em"])
                await rc.registrar_contato(i, rc.ContatoIn(tipo=tipo), PEDRO)
                chk(f"{i}: clique do dono para", parado(await ler(i)), await ler(i))

    # vence com o novo corretor e ele atende depois
    await reatribuir("V")
    await db.leads.update_one({"id": "V"}, {"$set": {"timer.inicio": ANTES}})
    await rc.timer_tick()
    chk("V venceu", (await ler("V"))["status"] == "vencido")
    await rc.registrar_contato("V", rc.ContatoIn(tipo="whatsapp"), PEDRO)
    v = await ler("V")
    chk("V atendido depois de vencer", parado(v) and v["timer"]["no_prazo"] is False, v)

    # dois avisos ao mesmo tempo contam um atendimento só
    await reatribuir("D")
    await asyncio.gather(*[rc.registrar_contato("D", rc.ContatoIn(tipo="whatsapp"), PEDRO) for _ in range(3)])
    d = await ler("D")
    chk("D um atendimento só", [e["resultado"] for e in d["timer_eventos"]].count("no_prazo") == 1, d["timer_eventos"])

    # antes de começar a contar (noturno): tempo não fica negativo
    await reatribuir("N")
    await db.leads.update_one({"id": "N"}, {"$set": {"timer.inicio": (datetime.now(timezone.utc) + timedelta(hours=5)).isoformat()}})
    await rc.registrar_contato("N", rc.ContatoIn(tipo="ligacao"), PEDRO)
    n = await ler("N")
    chk("N tempo zero", n["timer"]["tempo_s"] == 0 and n["timer"]["atendido_em"], n["timer"])

    # flyer + mensagem, simulação pelo WhatsApp e resposta do cliente na cadência
    await reatribuir("F")
    await flyers.registrar_envio("F", flyers.EnvioIn(titulo="Oi", texto="Oi", canal="whatsapp", plataforma="pc"), PEDRO)
    chk("F flyer/mensagem para", parado(await ler("F")))
    o = {"id": "o1", "numero": 1, "corretor_id": "u2", "corretor_name": "Pedro", "lead_id": "S"}
    await reatribuir("S")
    await rc.criar_link(o, PEDRO, "link", "cliente", "")
    chk("S copiar link não para", not (await ler("S"))["timer"]["atendido_em"])
    await rc.criar_link(o, ADM, "whatsapp", "cliente", "61999990000")
    chk("S envio pelo gerente não para", not (await ler("S"))["timer"]["atendido_em"])
    await rc.criar_link(o, PEDRO, "whatsapp", "cliente", "61999990000")
    chk("S simulação pelo WhatsApp para", parado(await ler("S")))
    await reatribuir("R")
    c = await cadencia.cfg()
    chave = next(k for k, r in c["respostas"].items() if r["acao"] not in ("agendar", "visita", "congelar", "perdido", "comprou"))
    await cadencia.acao("R", cadencia.AcaoIn(acao="respondeu", resposta=chave), PEDRO)
    chk("R resposta do cliente para", parado(await ler("R")), await ler("R"))

    # aviso "Atenda o lead agora" leva o lead para os botões da notificação
    await reatribuir("A")
    ini = (datetime.now(timezone.utc) - timedelta(seconds=(await ler("A"))["timer"]["prazo_s"] - 60)).isoformat()
    await db.leads.update_one({"id": "A"}, {"$set": {"timer.inicio": ini}})
    await rc.timer_tick()
    nt = await db.notifications.find_one({"event": "lead.timer", "user_id": "u2"}, {"_id": 0})
    chk("A notificação com o lead", (nt or {}).get("lead_id") == "A" and nt.get("telefone"), nt)

    # telas: todo botão de ligar/WhatsApp do lead avisa o servidor
    for arq, n in (("frontend/src/pages/MeuCRM.jsx", 2), ("frontend/src/components/RodadaCrm.jsx", 2), ("mobile/src/components/crm/Detalhe.tsx", 2), ("mobile/src/components/RodadaCrm.tsx", 2)):
        s = open(os.path.join(RAIZ, arq), encoding="utf-8").read()
        chk(f"{arq} botões", len(re.findall(r'contatar\("(?:whatsapp|ligacao)"\)', s)) == n and "avisarContato(ld.id, tipo" in s)
    for arq, n in (("frontend/src/components/KanbanModo.jsx", 1), ("mobile/src/components/KanbanModo.tsx", 1), ("frontend/src/components/NotifItem.jsx", 2), ("mobile/app/notificacoes.tsx", 2),
                   ("frontend/src/components/CadenciaLead.jsx", 2), ("frontend/src/components/FlyersMsgs.jsx", 1), ("frontend/src/components/LeadDetail.jsx", 1), ("mobile/app/lead/[id].tsx", 1)):
        s = open(os.path.join(RAIZ, arq), encoding="utf-8").read()
        chk(f"{arq} botões", s.count("avisarContato(") == n, s.count("avisarContato("))

    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
