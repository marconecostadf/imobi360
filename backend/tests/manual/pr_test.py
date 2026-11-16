import asyncio, sys, uuid, requests, pymongo, bcrypt
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from dotenv import dotenv_values
sys.path.insert(0, "/app/backend")
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + "/api"
from roleta_plantao import lembrete_tick
L = asyncio.new_event_loop()
TZ = ZoneInfo("America/Sao_Paulo"); ag = datetime.now(TZ); hm = lambda d: (ag + timedelta(minutes=d)).strftime("%H:%M")
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
base = db.users.find_one({"role": "CORRETOR", "active": True}, {"_id": 0})
PW = "Teste@1234"
u = {**base, "id": str(uuid.uuid4()), "email": "teste.rp8@teste.local", "name": "TESTE RP 8", "teste_rp": True, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(),
     "must_change_password": False, "cadastro_completo": True, "pending": False, "phone": "61999990008", "cpf": "00000000008"}
db.users.insert_one(dict(u))
esc = {"id": str(uuid.uuid4()), "status": "publicada", "teste_rp": True}; db.escalas.insert_one(dict(esc))
mk = lambda ini, fim: {"id": str(uuid.uuid4()), "data": ag.date().isoformat(), "local_id": "x", "local_nome": "TESTE RP LOCAL", "inicio": ini, "fim": fim, "vaga": 0, "corretor_id": u["id"], "corretor_nome": u["name"], "escala_id": esc["id"], "status": "escalado", "teste_rp": True}
p1, p2, p3 = mk(hm(-5), hm(20)), mk(hm(25), hm(28)), mk(hm(45), hm(48))
db.plantoes.insert_many([dict(p1), dict(p2), dict(p3)])
L.run_until_complete(lembrete_tick())
n = db.notifications.find_one({"user_id": u["id"], "event": "roleta.plantao_lembrete"})
n = db.notifications.find_one({"user_id": u["id"], "event": "roleta.plantao_lembrete", "plantao_id": p2["id"]})
ok(n and n["link"] == f"/?presenca={p2['id']}" and "Estou no plantão" in n["message"], f"lembrete com convite e link: {n and n['link']}")
c = requests.Session(); t = c.post(API + '/auth/login', json={"email": u["email"], "password": PW, "forcar": True}).json()
c.headers['Authorization'] = 'Bearer ' + (t.get('token') or t.get('access_token') or "")
m = c.get(API + '/plantao/meu-hoje').json()
ok([x["pode_marcar"] for x in m] == [True, True, False], f"meu-hoje: botão no atual e no próximo perto do início ({[x['pode_marcar'] for x in m]})")
ok(c.post(API + f"/plantoes/{p3['id']}/presenca").status_code == 400, "plantão depois do próximo -> 400")
r = c.post(API + f"/plantoes/{p1['id']}/presenca").json()
ok(r.get("presenca", {}).get("hora"), f"presença marcada {r}")
ok([x["pode_marcar"] for x in c.get(API + '/plantao/meu-hoje').json()] == [False, True, False], "após confirmar, botão some")
ok(c.post(API + f"/plantoes/{p2['id']}/presenca").status_code == 200, "próximo (dentro do tempo do lembrete) confirmável")
ok([x["pode_marcar"] for x in c.get(API + '/plantao/meu-hoje').json()] == [False, False, False], "o seguinte (45 min) não fica confirmável antes da hora")
ok(c.post(API + f"/plantoes/{p1['id']}/presenca").status_code == 200 and db.notifications.count_documents({"event": "roleta.plantao_presenca", "message": {"$regex": "TESTE RP 8"}}) >= 1, "idempotente + gerente avisado")
a = requests.Session(); t = a.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
a.headers['Authorization'] = 'Bearer ' + (t.get('token') or t.get('access_token'))
ph = a.get(API + '/plantao/presenca-hoje').json()
st = {x["id"]: x["situacao"] for x in ph["plantoes"]}
ok(st.get(p1["id"]) == "chegou" and st.get(p3["id"]) == "aguardando", f"painel do gerente {st.get(p1['id'])}/{st.get(p3['id'])} {ph['contagem']}")
ok(c.get(API + '/plantao/presenca-hoje').status_code == 403, "corretor não vê painel da equipe")
db.plantoes.update_one({"id": p3["id"]}, {"$set": {"inicio": hm(-5)}})
ok({x["id"]: x["situacao"] for x in a.get(API + '/plantao/presenca-hoje').json()["plantoes"]}[p3["id"]] == "atrasado", "turno começou sem presença -> atrasado")
uid = u["id"]
print("cleanup", db.notifications.delete_many({"$or": [{"user_id": uid}, {"message": {"$regex": "TESTE RP"}}, {"title": {"$regex": "TESTE RP"}}]}).deleted_count,
      db.plantoes.delete_many({"teste_rp": True}).deleted_count, db.escalas.delete_many({"teste_rp": True}).deleted_count, db.sessions.delete_many({"user_id": uid}).deleted_count,
      db.audit.delete_many({"user_id": uid}).deleted_count, db.users.delete_many({"teste_rp": True}).deleted_count)
