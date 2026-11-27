"""Cleanup of iter76 test data (ids recorded in /tmp/iter76_state.json). Deletes only what the iter76 tests created + seed_teste_escala users."""
import json, os, asyncio, sys
import requests
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient

BASE = open("/app/frontend/.env").read().split("REACT_APP_BACKEND_URL=")[1].split()[0].rstrip("/")
st = json.load(open("/tmp/iter76_state.json"))
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
for eid in st.get("escalas", []):
    print("escala", eid, s.delete(f"{BASE}/api/escalas/{eid}", params={"confirmar": "true", "motivo": "TEST cleanup"}).status_code)
for rid in st.get("roletas", []):
    print("roleta", rid, s.delete(f"{BASE}/api/roletas/{rid}").status_code)
for rid in st.get("restricoes", []):
    print("restricao", rid, s.delete(f"{BASE}/api/escala/restricoes/{rid}").status_code)
LOCAIS = [st["L"]["hi"], st["L"]["lo"]] + [st[k] for k in ("L_pres", "L_pres2") if st.get(k)]
EMAILS = [f"teste.{k}@luhimoveis.com.br" for k in ("gerente", "supervisor", "ana", "bruno", "carla", "davi")]


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    eids = st.get("escalas", [])
    pids = [x for x in (st.get("pa"), st.get("pb"), st.get("pc")) if x]
    uids = [u["id"] async for u in db.users.find({"email": {"$in": EMAILS}}, {"_id": 0, "id": 1})]
    print("plantoes", (await db.plantoes.delete_many({"$or": [{"escala_id": {"$in": eids}}, {"local_id": {"$in": LOCAIS}}]})).deleted_count)
    print("escalas", (await db.escalas.delete_many({"$or": [{"id": {"$in": eids}}, {"origem_id": {"$in": eids}}]})).deleted_count)
    print("locais", (await db.plantao_locais.delete_many({"id": {"$in": LOCAIS}})).deleted_count)
    print("escala_log", (await db.escala_log.delete_many({"escala_id": {"$in": eids}})).deleted_count)
    print("snapshots", (await db.escala_snapshots.delete_many({"escala_id": {"$in": eids}})).deleted_count)
    print("prefs", (await db.escala_prefs.delete_many({"id": {"$in": st.get("prefs", [])}})).deleted_count)
    print("restricoes", (await db.escala_restricoes.delete_many({"id": {"$in": st.get("restricoes", [])}})).deleted_count)
    print("roletas", (await db.roletas.delete_many({"id": {"$in": st.get("roletas", [])}})).deleted_count)
    chaves = {"$regex": "|".join(pids)} if pids else None
    q = {"$or": [{"user_id": {"$in": uids}}, *([{"chave": chaves}] if chaves else []), {"title": {"$regex": "TESTE – |TEST_"}}, {"message": {"$regex": "TESTE – |TEST_L76|TEST_ESC76|TEST_ROL76"}}]}
    print("notifications", (await db.notifications.delete_many(q)).deleted_count)
    print("activities", (await db.activities.delete_many({"$or": [{"title": {"$regex": "TESTE – |TEST_"}}, {"message": {"$regex": "TESTE – |TEST_L76|TEST_ESC76|TEST_ROL76"}}]})).deleted_count)
    print("push_fila", (await db.push_fila.delete_many({"$or": [{"user_id": {"$in": uids}}, {"title": {"$regex": "TESTE – |TEST_"}}, {"body": {"$regex": "TESTE – |TEST_"}}]})).deleted_count)
    print("sessions", (await db.sessions.delete_many({"user_id": {"$in": uids}})).deleted_count)
    print("leads", (await db.leads.delete_many({"id": {"$in": st.get("leads", [])}})).deleted_count)
    print("users", (await db.users.delete_many({"email": {"$in": EMAILS}})).deleted_count)

asyncio.run(main())
