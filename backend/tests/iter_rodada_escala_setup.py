"""Setup/cleanup of TEST_ data for the 'NOVA RODADA — Escala' UI checks (tenant luh). Usage: python iter_rodada_escala_setup.py setup|cleanup
Published escala = TEST corretores only, today only, turnos already started (no aviso véspera/antes window). Roleta is PAUSADA (tick skips it)."""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
from dotenv import dotenv_values
from motor.motor_asyncio import AsyncIOMotorClient

for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
TZ = ZoneInfo("America/Sao_Paulo")
P = "TEST_RD_"
T = "luh"
VALE_SOL = "8b1ca920-c88d-4754-8f81-d201c2734f2b"
U = {k: f"{P}{k}" for k in "ABCDE"}
L1, L2, E1, ROL = f"{P}vs_stand1", f"{P}vs_stand2", f"{P}esc_pub", f"{P}rol"
HOJE = datetime.now(TZ).date().isoformat()


async def setup(db):
    for k, uid in U.items():
        await db.users.insert_one({"id": uid, "name": f"TEST_RD Corretor {k}", "email": f"{uid.lower()}@example.invalid", "role": "CORRETOR", "active": True,
                                   "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"], "cadastro_completo": True, "imobiliaria_id": T,
                                   "created_at": datetime.now(TZ).isoformat()})
    pers = [{"id": "pm", "nome": "manhã", "inicio": "00:00", "fim": "11:00", "vagas": 2}, {"id": "pt", "nome": "tarde", "inicio": "11:00", "fim": "23:59", "vagas": 2}]
    await db.plantao_locais.insert_one({"id": L1, "nome": "TEST_RD Stand Vale 1", "tipo": "empreendimento", "empreendimento_id": VALE_SOL, "dias": list(range(7)), "ativo": True,
                                        "prioridade": 1, "periodos": pers, "qtd": {}, "imobiliaria_id": T})
    await db.plantao_locais.insert_one({"id": L2, "nome": "TEST_RD Stand Vale 2", "tipo": "empreendimento", "empreendimento_id": VALE_SOL, "dias": list(range(7)), "ativo": True,
                                        "prioridade": 2, "periodos": pers, "qtd": {}, "imobiliaria_id": T})
    await db.escalas.insert_one({"id": E1, "nome": "TEST_RD Escala publicada hoje", "status": "publicada", "inicio": HOJE, "fim": HOJE, "local_ids": [L1],
                                 "participantes": [U[k] for k in "ABCD"], "regras": [], "excecoes": [], "modo": "igualitario", "imobiliaria_id": T, "created_at": datetime.now(TZ).isoformat()})
    for per, ini, fim, quem in (("pm", "00:00", "11:00", "AB"), ("pt", "11:00", "23:59", "CD")):
        for i, k in enumerate(quem):
            await db.plantoes.insert_one({"id": f"{P}pl{per}{k}", "escala_id": E1, "data": HOJE, "local_id": L1, "local_nome": "TEST_RD Stand Vale 1", "periodo_id": per,
                                          "periodo_nome": "manhã" if per == "pm" else "tarde", "inicio": ini, "fim": fim, "vaga": i + 1, "necessario": 2, "corretor_id": U[k],
                                          "corretor_nome": f"TEST_RD Corretor {k}", "status": "escalado", "historico": [], "lembrete": True, "imobiliaria_id": T})
    await db.roletas.insert_one({"id": ROL, "nome": "TEST_RD Roleta Vale", "produto_id": VALE_SOL, "produto_nome": "Vale do Sol", "tipo": "normal", "status": "pausada",
                                 "dias": list(range(7)), "hora_ini": "00:00", "hora_fim": "23:59",
                                 "membros": [{"user_id": U[k], "nome": f"TEST_RD Corretor {k}", "qtd": None, "ausente": False} for k in "ABCDE"],
                                 "qtd_padrao": 1, "forma": "sequencial", "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": [],
                                 "prazo_aceite_min": 15, "imobiliaria_id": T, "escala": {"ativo": True, "locais": [L1], "participantes": "todos"}})
    print("setup ok", U, L1, L2, E1, ROL)


async def cleanup(db):
    rx = {"$regex": f"^{P}"}
    ids = [x["id"] async for x in db.escalas.find({"$or": [{"id": rx}, {"local_ids": {"$in": [L1, L2]}}, {"origem_id": rx}]}, {"_id": 0, "id": 1})]
    r = {}
    r["plantoes"] = (await db.plantoes.delete_many({"$or": [{"id": rx}, {"escala_id": {"$in": ids}}, {"local_id": {"$in": [L1, L2]}}, {"corretor_id": rx}]})).deleted_count
    r["escalas"] = (await db.escalas.delete_many({"id": {"$in": ids}})).deleted_count
    for c, f in (("plantao_locais", {"id": {"$in": [L1, L2]}}), ("roletas", {"id": ROL}), ("users", {"id": rx}), ("notifications", {"user_id": rx}),
                 ("plantao_avisos", {"corretor_id": rx}), ("escala_log", {"escala_id": {"$in": ids}}), ("escalas_lixeira", {"escala_id": {"$in": ids}})):
        r[c] = (await db[c].delete_many(f)).deleted_count
    print("cleanup", r, "escalas", ids)


async def main():
    db = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    await (setup(db) if sys.argv[1] == "setup" else cleanup(db))

asyncio.run(main())
