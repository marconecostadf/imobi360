"""Iter136 – Etapa 0 (represados/presença GPS): cria/remove dados TESTE (teste=True, prefixo TEST_E0_). Uso: python iter136_etapa0_setup.py setup|cleanup|represar"""
import asyncio, os, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
from core import hash_password, iso

db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TZ = ZoneInfo("America/Sao_Paulo")
P = "TEST_E0_"
B = {"teste": True, "imobiliaria_id": "luh"}
U = {"GER": ("GERENTE", "TEST_E0 Gerente"), "A": ("CORRETOR", "TEST_E0 Corretor A"), "B": ("CORRETOR", "TEST_E0 Corretor B"), "C": ("CORRETOR", "TEST_E0 Corretor C")}
LOCAL, ESC = P + "LOCAL", P + "ESC"
ROL_API, ROL_UI, ROL_ESC = P + "ROL_API", P + "ROL_UI", P + "ROL_ESC"


def roleta(rid, nome, membros, **k):
    return {"id": rid, "nome": nome, "produto_id": None, "produto_nome": f"{nome} Produto", "tipo": "normal", "status": "ativa", "dias": [0, 1, 2, 3, 4, 5, 6], "hora_ini": "00:00",
            "hora_fim": "23:59", "membros": [{"user_id": P + m, "nome": U[m][1], "qtd": None, "ausente": False} for m in membros], "qtd_padrao": 1, "forma": "sequencial",
            "fora_horario": "fila", "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": [], "created_at": iso(), **B, **k}


async def represar(rid, n, nome):
    for i in range(n):
        await db.leads.insert_one({"id": f"{P}LEAD_{rid}_{i}", "nome": f"TEST_E0 Lead {nome} {i}", "telefone": f"6199900{i:04d}", "produto": {"id": None, "nome": "TEST"}, "status": "novo",
                                   "corretor_id": None, "created_at": iso(), "historico": [], "passagens": [], "roleta_fila": True, "foi_represado": True,
                                   "represado": {"roleta_id": rid, "roleta_nome": nome, "desde": iso(datetime.now(TZ) - timedelta(minutes=20 + i)), "turno_key": None, "turno": "18:00–22:00", "local": "TEST_E0 Local"}, **B})


async def setup():
    await cleanup()
    hoje = datetime.now(TZ).date().isoformat()
    tv = ((await db.settings.find_one({"id": "sobre", "imobiliaria_id": "luh"}, {"_id": 0, "termos_versao": 1})) or (await db.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1})) or {}).get("termos_versao")
    for k, (role, nome) in U.items():
        await db.users.insert_one({"id": P + k, "email": f"test_e0_{k.lower()}@example.com", "name": nome, "role": role, "active": True, "pending": False, "cadastro_completo": True,
                                   "must_change_password": False, "password_hash": hash_password("Teste@123"), "superior_id": P + "GER" if role == "CORRETOR" else None,
                                   "produto": {"modo": "todos", "itens": []}, "permissions_override": None, "created_at": iso(), "termos_versao_aceita": tv, **B})
    await db.plantao_locais.insert_one({"id": LOCAL, "nome": "TEST_E0 Local", "tipo": "empreendimento", "empreendimento_id": None, "dias": [0, 1, 2, 3, 4, 5, 6], "ativo": True,
                                        "lat": -15.7801, "lng": -47.9292, "raio_m": 300, "periodos": [{"id": "pn", "nome": "noite", "inicio": "18:00", "fim": "23:30", "vagas": 3}], **B})
    await db.escalas.insert_one({"id": ESC, "nome": "TEST_E0 Escala", "status": "publicada", "inicio": hoje, "fim": hoje, "local_ids": [LOCAL], "created_at": iso(), **B})
    for i, k in enumerate("ABC"):
        await db.plantoes.insert_one({"id": f"{P}PL_{k}", "escala_id": ESC, "data": hoje, "local_id": LOCAL, "local_nome": "TEST_E0 Local", "periodo_id": "pn", "inicio": "18:00",
                                      "fim": "23:30", "vaga": i + 1, "corretor_id": P + k, "corretor_nome": U[k][1], "status": "ok", "presenca": None, **B})
    await db.roletas.insert_one(roleta(ROL_API, "TEST_E0 Roleta API", ["A"]))
    await db.roletas.insert_one(roleta(ROL_UI, "TEST_E0 Roleta UI", []))
    await db.roletas.insert_one(roleta(ROL_ESC, "TEST_E0 Roleta Escala", ["A", "B", "C"], escala={"ativo": True, "locais": [LOCAL], "participantes": "todos"}))
    await represar(ROL_API, 1, "API")
    await represar(ROL_UI, 2, "UI")
    await represar(ROL_ESC, 1, "ESC")
    # lead TESTE com período (não pode entrar no contador)
    await db.leads.insert_one({"id": P + "LEAD_PERIODO", "nome": "TEST_E0 Lead periodo", "corretor_id": P + "A", "created_at": iso(), "foi_represado": True,
                               "periodo": {"modo": "escala", "dia_semana": 0, "hora": 10, "data": hoje, "roleta_id": ROL_API, "roleta": "TEST_E0 Roleta API", "origem": "TEST"}, **B})
    print("setup ok", hoje)


async def cleanup():
    ids = [P + k for k in U]
    for col, f in (("users", {"id": {"$in": ids}}), ("plantao_locais", {"id": {"$regex": f"^{P}"}}), ("plantao_locais", {"nome": {"$regex": "^TEST_E0"}, "teste": True}),
                   ("escalas", {"id": ESC}), ("plantoes", {"escala_id": ESC}), ("roletas", {"id": {"$in": [ROL_API, ROL_UI, ROL_ESC]}}), ("leads", {"id": {"$regex": f"^{P}"}}),
                   ("represados_decisoes", {"roleta_id": {"$in": [ROL_API, ROL_UI, ROL_ESC]}}), ("notifications", {"user_id": {"$in": ids}}), ("push_fila", {"user_id": {"$in": ids}}),
                   ("sessions", {"user_id": {"$in": ids}}), ("sessoes_hist", {"user_id": {"$in": ids}}), ("lead_timers", {"lead_id": {"$regex": f"^{P}"}}),
                   ("activities", {"$or": [{"message": {"$regex": "TEST_E0"}}, {"title": {"$regex": "TEST_E0"}}]}),
                   ("audit", {"$or": [{"entity_id": {"$regex": f"^{P}"}}, {"user_id": {"$in": ids}}, {"detalhes.nome": {"$regex": "^TEST_E0"}}]})):
        r = await db[col].delete_many(f)
        if r.deleted_count:
            print("del", col, r.deleted_count)


if __name__ == "__main__":
    asyncio.run({"setup": setup, "cleanup": cleanup}[sys.argv[1]]())
