# Multi-imobiliária extra checks: cross-tenant session revoke via /users/{uid}/encerrar-acessos, origens for new agency
import os, requests, uuid
from pymongo import MongoClient
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
mdb = MongoClient("mongodb://localhost:27017")["test_database"]
tok = requests.post(f"{BASE}/auth/login", json={"email": "resp@alfa-teste.com", "password": "Senha1234", "forcar": True}).json()["token"]
h = {"Authorization": f"Bearer {tok}"}

# fake LUH user + session (TEST only)
uid = "TEST_luhfake_" + uuid.uuid4().hex[:6]
mdb.users.insert_one({"id": uid, "imobiliaria_id": "luh", "name": "TEST FAKE LUH", "email": f"{uid}@example.com", "role": "CORRETOR", "active": True})
sid = "TEST_sess_" + uuid.uuid4().hex[:6]
mdb.sessions.insert_one({"id": sid, "user_id": uid, "revoked": False, "expires_at": "2099-01-01T00:00:00+00:00"})
mdb.webauthn_credentials.insert_one({"id": "TEST_cred_" + uid, "user_id": uid, "credential_id": "TEST_cred_" + uid, "device_name": "TEST"})
try:
    r = requests.get(f"{BASE}/users/{uid}/dispositivos", headers=h)
    print("ALFA dispositivos of LUH user:", r.status_code, r.text[:200])
    r = requests.post(f"{BASE}/users/{uid}/encerrar-acessos", headers=h)
    print("ALFA encerrar-acessos LUH user:", r.status_code, r.text[:200])
    print("session revoked?", mdb.sessions.find_one({"id": sid}).get("revoked"), "cred left:", mdb.webauthn_credentials.count_documents({"user_id": uid}))
finally:
    mdb.users.delete_one({"id": uid}); mdb.sessions.delete_one({"id": sid}); mdb.webauthn_credentials.delete_many({"user_id": uid})
    mdb.audit.delete_many({"entity_id": uid})

r = requests.get(f"{BASE}/origens", headers=h)
print("ALFA origens:", r.status_code, r.text[:300])
