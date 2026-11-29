"""Iter137: cria/remove usuários TESTE (teste=True) para a Triagem SDR. Uso: python3 ui_setup_iter137_captacao.py [setup|cleanup]"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, hash_password, iso

USERS = [("sdr1", "TEST_ SDR Um", "SDR"), ("sdr2", "TEST_ SDR Dois", "SDR"), ("ger", "TEST_ Gerente Cap", "GERENTE"), ("cor", "TEST_ Corretor Cap", "CORRETOR")]


async def setup():
    from termos_padrao import versao_atual
    tv = await versao_atual()
    for key, nome, role in USERS:
        email = f"test_cap137_{key}@x.com"
        doc = {"id": f"test-cap137-{key}", "email": email, "name": nome, "role": role, "active": True, "pending": False, "cadastro_completo": True,
               "must_change_password": False, "password_hash": hash_password("Teste@123"), "produto": {"modo": "todos", "itens": []},
               "permissions_override": None, "teste": True, "created_at": iso(), "termos_versao_aceita": tv, "superior_id": "test-cap137-ger" if role == "CORRETOR" else None}
        await db.bruto.users.update_one({"email": email}, {"$set": {**doc, "imobiliaria_id": "luh"}}, upsert=True)
        print(role, email)


async def cleanup():
    ids = [f"test-cap137-{k}" for k, *_ in USERS]
    r = await db.bruto.users.delete_many({"id": {"$in": ids}})
    s = await db.bruto.sessions.delete_many({"user_id": {"$in": ids}})
    n = await db.bruto.notifications.delete_many({"user_id": {"$in": ids}})
    print("users", r.deleted_count, "sessions", s.deleted_count, "notifs", n.deleted_count)


asyncio.run(setup() if (sys.argv[1:] or ["setup"])[0] == "setup" else cleanup())
