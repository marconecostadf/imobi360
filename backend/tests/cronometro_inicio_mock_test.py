# Cronômetro começa em todo lead atribuído: criado pela IA (WhatsApp), aceito na roleta, triagem e reatribuído por qualquer caminho. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/cronometro_inicio_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import timedelta
import server, core, tenant, captacao, excluir_usuario as ex, interesses, rodada_crm as rd, routes_crm as rc, routes_leads as rl, routes_sdr as rs  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


def U(i, nome, role, sup=None):
    return {"id": i, "name": nome, "role": role, "superior_id": sup, "active": True, "email": f"{i}@x.com", "permissions": core.ALL if role == "ADMIN" else core.DEFAULT_ROLE_PERMS[role]}


ADM, GIL, SDR = U("adm", "Adm", "ADMIN"), U("g1", "Gil", "GERENTE"), U("s1", "Sara", "SDR", "g1")
CARLA, PEDRO = U("c1", "Carla", "CORRETOR", "g1"), U("c2", "Pedro", "CORRETOR", "g1")
ANTES = core.iso(core.now() - timedelta(days=5))


async def ler(i):
    return await db.leads.find_one({"id": i}, {"_id": 0})


def contando(ld, cid):
    return ld["corretor_id"] == cid and rc.enriquecer(dict(ld)).get("timer_restante_s", 0) > 0


def antigo(i, status="em_atendimento", **k):
    return {"id": i, "nome": f"Lead {i}", "telefone": "61988880000", "produto": {"id": "p1", "nome": "P1"}, "corretor_id": "c1", "corretor_nome": "Carla", "status": status, "encerrado": None,
            "crm_etapa": "novo", "origem": "WhatsApp", "created_by": "adm", "created_at": ANTES, "historico": [],
            "timer": {"inicio": ANTES, "atribuido_em": ANTES, "prazo_s": 3600, "modo": "corrido", "horario": {}, "aviso": True, "atendido_em": ANTES, "vencido_em": None}, **k}


async def main():
    await db.users.insert_many([dict(u) for u in (ADM, GIL, SDR, CARLA, PEDRO)])
    await db.loteamentos.insert_one({"id": "p1", "nome": "P1", "status": "ativo", "active": True})
    tel = iter(range(61990000000, 61990000100))

    async def criar(user, **k):
        r = await rl.create_lead(rl.LeadIn(nome="Ana", telefone=str(next(tel)), produto_id="p1", origem="WhatsApp", **k), user)
        return await ler(r["id"])

    async def prods(*a, **k):
        return [{"id": "p1", "nome": "P1"}]
    rl.produtos = interesses.produtos = prods  # o banco simulado não tem collation
    ia = await criar(CARLA, origem_ia=True)
    chk("lead da IA fica com o corretor e conta", contando(ia, "c1") and ia["status"] == "atribuido", ia)
    await rc.registrar_contato(ia["id"], rc.ContatoIn(tipo="whatsapp"), CARLA)
    chk("WhatsApp para o lead da IA", (await ler(ia["id"]))["timer"]["atendido_em"])
    manual = await criar({**CARLA, "permissions": CARLA["permissions"] + ["leads.cadastrar"]})
    chk("lead digitado pelo corretor segue a configuração (sem cronômetro)", manual["corretor_id"] == "c1" and not manual.get("timer"), manual)

    # IA pelo SDR: vai para a roleta e o cronômetro começa no aceite
    ld = await criar(SDR, origem_ia=True)
    chk("lead da IA criado pelo SDR ainda sem corretor", ld["corretor_id"] is None and not ld.get("timer"), ld)
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"oferta": {"corretor_id": "c2", "nome": "Pedro", "roleta_id": "r1", "em": core.iso(), "expira_em": core.iso(core.now() + timedelta(minutes=9))}}})
    await rs.aceitar(ld["id"], PEDRO)
    chk("aceito na roleta conta", contando(await ler(ld["id"]), "c2"), await ler(ld["id"]))

    # reatribuído
    await rl.atribuir(rl.AtribuirIn(lead_ids=[ia["id"]], corretor_id="c2"), ADM)
    chk("lead da IA reatribuído recomeça", contando(await ler(ia["id"]), "c2"))
    await db.leads.insert_one(antigo("T"))
    await rd.transferir(rd.TransfIn(lead_ids=["T"], corretor_id="c2", motivo="x"), ADM)
    chk("transferido recomeça", contando(await ler("T"), "c2"))
    sem = antigo("SP"); sem.pop("produto")
    await db.leads.insert_one(sem)
    await rc.iniciar_timer("SP")
    chk("lead sem produto não quebra", contando(await ler("SP"), "c1"))

    # triagem: quem assume passa a ser o dono
    await db.leads.insert_one(antigo("TR", "triagem", corretor_id=None, corretor_nome=None, timer=None, produto={"id": None, "nome": "A definir"}, triagem={"status": "aguardando", "por_id": None}))
    await captacao.acao("TR", captacao.AcaoIn(acao="atender"), SDR)
    chk("assumido na triagem conta", contando(await ler("TR"), "s1"), await ler("TR"))

    # usuário excluído: os leads passam e recomeçam, menos o já convertido
    await db.leads.insert_many([antigo("E1"), antigo("E2", "agendado"), antigo("E3", "convertido")])
    await ex._passar_leads(CARLA, PEDRO, ADM)
    e = {i: await ler(i) for i in ("E1", "E2", "E3")}
    chk("leads do excluído recomeçam e mantêm o status", contando(e["E1"], "c2") and contando(e["E2"], "c2") and [e[i]["status"] for i in e] == ["em_atendimento", "agendado", "convertido"], e)
    chk("convertido não conta", "timer_restante_s" not in rc.enriquecer(dict(e["E3"])) and e["E3"]["timer"]["atendido_em"] == ANTES)
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
