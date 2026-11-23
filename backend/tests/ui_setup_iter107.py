# Setup/cleanup for iter107 UI test: creates TEST_P107 client; `cleanup <id>` removes it
import os, random, sys, json, requests
from pymongo import MongoClient
B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((t * 10 % 11) % 10)
    return "".join(map(str, n))


s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
if sys.argv[1] == "setup":
    r = s.post(f"{B}/people", json={"nome": "TEST_P107", "email": "test_p107@example.com", "doc_numero": cpf(), "tipos": ["cliente"]})
    print(r.status_code, r.json().get("id"))
    for lid in ("99475aa1-0ad1-428f-8839-e565634a9fc1", "8ccbd960-8fcf-470c-a704-a48252529b7e"):
        lots = [x for x in s.get(f"{B}/lots", params={"loteamento_id": lid}).json() if x["status"] == "disponivel"]
        print(lid, lots[0]["id"] if lots else None)
else:
    pid = sys.argv[2]
    print(DB.people.delete_one({"id": pid}).deleted_count, DB.audit.delete_many({"entity_id": pid}).deleted_count)
