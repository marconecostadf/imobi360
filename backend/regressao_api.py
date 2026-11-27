"""Testes automáticos de REGRESSÃO (roleta e escala): botão do Administrador, bloqueio da publicação de versão e histórico."""
import asyncio
import json
import os
import sys

from fastapi import APIRouter, Depends, HTTPException, Request

from core import db, iso, new_id, require, audit

router = APIRouter()
_trava = asyncio.Lock()
P = {"_id": 0, "grupos.log": 0}


async def rodar(user, origem, versao=None):
    """Roda o conjunto fixo num banco isolado (subprocesso) e grava o histórico. Nunca toca dados reais."""
    if _trava.locked():
        raise HTTPException(409, "Os testes de regressão já estão rodando. Aguarde terminar.")
    async with _trava:
        env = {**os.environ, "DB_NAME": os.environ["DB_NAME"] + "_regressao"}
        p = await asyncio.create_subprocess_exec(sys.executable, "-m", "regressao.run", cwd="/app/backend", env=env, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        try:
            out, _ = await asyncio.wait_for(p.communicate(), 240)
        except asyncio.TimeoutError:
            p.kill()
            out = b""
        txt = out.decode(errors="replace")
        linha = next((l for l in reversed(txt.splitlines()) if l.startswith("RESULTADO_JSON ")), None)
        r = json.loads(linha[15:]) if linha else {"grupos": [{"grupo": "Execução", "testes": [{"nome": "execução dos testes", "ok": False, "motivo": "os testes não terminaram (erro ou tempo esgotado)"}], "log": txt[-6000:]}],
                                                   "total": 1, "falhas": 1, "ok": False, "segundos": None}
        doc = {"id": new_id(), "data": iso(), "versao": versao, "origem": origem, "por": user["name"], "por_id": user["id"], **r}
        await db.regressao_execucoes.insert_one(dict(doc))
        await audit(user, "regressao.rodada", "regressao", doc["id"], {"ok": r["ok"], "falhas": r["falhas"], "origem": origem})
        doc.pop("_id", None)
        return doc


def falhas(doc):
    return [f"{g['grupo']}: {t['nome']} ({t.get('motivo') or 'falhou'})" for g in doc["grupos"] for t in g["testes"] if not t["ok"]]


async def exigir_antes_de_publicar(user, request, numero):
    """Publicação de versão: roda os testes antes; se algum falhar, BLOQUEIA mostrando quais."""
    doc = await rodar(user, "publicacao", numero)
    if not doc["ok"]:
        f = falhas(doc)
        raise HTTPException(400, {"code": "regressao_falhou", "message": f"Publicação bloqueada: {len(f)} teste(s) de regressão da roleta/escala falharam. Corrija antes de publicar.",
                                  "falhas": f[:30], "execucao_id": doc["id"]})
    return doc


@router.post("/regressao/rodar")
async def rodar_ep(request: Request, user=Depends(require("regressao.rodar"))):
    from routes_app import build_web_real
    doc = await rodar(user, "manual", await build_web_real(request))
    for g in doc["grupos"]:
        g.pop("log", None)
    return doc


@router.get("/regressao/execucoes")
async def execucoes(user=Depends(require("regressao.rodar"))):
    return await db.regressao_execucoes.find({}, P).sort("data", -1).to_list(50)


@router.get("/regressao/execucoes/{eid}")
async def execucao(eid: str, user=Depends(require("regressao.rodar"))):
    d = await db.regressao_execucoes.find_one({"id": eid}, {"_id": 0})
    if not d:
        raise HTTPException(404, "Execução não encontrada")
    return d
