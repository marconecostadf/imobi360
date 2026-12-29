# Botão "Avisar corretor": o cliente entrou em contato novamente. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/novo_contato_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import server, core, tenant, lead_reentrada as rr, routes_crm as rc, routes_leads as rl, routes_meucrm as rm, rodada_crm as rd  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


from fastapi import HTTPException  # noqa: E402

CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver"]}
SDR = {"id": "s1", "name": "Sofia", "role": "SDR", "permissions": ["leads.ver", "leads.gerenciar", "leads.distribuir"]}
ADM = {"id": "a1", "name": "Admin", "role": "ADMIN", "permissions": ["leads.gerenciar", "crm.todos"]}


async def erro(c):
    try:
        await c
    except HTTPException as e:
        return e.status_code


async def main():
    await db.users.insert_one({"id": "u1", "name": "Carla", "role": "CORRETOR", "active": True, "email": "c@x.com"})
    base = {"telefone": "61999998888", "produto": {"id": "p1", "nome": "Botânico"}, "corretor_id": "u1", "corretor_nome": "Carla", "status": "em_atendimento", "historico": [], "created_by": "s1",
            "timer": {"inicio": "2026-12-01T10:00:00+00:00", "prazo_s": 3600, "atendido_em": None, "vencido_em": None, "modo": "corrido"}}
    await db.leads.insert_many([{**base, "id": "velho", "nome": "ANA", "crm_etapa": "visitou", "created_at": "2026-11-01T10:00:00+00:00"},
                                {**base, "id": "novo", "nome": "BIA", "crm_etapa": "visitou", "created_at": "2026-12-20T10:00:00+00:00"},
                                {**base, "id": "sem", "nome": "CID", "corretor_id": None, "corretor_nome": None, "created_at": "2026-12-20T10:00:00+00:00"},
                                {**base, "id": "fim", "nome": "DAN", "status": "perdido", "created_at": "2026-12-20T10:00:00+00:00"}])
    ordem = lambda r: [x["id"] for x in r if x["crm_etapa"] == "visitou"]  # noqa: E731
    chk("antes: mais novo primeiro", ordem((await rm.meu_crm(None, CARLA))["leads"]) == ["novo", "velho"])
    antes = await db.leads.find_one({"id": "velho"}, {"_id": 0})
    r = await rr.novo_contato("velho", rr.NovoContatoIn(recado=" ligar após 18h "), SDR)
    chk("resposta diz a coluna", r["coluna"] == "Visitou" and r["corretor_nome"] == "Carla", r)
    n = await db.notifications.find({}, {"_id": 0}).to_list(9)
    chk("só o corretor é avisado", [x["user_id"] for x in n] == ["u1"], n)
    chk("aviso diz onde está no kanban e o recado", '"Visitou"' in n[0]["message"] and "ligar após 18h" in n[0]["message"] and n[0]["categoria"] == "lead_voltou", n)
    ld = await db.leads.find_one({"id": "velho"}, {"_id": 0})
    chk("não muda corretor, coluna, status nem cronômetro", all(ld[k] == antes[k] for k in ("corretor_id", "crm_etapa", "status", "timer")), ld)
    chk("sobe ao topo da coluna", ordem((await rm.meu_crm(None, CARLA))["leads"]) == ["velho", "novo"])
    chk("sobe também na visão de todos", ordem(await rd.crm_todos(ADM)) == ["velho", "novo"])
    chk("histórico com quem avisou", ld["historico"][-1]["usuario"] == "Sofia" and "novamente" in ld["historico"][-1]["descricao"], ld["historico"])
    await rr.novo_contato("velho", rr.NovoContatoIn(), SDR)
    chk("pode avisar de novo no mesmo dia", await db.notifications.count_documents({}) == 2)
    await rc.registrar_contato("velho", rc.ContatoIn(tipo="whatsapp"), SDR)
    chk("contato do SDR não tira o selo", (await db.leads.find_one({"id": "velho"}))["reentrada"])
    await rc.registrar_contato("velho", rc.ContatoIn(tipo="whatsapp"), CARLA)
    chk("contato do corretor tira o selo", (await db.leads.find_one({"id": "velho"}))["reentrada"] is None)
    chk("corretor não usa o botão", await erro(rr.novo_contato("novo", rr.NovoContatoIn(), CARLA)) == 403)
    chk("lead sem corretor é recusado", await erro(rr.novo_contato("sem", rr.NovoContatoIn(), ADM)) == 400)
    chk("lead encerrado é recusado", await erro(rr.novo_contato("fim", rr.NovoContatoIn(), ADM)) == 400)
    print("OK", len(OK))
    [print("FALHOU", f) for f in FAIL]
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
