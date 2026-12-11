# Teste do lead vencido que volta para a roleta (opção no produto), sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/vencido_roleta_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta, timezone
import server, core, tenant, routes_crm, routes_sdr
tenant.definir('luh')
EV, ENV = [], []
async def bloq(*a, **k): EV.append((a[:3], k))
routes_crm.notify = bloq
async def rol(pid): return {"id": "r1", "nome": "Roleta Botânico"} if pid != "sem" else None
async def env(lead, r, user=None): ENV.append((lead["id"], r["id"], lead.get("corretor_id"))); return None
routes_sdr.roleta_do_produto, routes_sdr.enviar_para_roleta = rol, env
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
def lead(i, pid, **k):
    ini = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    d={"id":i,"nome":f"Ana {i}","telefone":"61999990000","produto":{"id":pid,"nome":pid},"corretor_id":"u1","corretor_nome":"Carla Souza","status":"atribuido",
       "historico":[],"timer":{"inicio":ini,"atribuido_em":ini,"prazo_s":3600,"modo":"corrido","horario":{},"aviso":True,"atendido_em":None,"vencido_em":None}}
    d.update(k); return d
async def main():
    await db.users.insert_many([{"id":"u1","name":"Carla Souza","role":"CORRETOR","active":True}])
    await db.loteamentos.insert_many([{"id":"pon","nome":"Ligado","redistribuir_vencido":True},{"id":"poff","nome":"Desligado"},{"id":"sem","nome":"Sem roleta","redistribuir_vencido":True}])
    await db.leads.insert_many([lead("A","pon"), lead("B","poff"), lead("C","pon", proprio=True), lead("D","sem")])
    await routes_crm.timer_tick()
    a = await db.leads.find_one({"id":"A"}, {"_id":0})
    chk("A saiu do corretor", a["corretor_id"] is None and a["status"]=="novo" and a["timer"] is None, a)
    chk("A enviado para a roleta", ("A","r1",None) in ENV, ENV)
    chk("A um só evento vencido", [e["resultado"] for e in a.get("timer_eventos",[])]==["vencido"], a.get("timer_eventos"))
    chk("A transferência registrada", a["transferencias"][0]["para"]=="roleta" and a["transferencias"][0]["por"]=="Sistema", a.get("transferencias"))
    chk("aviso menciona roleta", any("devolvido para a roleta Roleta Botânico" in x[0][2] for x in EV if x[0][0]=="lead.vencido"), EV)
    b = await db.leads.find_one({"id":"B"}, {"_id":0})
    chk("B (opção desligada) fica vencido com o corretor", b["corretor_id"]=="u1" and b["status"]=="vencido")
    c = await db.leads.find_one({"id":"C"}, {"_id":0})
    chk("C (lead próprio) fica com o corretor", c["corretor_id"]=="u1" and c["status"]=="vencido")
    d = await db.leads.find_one({"id":"D"}, {"_id":0})
    chk("D (sem roleta) fica com o corretor e registra", d["corretor_id"]=="u1" and d["status"]=="vencido" and "não há roleta ativa" in d["historico"][-1]["descricao"], d["historico"])
    chk("só A foi para a roleta", [e[0] for e in ENV]==["A"], ENV)
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
asyncio.run(main())
