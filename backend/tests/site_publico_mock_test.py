# Teste do site público (vitrine alimentada pelo cadastro), sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/site_publico_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import server, core, tenant, site_publico as sp
from fastapi import HTTPException
db = core.db
OK=[];FAIL=[]
def chk(n,c,i=""): (OK if c else FAIL).append(n+("" if c else f" -> {i}"))
ADM = {"id":"adm","name":"Admin","role":"ADMIN","permissions":["imoveis.ver","tabelas.gerenciar","config.gerenciar"]}
async def main():
    tenant.definir('luh')
    await db.settings.insert_one({"id":"company","nome_fantasia":"LUH IMOVEIS","telefone":"61995298181","creci":"30.713PJ"})
    base = {"publicacao":"aprovado","autorizacao":{"assinada":True,"preco":250000},"endereco":{"bairro":"Ypiranga","cidade":"Valparaíso de Goiás","rua":"secreta"},"proprietarios":["p"],"fotos":["f1","f2"],"tipo":"Casa","dados":{"quartos":"3","area_construida":"90"}}
    await db.imoveis.insert_many([
        {**base,"id":"i1","codigo":"IMV-0001","status":"disponivel","site":{"on":True},"created_at":"2026-12-01"},
        {**base,"id":"i2","codigo":"IMV-0002","status":"vendido","site":{"on":True},"created_at":"2026-12-02"},
        {**base,"id":"i3","codigo":"IMV-0003","status":"disponivel","site":{"on":False},"created_at":"2026-12-03"},
        {**base,"id":"i4","codigo":"IMV-0004","status":"suspenso","site":{"on":True},"created_at":"2026-12-04"},
        {**base,"id":"i5","codigo":"IMV-0005","status":"disponivel","site":{"on":True,"destaque":True},"created_at":"2026-11-01"}])
    await db.loteamentos.insert_many([{"id":"L1","nome":"Unique Residence","cidade":"Santa Maria","uf":"DF","site":{"on":True,"etiqueta":"Lançamento"}},
                                     {"id":"L2","nome":"Desativado","desativado":True,"site":{"on":True}},
                                     {"id":"L3","nome":"Fora","site":{"on":False}}])
    await db.lots.insert_many([{"id":"a","loteamento_id":"L1","status":"vendido"},{"id":"b","loteamento_id":"L1","status":"vendido"}])
    tenant._atual.set(None)
    r = await sp.site_inicio(h="www.luhimoveis.com.br")
    ids = [x["id"] for x in r["itens"]]
    chk("só publicados (sem desmarcado, suspenso, desativado)", set(ids)=={"i1","i2","i5","L1"}, ids)
    chk("destaque primeiro", ids[0]=="i5", ids)
    chk("vendidos no fim", ids[-2:]==["L1","i2"] or set(ids[-2:])=={"L1","i2"}, ids)
    v = {x["id"]:x for x in r["itens"]}
    chk("imóvel vendido com faixa", v["i2"]["vendido"] and not v["i1"]["vendido"])
    chk("produto 100% vendido", v["L1"]["vendido"], v["L1"])
    chk("dados do card", v["i1"]["valor"]==250000 and v["i1"]["quartos"]==3 and v["i1"]["area"]==90 and v["i1"]["foto_id"]=="f1", v["i1"])
    chk("empresa", r["empresa"]["nome"] and r["empresa"]["whatsapp"]=="61995298181", r["empresa"])
    d = await sp.site_imovel("imv-0001", h=None)
    chk("detalhe por código, sem rua/proprietário", d["item"]["codigo"]=="IMV-0001" and "proprietarios" not in d["item"] and "rua" not in str(d["item"]) and d["item"]["fotos"]==["f1","f2"], d["item"])
    try:
        await sp.site_imovel("i3"); chk("desmarcado dá 404", False)
    except HTTPException as e: chk("desmarcado dá 404", e.status_code==404)
    # retirar do site
    tenant.definir('luh')
    await sp.publicar_produto("L1", sp.PubIn(on=False), user=ADM)
    try:
        await sp.destaque(sp.DestaqueIn(tipo_item="produto", id="L1", on=True), user=ADM); chk("destaque exige publicado", False)
    except HTTPException as e: chk("destaque exige publicado", e.status_code==400)
    tenant._atual.set(None)
    r = await sp.site_inicio(h=None)
    chk("produto retirado some", "L1" not in [x["id"] for x in r["itens"]])
    # domínio
    tenant.definir('luh')
    await sp.salvar_cfg(sp.SiteCfgIn(dominios=["https://www.LuhImoveis.com.br/"], whatsapp="61900000000"), user=ADM)
    s = await db.settings.find_one({"id":"site"},{"_id":0})
    chk("domínio normalizado", s["dominios"]==["luhimoveis.com.br"], s)
    class R: headers={"host":"www.luhimoveis.com.br"}
    chk("reconhece domínio", (await sp.e_site(R(), h=None))["site"])
    chk("outro domínio não", not (await sp.e_site(R(), h="app.imobi360.com"))["site"])
    # contato vira lead
    tenant._atual.set(None)
    try:
        await sp.site_contato(sp.ContatoSiteIn(nome="Ana", whatsapp="61 98888-7777", lgpd=False)); chk("exige lgpd", False)
    except HTTPException as e: chk("exige lgpd", e.status_code==400)
    tenant._atual.set(None)
    c = await sp.site_contato(sp.ContatoSiteIn(nome="Ana", whatsapp="61 98888-7777", lgpd=True, tipo_item="imovel", item_id="i1"), h="luhimoveis.com.br")
    ld = await db.leads.find_one({"nome":"ANA"},{"_id":0})
    chk("lead criado com origem site", ld and "Site" in str(ld.get("origem")) and "IMV-0001" in ld["contatos"][0]["mensagem"] and ld.get("imobiliaria_id")=="luh", ld)
    chk("devolve whatsapp", c["whatsapp"] and c["whatsapp"].startswith("https://wa.me/55"), c)
asyncio.run(main())
print("\n".join("OK  "+x for x in OK)); print("\n".join("FALHOU "+x for x in FAIL)); print(f"{len(OK)} ok, {len(FAIL)} falhas"); sys.exit(1 if FAIL else 0)
