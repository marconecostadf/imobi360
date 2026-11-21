# Reprodução: inversão manhã/tarde com 2 corretores, 4 dias (parâmetros de evitar ligados/desligados). Apaga tudo no fim.
import os
import sys
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def login(email, pw):
    s = requests.Session()
    r = s.post(f"{BASE}/auth/login", json={"email": email, "password": pw, "forcar": True})
    s.headers["Authorization"] = f"Bearer {r.json()['token']}"
    return s


adm = login("admin@luhimoveis.com.br", "Admin@123")
uid = {k: MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"] for k in ("ana", "bruno", "carla")}
VAGAS = int(os.environ.get("VAGAS", "1")); NC = int(os.environ.get("NC", "2")); DIAS = int(os.environ.get("DIAS", "4")); UM = os.environ.get("UM") == "1"
uid = dict(list(uid.items())[:NC])
nome = {v: k.upper() for k, v in uid.items()}
cfg0 = adm.get(f"{BASE}/escala/config").json()
L = adm.post(f"{BASE}/plantao-locais", json={"nome": "TEST_REPRO inversao", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60,
                                             "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": VAGAS},
                                                          {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": VAGAS}], "um_plantao_por_dia": UM}).json()
L = next(x for x in adm.get(f"{BASE}/plantao-locais").json() if x["id"] == L["id"])
eids = []
try:
    for lig, ini in ((True, "2027-03-01"), (False, "2027-04-05")):
        adm.put(f"{BASE}/escala/config", json={"regra_dupla": lig, "regra_consecutivo": lig})
        fim = ini[:8] + f"{int(ini[8:]) + DIAS - 1:02d}"
        e = adm.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_REPRO {lig}", "inicio": ini, "fim": fim, "local_ids": [L["id"]],
                                                    "participantes": list(uid.values()), "modo": "igualitario", "regras": [{"corretor_id": uid["ana"], "tipo": "periodo", "periodo": "manha", "percentual": int(os.environ["PCT"])}] if os.environ.get("PCT") else []}).json()
        if "id" not in e:
            print(e)
            sys.exit(1)
        eids.append(e["id"])
        print(f"\n== parâmetros de evitar {'LIGADOS' if lig else 'DESLIGADOS'} ({ini}..{fim})")
        for d in sorted({p["data"] for p in e["plantoes"]}):
            m = [nome.get(p["corretor_id"], "-") for p in e["plantoes"] if p["data"] == d and p["periodo_id"] == L["periodos"][0]["id"]]
            t = [nome.get(p["corretor_id"], "-") for p in e["plantoes"] if p["data"] == d and p["periodo_id"] == L["periodos"][1]["id"]]
            print(d, "manhã", m, "tarde", t)
        for a in e["avisos"]:
            if a["tipo"] in ("resumo", "duplas") or (a["tipo"] == "regra_quebrada" and "Dias consecutivos" not in a["mensagem"]):
                print("  aviso:", a["mensagem"][:170])
        ana = [("M" if p["periodo_id"] == L["periodos"][0]["id"] else "T") for p in sorted(e["plantoes"], key=lambda p: p["data"]) if p["corretor_id"] == uid["ana"]]
        print("  ANA:", "".join(ana))
        v = adm.get(f"{BASE}/escalas/{e['id']}/validar").json()
        print("  validar inversao:", [x["motivo"] for x in v["alertas"] if x["tipo"] == "inversao"])
finally:
    adm.put(f"{BASE}/escala/config", json={"regra_dupla": cfg0.get("regra_dupla", True), "regra_consecutivo": cfg0.get("regra_consecutivo", True)})
    MDB.plantoes.delete_many({"escala_id": {"$in": eids}})
    MDB.escala_log.delete_many({"escala_id": {"$in": eids}})
    MDB.escalas.delete_many({"id": {"$in": eids}})
    MDB.plantao_locais.delete_one({"id": L["id"]})
    MDB.audit.delete_many({"entity_id": {"$in": eids + [L["id"]]}})
