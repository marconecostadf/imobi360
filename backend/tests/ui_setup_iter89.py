# UI setup/cleanup for iteration 89 (escala erros). Usage: python ui_setup_iter89.py setup|cleanup
import copy, json, os, sys, uuid
from pymongo import MongoClient

D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/iter89.json"

if sys.argv[1] == "setup":
    BOT = D.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
    out = {}
    def local(k, nome, **mut):
        lc = copy.deepcopy(BOT)
        lc.update(id=str(uuid.uuid4()), nome=f"TESTE_ERR {nome}", imobiliaria_id="luh", ativo=True, **mut)
        D.plantao_locais.insert_one(dict(lc)); out[k] = lc["id"]
    p0 = BOT["periodos"][0]
    local("sem", "SemHorario", tipo="avulso", dias=[1, 2, 3, 4, 5, 6], prioridade=2,
          periodos=[{**p0, "id": str(uuid.uuid4()), "nome": "Tarde", "inicio": "", "fim": ""}])
    local("quebrado", "Quebrado", periodos=["quebrado"])
    local("valido", "Valido")
    local("prio", "Prio15", prioridade="1.5")
    json.dump(out, open(F, "w")); print(out)
else:
    out = json.load(open(F)); locs = list(out.values())
    eids = [e["id"] for e in D.escalas.find({"local_ids": {"$in": locs}}, {"id": 1})]
    D.plantoes.delete_many({"escala_id": {"$in": eids}}); D.escala_log.delete_many({"escala_id": {"$in": eids}})
    D.escala_snapshots.delete_many({"escala_id": {"$in": eids}}); D.escalas.delete_many({"id": {"$in": eids}})
    D.plantao_locais.delete_many({"id": {"$in": locs}})
    a = D.escala_erros.delete_many({"local": {"$regex": "^TESTE_ERR (SemHorario|Quebrado|Valido|Prio15)"}}).deleted_count
    n = D.notifications.delete_many({"title": "Erro inesperado na escala", "message": {"$regex": "TESTE_ERR (Quebrado|SemHorario|Valido|Prio15)"}}).deleted_count
    print(f"cleanup: {len(locs)} locais, {len(eids)} escalas, {a} erros, {n} notifs")
