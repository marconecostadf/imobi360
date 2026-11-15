import asyncio, os, json, requests, sys
from dotenv import load_dotenv; load_dotenv('/app/backend/.env')
from motor.motor_asyncio import AsyncIOMotorClient
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split('\n')[0].strip() + "/api"
ADM = '673fbd3e-eb8b-4a34-b3ba-bad4cccaa75a'
LID, LOTE = "99475aa1-0ad1-428f-8839-e565634a9fc1", "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e"
VARIANTE = sys.argv[1] if len(sys.argv) > 1 else "antiga"
async def m():
    tok = requests.post(API + "/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    H = {"Authorization": f"Bearer {tok}"}
    res = requests.post(API + "/calc", headers=H, json={"loteamento_id": LID, "lote_id": LOTE, "params": {"entrada_tipo": "pct", "entrada_valor": 8}}).json()
    lot = await db.lots.find_one({"id": LOTE}, {"_id": 0})
    json.dump({"status": lot.get("status"), "reserva_id": lot.get("reserva_id"), "reserva_tipo": lot.get("reserva_tipo"), "reserva_corretor_id": lot.get("reserva_corretor_id")}, open("/tmp/lot_bk.json", "w"))
    l = await db.loteamentos.find_one({"id": LID}, {"_id": 0})
    if VARIANTE == "texto":
        fmt = lambda v: "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        for pa in res["entrada"]["partes"]:
            pa["valor"] = fmt(pa["valor"]); pa.pop("divisao", None)
            for x in pa["parcelas"]:
                x["valor"] = fmt(x["valor"]); x.pop("tipo", None)
        for pl in res["planos"]:
            for se in pl["series"]:
                se["valor"] = fmt(se["valor"]); se.pop("inicio", None)
        res["valor_final"] = fmt(res["valor_final"]); res["valor_base"] = None
        res["entrada"].pop("quadro", None); res.pop("composicoes", None)
        await db.loteamentos.update_one({"id": LID}, {"$set": {"regras_comissao.corretor.valor": "2,5", "regras_comissao.gerente.valor": "0,5"}})
        VAR = "antiga"
    else:
        VAR = VARIANTE
    if VAR == "antiga":
        res["entrada"].pop("quadro", None); res.pop("composicoes", None); res.pop("descontos_tabela", None)
        cli = {"id": "test-cli-prop", "nome": "TEST CLIENTE PROP", "doc_numero": "52998224725", "whatsapp": "61999998888", "email": None, "endereco": None, "conjuge": None, "estado_civil": None}
        corretor = {"id": ADM, "name": "Administrador LUH"}
        empresa = {}
    else:
        cli = {"id": "test-cli-prop", "nome": "TEST CLIENTE PROP", "doc_numero": "52998224725", "whatsapp": "+5561999998888", "email": "t@t.com", "endereco": {"cidade": "Brasília", "uf": "DF", "pais": "Brasil"}, "conjuge": {}}
        corretor = {"id": ADM, "name": "Administrador LUH", "genero": "masculino", "cargo": "Gerente"}
        empresa = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    await db.people.update_one({"id": cli["id"]}, {"$set": {**cli, "tipos": ["cliente"], "owner_id": ADM, "historico": []}}, upsert=True)
    pid, rid = "test-prop-old", "test-res-old"
    await db.reservas.insert_one({"id": rid, "lote_id": LOTE, "loteamento_id": LID, "loteamento_nome": l["nome"], "quadra": lot["quadra"], "lote": lot["lote"], "corretor_id": ADM, "cliente_id": cli["id"], "tipo": "aprovacao", "status": "ativa", "proposta_id": pid, "historico": [], "created_at": "2026-10-01T10:00:00+00:00"})
    await db.lots.update_one({"id": LOTE}, {"$set": {"status": "reservado", "reserva_id": rid, "reserva_tipo": "aprovacao"}})
    p = {"id": pid, "numero": 9901, "status": "aguardando_aprovacao", "orcamento_id": None, "cliente_id": cli["id"], "cliente": cli,
         "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao", "proprietaria", "loteadora", "endereco")},
         "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")}, "params": {"entrada_tipo": "pct", "entrada_valor": 8},
         "plano_id": res["planos"][2]["id"], "resultado": res, "observacoes": None, "corretor_id": ADM, "corretor": corretor, "gerente": None, "empresa": empresa,
         "assinaturas": [{"papel": "adquirente", "rotulo": "Adquirente", "nome": cli["nome"], "token": "tk-test-1"}], "envios": [], "created_at": "2026-10-01T10:00:00+00:00",
         "captador_id": None, "venda": False, "historico": [], "reserva_id": rid}
    if VAR == "antiga":
        p.pop("envios"); p.pop("docs_pendentes", None)
    await db.propostas.delete_many({"id": pid})
    await db.propostas.insert_one(p)
    await db.notifications.insert_one({"id": "test-notif-prop", "user_id": ADM, "title": "Proposta aguardando aprovação", "message": "TEST proposta #9901", "link": f"/propostas/{pid}", "read": False, "created_at": "2026-11-15T10:00:00+00:00", "tipo": "proposta.aprovacao"})
    print("ok", pid)
asyncio.run(m())
