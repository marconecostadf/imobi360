import requests, json, random
B = "https://luh-imoveis--9k4ochv6.preview.emergentagent.com/api"
s = requests.Session()
t = s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
s.headers["Authorization"] = f"Bearer {t}"

def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for k in (10, 11):
        d = sum(a * b for a, b in zip(n, range(k, 1, -1))) % 11
        n.append(0 if d < 2 else 11 - d)
    return "".join(map(str, n))

ids = {}
for nm in ("TEST_Cliente Iter20 A", "TEST_Cliente Iter20 B"):
    r = s.post(f"{B}/people", json={"nome": nm, "doc_numero": cpf(), "tipos": ["cliente"], "email": "test20@example.com"})
    print(r.status_code, r.text[:200])
    ids[nm] = r.json()["id"]
lts = s.get(f"{B}/loteamentos").json()
bot = [l for l in lts if "Botân" in l.get("nome", "")]
print([(l["id"], l["nome"]) for l in bot])
ids["lots"] = [(l["id"], l["nome"], l.get("motor")) for l in lts]
json.dump(ids, open("/tmp/iter20.json", "w"), indent=1)
print(json.dumps(ids, indent=1))
