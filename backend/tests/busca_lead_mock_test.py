# Consulta de leads: parte do nome ou qualquer trecho do telefone, com ou sem máscara. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/busca_lead_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
import server, core, tenant, routes_leads as rl  # noqa: F401
tenant.definir("luh")
db = core.db
ADM = {"id": "adm", "name": "Admin", "role": "ADMIN", "permissions": ["leads.gerenciar"]}
CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver"]}
LEADS = [("j", "JOÃO DA SILVA", "61999887766", "u1"), ("m", "MARIA CONCEIÇÃO SOUZA", "6133445566", "u2"), ("p", "PEDRO 2", "62981112233", None), ("a", "ANA SÁ", "(61) 98888-1234", "u2")]
CASOS = [("8877", "j"), ("887766", "j"), ("99988", "j"), ("9988-77", "j"), ("(61) 99988-7766", "j"), ("+55 61 99988", "j"), ("5561999887766", "j"), ("061999887766", "j"), ("6199887766", "j"),
         ("61933445566", "m"), ("4455", "m"), ("88812", "a"), ("8888-1234", "a"), ("(61", "jma"), ("62", "p"), ("2", "pa"),
         ("joao", "j"), ("JoÃo", "j"), ("silv", "j"), ("silva joao", "j"), ("conceicao", "m"), ("sou mar", "m"), ("sa", "a"), ("joao 7766", "j"), ("joao 5566", ""), ("pedro 2", "p"), ("zzz", ""),
         ("00000", ""), ("(", "jmpa"), ("  ", "jmpa"), (".*", "jmpa"), ("j.ao", "")]


async def ids(user, **k):
    a = dict.fromkeys(("status", "produto", "origem", "origem_original", "de", "ate", "corretor_id", "busca"))
    return sorted(x["id"] for x in await rl.list_leads(**{**a, **k}, user=user))


async def main():
    await db.leads.insert_many([{"id": i, "nome": n, "telefone": t, "corretor_id": c, "status": "novo", "origem": "Site", "produto": {"id": "p1", "nome": "X"}, "created_at": "2026-12-28T10:00:00+00:00"} for i, n, t, c in LEADS])
    erros = [(q, e, r) for q, e in CASOS if (r := await ids(ADM, busca=q)) != sorted(e)]
    if await ids(ADM, busca="61", corretor_id="u2") != ["a", "m"]:
        erros.append("busca + corretor")
    if await ids(CARLA, busca="61") != ["j"]:
        erros.append("corretor só acha os dele")
    print(f"{len(CASOS) + 2 - len(erros)} ok, {len(erros)} falha(s)", *erros, sep="\n")
    sys.exit(bool(erros))


asyncio.run(main())
