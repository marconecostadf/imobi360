# Seed for UI test of "Presença no plantão" (TESTE RP, teste_rp:true). Clean with rp_clean.py
import json, sys, uuid, requests, pymongo, bcrypt
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from dotenv import dotenv_values
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + "/api"
TZ = ZoneInfo("America/Sao_Paulo"); ag = datetime.now(TZ); hm = lambda d: (ag + timedelta(minutes=d)).strftime("%H:%M")
PW = "Teste@1234"
base = db.users.find_one({"role": "CORRETOR", "active": True}, {"_id": 0})
u = {**base, "id": str(uuid.uuid4()), "email": "teste.rp8@teste.local", "name": "TESTE RP 8", "teste_rp": True, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(),
     "must_change_password": False, "cadastro_completo": True, "pending": False, "cadastro_status": None, "phone": "61999990008", "cpf": "00000000008"}
u.pop("photo_id", None)
db.users.insert_one(dict(u))
s = requests.Session(); r = s.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s.headers['Authorization'] = 'Bearer ' + r['token']
prod = [x for x in s.get(API + '/produtos').json() if x["id"] not in ("imoveis", "todos")][-1]["id"]
loc = {"id": str(uuid.uuid4()), "nome": "TESTE RP LOCAL", "empreendimento_id": prod, "tipo": "empreendimento", "dias": [0,1,2,3,4,5,6], "periodos": [], "ativo": False, "teste_rp": True}
db.plantao_locais.insert_one(dict(loc))
esc = {"id": str(uuid.uuid4()), "status": "publicada", "teste_rp": True, "nome": "TESTE RP"}; db.escalas.insert_one(dict(esc))
mk = lambda ini, fim: {"id": str(uuid.uuid4()), "data": ag.date().isoformat(), "local_id": loc["id"], "local_nome": loc["nome"], "periodo_nome": "t", "inicio": ini, "fim": fim, "vaga": 0,
                       "corretor_id": u["id"], "corretor_nome": u["name"], "escala_id": esc["id"], "status": "escalado", "teste_rp": True}
p1, p2, p3 = mk(hm(-10), hm(40)), mk(hm(50), hm(80)), mk(hm(90), hm(110))
db.plantoes.insert_many([dict(p1), dict(p2), dict(p3)])
rr = s.post(API + '/roletas', json={"nome": "TESTE RP Roleta", "produto_id": prod, "tipo": "plantao", "locais": [], "dias": [0,1,2,3,4,5,6], "hora_ini": "00:00", "hora_fim": "23:59"})
rid = rr.json().get("id")
nid = str(uuid.uuid4())
db.notifications.insert_one({"id": nid, "user_id": u["id"], "event": "roleta.plantao_lembrete", "title": "TESTE RP Lembrete do plantão", "message": "TESTE RP Seu plantão começa em breve. Toque em Estou no plantão.",
                             "link": f"/?presenca={p2['id']}", "acao": "presenca", "plantao_id": p2["id"], "read": False, "created_at": datetime.now(timezone.utc).isoformat(), "tipo": "plantoes"})
out = {"uid": u["id"], "p1": p1["id"], "p2": p2["id"], "p3": p3["id"], "rid": rid, "roleta_status": rr.status_code, "nid": nid, "prod": prod, "times": [p1["inicio"], p2["inicio"], p3["inicio"]]}
json.dump(out, open("/tmp/rp_seed.json", "w")); print(out)
