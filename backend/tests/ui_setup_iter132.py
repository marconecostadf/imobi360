"""Iter132 UI seed/cleanup (TEST only). Usage: python ui_setup_iter132.py seed|clean"""
import os, sys, json, uuid
from datetime import datetime, timedelta, timezone
from pymongo import MongoClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
m = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter132_ids.json"


def cpf(base):
    d = [int(x) for x in base]
    for n in (10, 11):
        s = sum(v * (n - i) for i, v in enumerate(d)) % 11
        d.append(0 if s < 2 else 11 - s)
    return "".join(map(str, d))


def iso(dt=None):
    return (dt or datetime.now(timezone.utc)).isoformat()


if sys.argv[1] == "seed":
    adm = m.users.find_one({"email": "admin@luhimoveis.com.br"})["id"]
    ids = {"people": [], "autos": []}
    pid = "TEST_" + uuid.uuid4().hex
    m.people.insert_one({"id": pid, "nome": "TEST_UI132 CONFLITO", "whatsapp": "61977776601", "doc_numero": cpf("111444777"), "tipos": ["cliente"], "owner_id": adm,
                         "teste": True, "imobiliaria_id": "luh", "created_at": iso(), "historico": []})
    ids["people"].append(pid)

    def auto(nome, tel, doc, status="recebido", tipo="cliente", horas=48):
        aid = "TEST_" + uuid.uuid4().hex
        m.autocadastros.insert_one({"id": aid, "token": uuid.uuid4().hex, "status": status, "teste": True, "imobiliaria_id": "luh", "corretor_id": adm,
                                    "corretor_nome": "TEST ADM", "tipo": tipo, "created_at": iso(), "recebido_em": iso(), "prefill": {"nome": nome, "whatsapp": tel},
                                    "expires_at": iso(datetime.now(timezone.utc) + timedelta(hours=horas)), "documentos": [], "historico": [],
                                    "dados": {"nome": nome, "whatsapp": tel, "doc_numero": doc, "data_nascimento": "1990-01-01", "estado_civil": "Solteiro(a)"}})
        ids["autos"].append(aid)
        return aid
    ids["conflito"] = auto("TEST_UI132 CONFLITO", "+5561977776601", cpf("123456789"))
    ids["desc"] = auto("TEST_UI132 DESCARTE", "+5561977776602", cpf("529982247"))
    ids["env"] = auto("TEST_UI132 ENVIADO", "61977776603", cpf("246813579"), status="enviado", tipo="proprietario", horas=30)
    json.dump(ids, open(F, "w"))
    print(json.dumps(ids))
else:
    ids = json.load(open(F))
    for a in ids["autos"]:
        r = m.autocadastros.find_one({"id": a}, {"pessoa_id": 1})
        if r and r.get("pessoa_id") and r["pessoa_id"] not in ids["people"]:
            ids["people"].append(r["pessoa_id"])
        m.autocadastros.delete_one({"id": a, "teste": True})
    for p in ids["people"]:
        print("del person", p, m.people.delete_one({"id": p, "teste": True}).deleted_count)
