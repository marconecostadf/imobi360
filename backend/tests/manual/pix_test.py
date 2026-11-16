import asyncio, sys, uuid
sys.path.insert(0, "/app/backend")
from fastapi import HTTPException
from core import db
import routes_users as ru, routes_leads as rl

CPF = "52998224725"
def ok(c, m): print(("PASS " if c else "FAIL ") + m)

async def m():
    uid, gid = "t-" + uuid.uuid4().hex[:8], "t-" + uuid.uuid4().hex[:8]
    base = {"role": "CORRETOR", "active": True, "cpf": CPF, "name": "TESTE PIX CORRETOR", "superior_id": gid, "creci": "", "birth_date": "1990-01-01"}
    await db.users.insert_many([{"id": uid, "email": uid + "@t.com", **base}, {"id": gid, "email": gid + "@t.com", "role": "GERENTE", "active": True, "name": "TESTE GER"}])
    adm = await db.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0})
    ger = await db.users.find_one({"id": gid}, {"_id": 0}); cor = await db.users.find_one({"id": uid}, {"_id": 0})
    T = "TESTE PIX CORRETOR"
    casos = [("cpf", CPF), ("email", "teste@pix.com"), ("telefone", "+55 61 99999-0000"), ("aleatoria", "123e4567-e89b-12d3-a456-426614174000"), ("aleatoria", "123e4567e89b12d3a456426614174000")]
    for t, k in casos:
        await ru.user_pix(uid, ru.PixIn(tipo=t, chave=k, titular=T, titular_doc=CPF), user=adm)
        u = await db.users.find_one({"id": uid}, {"_id": 0, "pix": 1, "pix_historico": 1})
        ok(u["pix"]["tipo"] == t and u["pix"]["chave"] and u["pix_historico"][-1]["para"].startswith(t), f"admin grava {t}: {u['pix']['chave']} · hist {u['pix_historico'][-1]['de']} → {u['pix_historico'][-1]['para']}")
    n = len((await db.users.find_one({"id": uid}))["pix_historico"])
    for t, k in [("cpf", "11111111111"), ("email", "x@"), ("telefone", "123"), ("aleatoria", "abc"), ("cnpj", "11222333000100")]:
        try:
            await ru.user_pix(uid, ru.PixIn(tipo=t, chave=k, titular=T, titular_doc=CPF), user=adm); ok(False, f"inválida {t} aceita")
        except HTTPException as e:
            u = await db.users.find_one({"id": uid})
            ok(len(u["pix_historico"]) == n, f"inválida {t} recusada sem histórico ({e.detail})")
    await ru.user_pix(uid, ru.PixIn(tipo="email", chave="ger@pix.com", titular=T, titular_doc=CPF), user=ger)
    ok((await db.users.find_one({"id": uid}))["pix"]["chave"] == "ger@pix.com", "gerente da equipe grava")
    await ru.my_pix(ru.PixIn(tipo="email", chave="meu@pix.com", titular=T, titular_doc=CPF), user=cor)
    ok((await db.users.find_one({"id": uid}))["pix"]["chave"] == "meu@pix.com", "corretor grava em Meu perfil")
    body = rl.CadastroIn(name=T, cpf=CPF, birth_date="1990-01-01", phone="61999990000", creci="CRECI-T1", endereco={"cep": "70000000", "logradouro": "Rua", "numero": "1", "bairro": "B", "cidade": "Brasília", "uf": "DF"},
                         produto={"modo": "todos", "itens": []}, pix={"tipo": "telefone", "chave": "+55 61 98888-7777", "titular": T, "titular_doc": CPF})
    await rl.editar_corretor(uid, body, user=adm)
    u = await db.users.find_one({"id": uid}, {"_id": 0})
    ok(u["pix"]["chave"] == "61988887777" and u["creci"] == "CRECI-T1" and u["endereco"]["cidade"] == "Brasília", f"cadastro (Minha equipe) grava Pix + CRECI + endereço; hist {u['pix_historico'][-1]['de']} → {u['pix_historico'][-1]['para']}")
    n = len(u["pix_historico"])
    body.pix = {"tipo": "cpf", "chave": "11111111111", "titular": T, "titular_doc": CPF}; body.creci = "CRECI-T2"
    try:
        await rl.editar_corretor(uid, body, user=adm); ok(False, "cadastro com Pix inválido aceito")
    except HTTPException as e:
        u = await db.users.find_one({"id": uid})
        ok(u["creci"] == "CRECI-T1" and len(u["pix_historico"]) == n, f"cadastro com Pix inválido não grava nada ({e.detail})")
    print("cleanup", (await db.users.delete_many({"id": {"$in": [uid, gid]}})).deleted_count, (await db.audit.delete_many({"entity_id": uid})).deleted_count, (await db.notifications.delete_many({"body": {"$regex": "TESTE PIX"}})).deleted_count)
asyncio.run(m())
