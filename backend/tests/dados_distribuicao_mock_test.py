# Nome, interesse (produto) e origem corrigidos na tela de distribuir/redistribuir/transferir. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/dados_distribuicao_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from fastapi import HTTPException
import server, core, tenant, routes_crm, routes_sdr, routes_leads, rodada_crm, dados_distribuicao
from dados_distribuicao import DadosLead
tenant.definir('luh')
ENV, AVISOS = [], []
async def nada(*a, **k): return None
async def avisa(tipo, *a, **k): AVISOS.append((tipo, k.get("extra_users")))
for m in (routes_crm, routes_leads, rodada_crm): m.notify, m.audit = avisa, nada
dados_distribuicao.audit = nada
async def rol(pid): return {"id": "r" + pid, "nome": "Roleta " + pid, "status": "ativa"} if pid in ("pU", "pB") else None
async def env(lead, r, user=None): ENV.append((lead["id"], r["id"], lead["produto"]["id"], lead["nome"])); return {"nome": "Jacy"}
routes_sdr.roleta_do_produto, routes_sdr.enviar_para_roleta = rol, env
async def ids(user): return None
routes_sdr.equipe_ids = rodada_crm.visible_owner_ids = ids
async def ger(uid): return {"id": "g" + uid}
rodada_crm.manager_of = ger
async def prods(): return [{"id":"pU","nome":"Unique"},{"id":"pB","nome":"Botânico"},{"id":"imoveis","nome":"Imóveis de terceiros"}]  # mongomock não tem collation
routes_leads.produtos = prods
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
async def erro(coro):
    try: await coro
    except HTTPException as e: return e
P = ["leads.distribuir","leads.gerenciar","leads.transferir"]
GER = {"id":"g1","name":"Gil Gerente","role":"ADMIN","permissions":P}
SDR = {"id":"s1","name":"Sara SDR","role":"SDR","permissions":P}
def lead(i, **k):
    d = {"id": i, "nome": "JOAO", "telefone": "61999990000", "produto": {"id": "pU", "nome": "Unique"}, "interesse": {"id":"iU","nome":"UNIQUE","produto_id":"pU"}, "origem": "Faixas",
         "corretor_id": "u9", "corretor_nome": "Pedro", "status": "atribuido", "historico": [], "oferta": None, "roleta": {"id":"rpU","nome":"Roleta pU"}}
    d.update(k); return d
get = lambda i: db.leads.find_one({"id": i}, {"_id": 0})
async def main():
    await db.interesses.insert_many([{"id": i, "nome": n, "produto_id": p, "ativo": a} for i,n,p,a in (("iU","UNIQUE","pU",True),("iB","BOTÂNICO","pB",True),("iO","OUTROS",None,True),("iX","VELHO","pB",False))])
    await db.lead_origens.insert_many([{"id": o, "descricao": o, "ativa": True} for o in ("Faixas","Campanha Meta")])
    await db.users.insert_many([{"id":"u1","name":"Ana","active":True,"role":"CORRETOR"},{"id":"u2","name":"Foca","active":True,"role":"CORRETOR","produto":{"modo":"focado","itens":["pU"]}}])
    await db.leads.insert_many([lead(x) for x in "ABCDEFGH"] + [lead("Z", corretor_id=None, corretor_nome=None, status="novo")])
    T = DadosLead(nome=" joão silva ", interesse_id="iB", origem="Campanha Meta")

    r = await routes_crm.distribuir_interesse_previa(routes_crm.LeadIdsIn(lead_ids=["A"], dados=DadosLead(interesse_id="iB")), GER)
    chk("prévia usa o interesse escolhido", r["leads"][0]["roleta"]["id"]=="rpB", r)
    chk("prévia não salva", (await get("A"))["interesse"]["id"]=="iU")
    r = await routes_crm.distribuir_interesse_previa(routes_crm.LeadIdsIn(lead_ids=["A"], dados=DadosLead(interesse_id="iO")), GER)
    chk("prévia com OUTROS pede interesse", r["leads"][0]["situacao"]=="sem_interesse", r)
    r = await routes_crm.roleta_indicada(routes_crm.LeadIdsIn(lead_ids=["Z"], dados=DadosLead(interesse_id="iB")), GER)
    chk("roleta indicada acompanha o produto novo", r["roleta"] and r["roleta"]["id"]=="rpB", r)

    await routes_crm.distribuir_interesse(routes_crm.DistInteresseIn(lead_ids=["A"], dados=T), GER)
    a = await get("A"); hs = [h["descricao"] for h in a["historico"]]
    chk("roleta do interesse novo, já com o nome novo", ENV[-1]==("A","rpB","pB","JOÃO SILVA"), ENV)
    chk("A salvo", (a["nome"],a["interesse"]["id"],a["produto"]["id"],a["origem"],a["origem_original"])==("JOÃO SILVA","iB","pB","Campanha Meta","Faixas"), a)
    chk("A histórico", any(h.startswith("Nome: JOAO → JOÃO SILVA") for h in hs) and any(h.startswith("Interesse: UNIQUE → BOTÂNICO") for h in hs) and any(h.startswith("Origem: Faixas → Campanha Meta") for h in hs), hs)

    await routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["B"], corretor_id="u1", dados=T), GER)
    b = await get("B")
    chk("B atribuído com os dados novos", (b["corretor_id"],b["nome"],b["produto"]["id"],b["origem"])==("u1","JOÃO SILVA","pB","Campanha Meta"), b)
    e = await erro(routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["C"], corretor_id="u2", dados=T), GER))
    c = await get("C")
    chk("C confere o produto novo com o corretor", e and e.status_code==409, e)
    chk("C recusado não muda nada", (c["nome"],c["interesse"]["id"],c["origem"],c["historico"])==("JOAO","iU","Faixas",[]), c)
    await routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["C"], corretor_id="u2", dados=T, confirmar_excecao=True), GER)
    chk("C com exceção confirmada salva", (await get("C"))["nome"]=="JOÃO SILVA")

    await rodada_crm.transferir(rodada_crm.TransfIn(lead_ids=["D"], corretor_id="u1", dados=T), GER)
    d = await get("D")
    chk("D transferido com os dados novos", (d["corretor_id"],d["nome"],d["produto"]["id"],d["origem"])==("u1","JOÃO SILVA","pB","Campanha Meta"), d)

    e = await erro(routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["E"], corretor_id="u1", dados=T), SDR))
    d = await get("E")
    chk("SDR não altera a origem, e nada é salvo", e and e.status_code==403 and d["nome"]=="JOAO" and d["corretor_id"]=="u9", (e, d))
    await routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["E"], corretor_id="u1", dados=DadosLead(nome="Zé", interesse_id="iO")), SDR)
    d = await get("E")
    chk("SDR altera nome e interesse; OUTROS vira imóvel genérico", (d["nome"],d["interesse"]["id"],d["produto"]["id"])==("ZÉ","iO","imoveis"), d)

    e = await erro(routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["F","G"], corretor_id="u1", dados=T), GER))
    chk("dados só com 1 lead", e and e.status_code==400, e)
    e = await erro(routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["F"], corretor_id="u1", dados=DadosLead(nome="  ")), GER))
    chk("nome vazio barra", e and e.status_code==400, e)
    e = await erro(routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["F"], corretor_id="u1", dados=DadosLead(interesse_id="iX")), GER))
    chk("interesse inativo barra", e and e.status_code==400, e)
    await routes_leads.atribuir(routes_leads.AtribuirIn(lead_ids=["F","G"], corretor_id="u1"), GER)
    f = await get("F")
    chk("sem dados segue como antes", f["corretor_id"]=="u1" and f["nome"]=="JOAO" and not any(h["descricao"].startswith("Nome:") for h in f["historico"]), f)
    chk("corretor anterior não recebe aviso", AVISOS and not any("u9" in (u or []) for _, u in AVISOS), AVISOS)
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]
    sys.exit(bool(FAIL))
asyncio.run(main())
