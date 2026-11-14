# UI setup for iter43: TEST_ lead, TEST_ fictitious user, autocadastro link. Prints JSON with ids. Run with "cleanup <json>" to delete.
import os, sys, json, uuid, requests
sys.path.insert(0, "/app/backend/tests")
from test_iter43_parte2 import gen_cpf, mdb
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
h = {"Authorization": "Bearer " + requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]}
if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    d = json.load(open("/tmp/ui43.json"))
    leads = d["leads"]; people = [p["id"] for p in mdb.people.find({"$or": [{"lead_id": {"$in": leads}}, {"nome": {"$regex": "^TEST_I43UI"}}, {"id": {"$in": d.get("people", [])}}]}, {"id": 1})]
    autos = [a["id"] for a in mdb.autocadastros.find({"$or": [{"lead_id": {"$in": leads}}, {"pessoa_id": {"$in": people}}, {"id": {"$in": d["autos"]}}]}, {"id": 1})]
    print("del leads", mdb.leads.delete_many({"id": {"$in": leads}}).deleted_count)
    print("del people", mdb.people.delete_many({"id": {"$in": people}}).deleted_count)
    print("del autos", mdb.autocadastros.delete_many({"id": {"$in": autos}}).deleted_count)
    print("del users", mdb.users.delete_many({"id": {"$in": d["users"]}}).deleted_count)
    sys.exit()
out = {"leads": [], "users": [], "autos": []}
for i in range(2):
    nome = f"TEST_I43UI Lead{i} {uuid.uuid4().hex[:4]}"
    r = requests.post(f"{API}/leads", json={"nome": nome, "telefone": "6199" + str(uuid.uuid4().int)[:7], "email": "", "produto_id": "99475aa1-0ad1-428f-8839-e565634a9fc1", "origem": "Teste"}, headers=h)
    out["leads"].append(r.json()["id"]); out.setdefault("lead_nomes", []).append(nome)
r = requests.post(f"{API}/users", json={"name": "TEST_I43UI Corretor", "cpf": gen_cpf(), "phone": "61996665555", "email": f"test_i43ui_{uuid.uuid4().hex[:6]}@example.com", "role": "CORRETOR"}, headers=h)
out["users"].append(r.json()["id"])
r = requests.post(f"{API}/autocadastros", json={"nome": "TEST_I43UI Auto", "telefone": "61994443333"}, headers=h).json()
out["autos"].append(r["id"]); out["tok"] = mdb.autocadastros.find_one({"id": r["id"]})["token"]
out["cpf"] = gen_cpf(); out["cpf_new"] = gen_cpf()
json.dump(out, open("/tmp/ui43.json", "w")); print(json.dumps(out))
