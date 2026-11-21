"""Escala: mensagens de erro claras (o que, onde, como resolver), erro inesperado com código e Log de erros – Escalas."""
import re
import traceback
import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from core import db, iso, logger, new_id, notify, require

router = APIRouter()
P = {"_id": 0}
PREFIXOS = ("/api/escalas", "/api/escala/", "/api/plantoes", "/api/plantao-locais", "/api/local-exclusoes")
ACOES = [  # (método, regex do caminho, ação)
    ("POST", r"/escalas/gerar$", "gerar"), ("POST", r"/completar$", "completar vagas"), ("GET", r"/validar$", "validar"),
    ("POST", r"/publicar$", "publicar"), ("POST", r"/editar$", "editar publicada"), ("PUT", r"/config$", "salvar"),
    ("POST", r"/colocar$", "salvar"), ("POST", r"/inverter$", "salvar"), ("DELETE", r"/escalas/[^/]+$", "excluir"),
    ("GET", r"/escalas/[^/]+$", "abrir"), ("GET", r"/verificacao$", "validar"), ("POST", r"/plantoes", "salvar"), ("PUT", r"/plantoes", "salvar"),
    ("DELETE", r"/plantoes", "salvar"), ("POST", r"/duplicar$", "duplicar"), ("GET", r"/escala/geral", "abrir"),
]
VERBO = {"gerar": "gerar", "completar vagas": "completar as vagas d", "validar": "validar", "publicar": "publicar", "editar publicada": "editar",
         "salvar": "salvar", "excluir": "excluir", "abrir": "abrir", "duplicar": "duplicar"}
LINK_LOCAL = "/escala?aba=locais"


def _br(d):
    try:
        return date.fromisoformat(d).strftime("%d/%m")
    except (TypeError, ValueError):
        return str(d)


def problema(o_que, onde="", como="", link=None, link_label="Abrir"):
    return {"o_que": o_que, "onde": onde, "como": como, **({"link": link, "link_label": link_label} if link else {})}


def acao_de(metodo, path):
    return next((a for m, rx, a in ACOES if m == metodo and re.search(rx, path)), "salvar" if metodo != "GET" else "abrir")


async def registrar(request: Request, acao, mensagem, tecnico, codigo, local="", detalhe="", tipo="inesperado"):
    u = getattr(request.state, "usuario", None) or {}
    await db.escala_erros.insert_one({"id": new_id(), "codigo": codigo, "em": iso(), "usuario": u.get("name") or "", "usuario_id": u.get("id"),
                                      "local": local, "acao": acao, "mensagem": mensagem, "tecnico": tecnico, "detalhe": detalhe[-6000:],
                                      "tipo": tipo, "metodo": request.method, "caminho": request.url.path})


async def local_de(request: Request, path):
    ctx = getattr(request.state, "escala_local", None)
    if ctx:
        return ctx
    m = re.search(r"/escalas/([0-9a-f-]{36})", path)
    if not m:
        return ""
    e = await db.escalas.find_one({"id": m.group(1)}, {"_id": 0, "local_ids": 1, "nome": 1}) or {}
    ls = await db.plantao_locais.find({"id": {"$in": e.get("local_ids") or []}}, {"_id": 0, "nome": 1}).to_list(20)
    return ", ".join(x["nome"] for x in ls) or e.get("nome") or ""


async def falhar(request: Request, acao, titulo, problemas, status=400, code="escala_problemas", local=""):
    """Erro conhecido: lista TODOS os problemas de uma vez (o que, onde, como resolver) e registra no log."""
    codigo = "ESC-" + uuid.uuid4().hex[:6].upper()
    await registrar(request, acao, titulo, "; ".join(p["o_que"] for p in problemas), codigo, local, tipo="validacao")
    raise HTTPException(status, {"code": code, "message": titulo, "problemas": problemas, "codigo": codigo, "em": iso()})


async def capturar(request: Request, call_next):
    """Erro inesperado em rotas da escala: mensagem com código, registro completo no log e aviso ao Administrador."""
    path = request.url.path
    if not path.startswith(PREFIXOS):
        return await call_next(request)
    try:
        return await call_next(request)
    except Exception as ex:  # noqa: BLE001
        import tenant
        u = getattr(request.state, "usuario", None) or {}
        tok = tenant._atual.set(u.get("imob") or tenant.LUH)
        codigo = "ESC-" + uuid.uuid4().hex[:6].upper()
        acao = acao_de(request.method, path)
        tecnico = f"{type(ex).__name__}: {ex}"
        try:
            local = await local_de(request, path)
            msg = f"Ocorreu um erro inesperado ao {VERBO.get(acao, acao)}{'a' if acao == 'completar vagas' else ''} a escala{' do ' + local if local else ''}. Código: {codigo}. O administrador foi avisado."
            msg = msg.replace("vagas da a escala", "vagas da escala")
            await registrar(request, acao, msg, tecnico, codigo, local, traceback.format_exc())
            await notify("escala.erro", "Erro inesperado na escala", f"{codigo} · {u.get('name') or '-'} · {acao}{' · ' + local if local else ''}: {tecnico}"[:400], link="/configuracoes?aba=erros_escala")
        except Exception:  # noqa: BLE001
            logger.exception("escala_erros: falha ao registrar")
            msg = f"Ocorreu um erro inesperado. Código: {codigo}. O administrador foi avisado."
        finally:
            tenant._atual.reset(tok)
        logger.exception(f"escala {codigo} {request.method} {path}")
        resp = JSONResponse(status_code=500, content={"detail": {"code": "erro_inesperado", "message": msg, "codigo": codigo, "em": iso(),
                                                                "tecnico": tecnico if u.get("role") == "ADMIN" else None}})
        origin = request.headers.get("origin")
        if origin:
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Access-Control-Allow-Credentials"] = "true"
        return resp


@router.get("/escala/erros")
async def listar(local: Optional[str] = None, inicio: Optional[str] = None, fim: Optional[str] = None, acao: Optional[str] = None,
                 user=Depends(require("config.gerenciar"))):
    q = {}
    if local:
        q["local"] = {"$regex": re.escape(local), "$options": "i"}
    if acao:
        q["acao"] = acao
    if inicio or fim:
        q["em"] = {**({"$gte": inicio} if inicio else {}), **({"$lte": fim + "T23:59:59.999999+00:00"} if fim else {})}
    return await db.escala_erros.find(q, P).sort("em", -1).to_list(500)
