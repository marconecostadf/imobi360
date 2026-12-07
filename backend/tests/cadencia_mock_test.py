# Teste funcional da cadência sem Mongo real. Requer: pip install mongomock-motor. Rodar: python backend/tests/cadencia_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta
import server, core, tenant, cadencia as C, rodada_crm, routes_leads, routes_crm
tenant.definir('luh')
EV=[]
async def bloq(*a, **k): EV.append(a[:3])
for m in (C, core, rodada_crm, routes_leads, routes_crm):
    if hasattr(m,'notify'): m.notify = bloq
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
U1={"id":"u1","name":"Carla Souza","role":"CORRETOR","permissions":["leads.ver","agenda.ver"]}
G={"id":"g1","name":"Gerente","role":"GERENTE","permissions":["leads.ver","leads.gerenciar","agenda.ver","followup.equipe","followup.config"]}
def lead(i, **k):
    d={"id":i,"nome":f"Ana {i} Ribeiro","telefone":"61999990000","produto":{"id":"p1","nome":"Botânico"},"corretor_id":"u1","corretor_nome":"Carla Souza",
       "status":"atribuido","crm_etapa":"novo","encerrado":None,"created_at":core.iso(),"historico":[]}
    d.update(k); return d
async def main():
    await db.users.insert_many([{"id":"u1","name":"Carla Souza","role":"CORRETOR","active":True,"superior_id":"g1"},{"id":"g1","name":"Gerente","role":"GERENTE","active":True}])
    c = await C.cfg(); chk("cfg 14 dias", len(c["dias"])==14 and c["ativo"])
    await db.leads.insert_one(lead("L1"))
    await db.leads.insert_one(lead("Lold", created_at=(datetime.now()-timedelta(days=3)).astimezone().isoformat()))
    await C.cadencia_tick(forcar=True)
    l1 = await db.leads.find_one({"id":"L1"}); lo=await db.leads.find_one({"id":"Lold"})
    chk("auto inicia lead novo", (l1.get("cadencia") or {}).get("dia")==1, l1.get("cadencia"))
    chk("não inicia lead antigo", "cadencia" not in lo)
    await rodada_crm.fu_padrao_tick(forcar=True)
    l1 = await db.leads.find_one({"id":"L1"})
    chk("fu padrão não pega lead em cadência", not (l1.get("fu_padrao") or {}).get("ativo"), l1.get("fu_padrao"))
    st = await C.estado_lead(l1)
    chk("texto preenchido sem colchete conhecido", "[primeiro nome" not in st["dia"]["ligacao"] and "Ana" in st["dia"]["ligacao"] and "Carla" in st["dia"]["ligacao"], st["dia"]["ligacao"])
    chk("respostas do dia primeiro", st["respostas"][0]["chave"]=="morar" and st["respostas"][0]["do_dia"])
    p = await C.programacao("u1")
    chk("programação lead novo", p["pendentes"] and p["pendentes"][0]["tag"]=="novo" and p["pendentes"][0]["acao"]=="Ligar", p["pendentes"])
    r = await C.acao("L1", C.AcaoIn(acao="ligou", resultado="nao_atendeu"), U1)
    p = await C.programacao("u1")
    chk("ligou sem atender sai da lista", not any(i["lead_id"]=="L1" for i in p["pendentes"]) and any(i["lead_id"]=="L1" for i in p["feitos"]))
    await db.leads.update_one({"id":"L1"},{"$set":{"cadencia.wpp_libera":(core.now()-timedelta(minutes=1)).isoformat()}})
    await C.cadencia_tick(forcar=True)
    l1 = await db.leads.find_one({"id":"L1"})
    chk("whats liberado", l1["cadencia"]["etapa"]=="wpp" and any("Hora do WhatsApp" in str(e) for e in EV), l1["cadencia"])
    p = await C.programacao("u1"); chk("volta para lista com whats", any(i["lead_id"]=="L1" and i["acao"]=="Enviar WhatsApp" for i in p["pendentes"]))
    await C.acao("L1", C.AcaoIn(acao="wpp"), U1)
    await db.leads.update_one({"id":"L1"},{"$set":{"cadencia.data":(C.hoje()-timedelta(days=1)).isoformat()}})
    await C.cadencia_tick(forcar=True)
    l1 = await db.leads.find_one({"id":"L1"})
    chk("avança para dia 2", l1["cadencia"]["dia"]==2 and l1["cadencia"]["etapa"]=="ligar", l1["cadencia"])
    amanha=(datetime.now(C.TZ)+timedelta(days=1)).replace(hour=10,minute=0,second=0,microsecond=0).isoformat()
    r = await C.acao("L1", C.AcaoIn(acao="respondeu", resposta="r_liga", quando=amanha), U1)
    l1 = await db.leads.find_one({"id":"L1"}); ag = await db.agenda.find_one({"lead_id":"L1"})
    chk("respondeu sai da cadência", l1["cadencia"]["status"]=="resp" and l1["cadencia"]["resp_dia"]==2 and l1["resp_nivel"]==1, l1["cadencia"])
    chk("agenda retorno criada", ag and ag["tipo"]=="retorno")
    # dia 14 -> congela, reativa
    await db.leads.insert_one(lead("L2", cadencia={"ativo":True,"status":"cad","dia":14,"data":(C.hoje()-timedelta(days=1)).isoformat(),"etapa":"aguardando","iniciado_em":core.iso(),"reativacao":0}))
    await C.cadencia_tick(forcar=True)
    l2 = await db.leads.find_one({"id":"L2"})
    chk("dia 14 congela 30d", l2["cadencia"]["status"]=="cong" and l2["cadencia"]["reativar_em"]==(C.hoje()+timedelta(days=30)).isoformat(), l2["cadencia"])
    await db.leads.update_one({"id":"L2"},{"$set":{"cadencia.reativar_em":C.hoje().isoformat()}})
    await C.cadencia_tick(forcar=True); l2 = await db.leads.find_one({"id":"L2"})
    chk("reativa", l2["cadencia"]["status"]=="reat" and l2["cadencia"]["reativacao"]==1, l2["cadencia"])
    st = await C.estado_lead(l2); chk("texto reativação", "Reativação de 30" in st["dia"]["titulo"])
    p = await C.programacao("u1"); chk("reativação na lista", any(i["lead_id"]=="L2" and i["tag"]=="reativacao" for i in p["pendentes"]))
    await C.acao("L2", C.AcaoIn(acao="semresp"), U1); l2 = await db.leads.find_one({"id":"L2"})
    chk("reativação sem resposta congela de novo", l2["cadencia"]["status"]=="cong" and l2["cadencia"]["reativar_em"], l2["cadencia"])
    # congelar por resposta
    await db.leads.insert_one(lead("L3", created_at=core.iso()))
    await C.acao("L3", C.AcaoIn(acao="iniciar"), U1)
    try:
        await C.acao("L3", C.AcaoIn(acao="respondeu", resposta="r_agora", quando=C.hoje().isoformat()), U1); chk("congelar hoje recusa", False)
    except Exception as e: chk("congelar hoje recusa", "futura" in str(getattr(e,'detail',e)))
    await C.acao("L3", C.AcaoIn(acao="respondeu", resposta="r_agora", quando=(C.hoje()+timedelta(days=45)).isoformat()), U1)
    l3 = await db.leads.find_one({"id":"L3"}); chk("congelado por resposta", l3["cadencia"]["status"]=="cong" and l3["cadencia"]["resp_dia"]==1)
    # perdido
    await db.leads.insert_one(lead("L4")); await C.acao("L4", C.AcaoIn(acao="iniciar"), U1)
    await C.acao("L4", C.AcaoIn(acao="respondeu", resposta="r_comprou"), U1); l4=await db.leads.find_one({"id":"L4"})
    chk("comprou = perdido", l4["status"]=="perdido" and "Comprou" in l4["motivo_perda"] and l4["cadencia"]["status"]=="perd")
    # visita + folha
    await db.leads.insert_one(lead("L5")); await C.acao("L5", C.AcaoIn(acao="iniciar"), U1)
    r = await C.acao("L5", C.AcaoIn(acao="respondeu", resposta="c1", quando=amanha), U1)
    l5=await db.leads.find_one({"id":"L5"}); chk("visita nível 4", l5["resp_nivel"]==4 and r.get("agendamento"))
    f = await C.ver_folha(r["agendamento"], U1); chk("folha 7 momentos", len(f["momentos"])==7 and "Ana" in f["momentos"][1]["script"])
    await C.salvar_folha(r["agendamento"], C.FolhaIn(folha={"fez_sentido":"localização e tamanho do lote","duvida_real":"condicao","proximo_passo":"Vou te mandar a simulação hoje"}), U1)
    pv = await C.pos_visita(r["agendamento"], U1); chk("pós-visita", "condição de pagamento" in pv["texto"] and "localização" in pv["texto"], pv["texto"])
    # conversa e objeção
    for k in ("respondeu","objetivo","motivo","regiao","prazo","capacidade"):
        cv = await C.conversa("L1", C.ConversaIn(portao=k), U1)
    chk("conversa nível 3 e etapa 3", cv["nivel"]==3 and cv["conversa"]["etapa"]==3, (cv["nivel"], cv["conversa"]["etapa"]))
    cv = await C.conversa("L1", C.ConversaIn(temperatura="quente"), U1); chk("temperatura avança etapa", cv["conversa"]["etapa"]==4)
    ob = await C.objecoes_lead("L1", U1); chk("12 objeções", len(ob["objecoes"])==12 and all(len(o["leituras"])==6 for o in ob["objecoes"]))
    r = await C.registrar_objecao("L1", C.ObjecaoIn(objecao=1, leitura=0), U1); chk("registra objeção", r["acao"]=="simulador")
    # gestor
    e = await C.equipe(G); chk("equipe", e["corretores"] and e["corretores"][0]["corretor_nome"]=="Carla Souza", e)
    pl = await C.placar(user=G); chk("placar", pl["totais"]["iniciados"]>=4 and pl["por_dia"][1]>=1 and pl["objecoes"][0]["objecao"]=="Tá caro", pl["totais"])
    await db.leads.insert_one(lead("L7")); await C.acao("L7", C.AcaoIn(acao="iniciar"), U1)
    lin = await C.resumo_linha("u1"); chk("resumo linha", lin.startswith("Programação do dia"), lin)
    # tira de cadência quando perdido por fora
    await db.leads.insert_one(lead("L6")); await C.acao("L6", C.AcaoIn(acao="iniciar"), U1)
    await db.leads.update_one({"id":"L6"},{"$set":{"status":"perdido"}}); await C.cadencia_tick(forcar=True)
    l6=await db.leads.find_one({"id":"L6"}); chk("para cadência de perdido", not l6["cadencia"]["ativo"])
    # config put
    c = await C.cfg(); c["dias"][0]["titulo"]="Primeiro contato"
    await C.put_cfg(C.CfgIn(**{k:c[k] for k in ("ativo","auto_iniciar","horas_whats","pular_domingo","dias","reativacao","respostas","geral")}), G)
    c = await C.cfg(); chk("config salva", c["dias"][0]["titulo"]=="Primeiro contato")
    print("OK", len(OK)); print("\n".join("FAIL "+f for f in FAIL))
asyncio.run(main())
