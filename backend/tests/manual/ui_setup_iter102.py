# Iteration 102 UI setup (chaves): TEST SDR + CORRETOR, 2 TEST imóveis, 1 kit with senhas, 1 retirada aguardando. Usage: create | delete
import json, os, sys, uuid, bcrypt, requests
from datetime import datetime, timezone
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui102.json"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
if sys.argv[1] == "create":
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    st = {"users": [], "imoveis": [], "cfg_prev": DB.settings.find_one({"id": "chaves_cfg"}, {"_id": 0}), "t0": datetime.now(timezone.utc).isoformat()}
    for n, role in (("TEST_UI102_SDR", "SDR"), ("TEST_UI102_COR", "CORRETOR")):
        uid = str(uuid.uuid4())
        DB.users.insert_one({"id": uid, "name": n, "email": n.lower() + "@x.com", "role": role, "active": True, "pending": False, "cadastro_completo": True,
                             "must_change_password": False, "password_hash": bcrypt.hashpw(b"Teste@1234", bcrypt.gensalt()).decode(), "termos_versao_aceita": adm.get("termos_versao_aceita"),
                             "imobiliaria_id": "luh", "produto": {"modo": "todos", "itens": []}, "permissions_extra": [], "perfil_atendimento": ["Todos"], "phone": "6199" + str(uuid.uuid4().int)[:7]})
        st["users"].append(uid); st[role] = uid
    for i in range(2):
        iid = str(uuid.uuid4())
        DB.imoveis.insert_one({"id": iid, "titulo": f"TEST_UI102_IMOVEL_{i}", "codigo": f"TUI{i}", "endereco": {"logradouro": "Rua UI", "numero": str(i), "bairro": "Centro", "cidade": "Brasília"},
                               "imobiliaria_id": "luh", "created_at": datetime.now(timezone.utc).isoformat()})
        st["imoveis"].append(iid)
    hs = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "test_ui102_sdr@x.com", "password": "Teste@1234", "forcar": True}).json()["token"]}
    k = requests.post(f"{BASE}/chaves/kits", headers=hs, json={"imovel_id": st["imoveis"][0], "codigo": "TEST-UIK1", "local_guarda": "Gaveta UI", "qtd_chaves": 2, "tem_tag": True, "qtd_tag": 1,
                                                           "tem_senhas": True, "senhas": [{"descricao": "Alarme", "senha": "4321"}]}).json()
    st["kit"] = k["id"]
    hc = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "test_ui102_cor@x.com", "password": "Teste@1234", "forcar": True}).json()["token"]}
    r = requests.post(f"{BASE}/chaves/retiradas", headers=hc, data={"dados": json.dumps({"kit_id": k["id"], "selfie_origem": "camera", "itens": {"chaves": 2, "tags": 1, "enviar_senhas": True}})},
                      files={"selfie": ("s.png", PNG, "image/png")}).json()
    st["ret"] = r["id"]; st["tok"] = DB.chaves_retiradas.find_one({"id": r["id"]})["token"]
    json.dump(st, open(F, "w")); print(json.dumps({k2: v for k2, v in st.items() if k2 != "cfg_prev"}))
else:
    st = json.load(open(F))
    kits = [k["id"] for k in DB.chaves_kits.find({"imovel_id": {"$in": st["imoveis"]}}, {"id": 1})]
    rids = [r["id"] for r in DB.chaves_retiradas.find({"kit_id": {"$in": kits}}, {"id": 1})]
    DB.chaves_retiradas.delete_many({"kit_id": {"$in": kits}}); DB.chaves_visualizacoes.delete_many({"kit_id": {"$in": kits}}); DB.chaves_kits.delete_many({"id": {"$in": kits}})
    adm = DB.users.find_one({"email": "admin@luhimoveis.com.br"})
    DB.files.delete_many({"folder": "chaves", "owner_id": {"$in": st["users"] + [adm["id"]]}, "created_at": {"$gte": st["t0"]}})
    DB.notifications.delete_many({"$or": [{"user_id": {"$in": st["users"]}}, {"link": {"$in": [f"/chaves?retirada={r}" for r in rids]}}]})
    DB.activities.delete_many({"link": {"$in": [f"/chaves?retirada={r}" for r in rids]}})
    DB.audit.delete_many({"$or": [{"entity_id": {"$in": rids + kits}}, {"actor_id": {"$in": st["users"]}}]})
    DB.imoveis.delete_many({"id": {"$in": st["imoveis"]}})
    DB.sessions.delete_many({"user_id": {"$in": st["users"]}}); print("users", DB.users.delete_many({"id": {"$in": st["users"]}}).deleted_count)
    if st["cfg_prev"]:
        DB.settings.replace_one({"id": "chaves_cfg"}, st["cfg_prev"])
    else:
        DB.settings.delete_one({"id": "chaves_cfg"})
