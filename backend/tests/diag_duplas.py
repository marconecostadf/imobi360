# Diagnóstico: duplas repetidas com 4 corretores (cenário equivalente à Unique 23/11–31/12). Dados fictícios, apagados no fim.
import os
from collections import Counter
import requests
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
U = {k: MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"}) for k in ("ana", "bruno", "carla")}
duda = {**U["carla"], "id": "teste-duda-diag", "email": "teste.duda@luhimoveis.com.br", "name": "TESTE – Corretora Duda", "cpf": "00000000191"}
duda.pop("_id")
MDB.users.insert_one(duda)
ids = {"PRI": U["ana"]["id"], "NAI": U["bruno"]["id"], "PAU": U["carla"]["id"], "JAC": duda["id"]}
nm = {v: k for k, v in ids.items()}
cfg0 = s.get(f"{BASE}/escala/config").json()
locs, eids = [], []


def local(vagas, um=False):
    r = s.post(f"{BASE}/plantao-locais", json={"nome": f"TEST_DIAG {vagas} {um}", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 60, "um_plantao_por_dia": um,
                                               "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": vagas}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": vagas}]}).json()
    locs.append(r["id"])
    return next(x for x in s.get(f"{BASE}/plantao-locais").json() if x["id"] == r["id"])


def rodar(titulo, L, regras=(), evitar=True, ini="2027-11-23", fim="2027-12-31"):
    s.put(f"{BASE}/escala/config", json={"regra_dupla": evitar, "regra_consecutivo": evitar})
    e = s.post(f"{BASE}/escalas/gerar", json={"nome": f"TEST_DIAG {titulo}", "inicio": ini, "fim": fim, "local_ids": [L["id"]], "participantes": list(ids.values()),
                                              "modo": "igualitario", "regras": list(regras)}).json()
    eids.append(e["id"])
    dia = {}
    for p in e["plantoes"]:
        if p["corretor_id"]:
            dia.setdefault(p["data"], set()).add(nm[p["corretor_id"]])
    c = Counter()
    for g in dia.values():
        g = sorted(g)
        c.update((g[i], g[j]) for i in range(len(g)) for j in range(i + 1, len(g)))
    tot = Counter(nm[p["corretor_id"]] for p in e["plantoes"] if p["corretor_id"])
    print(f"\n== {titulo}\n   duplas (dias juntas): {dict(c.most_common())}\n   plantões: {dict(tot)}")
    print("   primeiros dias:", " | ".join(f"{d[8:]}/{d[5:7]} {'+'.join(sorted(g))}" for d, g in sorted(dia.items())[:8]))
    from datetime import date as _d
    qs = {d for d in dia if _d.fromisoformat(d).weekday() in (3, 4)}
    cq, co = Counter(), Counter()
    for d, g in dia.items():
        g = sorted(g)
        (cq if d in qs else co).update((g[i], g[j]) for i in range(len(g)) for j in range(i + 1, len(g)))
    print(f"   qui/sex ({len(qs)} dias): {dict(cq)}\n   demais dias ({len(dia) - len(qs)}): {dict(co.most_common())}")
    pri = "".join("M" if p["periodo_id"] == L["periodos"][0]["id"] else "T" for p in sorted(e["plantoes"], key=lambda p: p["data"]) if p["corretor_id"] == ids["PRI"])
    print(f"   PRI turnos ({pri.count('M')}M/{pri.count('T')}T): {pri}")
    seq = [f"{d[8:]}/{d[5:7]}{'*' if d in qs else ''} {'+'.join(sorted(g))}" for d, g in sorted(dia.items())]
    print("   sequência:", " | ".join(seq[:21]))
    q = Counter(a["regra"] for a in e["avisos"] if a["tipo"] == "regra_quebrada")
    print("   regras quebradas:", dict(q), "| vagas abertas:", sum(1 for a in e["avisos"] if a["tipo"] == "vaga_aberta"))


try:
    L1 = local(1)
    rids = [s.post(f"{BASE}/escala/restricoes", json={"corretor_id": ids[k], "tipo": "semana", "dias": [4, 5], "turno": "dia", "motivo": "TEST_DIAG"}).json()["id"] for k in ("PAU", "JAC")]
    regras = [{"corretor_id": ids["PRI"], "tipo": "periodo", "periodo": "manha", "percentual": 60}]
    for ev, ini, fim in ((True, "2027-11-23", "2027-12-31"), (False, "2028-11-23", "2028-12-31")):
        rodar(f"Regras do usuário (PAU/JAC sem qui/sex, PRI 60% manhã) – evitar {'LIGADO' if ev else 'DESLIGADO'}", L1, regras, evitar=ev, ini=ini, fim=fim)
finally:
    MDB.escala_restricoes.delete_many({"motivo": "TEST_DIAG"})
    s.put(f"{BASE}/escala/config", json={"regra_dupla": cfg0.get("regra_dupla", True), "regra_consecutivo": cfg0.get("regra_consecutivo", True)})
    MDB.plantoes.delete_many({"escala_id": {"$in": eids}})
    MDB.escala_log.delete_many({"escala_id": {"$in": eids}})
    MDB.escalas.delete_many({"id": {"$in": eids}})
    MDB.plantao_locais.delete_many({"id": {"$in": locs}})
    MDB.audit.delete_many({"entity_id": {"$in": eids + locs}})
    MDB.users.delete_one({"id": duda["id"]})
