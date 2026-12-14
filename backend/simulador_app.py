"""Simulador independente (app instalável do corretor).

O corretor entra uma vez (e-mail e senha) e o aparelho ganha uma chave própria, separada da sessão do sistema
(não derruba o login do celular). A chave só troca por um acesso de escopo "sim", que o get_current_user
limita às telas da simulação. Corretor inativado: a troca e qualquer chamada passam a falhar.
"""
import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from core import db, iso, new_id, verify_password, create_token, aparelho_label, require, now
from datetime import timedelta

router = APIRouter()

# Caminhos que o acesso do simulador pode usar (prefixos de /api). Todo o resto responde 403.
SIM_LIBERADO = (
    "/api/auth/me", "/api/meta", "/api/config/regional", "/api/public/", "/api/files/", "/api/produtos",
    "/api/loteamentos", "/api/lots", "/api/calc", "/api/orcamentos", "/api/orcamento-leads", "/api/orcamento-contato",
    "/api/people", "/api/corretor-responsavel/opcoes", "/api/imprimir/orcamento", "/api/simulador/",
)
# Dentro dos liberados, só estes métodos/rotas gravam: salvar simulação, enviar (link e lead pelo WhatsApp) e o PDF.
SIM_GRAVA = ("/api/calc", "/api/orcamentos", "/api/orcamentos/lead-whatsapp", "/api/imprimir/orcamento", "/api/simulador/")


def sim_permitido(path: str, method: str) -> bool:
    if not path.startswith(SIM_LIBERADO):
        return False
    if method in ("GET", "HEAD", "OPTIONS"):
        return not path.startswith("/api/people/") or path == "/api/people"
    if method == "POST":
        return path in SIM_GRAVA or path.startswith("/api/simulador/") or (path.startswith("/api/orcamentos/") and path.endswith("/links"))
    return False


def _hash(ch):
    return hashlib.sha256(ch.encode()).hexdigest()


async def _nova_chave(user, request):
    ch = "sim_" + secrets.token_urlsafe(32)
    ua = (request.headers.get("user-agent") or "")[:200]
    d = {"id": new_id(), "user_id": user["id"], "hash": _hash(ch), "aparelho": aparelho_label(ua), "user_agent": ua,
         "created_at": iso(), "last_used": iso(), "revoked": False}
    await db.simulador_chaves.insert_one(dict(d))
    return ch, d["id"]


def _token(user, kid):
    return create_token(user["id"], user.get("email"), escopo={"esc": "sim", "kid": kid})


class EntrarIn(BaseModel):
    email: str
    senha: str


@router.post("/simulador/entrar")
async def entrar(body: EntrarIn, request: Request):
    """Login uma vez no app: confere usuário e senha, sem abrir sessão do sistema (não derruba o login do celular)."""
    email = body.email.strip().lower()
    ident = f"sim:{email}"
    att = await db.login_attempts.find_one({"identifier": ident})
    if att and att.get("count", 0) >= 5 and att.get("locked_until", "") > iso():
        raise HTTPException(429, "Muitas tentativas. Tente novamente em 15 minutos.")
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if not user or not verify_password(body.senha, user.get("password_hash", "")):
        cnt = (att or {}).get("count", 0) + 1
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {"count": cnt, "locked_until": iso(now() + timedelta(minutes=15))}}, upsert=True)
        raise HTTPException(401, "E-mail ou senha inválidos")
    await db.login_attempts.delete_one({"identifier": ident})
    if not user.get("active", True):
        raise HTTPException(403, "Usuário inativo. Procure o administrador.")
    if user.get("must_change_password"):
        raise HTTPException(403, "Troque a senha provisória no sistema antes de instalar o simulador.")
    ch, kid = await _nova_chave(user, request)
    return {"chave": ch, "token": _token(user, kid)}


@router.post("/simulador/chave")
async def chave_do_sistema(request: Request, user=Depends(require("orcamento.criar"))):
    """Já logado no sistema (mesmo navegador): gera a chave do simulador sem pedir a senha de novo."""
    if user.get("simulador"):
        raise HTTPException(403, "Disponível só no sistema")
    ch, kid = await _nova_chave(user, request)
    return {"chave": ch, "token": _token(user, kid)}


class TrocaIn(BaseModel):
    chave: str


@router.post("/simulador/token")
async def trocar(body: TrocaIn):
    k = await db.simulador_chaves.find_one({"hash": _hash(body.chave or "")}, {"_id": 0})
    if not k or k.get("revoked"):
        raise HTTPException(401, "Simulador desconectado. Entre de novo com seu usuário.")
    user = await db.users.find_one({"id": k["user_id"]}, {"_id": 0, "id": 1, "email": 1, "active": 1})
    if not user or not user.get("active", True):
        await db.simulador_chaves.update_one({"id": k["id"]}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "usuario_inativo"}})
        raise HTTPException(401, "Usuário inativo. O simulador foi desconectado.")
    await db.simulador_chaves.update_one({"id": k["id"]}, {"$set": {"last_used": iso()}})
    return {"token": _token(user, k["id"])}


@router.post("/simulador/sair")
async def sair(body: TrocaIn):
    await db.simulador_chaves.update_one({"hash": _hash(body.chave or "")}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "saiu"}})
    return {"ok": True}
