# Teste: WhatsApp/e-mail do orçamento preenchidos pelo cadastro do cliente. Dados TESTE_ORC, apagados no fim.
import os, uuid
import requests
from pymongo import MongoClient

B = "http://localhost:8001/api"
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
falhas, pids, oids = [], [], []


def ok(c, m):
    print(("OK    " if c else "FALHA ") + m)
    c or falhas.append(m)


def pessoa(nome, **kw):
    pid = str(uuid.uuid4())
    D.people.insert_one({"id": pid, "nome": f"TESTE_ORC {nome}", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "historico": [], "created_at": "2026-11-21", **kw})
    pids.append(pid)
    return pid


lt = D.loteamentos.find_one({"ativo": {"$ne": False}, "motor": {"$ne": "unique"}}, {"_id": 0, "id": 1, "nome": 1})
base = {"loteamento_id": lt["id"], "valor_simulacao": 100000, "cenarios": [{"nome": "C1", "params": {"entrada_tipo": "pct", "entrada_valor": 10, "prazo": 60}}]}
try:
    c1, c2, c3 = pessoa("Completo", whatsapp="61999998888", email="completo@teste.local"), pessoa("SoWhats", whatsapp="+55 (61) 98888-7777"), pessoa("Nada")
    ok(s.get(f"{B}/orcamento-contato", params={"cliente_id": c1}).json() == {"whatsapp": "+5561999998888", "email": "completo@teste.local"}, "contato do cadastro em E.164")
    x = s.get(f"{B}/orcamento-contato", params={"cliente_id": c2}).json()
    ok(x == {"whatsapp": "+5561988887777", "email": ""}, f"cliente só com WhatsApp: e-mail vazio {x}")
    ok(s.get(f"{B}/orcamento-contato", params={"cliente_id": c3}).json() == {"whatsapp": "", "email": ""}, "cliente sem nada: sem erro")
    calc0 = s.post(f"{B}/calc", json={"loteamento_id": lt["id"], "valor_simulacao": 100000, "params": base["cenarios"][0]["params"]}).json()
    r = s.post(f"{B}/orcamentos", json={**base, "cliente_id": c1, "cliente_whatsapp": "(61) 99999-8888", "cliente_email": "completo@teste.local"})
    ok(r.status_code == 200, f"salvar orçamento ({r.status_code} {r.text[:150]})")
    oid = r.json()["id"]; oids.append(oid)
    o = s.get(f"{B}/orcamentos/{oid}").json()
    ok(o["cliente_whatsapp"] == "+5561999998888" and o["cliente_email"] == "completo@teste.local" and o["reenvio_telefone"] == "+5561999998888", "reabrir: campos gravados (E.164) e usados no envio")
    import json as _j
    k = lambda r: _j.dumps({a: b for a, b in r.items() if a not in ("memoria",)}, sort_keys=True, default=str)
    ok(k(o["cenarios"][0]["resultado"]) == k(calc0), "cálculo do orçamento igual ao /calc")
    r = s.put(f"{B}/orcamentos/{oid}", json={**base, "cliente_id": c1, "cliente_whatsapp": "+5561999998888", "cliente_email": "novo@teste.local", "atualizar_cadastro": False})
    ok(r.status_code == 200 and D.people.find_one({"id": c1})["email"] == "completo@teste.local" and D.orcamentos.find_one({"id": oid})["cliente_email"] == "novo@teste.local", "'Não': só no orçamento")
    r = s.put(f"{B}/orcamentos/{oid}", json={**base, "cliente_id": c1, "cliente_whatsapp": "+5561999998888", "cliente_email": "novo@teste.local", "atualizar_cadastro": True})
    ok(r.status_code == 200 and D.people.find_one({"id": c1})["email"] == "novo@teste.local", "'Sim': cadastro atualizado")
    r = s.put(f"{B}/orcamentos/{oid}", json={**base, "cliente_id": c2, "cliente_whatsapp": "+5561988887777", "cliente_email": ""})
    o = s.get(f"{B}/orcamentos/{oid}").json()
    ok(o["cliente_id"] == c2 and o["cliente_whatsapp"] == "+5561988887777" and not o["cliente_email"], "trocar cliente: campos do novo cliente")
    r = s.post(f"{B}/orcamentos", json={**base, "cliente_id": c1, "cliente_email": "invalido"})
    ok(r.status_code == 400, "e-mail inválido recusado")
    r = s.post(f"{B}/orcamentos", json={**base, "cliente_id": c1}); oids.append(r.json()["id"])
    D.orcamentos.update_one({"id": r.json()["id"]}, {"$unset": {"cliente_whatsapp": "", "cliente_email": ""}})
    o = s.get(f"{B}/orcamentos/{r.json()['id']}").json()
    ok(o.get("cliente_whatsapp") == "+5561999998888" and o.get("cliente_email") == "novo@teste.local", "orçamento antigo com campos vazios: preenchido ao abrir")
finally:
    D.orc_links.delete_many({"orcamento_id": {"$in": oids}})
    D.orcamentos.delete_many({"id": {"$in": oids}})
    D.people.delete_many({"id": {"$in": pids}})
    D.audit.delete_many({"entity_id": {"$in": oids}})
    print(f"limpeza: {len(oids)} orçamentos, {len(pids)} clientes TESTE_ORC")
print("FALHAS:", falhas)
