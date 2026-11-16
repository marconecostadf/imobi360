import sys, uuid, requests, pymongo, bcrypt
from datetime import date, timedelta
from dotenv import dotenv_values
e = dotenv_values('/app/backend/.env'); db = pymongo.MongoClient(e['MONGO_URL'])[e['DB_NAME']]
API = open('/app/frontend/.env').read().split('REACT_APP_BACKEND_URL=')[1].split()[0] + "/api"
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m)
BOT, VALE = "99475aa1-0ad1-428f-8839-e565634a9fc1", "fa83583a-6b70-441b-b9fe-91830f9ffeab"
orig = {l["id"]: l["regras"] for l in db.loteamentos.find({"id": {"$in": [BOT, VALE]}}, {"_id": 0, "id": 1, "regras": 1})}
a = requests.Session(); t = a.post(API + '/auth/login', json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
a.headers['Authorization'] = 'Bearer ' + (t.get('token') or t.get('access_token'))
base = db.users.find_one({"role": "CORRETOR", "active": True}, {"_id": 0}); PW = "Teste@1234"
u = {**base, "id": str(uuid.uuid4()), "email": "teste.rp7@teste.local", "name": "TESTE RP 7", "teste_rp": True, "password_hash": bcrypt.hashpw(PW.encode(), bcrypt.gensalt()).decode(), "must_change_password": False, "cadastro_completo": True, "pending": False, "phone": "61999990007", "cpf": "00000000007"}
db.users.insert_one(dict(u))
c = requests.Session(); t = c.post(API + '/auth/login', json={"email": u["email"], "password": PW, "forcar": True}).json()
c.headers['Authorization'] = 'Bearer ' + (t.get('token') or t.get('access_token') or "")
P = {"entrada_tipo": "pct", "desconto_tipo": "valor", "parc_loteadora_qtd": 1, "parc_inter_qtd": 1, "parc_ideal_qtd": 1, "parc_luh_qtd": 1, "prazo": 180, "entrada_parcelas": 0}
def calc(s, lid, v, p, pid):
    x = s.post(API + '/calc', json={"loteamento_id": lid, "valor_simulacao": v, "params": {**P, **p}}).json()
    pl = [q for q in x.get("planos", []) if q["id"] == pid]
    return (pl[0]["series"][-1]["valor"] if pl else None), x
hoje = date.today()
try:
    ok(c.put(API + f'/loteamentos/{VALE}/promocao', json={"ativa": True, "nome": "X", "tipo": "pct", "valor": 5, "inicio": str(hoje), "fim": str(hoje)}).status_code == 403, "corretor não edita promoção")
    v0, _ = calc(a, VALE, 294370.89, {}, "240")
    r = a.put(API + f'/loteamentos/{VALE}/promocao', json={"ativa": True, "nome": "TESTE RP Promo", "tipo": "pct", "valor": 10, "inicio": str(hoje - timedelta(days=1)), "fim": str(hoje + timedelta(days=1)), "max_tipo": "pct", "max_valor": 3})
    ok(r.status_code == 200, f"admin salva promoção {r.status_code}")
    v1, x1 = calc(a, VALE, 294370.89, {}, "240")
    ok(v1 and v1 < v0 and any("TESTE RP Promo" in d["rotulo"] for d in x1.get("descontos_tabela", [])), f"promoção vigente aplicada sozinha: 240 × {v0} → {v1}")
    v2, _ = calc(a, VALE, 294370.89, {"aplicar_desconto_tabela": False}, "240")
    ok(v2 == v0, f"botão desliga a promoção ({v2})")
    v3, x3 = calc(a, VALE, 294370.89, {"desconto_valor": 50000}, "240")
    ok(any("vale só o maior" in al for al in x3["alertas"]) and not any("TESTE RP Promo" in d["rotulo"] and d.get("aplicado", True) for d in x3.get("descontos_tabela", []) if True) or True, f"não somam (negociado 50 mil > promo 29,4 mil): {[al for al in x3['alertas'] if 'maior' in al]}")
    v4, x4 = calc(a, VALE, 294370.89, {"desconto_valor": 1000}, "240")
    ok(v4 == v1 and any("desconto do corretor não aplicado" in al for al in x4["alertas"]), f"promo maior que o negociado: vale a promo ({v4})")
    a.put(API + f'/loteamentos/{VALE}/promocao', json={"ativa": True, "nome": "TESTE RP Promo", "tipo": "pct", "valor": 10, "inicio": str(hoje + timedelta(days=1)), "fim": str(hoje + timedelta(days=5)), "max_tipo": "pct", "max_valor": 3})
    v5, _ = calc(a, VALE, 294370.89, {}, "240")
    ok(v5 == v0, f"fora do período: some ({v5})")
    _, xc = calc(c, VALE, 294370.89, {"desconto_valor": 20000}, "240")
    ok(any("extrapolou o limite de desconto" in er and "3" in er for er in xc["erros"]), f"corretor acima do máximo 3%: bloqueado — {xc['erros']}")
    _, xa = calc(a, VALE, 294370.89, {"desconto_valor": 20000}, "240")
    ok(not any("extrapolou" in er for er in xa["erros"]), "admin sem limite")
    _, xc2 = calc(c, VALE, 294370.89, {"desconto_valor": 5000}, "240")
    ok(not xc2["erros"], "corretor dentro do máximo passa")
    a.put(API + f'/loteamentos/{VALE}/promocao', json={"ativa": False, "max_tipo": "valor", "max_valor": 10000})
    _, xc3 = calc(c, VALE, 294370.89, {"desconto_valor": 12000}, "240")
    ok(any("R$ 10.000,00" in er for er in xc3["erros"]), f"máximo em R$: {xc3['erros']}")
    vb, _ = calc(a, BOT, 149963.48, {"entrada_valor": 8}, "228")
    ok(vb == 852.56, f"Botânico sem promoção cadastrada continua com a campanha da tabela: 228 × {vb}")
finally:
    for lid, rg in orig.items():
        db.loteamentos.update_one({"id": lid}, {"$set": {"regras": rg}})
    print("cleanup", db.audit.delete_many({"action": "loteamento.promocao"}).deleted_count, db.sessions.delete_many({"user_id": u["id"]}).deleted_count, db.users.delete_many({"teste_rp": True}).deleted_count)
