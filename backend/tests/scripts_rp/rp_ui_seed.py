import sys, uuid, pymongo, bcrypt, requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dotenv import dotenv_values
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + "/api"
TZ = ZoneInfo("America/Sao_Paulo"); agora = datetime.now(TZ); hoje = agora.date().isoformat()
hm = lambda d: (agora + timedelta(minutes=d)).strftime("%H:%M")
PW = "Teste@1234"
base = db.users.find_one({"role": "CORRETOR", "active": True}, {"_id": 0})
cs = []
for i in range(1, 5):
    u = {**base, "id": str(uuid.uuid4()), "email": f"teste.rp{i}@teste.local", "name": f"TESTE RP {i}", "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(),
         "teste_rp": True, "must_change_password": False, "cadastro_completo": True, "pending": False, "cadastro_status": None, "phone": f"6199999000{i}", "cpf": f"0000000000{i}"}
    u.pop("photo_id", None); db.users.insert_one(dict(u)); cs.append(u)
s0 = requests.Session(); r0 = s0.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s0.headers['Authorization'] = 'Bearer ' + (r0.get('token') or r0.get('access_token'))
prods = [x for x in s0.get(API + '/produtos').json() if x["id"] not in ("imoveis", "todos")]
P = prods[-1]; P2 = prods[-2]
loc = {"id": str(uuid.uuid4()), "nome": "TESTE RP LOCAL", "empreendimento_id": P["id"], "tipo": "empreendimento", "dias": [0,1,2,3,4,5,6], "periodos": [], "ativo": False, "teste_rp": True}
db.plantao_locais.insert_one(dict(loc))
loc2 = {"id": str(uuid.uuid4()), "nome": "TESTE RP LOCAL2", "empreendimento_id": P2["id"], "tipo": "empreendimento", "dias": [0,1,2,3,4,5,6], "periodos": [], "ativo": False, "teste_rp": True}
db.plantao_locais.insert_one(dict(loc2))
esc = {"id": str(uuid.uuid4()), "status": "publicada", "teste_rp": True, "nome": "TESTE RP"}
db.escalas.insert_one(dict(esc))
def pl(c, l, ini, fim):
    d = {"id": str(uuid.uuid4()), "data": hoje, "local_id": l["id"], "local_nome": l["nome"], "periodo_nome": "t", "inicio": ini, "fim": fim, "vaga": 0,
         "corretor_id": c["id"], "corretor_nome": c["name"], "escala_id": esc["id"], "status": "escalado", "teste_rp": True}
    db.plantoes.insert_one(dict(d))
for c in cs[:3]: pl(c, loc, hm(-60), hm(120))
pl(cs[3], loc2, hm(-60), hm(120))
print("PROD", P["id"], P.get("nome"), "| PROD2", P2["id"], P2.get("nome"))
print("USERS", [(c["id"], c["email"]) for c in cs])
