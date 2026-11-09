"""Rodada 7–10: substitui corretores de teste pela equipe real (11 corretores) e lista vínculos reais antes de apagar."""
import asyncio
import os
import sys

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from core import db, iso, new_id, hash_password  # noqa: E402
import secrets  # noqa: E402

REAIS = [("DIONELIA", "todos"), ("IRENE", "focado"), ("POLLYANNA", "focado"), ("JACY", "todos"), ("PAULA", "todos"), ("PRISCILA", "focado"),
         ("EVANDRO", "todos"), ("KLESIA", "focado"), ("JONES", "todos"), ("NAIARA", "focado"), ("IURY", "todos")]


def _teste(u):
    return u["email"].startswith("teste.") or u["email"].startswith("test_") or u["name"].upper().startswith("TESTE") or u["email"].endswith(("@x.com", "@example.com"))


async def main():
    testes = [u async for u in db.users.find({"role": {"$ne": "ADMIN"}}, {"_id": 0}) if _teste(u)]
    ids = [u["id"] for u in testes]
    bloqueados = []
    for u in testes:
        vinc = {}
        for col, campo in (("leads", "corretor_id"), ("orcamentos", "corretor_id"), ("propostas", "corretor_id"), ("reservas", "corretor_id"), ("people", "owner_id"), ("imoveis", "captador_id")):
            docs = await db[col].find({campo: u["id"]}, {"_id": 0, "nome": 1, "cliente_nome": 1, "numero": 1}).to_list(500)
            reais = [d for d in docs if not str(d.get("nome") or d.get("cliente_nome") or "").upper().startswith(("TEST", "TESTE"))]
            if reais:
                vinc[col] = len(reais)
        if vinc:
            bloqueados.append((u, vinc))
    bl_ids = {u["id"] for u, _ in bloqueados}
    for u, v in bloqueados:
        print(f"NÃO APAGADO (vínculos reais): {u['name']} <{u['email']}> {v}")
    apagar = [i for i in ids if i not in bl_ids]
    # retirar de roletas, escalas e equipes
    await db.roletas.update_many({}, {"$pull": {"membros": {"user_id": {"$in": ids}}}})
    await db.plantoes.update_many({"corretor_id": {"$in": ids}}, {"$set": {"corretor_id": None, "corretor_nome": None}})
    await db.users.update_many({"superior_id": {"$in": ids}}, {"$set": {"superior_id": None}})
    await db.users.update_many({"manager_id": {"$in": ids}}, {"$set": {"manager_id": None}})
    for col in ("sessions", "escala_ausencias", "escala_solicitacoes", "escala_trocas", "webauthn_credentials", "expo_push_tokens", "push_subs", "password_tokens"):
        await db[col].delete_many({"user_id": {"$in": apagar}})
    await db.notifications.delete_many({"user_id": {"$in": apagar}})
    r = await db.users.delete_many({"id": {"$in": apagar}})
    print(f"usuários de teste removidos: {r.deleted_count} {[u['email'] for u in testes if u['id'] in apagar]}")
    adm = await db.users.find_one({"role": "ADMIN"}, {"_id": 0, "id": 1})
    criados = 0
    for nome, modo in REAIS:
        if await db.users.find_one({"name": nome, "role": "CORRETOR"}):
            continue
        uid = new_id()
        await db.users.insert_one({"id": uid, "name": nome, "email": f"pendente.{nome.lower()}.{uid[:6]}@sem-email.local", "role": "CORRETOR", "superior_id": None,
                                   "active": True, "password_hash": hash_password(secrets.token_urlsafe(24)), "acesso_pendente": True, "cadastro_completo": False, "real": True,
                                   "produto": {"modo": modo, "itens": []}, "perfil_atendimento": ["Todos"], "phone": "", "created_at": iso(), "permissions_extra": []})
        criados += 1
    print(f"corretores reais criados: {criados}; adm={bool(adm)}")


asyncio.run(main())
