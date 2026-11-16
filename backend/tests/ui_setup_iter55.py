# UI setup for iter55: TEST corretor + leads in re-entry / transferencia pendente states. Usage: python ui_setup_iter55.py [cleanup]
import sys, json, uuid, random, datetime, requests, bcrypt
sys.path.insert(0, "/app/backend/tests")
from test_iter55_nova_rodada7 import API, DB, UNIQUE, BOTANICO, gen_cpf, login

STATE = "/tmp/ui55.json"
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    st = json.load(open(STATE))
    s = requests.Session(); s.headers["Authorization"] = "Bearer " + login("admin@luhimoveis.com.br", "Admin@123").json()["token"]
    left = [l for l in st["leads"] if DB.leads.find_one({"id": l})]
    if left:
        print(s.post(f"{API}/leads/excluir", json={"lead_ids": left, "motivo": "Teste", "confirmacao": "EXCLUIR"}).text[:200])
    for l in st["leads"]:
        DB.leads_excluidos.delete_many({"lead_id": l}); DB.notifications.delete_many({"link": {"$regex": l}})
    DB.agenda.delete_many({"id": st["agenda"]})
    DB.notifications.delete_many({"user_id": st["cor"]}); DB.sessions.delete_many({"user_id": st["cor"]})
    DB.users.delete_many({"id": st["cor"]})
    print("cleaned")
    sys.exit()
s = requests.Session(); s.headers["Authorization"] = "Bearer " + login("admin@luhimoveis.com.br", "Admin@123").json()["token"]
suf = uuid.uuid4().hex[:5]
cor = f"TESTE55-UICOR-{suf}"; em = f"teste55_uicor_{suf}@x.com"; cpf = gen_cpf()
DB.users.insert_one({"id": cor, "name": f"TESTE CORRETOR UI {suf}", "email": em, "role": "CORRETOR", "active": True, "pending": False, "cadastro_completo": True,
                     "must_change_password": False, "cpf": cpf, "password_hash": bcrypt.hashpw(b"Teste@123", bcrypt.gensalt()).decode(), "phone": "61999990001",
                     "birth_date": "1990-01-01", "creci": f"UI{suf}", "endereco": {"cep": "70000000", "logradouro": "Rua A", "numero": "1", "bairro": "B", "cidade": "Brasília", "uf": "DF"},
                     "perfil_atendimento": ["Todos"], "termos_aceitos_em": "2026-01-01T00:00:00+00:00", "versao_vista": "999",
                     "produto": {"modo": "focado", "itens": [BOTANICO]}, "created_at": "2026-01-01T00:00:00+00:00", "permissions": []})
t1, t2 = "6198" + str(random.randint(1000000, 9999999)), "6198" + str(random.randint(1000000, 9999999))
l1 = s.post(f"{API}/leads", json={"nome": f"TESTE55 PENDENTE {suf}", "telefone": t1, "produto_id": BOTANICO, "corretor_id": cor}).json()["id"]
l2 = s.post(f"{API}/leads", json={"nome": f"TESTE55 REENTRA {suf}", "telefone": t2, "produto_id": BOTANICO, "corretor_id": cor}).json()["id"]
ag = f"TESTE55-UIAG-{suf}"
DB.agenda.insert_one({"id": ag, "lead_id": l1, "status": "agendado", "corretor_id": cor, "corretor_nome": f"TESTE CORRETOR UI {suf}", "tipo": "visita", "descricao": "TESTE",
                      "inicio": (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3)).isoformat(), "fim": (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=3, hours=1)).isoformat()})
print(s.post(f"{API}/leads", json={"nome": "x", "telefone": t1, "produto_id": UNIQUE}).json())
print(s.post(f"{API}/leads", json={"nome": "x", "telefone": t2, "produto_id": BOTANICO}).json())
json.dump({"cor": cor, "email": em, "leads": [l1, l2], "agenda": ag}, open(STATE, "w"))
print(json.dumps({"cor": cor, "email": em, "l1": l1, "l2": l2}))
