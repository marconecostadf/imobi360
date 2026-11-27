# Etapa 5 UI setup: creates TEST avaliação + concluded ficha with preço a estudar (modo teste)
import os, sys, json, requests
from datetime import datetime, timedelta
BASE = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0].rstrip('/') + '/api'
s = requests.Session()
r = s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
tok = r.json()["token"]
s.headers.update({"Authorization": f"Bearer {tok}", "X-Modo-Teste": "1"})
name = sys.argv[1] if len(sys.argv) > 1 else "TEST UI E5"
dia = (datetime.now() + timedelta(days=int(sys.argv[2]) if len(sys.argv) > 2 else 1)).strftime("%Y-%m-%dT10:00")
a = s.post(f"{BASE}/avaliacoes", json={"proprietario": {"nome": name, "telefone": "61999990077"}, "imovel": {"tipo": "casa"}, "inicio": dia, "duracao_min": 60})
print("create", a.status_code, a.text[:300])
aid = a.json().get("id")
c = s.post(f"{BASE}/avaliacoes/{aid}/ficha/concluir", json={"dados": {"tipo": "Casa", "fachada": [{"uid": "u1", "fid": None}], "preco_estudar": True, "preco_pretendido": "500.000"}, "rev": 1})
print("concluir", c.status_code, c.text[:300])
t = s.get(f"{BASE}/avaliacoes/tickets").json()
print("tickets", [(x["numero"], x["cliente"], x["cor"]) for x in t if x["avaliacao_id"] == aid])
print(json.dumps({"aid": aid, "token": tok}))
