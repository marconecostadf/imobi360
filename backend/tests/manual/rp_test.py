import asyncio, sys, requests, pymongo, uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dotenv import dotenv_values
sys.path.insert(0, "/app/backend")
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + "/api"
TZ = ZoneInfo("America/Sao_Paulo"); agora = datetime.now(TZ); hoje = agora.date().isoformat()
hm = lambda d: (agora + timedelta(minutes=d)).strftime("%H:%M")
import bcrypt
PW = "Teste@1234"
base = db.users.find_one({"role": "CORRETOR", "active": True}, {"_id": 0})
cs = []
for i in range(1, 5):
    u = {**base, "id": str(uuid.uuid4()), "email": f"teste.rp{i}@teste.local", "name": f"TESTE RP {i}", "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(),
         "teste_rp": True, "must_change_password": False, "cadastro_completo": True, "pending": False, "cadastro_status": None, "phone": f"6199999000{i}", "cpf": f"0000000000{i}"}
    u.pop("photo_id", None)
    db.users.insert_one(dict(u)); cs.append(u)
gid = db.users.find_one({"id": base["id"]}).get("manager_id")
s0 = requests.Session(); r0 = s0.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s0.headers['Authorization'] = 'Bearer ' + (r0.get('token') or r0.get('access_token'))
prod = [x for x in s0.get(API + '/produtos').json() if x["id"] not in ("imoveis", "todos")][-1]["id"]
loc = {"id": str(uuid.uuid4()), "nome": "TESTE RP LOCAL", "empreendimento_id": prod, "tipo": "empreendimento", "dias": [0,1,2,3,4,5,6], "periodos": [], "ativo": False, "teste_rp": True}
db.plantao_locais.insert_one(dict(loc))
esc = {"id": str(uuid.uuid4()), "status": "publicada", "teste_rp": True, "nome": "TESTE RP"}
db.escalas.insert_one(dict(esc))
def pl(c, ini, fim, pres=True):
    d = {"id": str(uuid.uuid4()), "data": hoje, "local_id": loc["id"], "local_nome": loc["nome"], "periodo_nome": "t", "inicio": ini, "fim": fim, "vaga": 0,
         "corretor_id": c["id"], "corretor_nome": c["name"], "escala_id": esc["id"], "status": "escalado", "teste_rp": True, **({"presenca": {"hora": ini, "em": "x", "atraso_min": 0}} if pres else {})}
    db.plantoes.insert_one(dict(d)); return d
A = [pl(c, hm(-60), hm(30)) for c in cs[:3]]
A5 = None
B = [pl(cs[3], hm(30), hm(50), pres=False)]
s = requests.Session()
r = s.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s.headers['Authorization'] = 'Bearer ' + (r.get('token') or r.get('access_token'))
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
rid = s.post(API + '/roletas', json={"nome": "TESTE RP Roleta", "produto_id": prod, "tipo": "plantao", "locais": [], "dias": [0,1,2,3,4,5,6], "hora_ini": "00:00", "hora_fim": "23:59"}).json()["id"]
p = s.get(API + f'/roletas/{rid}/plantao').json()
nt = lambda uid: [n["message"] for n in db.notifications.find({"user_id": uid, "event": "roleta.plantao_turno"})]
ok(all(any("ESTÁ na Roleta" in m for m in nt(c["id"])) for c in cs[:3]) and not nt(cs[3]["id"]), "aviso do turno: 3 corretores 'ESTÁ na roleta'")
ok([x["nome"] for x in p["participantes"]] == ["TESTE RP 1", "TESTE RP 2", "TESTE RP 3"] and p["confirmacao"] is None, f"turno A participantes {[x['nome'] for x in p['participantes']]} selo pendente")
L1 = s.post(API + '/leads', json={"nome": "TESTE RP LEAD 1", "telefone": "61988880001", "produto_id": prod, "origem": "Teste", "roleta_id": rid}).json()
ok(L1.get("ofertado_a") == "TESTE RP 1", f"lead roleta ofertado a {L1.get('ofertado_a')}")
pos_antes = db.roletas.find_one({"id": rid})["pos"], db.roletas.find_one({"id": rid})["na_vez"]
L2 = s.post(API + '/leads', json={"nome": "TESTE RP LEAD 2", "telefone": "61988880002", "produto_id": prod, "origem": "Teste", "corretor_id": cs[3]["id"]}).json()
ld2 = db.leads.find_one({"id": L2["id"]})
r2 = db.roletas.find_one({"id": rid})
ok(ld2["corretor_id"] == cs[3]["id"] and "Atribuição direta" in ld2["historico"][-1]["descricao"] and (r2["pos"], r2["na_vez"]) == pos_antes, f"direto: hist='{ld2['historico'][-1]['descricao']}' ordem inalterada")
ok(bool(db.notifications.find_one({"user_id": cs[3]["id"], "event": "lead.atribuido"})), "notificação lead.atribuido ao corretor")
s.post(API + f'/roletas/{rid}/plantao/ajuste', json={"user_id": cs[1]["id"], "acao": "retirar", "motivo": "em atendimento"})
p = s.get(API + f'/roletas/{rid}/plantao').json()
ok("TESTE RP 2" not in [x["nome"] for x in p["participantes"]] and p["retirados"][0]["motivo"] == "em atendimento", "retirar manual")
ok(any("NÃO está" in m for m in nt(cs[1]["id"])), "aviso ao retirado")
c = s.post(API + f'/roletas/{rid}/plantao/confirmar', json={"participando": [cs[0]["id"], cs[2]["id"]], "incluir": [cs[3]["id"]]}).json()
p = s.get(API + f'/roletas/{rid}/plantao').json()
ok(p["confirmacao"] and "TESTE RP 4" in [x["nome"] for x in p["participantes"]] and [x for x in p["participantes"] if x["nome"] == "TESTE RP 4"][0]["origem"] == "Incluído manualmente", f"confirmada por {p['confirmacao'] and p['confirmacao']['por']}; incluído manual")
db.plantoes.update_one({"id": A[2]["id"]}, {"$set": {"corretor_id": cs[1]["id"], "corretor_nome": "TESTE RP 2"}})
p = s.get(API + f'/roletas/{rid}/plantao').json()
ok("TESTE RP 3" not in [x["nome"] for x in p["participantes"]], f"escala alterada no turno -> {[x['nome'] for x in p['participantes']]}")
# virada de turno
db.plantoes.update_many({"id": {"$in": [x["id"] for x in A]}}, {"$set": {"fim": hm(-1)}})
db.plantoes.update_many({"id": {"$in": [x["id"] for x in B]}}, {"$set": {"inicio": hm(-1)}})
from roleta_plantao import plantao_tick
LOOP = asyncio.new_event_loop()
n0 = db.notifications.count_documents({"event": "roleta.plantao_confirmar"})
LOOP.run_until_complete(plantao_tick())
p = s.get(API + f'/roletas/{rid}/plantao').json()
nconf = db.notifications.find_one({"user_id": cs[3]["id"], "event": "roleta.plantao_turno", "acao": "presenca"})
ok(not p["participantes"] and nconf and "NÃO vai receber os leads de forma automática" in nconf["message"] and nconf["plantao_id"] == B[0]["id"], f"sem presença: fora da roleta + aviso com botão ({p['participantes']})")
Lx = s.post(API + '/leads', json={"nome": "TESTE RP LEAD X", "telefone": "61988880010", "produto_id": prod, "origem": "Teste"}).json()
ok(db.leads.find_one({"id": Lx["id"]}).get("roleta_fila"), "nenhum confirmado: lead aguardando distribuição")
c4 = requests.Session(); t4 = c4.post(API + '/auth/login', json={"email": cs[3]["email"], "password": PW, "forcar": True}).json()
c4.headers['Authorization'] = 'Bearer ' + (t4.get('token') or t4.get('access_token') or "")
ok(c4.post(API + f"/plantoes/{B[0]['id']}/presenca").status_code == 200, "corretor confirma presença pelo aviso")
lx = db.leads.find_one({"id": Lx["id"]})
ok(lx.get("corretor_id") == cs[3]["id"], f"ao confirmar entra na roleta e recebe o lead que aguardava ({lx.get('corretor_nome')})")
p = s.get(API + f'/roletas/{rid}/plantao').json()
ok([x["nome"] for x in p["participantes"]] == ["TESTE RP 4"] and p["confirmacao"] is None and not p["retirados"], f"virada: {[x['nome'] for x in p['participantes']]} (ajustes zerados)")
L5 = s.post(API + '/leads', json={"nome": "TESTE RP LEAD 5", "telefone": "61988880005", "produto_id": prod, "origem": "Teste"}).json()
ld5 = db.leads.find_one({"id": L5["id"]})
ok(ld5.get("corretor_id") == cs[3]["id"] and not ld5.get("oferta") and "único corretor" in ld5["historico"][-1]["descricao"], f"1 corretor no plantão (auto pelo empreendimento): direto -> {ld5.get('corretor_nome')} / {ld5['historico'][-1]['descricao']}")
ok(s.get(API + f'/roletas/{rid}/plantao').json()["modo"] == "direta", "painel modo direta")
ok(any("único corretor" in m for m in nt(cs[3]["id"])), "aviso turno: único corretor")
ok(s.post(API + '/roletas', json={"nome": "TESTE RP Dup", "produto_id": prod, "tipo": "plantao"}).status_code == 400, "uma Roleta do Plantão por empreendimento")
ok(s.post(API + '/roletas', json={"nome": "TESTE RP Todos", "produto_id": "todos", "tipo": "plantao"}).status_code == 400, "plantão exige empreendimento")
n1 = db.notifications.count_documents({"event": "roleta.plantao_confirmar"})
ok(n1 > n0, f"pedido de confirmação enviado a SDR/gerentes ({n1 - n0})")
db.roletas.update_one({"id": rid}, {"$set": {"turno.pedido_em": (datetime.now(ZoneInfo('UTC')) - timedelta(minutes=31)).isoformat()}})
LOOP.run_until_complete(plantao_tick())
LOOP.run_until_complete(plantao_tick())
n2 = db.notifications.count_documents({"event": "roleta.plantao_confirmar"})
ok(n2 - n1 == n1 - n0 and db.roletas.find_one({"id": rid})["turno"]["reenviado"], f"reenvio único após 30 min ({n2 - n1})")
# fora do plantão
db.plantoes.update_many({"teste_rp": True}, {"$set": {"fim": hm(-1)}})
L3 = s.post(API + '/leads', json={"nome": "TESTE RP LEAD 3", "telefone": "61988880003", "produto_id": prod, "origem": "Teste", "roleta_id": rid}).json()
ld3 = db.leads.find_one({"id": L3["id"]})
ok(ld3.get("roleta_fila") and not ld3.get("oferta") and db.notifications.find_one({"event": "roleta.fora_horario", "message": {"$regex": "TESTE RP LEAD 3"}}), "fora do plantão: aguardando distribuição + aviso")
ag = s.get(API + '/leads-aguardando').json()
ok(any(x["id"] == L3["id"] for x in ag), f"lead na lista Aguardando ({len(ag)})")
ce = s.get(API + '/push/celulares').json()
ok(set(ce["contagem"]) == {"celular", "so_navegador", "bloqueado", "falta"} and any(u["id"] == cs[0]["id"] and u["status"] == "falta" for u in ce["usuarios"]), f"celulares registrados {ce['contagem']}")
# corretor
c1 = requests.Session()
t = c1.post(API + '/auth/login', json={"email": cs[0]["email"], "password": PW, "forcar": True}).json()
c1.headers['Authorization'] = 'Bearer ' + (t.get('token') or t.get('access_token') or "")
perms = t.get("user", {}).get("permissions", [])
ok("leads.distribuir" not in perms, "corretor sem leads.distribuir")
x = c1.post(API + '/leads', json={"nome": "TESTE RP LEAD 4", "telefone": "61988880004", "produto_id": prod, "roleta_id": rid})
ok(x.status_code == 200 and x.json().get("corretor_id") == cs[0]["id"], f"corretor cadastra -> atribuído a si ({x.status_code})")
ok(c1.post(API + '/leads/atribuir', json={"lead_ids": [x.json().get('id')], "corretor_id": cs[1]["id"]}).status_code == 403, "corretor não atribui (403)")
ok(c1.get(API + f'/roletas/{rid}/plantao').status_code == 403, "corretor não acessa tela da roleta")
print("minha:", c1.get(API + '/roleta-plantao/minha').json())
print("IDS", rid, [u["id"] for u in cs])
ok(c1.get(API + '/push/celulares').status_code == 403 and c1.get(API + '/leads-aguardando').status_code == 403, "corretor sem acesso a celulares/aguardando")
