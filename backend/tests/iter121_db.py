# Iter121: read-only inspection of the TEST ficha / avaliacao / files (python tests/iter121_db.py)
import asyncio, os, json
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv('/app/backend/.env')
db = AsyncIOMotorClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
AID = json.load(open('/tmp/iter121.json'))['aid']


async def m():
    a = await db.avaliacoes.find_one({"id": AID}, {"_id": 0, "teste": 1, "ficha_status": 1, "historico": 1})
    print("avaliacao", a and {"teste": a.get("teste"), "ficha_status": a.get("ficha_status"), "hist": [h.get("texto") or h.get("acao") for h in a.get("historico", [])][-3:]})
    f = await db.aval_fichas.find_one({"avaliacao_id": AID}, {"_id": 0})
    if f:
        d = f["dados"]
        print("ficha teste", f.get("teste"), "status", f.get("status"), "rev", f.get("rev"), "por", f.get("avaliado_por"), "lead", f.get("lead_id"))
        print("obs", repr(d.get("obs")), "fachada", d.get("fachada"))
        print("comodos", {k: [(l.get("desc"), l.get("fotos")) for l in v.get("linhas", [])] for k, v in (d.get("comodos") or {}).items() if v.get("on")})
        print("tipo", d.get("tipo"), d.get("conservacao"), d.get("idade"), d.get("doc"), d.get("endereco"), d.get("geo"), d.get("preco_pretendido"), d.get("preco_avaliacao"))
    else:
        print("no ficha")
    fs = await db.files.find({"folder": "avaliacoes", "meta.avaliacao_id": AID}, {"_id": 0, "id": 1, "meta": 1, "teste": 1, "is_deleted": 1, "size": 1}).to_list(50)
    print("files", len(fs), fs)
    print("counts aval/fichas/teste", await db.avaliacoes.count_documents({}), await db.aval_fichas.count_documents({}), await db.aval_fichas.count_documents({"teste": True}))
asyncio.run(m())
