import re
"""Sessões persistentes (refresh token com rotação) e login por biometria (WebAuthn/passkeys)."""
import json
from datetime import timedelta
from typing import Optional
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from webauthn import (generate_registration_options, verify_registration_response, generate_authentication_options,
                      verify_authentication_response, options_to_json)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, UserVerificationRequirement, ResidentKeyRequirement,
                                      AuthenticatorAttachment, PublicKeyCredentialDescriptor)

from core import MSG_OUTRO_APARELHO, db, now, iso, new_id, get_current_user, require, audit, issue_session, revoke_sessions, create_token, _hash_rt, session_days

router = APIRouter()


def _rp(request):
    origin = request.headers.get("origin") or ""
    host = urlparse(origin).hostname
    if not host:
        raise HTTPException(400, "Origem inválida")
    return host, origin


# ---------- sessões ----------
class RefreshIn(BaseModel):
    refresh_token: str


@router.post("/auth/refresh")
async def refresh(body: RefreshIn):
    s = await db.sessions.find_one({"refresh_hash": _hash_rt(body.refresh_token)}, {"_id": 0})
    if not s:
        old = await db.sessions.find_one({"prev_hashes": _hash_rt(body.refresh_token), "revoked": False}, {"_id": 0, "id": 1})
        if old:
            await db.sessions.update_one({"id": old["id"]}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "reuso_refresh"}})
    if not s or s["revoked"] or s["expires_at"] < iso():
        if s and not s["revoked"]:
            await db.sessions.update_one({"id": s["id"]}, {"$set": {"revoked": True, "motivo": "expirada"}})
        raise HTTPException(401, MSG_OUTRO_APARELHO if s and s.get("motivo") == "novo_acesso" else "Sessão expirada. Entre novamente.")
    u = await db.users.find_one({"id": s["user_id"]}, {"_id": 0, "id": 1, "email": 1, "active": 1})
    if not u or not u.get("active", True):
        await revoke_sessions(s["user_id"], "usuario_desativado")
        raise HTTPException(401, "Usuário inativo")
    import secrets
    rt = secrets.token_urlsafe(48)
    await db.sessions.update_one({"id": s["id"]}, {"$set": {"refresh_hash": _hash_rt(rt), "last_used": iso()},
                                                   "$push": {"prev_hashes": {"$each": [s["refresh_hash"]], "$slice": -20}}})
    return {"token": create_token(u["id"], u["email"], s["id"]), "refresh_token": rt}


@router.post("/auth/logout")
async def logout(request: Request, user=Depends(get_current_user)):
    sid = getattr(request.state, "sid", None)
    if sid:
        await db.sessions.update_one({"id": sid}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "logout"}})
    return {"ok": True}


class SessaoCfgIn(BaseModel):
    dias: int


@router.get("/settings/sessao")
async def get_sessao(user=Depends(get_current_user)):
    return {"dias": await session_days()}


@router.put("/settings/sessao")
async def put_sessao(body: SessaoCfgIn, user=Depends(require("config.gerenciar"))):
    if not 1 <= body.dias <= 365:
        raise HTTPException(400, "Prazo deve ser entre 1 e 365 dias")
    await db.settings.update_one({"id": "sessao"}, {"$set": {"dias": body.dias}}, upsert=True)
    await audit(user, "config.sessao", "settings", "sessao", {"dias": body.dias})
    return {"dias": body.dias}


@router.post("/users/{uid}/encerrar-acessos")
async def encerrar_acessos(uid: str, user=Depends(require("usuarios.gerenciar"))):
    if uid == user["id"]:
        raise HTTPException(400, "Você não pode encerrar os próprios acessos por aqui. Use Meu perfil.")
    if not await db.users.find_one({"id": uid}, {"_id": 0, "id": 1}):  # só usuários da própria imobiliária
        raise HTTPException(404, "Usuário não encontrado")
    await revoke_sessions(uid, "admin_encerrou")
    r = await db.webauthn_credentials.delete_many({"user_id": uid})
    await audit(user, "usuario.acessos_encerrados", "user", uid, {"biometrias_removidas": r.deleted_count})
    return {"ok": True, "biometrias_removidas": r.deleted_count}


@router.get("/users/{uid}/dispositivos")
async def user_dispositivos(uid: str, user=Depends(require("usuarios.gerenciar"))):
    if not await db.users.find_one({"id": uid}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Usuário não encontrado")
    creds = await db.webauthn_credentials.find({"user_id": uid}, {"_id": 0, "id": 1, "device_name": 1, "created_at": 1}).to_list(50)
    sess = await db.sessions.count_documents({"user_id": uid, "revoked": False, "expires_at": {"$gt": iso()}})
    return {"biometrias": creds, "sessoes_ativas": sess}


# ---------- biometria ----------
class RegVerifyIn(BaseModel):
    credential: dict
    device_name: Optional[str] = ""


def eh_computador(ua):
    ua = ua or ""
    return not re.search(r"android|iphone|ipad|ipod|mobile|okhttp|expo", ua, re.I) and bool(re.search(r"windows|macintosh|linux|cros|x11", ua, re.I))


@router.post("/auth/webauthn/register/options")
async def reg_options(request: Request, user=Depends(get_current_user)):
    if eh_computador(request.headers.get("user-agent")):
        raise HTTPException(400, "A biometria está disponível somente no celular. No computador, entre com e-mail e senha.")
    rp_id, _ = _rp(request)
    existing = await db.webauthn_credentials.find({"user_id": user["id"]}, {"_id": 0, "credential_id": 1}).to_list(50)
    opts = generate_registration_options(
        rp_id=rp_id, rp_name="Imobi360 LUH IMÓVEIS", user_id=user["id"].encode(), user_name=user["email"], user_display_name=user["name"],
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(c["credential_id"])) for c in existing],
        authenticator_selection=AuthenticatorSelectionCriteria(authenticator_attachment=AuthenticatorAttachment.PLATFORM,
                                                               resident_key=ResidentKeyRequirement.REQUIRED, user_verification=UserVerificationRequirement.REQUIRED))
    await db.webauthn_challenges.insert_one({"id": new_id(), "user_id": user["id"], "kind": "reg", "challenge": bytes_to_base64url(opts.challenge),
                                             "expires_at": iso(now() + timedelta(minutes=5))})
    return json.loads(options_to_json(opts))


@router.post("/auth/webauthn/register/verify")
async def reg_verify(body: RegVerifyIn, request: Request, user=Depends(get_current_user)):
    rp_id, origin = _rp(request)
    ch = await db.webauthn_challenges.find_one_and_delete({"user_id": user["id"], "kind": "reg", "expires_at": {"$gt": iso()}}, sort=[("expires_at", -1)])
    if not ch:
        raise HTTPException(400, "Cadastro expirado. Tente novamente.")
    try:
        v = verify_registration_response(credential=body.credential, expected_challenge=base64url_to_bytes(ch["challenge"]),
                                         expected_rp_id=rp_id, expected_origin=origin, require_user_verification=True)
    except Exception as e:
        raise HTTPException(400, f"Não foi possível cadastrar a biometria: {e}")
    cid = bytes_to_base64url(v.credential_id)
    if eh_computador(request.headers.get("user-agent")):
        raise HTTPException(400, "A biometria está disponível somente no celular.")
    rec = {"id": new_id(), "user_id": user["id"], "credential_id": cid, "public_key": bytes_to_base64url(v.credential_public_key), "user_agent": request.headers.get("user-agent", "")[:300],
           "sign_count": v.sign_count, "rp_id": rp_id, "device_name": (body.device_name or "Dispositivo")[:80], "created_at": iso(),
           "transports": body.credential.get("response", {}).get("transports") or []}
    await db.webauthn_credentials.insert_one(dict(rec))
    await audit(user, "biometria.cadastrada", "user", user["id"], {"dispositivo": rec["device_name"]})
    return {"id": rec["id"], "credential_id": cid, "device_name": rec["device_name"], "created_at": rec["created_at"]}


@router.get("/auth/webauthn/devices")
async def my_devices(user=Depends(get_current_user)):
    return await db.webauthn_credentials.find({"user_id": user["id"]}, {"_id": 0, "id": 1, "credential_id": 1, "device_name": 1, "created_at": 1, "last_used": 1}).to_list(50)


@router.delete("/auth/webauthn/devices/{did}")
async def del_device(did: str, user=Depends(get_current_user)):
    r = await db.webauthn_credentials.delete_one({"id": did, "user_id": user["id"]})
    if not r.deleted_count:
        raise HTTPException(404, "Dispositivo não encontrado")
    await audit(user, "biometria.removida", "user", user["id"], {"device": did})
    return {"ok": True}


@router.post("/auth/webauthn/login/options")
async def login_options(request: Request):
    rp_id, _ = _rp(request)
    opts = generate_authentication_options(rp_id=rp_id, user_verification=UserVerificationRequirement.REQUIRED)
    cid = new_id()
    await db.webauthn_challenges.insert_one({"id": cid, "kind": "auth", "challenge": bytes_to_base64url(opts.challenge), "expires_at": iso(now() + timedelta(minutes=5))})
    return {"challenge_id": cid, "options": json.loads(options_to_json(opts))}


class AuthVerifyIn(BaseModel):
    challenge_id: str
    credential: dict
    manter: Optional[bool] = True
    forcar: Optional[bool] = False


@router.post("/auth/webauthn/login/verify")
async def login_verify(body: AuthVerifyIn, request: Request):
    rp_id, origin = _rp(request)
    ch = await db.webauthn_challenges.find_one_and_delete({"id": body.challenge_id, "kind": "auth", "expires_at": {"$gt": iso()}})
    if not ch:
        raise HTTPException(400, "Tempo esgotado. Tente novamente.")
    cred = await db.webauthn_credentials.find_one({"credential_id": body.credential.get("id") or body.credential.get("rawId")}, {"_id": 0})
    if not cred:
        raise HTTPException(401, "Biometria não reconhecida neste sistema. Entre com e-mail e senha.")
    if cred.get("desativada_computador"):
        raise HTTPException(401, "A biometria está disponível somente no celular. No computador, entre com e-mail e senha.")
    if cred.get("bloqueada_ate_login"):
        raise HTTPException(401, "A biometria deste aparelho foi suspensa porque sua conta foi acessada em outro aparelho. Entre com e-mail e senha e ative a biometria de novo.")
    try:
        v = verify_authentication_response(credential=body.credential, expected_challenge=base64url_to_bytes(ch["challenge"]), expected_rp_id=rp_id,
                                           expected_origin=origin, credential_public_key=base64url_to_bytes(cred["public_key"]),
                                           credential_current_sign_count=cred.get("sign_count", 0), require_user_verification=True)
    except Exception:
        raise HTTPException(401, "Biometria não confirmada")
    user = await db.users.find_one({"id": cred["user_id"]}, {"_id": 0})
    if not user or not user.get("active", True):
        raise HTTPException(403, "Usuário inativo. Procure o administrador.")
    await db.webauthn_credentials.update_one({"id": cred["id"]}, {"$set": {"sign_count": v.new_sign_count, "last_used": iso()}})
    await audit({"id": user["id"], "name": user["name"]}, "login.biometria", "user", user["id"], {"dispositivo": cred["device_name"]})
    out = await issue_session(user, bool(body.manter), request, via="biometria", forcar=bool(body.forcar))
    await db.webauthn_credentials.update_one({"id": cred["id"]}, {"$unset": {"bloqueada_ate_login": ""}})
    return out


# ---------- biometria nativa (app de celular: Face ID / digital do aparelho) ----------
# O app confirma a biometria no próprio aparelho e só então usa um segredo de dispositivo guardado no
# armazenamento seguro (Keychain/Keystore). O segredo é trocado a cada uso; o servidor guarda só o hash.
class NativeRegIn(BaseModel):
    device_name: Optional[str] = ""


class NativeLoginIn(BaseModel):
    credential_id: str
    secret: str
    manter: Optional[bool] = True
    forcar: Optional[bool] = False


@router.post("/auth/biometria-nativa/register")
async def native_register(body: NativeRegIn, user=Depends(get_current_user)):
    import secrets
    secret = secrets.token_urlsafe(48)
    cid = bytes_to_base64url(secrets.token_bytes(24))
    rec = {"id": new_id(), "user_id": user["id"], "credential_id": cid, "kind": "nativo", "secret_hash": _hash_rt(secret), "public_key": "",
           "sign_count": 0, "rp_id": "app", "device_name": (body.device_name or "Celular")[:80], "created_at": iso(), "transports": []}
    await db.webauthn_credentials.insert_one(dict(rec))
    await audit(user, "biometria.cadastrada", "user", user["id"], {"dispositivo": rec["device_name"], "tipo": "app"})
    return {"id": rec["id"], "credential_id": cid, "device_name": rec["device_name"], "created_at": rec["created_at"], "secret": secret}


@router.post("/auth/biometria-nativa/login")
async def native_login(body: NativeLoginIn, request: Request):
    import hmac
    import secrets
    cred = await db.webauthn_credentials.find_one({"credential_id": body.credential_id, "kind": "nativo"}, {"_id": 0})
    if not cred or not hmac.compare_digest(cred.get("secret_hash", ""), _hash_rt(body.secret)):
        raise HTTPException(401, "Biometria não reconhecida neste sistema. Entre com e-mail e senha.")
    if cred.get("bloqueada_ate_login"):
        raise HTTPException(401, "A biometria deste aparelho foi suspensa porque sua conta foi acessada em outro aparelho. Entre com e-mail e senha e ative a biometria de novo.")
    user = await db.users.find_one({"id": cred["user_id"]}, {"_id": 0})
    if not user or not user.get("active", True):
        raise HTTPException(403, "Usuário inativo. Procure o administrador.")
    out = await issue_session(user, bool(body.manter), request, via="biometria", forcar=bool(body.forcar))
    new_secret = secrets.token_urlsafe(48)
    await db.webauthn_credentials.update_one({"id": cred["id"]}, {"$set": {"secret_hash": _hash_rt(new_secret), "last_used": iso()}})
    await audit({"id": user["id"], "name": user["name"]}, "login.biometria", "user", user["id"], {"dispositivo": cred["device_name"], "tipo": "app"})
    await db.webauthn_credentials.update_one({"id": cred["id"]}, {"$unset": {"bloqueada_ate_login": ""}})
    out["secret"] = new_secret
    return out
