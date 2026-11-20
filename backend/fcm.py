"""Push do app Android/iOS direto pelo Firebase (FCM HTTP v1) com o service-account.json enviado em Integrações."""
import asyncio
import base64
import hashlib
import json
import os
import time

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File

from core import db, iso, get_current_user, audit

router = APIRouter()
PROJETO_APP = "luh-imoveis"  # projeto do google-services.json embutido no app
_tok = {"v": None, "exp": 0, "sa": None}


def _fernet():
    k = hashlib.sha256(("firebase-sa|" + os.environ["JWT_SECRET"]).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(k))


def _so_admin(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador")
    return user


async def _sa():
    d = await db.settings.find_one({"id": "firebase_sa"}, {"_id": 0})
    if not d or not d.get("cifrado"):
        return None
    try:
        return json.loads(_fernet().decrypt(d["cifrado"].encode()))
    except InvalidToken:
        return None


def _token_sync(sa):
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    c = service_account.Credentials.from_service_account_info(sa, scopes=["https://www.googleapis.com/auth/firebase.messaging"])
    c.refresh(Request())
    return c.token


async def _access_token(sa):
    chave = sa.get("private_key_id")
    if _tok["v"] and _tok["sa"] == chave and time.time() < _tok["exp"]:
        return _tok["v"]
    v = await asyncio.to_thread(_token_sync, sa)
    _tok.update(v=v, exp=time.time() + 3000, sa=chave)
    return v


async def fcm_enviar(tokens, title, body, link):
    """Envia para os tokens nativos. Retorna {"ok": n, "erros": [...], "invalidos": [tokens]}."""
    out = {"ok": 0, "erros": [], "invalidos": []}
    sa = await _sa()
    if not sa:
        out["erros"].append("Firebase não configurado: envie o service-account.json em Integrações")
        return out
    try:
        at = await _access_token(sa)
    except Exception as e:
        out["erros"].append(f"Firebase recusou o arquivo: {str(e)[:150]}")
        return out
    url = f"https://fcm.googleapis.com/v1/projects/{sa['project_id']}/messages:send"
    async with httpx.AsyncClient(timeout=15, headers={"Authorization": f"Bearer {at}"}) as c:
        for t in tokens:
            msg = {"message": {"token": t, "notification": {"title": title, "body": body or ""}, "data": {"link": link or "/", "action_url": link or "/"},
                               "android": {"priority": "HIGH", "notification": {"sound": "default", "icon": "notification_icon", "color": "#C9A227"}}}}
            try:
                r = await c.post(url, json=msg)
            except Exception as e:
                out["erros"].append(f"firebase: {type(e).__name__}")
                continue
            if r.status_code < 300:
                out["ok"] += 1
                continue
            err = (r.json().get("error") or {}) if r.headers.get("content-type", "").startswith("application/json") else {}
            det = " ".join(str(x.get("errorCode", "")) for x in err.get("details", []) if isinstance(x, dict))
            if r.status_code == 404 or "UNREGISTERED" in det:
                out["invalidos"].append(t)
                out["erros"].append("aparelho não está mais registrado (app reinstalado ou desinstalado)")
            elif sa["project_id"] != PROJETO_APP and ("SENDER_ID_MISMATCH" in det or r.status_code == 403):
                out["erros"].append(f"o arquivo é de outro projeto Firebase ({sa['project_id']}); o app usa o projeto {PROJETO_APP}")
            elif "SENDER_ID_MISMATCH" in det:
                out["erros"].append("o aparelho foi registrado por um app de outro projeto Firebase; reabra o app 1.0.10 para registrar de novo")
            elif r.status_code == 403:
                out["erros"].append(f"permissão negada pelo Firebase ({(err.get('message') or '')[:120]}); confira se a 'Firebase Cloud Messaging API' está ativada no projeto e se a conta de serviço tem permissão")
            else:
                out["erros"].append(f"firebase {r.status_code}: {(err.get('message') or r.text)[:150]}")
    return out


async def push_app(user_id, title, body, link, device_id=None):
    q = {"user_id": user_id, "token": {"$exists": True}, **({"id": device_id} if device_id else {})}
    devs = await db.push_relay_devices.find(q, {"_id": 0}).to_list(20)
    if not devs:
        return {"aparelhos": 0, "ok": 0, "erros": []}
    r = await fcm_enviar([d["token"] for d in devs], title, body, link)
    if r["invalidos"]:
        await db.push_relay_devices.delete_many({"token": {"$in": r["invalidos"]}})
    await db.push_relay_devices.update_many({"user_id": user_id, "token": {"$in": [d["token"] for d in devs if d["token"] not in r["invalidos"]]}},
                                            {"$set": {"status": "ativo" if r["ok"] else "erro no envio", "ultimo_envio": iso()}})
    return {"aparelhos": len(devs), "ok": r["ok"], "erros": r["erros"]}


def _resumo(d):
    if not d:
        return {"configurado": False}
    return {"configurado": True, "project_id": d.get("project_id"), "client_email": d.get("client_email"), "enviado_em": d.get("enviado_em"), "enviado_por": d.get("enviado_por"),
            "projeto_confere": d.get("project_id") == PROJETO_APP, "projeto_app": PROJETO_APP, "ultimo_teste": d.get("ultimo_teste")}


@router.get("/integracoes/firebase")
async def status_firebase(user=Depends(_so_admin)):
    d = await db.settings.find_one({"id": "firebase_sa"}, {"_id": 0, "cifrado": 0})
    return {**_resumo(d), "aparelhos_app": await db.push_relay_devices.count_documents({"token": {"$exists": True}}),
            "aparelhos_sem_token": await db.push_relay_devices.count_documents({"token": {"$exists": False}})}


@router.post("/integracoes/firebase")
async def enviar_sa(arquivo: UploadFile = File(...), user=Depends(_so_admin)):
    raw = await arquivo.read()
    if len(raw) > 20000:
        raise HTTPException(400, "Arquivo grande demais para um service-account.json")
    try:
        sa = json.loads(raw)
    except Exception:
        raise HTTPException(400, "O arquivo não é um JSON válido")
    if not isinstance(sa, dict) or sa.get("type") != "service_account" or not all(sa.get(k) for k in ("project_id", "private_key", "client_email", "private_key_id")):
        raise HTTPException(400, "Este não é um service-account.json do Firebase (Configurações do projeto › Contas de serviço › Gerar nova chave privada). O google-services.json é outro arquivo.")
    try:
        await asyncio.to_thread(_token_sync, sa)
    except Exception as e:
        raise HTTPException(400, f"O Google recusou a chave deste arquivo (pode ter sido revogada): {str(e)[:150]}")
    d = {"id": "firebase_sa", "cifrado": _fernet().encrypt(json.dumps(sa).encode()).decode(), "project_id": sa["project_id"], "client_email": sa["client_email"],
         "enviado_em": iso(), "enviado_por": user["name"], "ultimo_teste": None}
    await db.settings.update_one({"id": "firebase_sa"}, {"$set": d}, upsert=True)
    _tok.update(v=None, exp=0, sa=None)
    await audit(user, "integracao.firebase_sa", "settings", "firebase_sa", {"project_id": sa["project_id"], "client_email": sa["client_email"]})
    return _resumo(d)


@router.post("/integracoes/firebase/testar")
async def testar_firebase(user=Depends(_so_admin)):
    devs = await db.push_relay_devices.find({"user_id": user["id"], "token": {"$exists": True}}, {"_id": 0}).to_list(20)
    if not await _sa():
        res = {"ok": False, "mensagem": "Firebase não configurado: envie o service-account.json primeiro."}
    elif not devs:
        res = {"ok": False, "mensagem": "Seu celular ainda não está registrado: abra o app da LUH no celular (versão 1.0.10 ou mais nova), entre e aceite as notificações. Depois teste de novo."}
    else:
        r = await push_app(user["id"], "Teste de notificação", "Se você está vendo isto no celular, o push pelo Firebase está funcionando.", "/notificacoes")
        res = {"ok": r["ok"] > 0, "enviados": r["ok"], "aparelhos": r["aparelhos"],
               "mensagem": f"Push enviado para {r['ok']} de {r['aparelhos']} aparelho(s). Confira o celular." if r["ok"] else "Falhou: " + "; ".join(dict.fromkeys(r["erros"]))}
    await db.settings.update_one({"id": "firebase_sa"}, {"$set": {"ultimo_teste": {**res, "em": iso()}}})
    return res
