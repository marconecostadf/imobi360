# Helper: deactivate TEST_UI* users created for UI tests (by email list passed as args)
import os, sys, requests
API = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
t = requests.post(f"{API}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123"}).json()["token"]
h = {"Authorization": f"Bearer {t}"}
emails = set(sys.argv[1:])
for u in requests.get(f"{API}/users", headers=h).json():
    if u["email"] in emails and u["name"].startswith("TEST_"):
        body = {k: u.get(k) or "" for k in ("name", "cpf", "phone", "email", "role", "creci", "birth_date", "region")}
        body.update(superior_id=u.get("superior_id"), active=False)
        r = requests.put(f"{API}/users/{u['id']}", json=body, headers=h)
        print(u["email"], r.status_code, r.text[:80])
