# UI setup/cleanup for iteration 25: TEST client + saved (and expired) quote with public link
import os, sys, random, json, requests
from pymongo import MongoClient
B = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l)
DB = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
ST = "/tmp/iter25_ui.json"
if sys.argv[1] == "setup":
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
    d = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        v = sum(x * w for x, w in zip(d, range(len(d) + 1, 1, -1))) % 11
        d.append(0 if v < 2 else 11 - v)
    cli = s.post(f"{B}/api/people", json={"nome": "TEST_iter25 UI Cliente", "doc_numero": "".join(map(str, d)), "tipos": ["cliente"]}).json()["id"]
    body = {"cliente_id": cli, "loteamento_id": "99475aa1-0ad1-428f-8839-e565634a9fc1", "lote_id": "5dc9b6a0-b2ea-4ce5-9b42-4c8bbc0f1d7e",
            "cenarios": [{"nome": "TEST_c1", "params": {"entrada_tipo": "pct", "entrada_valor": "8", "desconto_tipo": "valor"}, "plano_id": None}]}
    ok = s.post(f"{B}/api/orcamentos", json=body).json()["id"]
    exp = s.post(f"{B}/api/orcamentos", json=body).json()["id"]
    s.post(f"{B}/api/orcamentos/{exp}/links", json={"canal": "link"})
    tok = DB.orc_links.find_one({"orcamento_id": exp})["token"]
    DB.orcamentos.update_one({"id": exp}, {"$set": {"validade": "2020-01-01T23:59:59+00:00"}})
    st = {"cli": cli, "ok": ok, "exp": exp, "tok": tok}
    json.dump(st, open(ST, "w")); print(st)
else:
    st = json.load(open(ST))
    ids = [st["ok"], st["exp"]] + [o["id"] for o in DB.orcamentos.find({"cliente_id": st["cli"]}, {"id": 1})]
    DB.orc_links.delete_many({"orcamento_id": {"$in": ids}})
    print("orc", DB.orcamentos.delete_many({"id": {"$in": ids}}).deleted_count, "prop", DB.propostas.count_documents({"cliente.id": st["cli"]}))
    DB.people.delete_one({"id": st["cli"]})
