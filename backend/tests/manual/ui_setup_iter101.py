# Iteration 101 UI setup: TEST gerente + corretor, TEST lead with 3000-char obs, TEST local+escala with necessario>plantoes. Usage: create | delete
import json, os, sys, uuid, bcrypt, requests
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui101.json"
tk = requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
h = {"Authorization": f"Bearer {tk}"}
if sys.argv[1] == "create":
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    st = {"users": [], "leads": []}
    for n, role, sup in (("TEST_UI101_GER", "GERENTE", None), ("TEST_UI101_COR", "CORRETOR", "G")):
        uid = str(uuid.uuid4())
        DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": role, "superior_id": st.get("G"), "active": True, "pending": False, "cadastro_completo": True,
                             "must_change_password": False, "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "termos_versao_aceita": adm.get("termos_versao_aceita"),
                             "imobiliaria_id": "luh", "produto": {"modo": "todos", "itens": []}, "permissions_extra": [], "perfil_atendimento": ["Todos"], "phone": "6199" + str(uuid.uuid4().int)[:7]})
        st["users"].append(uid); st["G" if role == "GERENTE" else "C"] = uid
    cfg = DB.settings.find_one({"id": "crm_cfg"}) or {}
    et = ((cfg.get("colunas") or [{"id": "novo"}])[0])["id"]
    texto = "\n".join([f"Linha {i} " + "x" * 90 for i in range(30)])[:3000]
    lid = str(uuid.uuid4())
    DB.leads.insert_one({"id": lid, "nome": "TEST_UI101_LEAD", "telefone": "61991239901", "telefone_e164": "+5561991239901", "corretor_id": st["C"], "corretor_nome": "TEST_UI101_COR",
                         "status": "atribuido", "encerrado": None, "created_at": "2026-11-20T12:00:00+00:00", "historico": [], "crm_etapa": et, "imobiliaria_id": "luh", "proprio": True,
                         "produto": {"id": "x", "nome": "TEST"}, "observacoes": [{"id": "obs101", "data": "2026-11-20T12:00:00+00:00", "autor": "TEST", "autor_id": st["C"], "texto": texto}]})
    st["leads"].append(lid); st["lead"] = lid
    b = DB.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
    p = {k: v for k, v in b["periodos"][0].items() if k != "id"} | {"vagas": 1}
    st["local"] = requests.post(f"{BASE}/plantao-locais", headers=h, json={"nome": "TEST_UI101_LOCAL", "tipo": b["tipo"], "empreendimento_id": b["empreendimento_id"], "dias": b["dias"],
                                                                         "periodos": [p], "ativo": True, "prioridade": 99, "qtd": {}}).json()["id"]
    st["escala"] = requests.post(f"{BASE}/escalas/gerar", headers=h, json={"inicio": "2026-12-01", "fim": "2026-12-03", "local_ids": [st["local"]], "nome": "TEST_UI101"}).json()["id"]
    DB.plantoes.update_many({"escala_id": st["escala"]}, {"$set": {"necessario": 2}})
    json.dump(st, open(F, "w")); print(st)
else:
    st = json.load(open(F))
    DB.agenda.delete_many({"lead_id": {"$in": st["leads"]}}); DB.fu_eventos.delete_many({"lead_id": {"$in": st["leads"]}})
    imps = list(DB.importacoes.find({"por_id": {"$in": st["users"]}}, {"_id": 0, "id": 1, "leads": 1}))
    ll = st["leads"] + [l for i in imps for l in i["leads"]]
    DB.agenda.delete_many({"lead_id": {"$in": ll}}); DB.fu_eventos.delete_many({"lead_id": {"$in": ll}}); print("leads", DB.leads.delete_many({"id": {"$in": ll}}).deleted_count)
    DB.importacoes.delete_many({"id": {"$in": [i["id"] for i in imps]}}); DB.import_tmp.delete_many({"por_id": {"$in": st["users"]}})
    print(requests.delete(f"{BASE}/escalas/{st['escala']}", headers=h).status_code, requests.delete(f"{BASE}/escalas-lixeira/{st['escala']}", headers=h).status_code)
    DB.plantoes.delete_many({"escala_id": st["escala"]}); DB.escalas.delete_many({"$or": [{"id": st["escala"]}, {"origem_id": st["escala"]}]})
    print(requests.delete(f"{BASE}/plantao-locais/{st['local']}", headers=h).status_code); DB.plantao_locais.delete_many({"id": st["local"]})
    DB.notifications.delete_many({"user_id": {"$in": st["users"]}}); DB.sessions.delete_many({"user_id": {"$in": st["users"]}}); DB.users.delete_many({"id": {"$in": st["users"]}})
