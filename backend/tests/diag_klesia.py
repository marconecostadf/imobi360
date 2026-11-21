import sys; sys.path.insert(0, "/app/backend")
import asyncio, os, uuid, json, urllib.request
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
API = "http://localhost:8001/api"
db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
COMPLETO = {"cpf": "00000000191", "birth_date": "1990-01-01", "phone": "11999999999", "creci": "123", "produto": ["Loteamento"],
            "perfil_atendimento": ["Todos"], "pix": {"chave": "x"}, "termos_aceitos_em": "2026-01-01",
            "endereco": {"cep": "1", "logradouro": "a", "numero": "1", "bairro": "b", "cidade": "c", "uf": "SP"}}
CASOS = {
    "01 ok (controle)": {},
    "02 incompleto_aprovado, cadastro completo": {"incompleto_aprovado": True, "cadastro_completo": True},
    "03 incompleto_aprovado, sem Pix": {"incompleto_aprovado": True, "cadastro_completo": True, "pix": {}},
    "04 incompleto_aprovado, sem aceite dos Termos": {"incompleto_aprovado": True, "cadastro_completo": True, "termos_aceitos_em": None},
    "05 incompleto_aprovado, cadastro_completo ausente": {"incompleto_aprovado": True},
    "06 inativo": {"active": False},
    "07 pendente": {"pending": True},
    "08 recusado (ativo)": {"recusado": True},
    "09 perfil SUPERVISOR": {"role": "SUPERVISOR"},
    "10 imobiliaria_id diferente": {"imobiliaria_id": "outra"},
    "11 imobiliaria_id ausente": {"imobiliaria_id": None},
    "12 sem produto": {"produto": []},
    "13 sem perfil de atendimento": {"perfil_atendimento": []},
    "14 active ausente": {"active": None},
    "15 active texto 'true'": {"active": "true"},
    "16 active número 1": {"active": 1},
    "17 role minúsculo 'corretor'": {"role": "corretor"},
    "18 pending texto 'false'": {"pending": "false"},
}


def req(path, token=None, body=None):
    r = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    return json.loads(urllib.request.urlopen(r).read())


async def main():
    ids = {}
    for nome, extra in CASOS.items():
        uid = "TESTEK-" + uuid.uuid4().hex[:8]
        d = {"id": uid, "name": f"TESTE KLESIA {nome}", "email": f"{uid}@teste.local", "role": "CORRETOR", "active": True, "imobiliaria_id": "luh", **COMPLETO, **extra}
        if extra.get("active") is None and "active" in extra:
            d.pop("active")
        if "imobiliaria_id" in extra and extra["imobiliaria_id"] is None:
            d.pop("imobiliaria_id")
        await db.users.insert_one(d)
        ids[uid] = nome
    try:
        tk = req("/auth/login", body={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})["token"]
        lista = {c["id"]: c for c in req("/escala/corretores?fora=true", tk)}
        equipe = {u["id"] for u in req("/users", tk)}
        for uid, nome in ids.items():
            c = lista.get(uid)
            st = "FORÇA DE TRABALHO" if c and not c.get("motivo_fora") else (f"CINZA: {c['motivo_fora']}" if c else "OCULTO (sem aviso)")
            try:
                dg = req(f"/users/{uid}/diagnostico-escala", tk)
            except Exception:
                dg = {"na_forca": False, "motivo": "diagnóstico: 404 (outra imobiliária)", "verificacoes": []}
            print(f"{nome:50} equipe={'sim' if uid in equipe else 'não':3} -> {st}  | diag: {'NA FORÇA' if dg['na_forca'] else dg['motivo'][:60]} ✗={[c['campo'] for c in dg['verificacoes'] if not c['ok']]}")
        k = await db.users.find({"name": {"$regex": "KLESIA", "$options": "i"}, "id": {"$nin": list(ids)}}, {"_id": 0, "password_hash": 0}).to_list(5)
        from core import cadastro_faltando
        for u in k:
            print("REAL", u["name"], {x: u.get(x) for x in ("role", "active", "pending", "recusado", "incompleto_aprovado", "cadastro_completo", "imobiliaria_id")}, "faltando:", cadastro_faltando(u), "lista:", "sim" if u["id"] in lista else "não")
    finally:
        r = await db.users.delete_many({"id": {"$in": list(ids)}})
        await db.sessions.delete_many({"user_id": {"$in": list(ids)}})
        print("limpeza:", r.deleted_count, "usuários TESTE removidos")

asyncio.run(main())
