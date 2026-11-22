# Setup/cleanup de usuários de teste para UI (iter99). uso: python iter99_ui_setup.py setup|cleanup
import sys, os, json, uuid, requests
sys.path.insert(0, "/app/backend/tests")
os.environ.setdefault("REACT_APP_BACKEND_URL", open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0])
from test_central_vendas import API, ADMIN, gen_cpf, H
from test_iter40_primeiro_acesso_versoes import _cadastro
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter99_ui.json"
def lg(e, p):
    return requests.post(f"{API}/auth/login", json={"email": e, "password": p, "forcar": True}).json()["token"]
if sys.argv[1] == "setup":
    ha = H(lg(ADMIN["email"], ADMIN["password"])); suf = uuid.uuid4().hex[:4]; out = {}
    for key, role, sup in (("ger", "GERENTE", None), ("cor", "CORRETOR", "ger")):
        u = {"name": f"TEST_UI99 {key} Souza {suf}", "cpf": gen_cpf(), "phone": f"619{uuid.uuid4().int % 10**8:08d}", "email": f"test_ui99{key}_{suf}@x.com", "role": role, **({"superior_id": out["ger"]["id"]} if sup else {})}
        r = requests.post(f"{API}/users", json=u, headers=ha).json()
        tk = lg(u["email"], r["temp_password"])
        requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "Teste@1234"}, headers=H(tk))
        hk = H(lg(u["email"], "Teste@1234"))
        assert requests.post(f"{API}/me/completar-cadastro", json={**_cadastro(u), "phone": u["phone"]}, headers=hk).status_code == 200
        assert requests.post(f"{API}/users/{r['id']}/aprovar", json={"role": role, "superior_id": u.get("superior_id")}, headers=ha).status_code == 200
        out[key] = {"id": r["id"], "email": u["email"]}
    json.dump(out, open(F, "w")); print(out)
else:
    out = json.load(open(F)); ids = [v["id"] for v in out.values()]
    av = [a["id"] for a in DB.avaliacoes.find({"$or": [{"corretor_id": {"$in": ids}}, {"convocados.user_id": {"$in": ids}}]})]
    DB.imoveis.delete_many({"avaliacao_id": {"$in": av}}); DB.agenda.delete_many({"avaliacao_id": {"$in": av}}); DB.avaliacoes.delete_many({"id": {"$in": av}})
    for c in ("notifications", "sessions", "sessoes_hist", "push_subs", "expo_push_tokens"):
        DB[c].delete_many({"user_id": {"$in": ids}})
    DB.users.delete_many({"id": {"$in": ids}}); print("cleaned", ids, av)
