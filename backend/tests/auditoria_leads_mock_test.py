# Teste da auditoria dos leads (aba Leads em Atividades) e da retenção de 6 meses, sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/auditoria_leads_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta, timezone
import server, core, tenant, routes_crm, routes_sdr
import asyncio
from datetime import datetime, timedelta, timezone
import server, core, tenant, lead_auditoria as la, routes_leads
tenant.definir('luh')
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
ago = lambda **k: (datetime.now(timezone.utc) - timedelta(**k)).isoformat()
ADM = {"id":"adm","name":"Admin","role":"ADMIN","permissions":["auditoria.ver","leads.gerenciar"]}
CARLA = {"id":"u1","name":"Carla Souza","role":"CORRETOR","permissions":["leads.ver"]}
async def main():
    await db.leads.insert_many([
        {"id":"A","nome":"JOAO SILVA","telefone":"61999998888","email":"","tipo_imovel":"","produto":{"id":"p1","nome":"Botânico"},"corretor_id":"u1","corretor_nome":"Carla Souza",
         "status":"atribuido","atribuido_em":ago(minutes=12),"visto":False,
         "historico":[{"data":ago(minutes=12),"usuario":"Sistema","descricao":"Atribuído a Carla Souza — Roleta"},{"data":ago(days=200),"usuario":"X","descricao":"evento antigo"}],
         "observacoes":[{"id":"o1","data":ago(minutes=5),"autor":"Carla Souza","texto":"cliente pediu retorno"}]},
        {"id":"B","nome":"MARIA","telefone":"61911112222","produto":{"id":"p2","nome":"Unique"},"corretor_id":"u2","corretor_nome":"Pedro",
         "historico":[{"data":ago(hours=1),"usuario":"Pedro","descricao":"Status: atribuido → em_atendimento"}]}])
    ld = await db.leads.find_one({"id":"A"},{"_id":0})
    await la.registrar_recepcao(ld, CARLA)
    await la.registrar_recepcao({**ld}, CARLA)  # segunda vez não duplica
    a = await db.leads.find_one({"id":"A"},{"_id":0})
    rec = [h for h in a["historico"] if h["descricao"].startswith("Recebido por")]
    chk("recepção registrada 1 vez", len(rec)==1 and a["visto"] and a.get("recebido_em"), a["historico"])
    chk("recepção com tempo", "12 min após a atribuição" in rec[0]["descricao"], rec)
    m = la.diff_dados(a, {"nome":"JOAO S","email":"","telefone":"61999998888","tipo_imovel":"","produto":{"id":"p2","nome":"Unique"}})
    chk("diff edição", m=="Nome: JOAO SILVA → JOAO S; Produto: Botânico → Unique", m)
    r = await la.auditoria_leads(q=None, tipo=None, lead_id=None, user=ADM)
    descs = [x["descricao"] for x in r]
    chk("junta histórico e observações", "Observação: cliente pediu retorno" in descs and any(d.startswith("Recebido por") for d in descs), descs)
    chk("fora de 6 meses não aparece", "evento antigo" not in descs, descs)
    chk("ordenado do mais novo", [x["data"] for x in r]==sorted([x["data"] for x in r], reverse=True))
    r = await la.auditoria_leads(q="9888", tipo=None, lead_id=None, user=ADM)
    chk("busca por telefone", r and all(x["lead_id"]=="A" for x in r), r)
    r = await la.auditoria_leads(q="pedro", tipo=None, lead_id=None, user=ADM)
    chk("busca por corretor", r and all(x["lead_id"]=="B" for x in r), r)
    r = await la.auditoria_leads(q=None, tipo="recepcao", lead_id=None, user=ADM)
    chk("filtro recepção", len(r)==1 and r[0]["descricao"].startswith("Recebido"), r)
    r = await la.auditoria_leads(q=None, tipo=None, lead_id=None, user=CARLA)
    chk("corretor só vê os dele", r and all(x["lead_id"]=="A" for x in r), r)
    await db.activities.insert_many([{"id":"a1","created_at":ago(days=200)},{"id":"a2","created_at":ago(days=10)}])
    await db.audit.insert_many([{"id":"x1","action":"lead.atribuido","created_at":ago(days=190)},{"id":"x2","action":"usuario.cadastro_concluido","created_at":ago(days=190)},{"id":"x3","action":"lead.criado","created_at":ago(days=1)}])
    res = await la.limpar()
    chk("retenção apaga o que passou de 6 meses", res=={"atividades":1,"auditoria":1}, res)
    chk("mantém recentes e histórico de cadastro", {x["id"] async for x in db.audit.find({})}=={"x2","x3"} and {x["id"] async for x in db.activities.find({})}=={"a2"})
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
asyncio.run(main())
