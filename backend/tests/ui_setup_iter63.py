"""UI setup/cleanup for iter63: `python ui_setup_iter63.py create|clean`. Creates TEST orçamento, proposta, local 'TESTE Garden UI', escala 2027-04 with test corretores."""
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UNI, BOT = "8ccbd960-8fcf-470c-a704-a48252529b7e", "99475aa1-0ad1-428f-8839-e565634a9fc1"
F = "/tmp/ui_iter63.json"


def create():
    pre = [u["email"] for u in mdb.users.find({"email": {"$regex": r"^teste\."}}, {"email": 1})]
    subprocess.run([sys.executable, "/app/backend/scripts/seed_teste_escala.py"], check=True, capture_output=True)
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
    me = s.get(f"{BASE}/auth/me").json()
    T0 = datetime.now(timezone.utc).isoformat()
    cid = str(uuid.uuid4())
    mdb.people.insert_one({"id": cid, "nome": "TESTE Cliente UI63", "tipos": ["cliente"], "owner_id": None, "created_at": T0, "documentos": [], "historico": []})
    o = s.post(f"{BASE}/orcamentos", json={"cliente_id": cid, "loteamento_id": UNI, "valor_simulacao": 199990,
                                         "cenarios": [{"nome": "A TESTE", "params": {}}, {"nome": "B TESTE", "params": {"plano_facil": True}}]}).json()
    lot = mdb.lots.find_one({"loteamento_id": BOT, "status": "disponivel"}, {"_id": 0})
    res = s.post(f"{BASE}/calc", json={"loteamento_id": BOT, "lote_id": lot["id"], "params": {"entrada_tipo": "pct", "entrada_valor": 8}}).json()
    l = mdb.loteamentos.find_one({"id": BOT}, {"_id": 0})
    pid = "test-prop-ui63"
    cli = {"id": cid, "nome": "TESTE Cliente UI63", "doc_numero": "52998224725", "conjuge": None}
    mdb.propostas.insert_one({"id": pid, "numero": 99963, "status": "aprovada", "cliente_id": cid, "cliente": cli, "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao")},
                              "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")}, "params": {}, "plano_id": res["planos"][0]["id"],
                              "resultado": res, "corretor_id": me["id"], "corretor": {"id": me["id"], "name": me["name"]}, "assinaturas": [], "envios": [], "documentos": [], "historico": [],
                              "created_at": T0, "venda": False})
    per = [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1, "turno": "manha"}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1, "turno": "tarde"}]
    lc = s.post(f"{BASE}/plantao-locais", json={"nome": "TESTE Garden UI", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "periodos": per, "prioridade": 95}).json()
    m, t = lc["periodos"][0]["id"], lc["periodos"][1]["id"]
    qtd = {str(d): {m: 1, t: 1} for d in range(1, 6)}; qtd["6"] = {m: 2, t: 2}; qtd["0"] = {m: "TODOS", t: "TODOS"}
    s.put(f"{BASE}/plantao-locais/{lc['id']}", json={"nome": lc["nome"], "tipo": "avulso", "dias": lc["dias"], "periodos": lc["periodos"], "prioridade": 95, "qtd": qtd})
    uids = {k: mdb.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"})["id"] for k in ("ana", "bruno", "carla", "davi")}
    for k, mm, ob in (("ana", 70, False), ("bruno", 20, False), ("carla", 100, True)):
        s.post(f"{BASE}/escala/preferencias", json={"corretor_id": uids[k], "local_id": lc["id"], "manha": mm, "obrigatoria": ob})
    x = s.post(f"{BASE}/escala/qtd-excecoes", json={"local_id": lc["id"], "inicio": "2027-04-07", "fim": "2027-04-07", "turnos": "ambos", "qtd": 3, "motivo": "TESTE Evento UI"}).json()
    e = s.post(f"{BASE}/escalas/gerar", json={"nome": "TESTE UI63", "inicio": "2027-04-05", "fim": "2027-04-11", "local_ids": [lc["id"]], "participantes": list(uids.values())}).json()
    json.dump({"pre": pre, "orc": o["id"], "prop": pid, "cli": cid, "local": lc["id"], "escala": e["id"], "uids": uids, "T0": T0}, open(F, "w"))
    print(json.load(open(F)))


def clean():
    d = json.load(open(F))
    ids = list(d["uids"].values())
    for k in ("plantoes", "escala_log"):
        mdb[k].delete_many({"escala_id": d["escala"]})
    mdb.escalas.delete_many({"id": d["escala"]})
    mdb.escala_qtd_exc.delete_many({"local_id": d["local"]})
    mdb.escala_prefs.delete_many({"corretor_id": {"$in": ids}})
    mdb.plantao_locais.delete_many({"id": d["local"]}); mdb.audit.delete_many({"entity_id": d["local"]})
    mdb.orcamentos.delete_many({"id": d["orc"]}); mdb.propostas.delete_many({"id": d["prop"]}); mdb.people.delete_many({"id": d["cli"]})
    print("impressoes", mdb.impressoes.delete_many({"data": {"$gte": "2026-11-18T11:40"}}).deleted_count)
    for c in ("notifications", "push_fila"):
        mdb[c].delete_many({"$or": [{"user_id": {"$in": ids}}, {"message": {"$regex": "TESTE – |TESTE Garden"}}]})
    for u in mdb.users.find({"email": {"$regex": r"^teste\."}}, {"email": 1, "id": 1}):
        if u["email"] not in d["pre"]:
            mdb.sessions.delete_many({"user_id": u["id"]}); mdb.users.delete_one({"id": u["id"]})
    print("cleaned")


{"create": create, "clean": clean}[sys.argv[1]]()
