"""Versão definida pelo BUILD implantado: cada build novo (build_id do /version.json) recebe o próximo número, a partir da base de src/version.js. Fonte única: GET /api/version."""
import asyncio
import hashlib
from pathlib import Path

import httpx
from fastapi import APIRouter, Request, Response

from core import db, iso, now

router = APIRouter()
RAIZ = Path(__file__).resolve().parent
_lock = asyncio.Lock()
_cache = {}


def vkey(v):
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except ValueError:
        return (0,)


def proxima(v):
    a = list(vkey(v)) + [0, 0, 0]
    return f"{a[0]}.{a[1]}.{a[2] + 1}"


def version_code(v):
    a = list(vkey(v)) + [0, 0, 0]
    return a[0] * 1000 + a[1] * 100 + a[2]


def _hash(base, filtro):
    """Mesmo algoritmo de frontend/scripts_version.js (arquivos ordenados: caminho + conteúdo)."""
    if not base.exists():
        return None
    h = hashlib.sha1()
    for p in sorted((x for x in base.rglob("*") if x.is_file() and filtro(x.relative_to(base).as_posix())), key=lambda x: x.relative_to(base).as_posix()):
        h.update((p.relative_to(base).as_posix() + "\n").encode())
        h.update(p.read_bytes())
        h.update(b"\n")
    return h.hexdigest()[:16]


def hash_backend():
    return _hash(RAIZ, lambda r: r.endswith(".py") and not r.startswith(("tests/", "scripts/")) and "__pycache__" not in r and "/" not in r)


def hash_frontend():
    return _hash(RAIZ.parent / "frontend" / "src", lambda r: r != "build_info.js")


async def ler_build(host, fresco=False):
    c = _cache.get(host)
    if c and not fresco and (now() - c[0]).total_seconds() < 30:
        return c[1]
    try:
        async with httpx.AsyncClient(timeout=6) as cl:
            r = await cl.get(f"https://{host}/version.json", params={"t": int(now().timestamp())}, headers={"Cache-Control": "no-cache"})
        j = r.json()
    except Exception:
        j = None
    if j and j.get("build_id"):
        _cache[host] = (now(), j)
    return j


async def registrar(j):
    """Build novo → próximo número (base de src/version.js se ela for maior). Idempotente por build_id."""
    async with _lock:
        b = await db.builds_web.find_one({"build_id": j["build_id"]}, {"_id": 0})
        if b:
            return b
        ult = None
        async for x in db.builds_web.find({}, {"_id": 0, "versao": 1}):
            if not ult or vkey(x["versao"]) > vkey(ult):
                ult = x["versao"]
        base = j.get("base") or j.get("versao") or "0.0.1"
        v = base if not ult or vkey(base) > vkey(ult) else proxima(ult)
        b = {"build_id": j["build_id"], "versao": v, "build_em": j.get("build_em"), "registrado_em": iso(), "hash_backend": j.get("hash_backend"), "hash_frontend": j.get("hash_frontend")}
        await db.builds_web.insert_one(dict(b))
        return b


async def atual(request, fresco=False):
    host = request.headers.get("x-forwarded-host") or request.headers.get("host")
    j = await ler_build(host, fresco)
    if not j or not j.get("build_id"):
        return None
    return await registrar(j)


def pendente(b):
    """Código diferente do que foi montado no build implantado → há alterações ainda não implantadas."""
    if not b:
        return False
    hb, hf = hash_backend(), hash_frontend()
    return bool((b.get("hash_backend") and hb and hb != b["hash_backend"]) or (b.get("hash_frontend") and hf and hf != b["hash_frontend"]))


@router.get("/version")
async def version(request: Request, response: Response, build: str = ""):
    response.headers["Cache-Control"] = "no-store"
    b = await atual(request)
    meu = (await db.builds_web.find_one({"build_id": build}, {"_id": 0, "versao": 1}) or {}).get("versao") if build else None
    if not b:
        return {"versao": None, "build_id": None, "versao_do_build": meu}
    return {"versao": b["versao"], "build_id": b["build_id"], "build_em": b.get("build_em"), "version_code": version_code(b["versao"]),
            "versao_do_build": meu or (b["versao"] if build == b["build_id"] else None), "alteracoes_nao_implantadas": pendente(b)}
