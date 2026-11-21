# Iter93 helper: insere/remove uma proposta TESTE (Mirante, com Price/IPCA) e um orçamento TESTE para checar CalcResult web. uso: python3 iter93_seed_proposta.py add|del
import os, sys, json
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from pymongo import MongoClient
from calc import calcular
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
PID, OID = "TEST_iter93_prop", "TEST_iter93_orc"
if sys.argv[1] == "add":
    lt = D.loteamentos.find_one({"nome": {"$regex": "Mirante"}}, {"_id": 0})
    lot = D.lots.find_one({"loteamento_id": lt["id"]}, {"_id": 0}, sort=[("status", 1)])
    r = calcular(lt["motor"], lot, lt["regras"], {"prazo": 60, "dia_vencimento": 10})
    pl = next(p for p in r["planos"] if "Price" in " ".join(s["descricao"] for s in p["series"]))
    adm = D.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "id": 1, "name": 1, "imobiliaria_id": 1})
    base = {"imobiliaria_id": adm.get("imobiliaria_id") or "luh", "corretor_id": adm["id"], "created_at": "2026-11-21T12:00:00"}
    D.propostas.insert_one({"id": PID, "numero": 999993, "status": "cancelada", "cliente": {"nome": "TESTE_ITER93 Cliente", "conjuge": {}, "endereco": {}}, "cliente_id": None,
                            "corretor": {"name": adm["name"]}, "corretor_name": adm["name"], "loteamento": {**lt}, "lote": lot, "resultado": r, "plano_id": pl["id"], "params": {},
                            "assinaturas": [], "envios": [], "documentos": [], "historico": [], **base})
    D.orcamentos.insert_one({"id": OID, "numero": 999993, "cliente_nome": "TESTE_ITER93 Cliente", "corretor_name": adm["name"], "loteamento_id": lt["id"], "loteamento_nome": lt["nome"],
                             "lote_id": lot["id"], "quadra": lot["quadra"], "lote": lot["lote"], "organizacao": lt.get("organizacao"), "regras": lt["regras"], "status": "valido",
                             "validade": "2026-12-31", "cenarios": [{"nome": "C1", "resultado": r, "plano_id": pl["id"], "params": {}}], "montado_por_id": adm["id"], **base})
    print(json.dumps({"plano": pl["id"], "nome": pl["nome"], "series": [s["descricao"] for s in pl["series"]], "proj": bool(pl.get("projecao"))}, ensure_ascii=False))
else:
    print(D.propostas.delete_one({"id": PID}).deleted_count, D.orcamentos.delete_one({"id": OID}).deleted_count)
