# UI setup/cleanup for iteration 36 (icon-only buttons): TEST client + quote + public link + TEST imovel
import sys, random, json, requests
from pymongo import MongoClient
B = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
ST = "/tmp/iter36_ui.json"
if sys.argv[1] == "setup":
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    r = s.post(f"{B}/api/people", json={"nome": "TEST_iter36 UI Cliente", "doc_numero": "".join(map(str, d)), "tipos": ["cliente"]}); print(r.status_code, r.text[:200])
    cli = r.json()["id"]
    orc = None; lid = None
    for l in s.get(f"{B}/api/loteamentos").json():
        lot = DB.lots.find_one({"loteamento_id": l["id"], "status": "disponivel"}, {"_id": 0, "id": 1})
        if not lot: continue
        body = {"cliente_id": cli, "loteamento_id": l["id"], "lote_id": lot["id"], "cenarios": [{"nome": "TEST_c1", "params": {"entrada_tipo": "pct", "entrada_valor": "10", "desconto_tipo": "valor"}, "plano_id": None}]}
        r = s.post(f"{B}/api/orcamentos", json=body)
        print(l["nome"], r.status_code, r.text[:150])
        if r.status_code == 200: orc = r.json()["id"]; lid = l["id"]; break
    tok = s.post(f"{B}/api/orcamentos/{orc}/links", json={"canal": "link"}).json()["token"] if orc else None
    r = s.post(f"{B}/api/imoveis", json={"titulo": "TEST_iter36 Imovel", "tipo": "casa"}); print("imovel", r.status_code, r.text[:200])
    im = r.json().get("id") if r.status_code == 200 else None
    st = {"cli": cli, "orc": orc, "tok": tok, "imovel": im, "lot": lid}
    json.dump(st, open(ST, "w")); print(st)
else:
    st = json.load(open(ST))
    ids = [o["id"] for o in DB.orcamentos.find({"cliente_id": st["cli"]}, {"id": 1})]
    DB.orc_links.delete_many({"orcamento_id": {"$in": ids}})
    print("orc", DB.orcamentos.delete_many({"id": {"$in": ids}}).deleted_count)
    print("people", DB.people.delete_one({"id": st["cli"]}).deleted_count)
    if st.get("imovel"): print("imovel", DB.imoveis.delete_one({"id": st["imovel"]}).deleted_count)
