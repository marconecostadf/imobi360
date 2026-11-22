# Erases (0-byte overwrite) stored chaves objects with no live file record: leftovers from test runs.
import asyncio
import sys

import requests

sys.path.insert(0, "/app/backend")
import core  # noqa: E402


async def main():
    vivos = {f["storage_path"] async for f in core.db.files.find({"folder": "chaves", "conteudo_apagado_em": None}, {"_id": 0, "storage_path": 1})}
    r = requests.get(f"{core.STORAGE_URL}/objects", params={"prefix": f"{core.STORAGE_PREFIX}/chaves/"}, headers={"X-Storage-Key": core.init_storage()}, timeout=60)
    r.raise_for_status()
    n = 0
    for o in r.json().get("objects") or []:
        if o["path"] not in vivos and o.get("size"):
            core.wipe_object(o["path"]); n += 1
    print("apagados", n, "restantes_com_conteudo", sum(1 for o in r.json().get("objects") or [] if o["path"] in vivos))


asyncio.run(main())
