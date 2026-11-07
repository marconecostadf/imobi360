# Iteration 17: read-only check that _mesclar_anual raises 400 for a subdivision with no table
import asyncio
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from fastapi import HTTPException
import routes_loteamentos as rl


async def main():
    try:
        await rl._mesclar_anual("TEST_no_such_subdivision", [{"quadra": "16", "lote": "01", "planos_impressos": {"anual_180_b": 1}}])
        print("FAIL: no exception")
    except HTTPException as e:
        print("OK", e.status_code, e.detail)

asyncio.run(main())
