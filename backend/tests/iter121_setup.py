# Iter121 setup: login admin and create a TEST avaliação (X-Modo-Teste) for the ETAPA 4 ficha tests
import os, json, requests, datetime
BASE = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0].rstrip('/')
r = requests.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
tok = r.json()["token"]
H = {"Authorization": f"Bearer {tok}", "X-Modo-Teste": "1"}
ini = (datetime.datetime.utcnow() + datetime.timedelta(days=1)).replace(hour=15, minute=0, second=0, microsecond=0).isoformat() + "Z"
r = requests.post(f"{BASE}/api/avaliacoes", headers=H, json={"proprietario": {"nome": "TEST Proprietario E4", "telefone": "61999990009"}, "imovel": {"tipo": "casa"}, "inicio": ini, "duracao_min": 60})
print(r.status_code, r.text[:400])
a = r.json()
json.dump({"token": tok, "aid": a.get("id"), "base": BASE}, open('/tmp/iter121.json', 'w'))
