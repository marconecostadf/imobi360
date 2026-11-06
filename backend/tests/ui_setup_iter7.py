# Iteration 7 UI setup: creates a TEST_ CORRETOR with known password for WebAuthn UI tests
import os, sys, uuid, requests
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_central_vendas import API, ADMIN, gen_cpf, H  # noqa

a = requests.post(f"{API}/auth/login", json=ADMIN).json()["token"]
email = f"test_i7_ui_{uuid.uuid4().hex[:6]}@x.com"
r = requests.post(f"{API}/users", json={"name": "TEST_I7 Biometria", "cpf": gen_cpf(), "phone": "61999990000", "email": email, "role": "CORRETOR", "active": True}, headers=H(a)).json()
t = requests.post(f"{API}/auth/login", json={"email": email, "password": r["temp_password"]}).json()["token"]
requests.post(f"{API}/auth/change-password", json={"current_password": r["temp_password"], "new_password": "TestPw1234"}, headers=H(t))
print(email, r["id"])
