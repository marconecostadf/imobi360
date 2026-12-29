"""Versão definida pelo BUILD implantado: cada build novo (build_id do /version.json = conteúdo das telas, do servidor e dos arquivos publicados) recebe o próximo número, a partir da base de src/version.js. Fonte única: GET /api/version."""
import asyncio
import hashlib
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from core import db, iso, now, require, audit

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


def build_id_do_codigo(hf=None, hb=None):
    """Mesmo build_id que o scripts_version.js grava: telas + servidor + arquivos públicos + modelos de documentos."""
    partes = [hf or hash_frontend(), hb or hash_backend(), _hash(RAIZ.parent / "frontend" / "public", lambda r: r != "version.json"), _hash(RAIZ / "templates", lambda r: True)]
    return "c-" + hashlib.sha1("|".join(x or "-" for x in partes).encode()).hexdigest()[:16]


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
        async for x in db.builds_web.find({"substituido": {"$ne": True}}, {"_id": 0, "versao": 1}):
            if x.get("versao") and (not ult or vkey(x["versao"]) > vkey(ult)):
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
    mb = await db.builds_web.find_one({"build_id": build}, {"_id": 0}) if build else None
    meu = (await vigente() if mb.get("substituido") else mb.get("versao")) if mb else None
    if not b:
        return {"versao": None, "build_id": None, "versao_do_build": meu}
    return {"versao": b["versao"], "build_id": b["build_id"], "build_em": b.get("build_em"), "version_code": version_code(b["versao"]),
            "versao_do_build": meu or (b["versao"] if build == b["build_id"] else None), "alteracoes_nao_implantadas": pendente(b)}


async def vigente():
    """Maior versão publicada em Versões do App (fora TESTE)."""
    out = None
    async for v in db.app_versoes.find({"status": "publicada", "versao_teste": {"$ne": True}}, {"_id": 0, "numero": 1}):
        if not out or vkey(v["numero"]) > vkey(out):
            out = v["numero"]
    return out


class AjusteIn(BaseModel):
    versao: str


@router.post("/app-versoes/ajustar-numero")
async def ajustar(body: AjusteIn, request: Request, user=Depends(require("versoes.gerenciar"))):
    """Corrige números pulados: o build implantado passa a ter o número informado (maior que a última publicada); builds não publicados com esse número ou acima ficam substituídos."""
    import re
    v = body.versao.strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
        raise HTTPException(400, "Informe a versão no formato 1.0.37")
    pub = await vigente()
    if pub and vkey(v) <= vkey(pub):
        raise HTTPException(400, f"A versão precisa ser maior que a última publicada ({pub})")
    if await db.app_versoes.find_one({"numero": v, "status": "publicada"}):
        raise HTTPException(400, f"A versão {v} já foi publicada")
    b = await atual(request, fresco=True)
    if not b:
        raise HTTPException(400, "Não foi possível ler o build implantado (/version.json). Faça o Deploy e tente de novo.")
    async with _lock:
        async for x in db.builds_web.find({"build_id": {"$ne": b["build_id"]}, "substituido": {"$ne": True}}, {"_id": 0, "build_id": 1, "versao": 1}):
            if x.get("versao") and vkey(x["versao"]) >= vkey(v):
                await db.builds_web.update_one({"build_id": x["build_id"]}, {"$set": {"substituido": True, "versao_original": x["versao"], "versao": None, "substituido_em": iso()}})
        await db.builds_web.update_one({"build_id": b["build_id"]}, {"$set": {"versao": v, "versao_anterior": b["versao"], "ajustado_em": iso(), "ajustado_por": user["name"]}})
    await db.settings.update_one({"id": "build_web"}, {"$set": {"versao": v, "visto_em": iso()}}, upsert=True)
    await audit(user, "versao.numero_ajustado", "build_web", b["build_id"], {"de": b["versao"], "para": v})
    return {"versao": v, "antes": b["versao"], "build_id": b["build_id"]}
