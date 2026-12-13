# Teste da distribuição pelo interesse do lead (roleta do produto do interesse), sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/distribuir_interesse_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from fastapi import HTTPException
import server, core, tenant, routes_crm, routes_sdr
tenant.definir('luh')
ENV = []
async def nada(*a, **k): return None
routes_crm.notify = nada; routes_crm.audit = nada
async def rol(pid): return {"id": "r" + pid, "nome": "Roleta " + pid} if pid != "pS" else None
async def env(lead, r, user=None): ENV.append((lead["id"], r["id"], lead["produto"]["id"])); return {"nome": "Jacy"}
routes_sdr.roleta_do_produto, routes_sdr.enviar_para_roleta = rol, env
import routes_leads
async def prods(): return [{"id":"pU","nome":"Unique"},{"id":"pB","nome":"Botânico"},{"id":"pS","nome":"Sem roleta"}]  # mongomock não tem collation
routes_leads.produtos = prods
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
SDR = {"id":"s1","name":"Sara SDR","role":"ADMIN","permissions":["leads.distribuir","leads.gerenciar"]}
I = lambda i, n, p: {"id": i, "nome": n, "produto_id": p, "ativo": True}
def lead(i, it, pid="pU", **k):
    d = {"id": i, "nome": f"Lead {i}", "telefone": "61999990000", "produto": {"id": pid, "nome": pid}, "interesse": it, "corretor_id": None, "corretor_nome": None,
         "status": "novo", "historico": [], "oferta": None}
    d.update(k); return d
async def main():
    await db.loteamentos.insert_many([{"id":"pU","nome":"Unique"},{"id":"pB","nome":"Botânico"},{"id":"pS","nome":"Sem roleta"}])
    iu, ib, io, isr = I("iU","UNIQUE","pU"), I("iB","BOTÂNICO","pB"), I("iO","OUTROS",None), I("iS","SEM ROLETA","pS")
    await db.interesses.insert_many([dict(x) for x in (iu, ib, io, isr)])
    sel = lambda x: {"id": x["id"], "nome": x["nome"], "cor": None, "produto_id": x["produto_id"]}
    await db.leads.insert_many([lead("A", sel(ib), "pU"), lead("B", sel(iu)), lead("C", sel(io)), lead("D", sel(isr)),
                                lead("E", sel(iu), corretor_id="u9", corretor_nome="Pedro", status="atribuido")])
    pv = {x["lead_id"]: x for x in (await routes_crm.distribuir_interesse_previa(routes_crm.LeadIdsIn(lead_ids=list("ABCDE")), SDR))["leads"]}
    chk("prévia A pela roleta do interesse (Botânico)", pv["A"]["situacao"]=="ok" and pv["A"]["roleta"]["id"]=="rpB", pv["A"])
    chk("prévia C sem interesse (OUTROS)", pv["C"]["situacao"]=="sem_interesse", pv["C"])
    chk("prévia D sem roleta", pv["D"]["situacao"]=="sem_roleta", pv["D"])
    chk("prévia não vaza internos", not any(k.startswith("_") for x in pv.values() for k in x), pv)
    try:
        await routes_crm.distribuir_interesse(routes_crm.DistInteresseIn(lead_ids=["A","C"]), SDR); chk("C sem interesse barra", False)
    except HTTPException as e:
        chk("C sem interesse barra", e.status_code==400 and "sem interesse" in e.detail, e.detail)
    chk("nada enviado quando barra", ENV==[], ENV)
    r = await routes_crm.distribuir_interesse(routes_crm.DistInteresseIn(lead_ids=["A","B","C","E"], interesses={"C":"iU"}), SDR)
    chk("enviados", sorted(ENV)==[("A","rpB","pB"),("B","rpU","pU"),("C","rpU","pU"),("E","rpU","pU")], ENV)
    chk("retorna corretor", all(x["ofertado_a"]=="Jacy" for x in r["enviados"]), r)
    a = await db.leads.find_one({"id":"A"},{"_id":0})
    chk("A produto ajustado ao interesse", a["produto"]["id"]=="pB" and "Produto ajustado ao interesse" in a["historico"][-1]["descricao"], a)
    c = await db.leads.find_one({"id":"C"},{"_id":0})
    chk("C interesse cadastrado", c["interesse"]["id"]=="iU" and any("Interesse cadastrado" in h["descricao"] for h in c["historico"]), c)
    e = await db.leads.find_one({"id":"E"},{"_id":0})
    chk("E saiu do corretor anterior", e["corretor_id"] is None and e["transferencias"][0]["de"]=="Pedro", e)
    try:
        await routes_crm.distribuir_interesse(routes_crm.DistInteresseIn(lead_ids=["D"]), SDR); chk("D sem roleta barra", False)
    except HTTPException as x:
        chk("D sem roleta barra", "Não há roleta ativa" in x.detail, x.detail)
    try:
        await routes_crm.distribuir_interesse(routes_crm.DistInteresseIn(lead_ids=["C"], interesses={"C":"iO"}), SDR); chk("interesse sem produto recusado", False)
    except HTTPException as x:
        chk("interesse sem produto recusado", "ligado a um produto" in x.detail, x.detail)
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
asyncio.run(main())
