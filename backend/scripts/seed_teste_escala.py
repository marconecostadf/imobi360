"""Cria usuários fictícios 'TESTE –' para testar a escala de plantões (idempotente)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, hash_password, new_id, iso, DEFAULT_ROLE_PERMS

SENHA = "Teste@123"
USERS = [("gerente", "TESTE – Gerente Gil", "GERENTE", None, None), ("supervisor", "TESTE – Supervisora Sara", "SUPERVISOR", "gerente", None),
         ("ana", "TESTE – Corretora Ana", "CORRETOR", "supervisor", None), ("bruno", "TESTE – Corretor Bruno", "CORRETOR", "supervisor", None),
         ("carla", "TESTE – Corretora Carla", "CORRETOR", "supervisor", None), ("davi", "TESTE – Corretor Davi (Focado Botânico)", "CORRETOR", "gerente", "Botânico")]


async def main():
    ids = {}
    for key, nome, role, sup, foco in USERS:
        email = f"teste.{key}@luhimoveis.com.br"
        u = await db.users.find_one({"email": email}, {"_id": 0, "id": 1})
        uid = u["id"] if u else new_id()
        ids[key] = uid
        produto = {"modo": "todos", "itens": []}
        if foco:
            b = await db.loteamentos.find_one({"nome": {"$regex": foco}, "parent_id": None}, {"_id": 0, "id": 1})
            produto = {"modo": "focado", "itens": [b["id"]]}
        doc = {"id": uid, "email": email, "name": nome, "role": role, "active": True, "pending": False, "cadastro_completo": True, "must_change_password": False,
               "password_hash": hash_password(SENHA), "superior_id": ids.get(sup), "produto": produto, "permissions_override": None}
        if not u:
            doc["created_at"] = iso()
        await db.users.update_one({"email": email}, {"$set": doc}, upsert=True)
        print(role, email, SENHA)


asyncio.run(main())
