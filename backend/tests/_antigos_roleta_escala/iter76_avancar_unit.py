"""Method-level check of routes_sdr._avancar with exige_presenca when a new round starts and a member is not present."""
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import routes_sdr, roleta_plantao


async def main():
    async def noop(r): pass
    async def pres(): return {"A"}
    routes_sdr.marcar_notif = noop
    roleta_plantao.presentes_agora = pres
    r = {"id": "x", "nome": "TEST", "tipo": "normal", "exige_presenca": True, "membros": [{"user_id": "A"}, {"user_id": "B"}],
         "volta": {"A": 1}, "rodada": 1, "qtd_padrao": 1}
    try:
        m = await routes_sdr._avancar(r)
        print("OK chosen:", m)
    except Exception as e:
        print("BUG:", type(e).__name__, e)

asyncio.run(main())
