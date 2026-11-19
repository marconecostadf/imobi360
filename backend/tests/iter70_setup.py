# Iter70 setup: snapshots (company, loteamento Botânico, lots, counter) + TEST_ gerente/corretor + TEST_ clientes (com/sem cônjuge). State -> /tmp/iter70.json
import json, os, random, sys, uuid, asyncio, requests
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
LID = "99475aa1-0ad1-428f-8839-e565634a9fc1"


def gen_cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(a * b for a, b in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def tok(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw, "forcar": True})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


async def snap():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    return {"company": await db.settings.find_one({"id": "company"}, {"_id": 0}),
            "lot": await db.loteamentos.find_one({"id": LID}, {"_id": 0, "cidade": 1, "coligada": 1, "uf": 1, "foro_cidade": 1, "foro_uf": 1, "regras": 1, "regras_comissao": 1}),
            "lots": await db.lots.find({"loteamento_id": LID}, {"_id": 0}).to_list(500),
            "counter": await db.counters.find_one({"id": "propostas"}, {"_id": 0}),
            "notif_ids": [n["id"] for n in await db.notifications.find({}, {"_id": 0, "id": 1}).to_list(5000) if n.get("id")]}


if __name__ == "__main__":
    st = asyncio.run(snap())
    json.dump(st, open("/tmp/iter70_snap.json", "w"), default=str)
    h = tok("admin@luhimoveis.com.br", "Admin@123")
    suf = uuid.uuid4().hex[:4]
    out = {"suf": suf, "h": h}

    def mk(key, role, sup=None):
        u = {"name": f"TEST_I70 {key} {suf}", "cpf": gen_cpf(), "phone": "61900000000", "email": f"test_i70{key}_{suf}@x.com", "role": role}
        if sup:
            u["superior_id"] = sup
        r = requests.post(f"{API}/users", json=u, headers=h)
        r.raise_for_status()
        r = r.json()
        t = tok(u["email"], r["temp_password"])
        requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "Teste@1234"}, headers=t)
        out[key] = {"id": r["id"], "email": u["email"], "name": u["name"], "cpf": u["cpf"]}
        async def fix():
            db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            await db.users.update_one({"id": r["id"]}, {"$set": {"pending": False, "cadastro_completo": True, "must_change_password": False, "active": True}})
        asyncio.run(fix())
    mk("ger", "GERENTE")
    mk("cor", "CORRETOR", out["ger"]["id"])
    hc = tok(out["cor"]["email"], "Teste@1234")
    base = {"data_nascimento": "1985-03-02", "profissao": "Engenheiro", "whatsapp": "61900000001", "rg": "1234567", "orgao_expedidor": "SSP/DF",
            "nacionalidade": "Brasileira", "naturalidade_cidade": "Brasília", "renda": 10000, "motivo_compra": "Moradia", "origem": "Instagram",
            "endereco": {"cep": "70040010", "logradouro": "SBS Quadra 1", "numero": "10", "bairro": "Asa Sul", "cidade": "Brasília", "uf": "DF"}}
    c1 = {**base, "nome": f"TEST_I70 Cliente Casado {suf}", "doc_numero": gen_cpf(), "estado_civil": "Casado(a)", "email": f"delivered+i70a{suf}@resend.dev",
          "regime_casamento": "Comunhão parcial de bens",
          "conjuge": {"nome": f"TEST_I70 Conjuge {suf}", "cpf": gen_cpf(), "data_nascimento": "1987-05-04", "whatsapp": "61900000002", "email": f"delivered+i70b{suf}@resend.dev", "profissao": "Médica", "regime_casamento": "Comunhão parcial de bens"}}
    c2 = {**base, "nome": f"TEST_I70 Cliente Solteiro {suf}", "doc_numero": gen_cpf(), "estado_civil": "Solteiro(a)", "email": f"delivered+i70c{suf}@resend.dev"}
    for k, c in (("cli_cj", c1), ("cli_sol", c2)):
        r = requests.post(f"{API}/people", json=c, headers=hc)
        print(k, r.status_code, r.text[:200])
        out[k] = r.json()["id"]
        out[k + "_cpf"] = c["doc_numero"]
    out["cj_cpf"] = c1["conjuge"]["cpf"]
    out["hc"] = hc
    json.dump(out, open("/tmp/iter70.json", "w"))
    print(json.dumps({k: v for k, v in out.items() if k not in ("h", "hc")}))
