# Runs chaves.chaves_tick(agora=ISO) with a simulated time. Usage: python chaves_tick_run.py 2026-01-20T10:00:00-03:00
import asyncio, sys
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from datetime import datetime
import chaves

asyncio.run(chaves.chaves_tick(agora=datetime.fromisoformat(sys.argv[1])))
print("TICK_OK")
