"""Preferência "WHATSAPP QUE USO" (celular e computador), gravada no cadastro do usuário. Só afeta os botões que ABREM o WhatsApp no aparelho."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, get_current_user, audit

router = APIRouter()
CEL = ("auto", "whatsapp", "business", "perguntar")
PC = ("web", "app")


class PrefIn(BaseModel):
    celular: Optional[str] = None
    computador: Optional[str] = None
    origem: str = "manual"  # manual | deteccao (app Android)


async def _salvar(uid, body, user):
    if body.celular is not None and body.celular not in CEL or body.computador is not None and body.computador not in PC:
        raise HTTPException(400, "Opção inválida")
    u = await db.users.find_one({"id": uid}, {"_id": 0, "whatsapp_pref": 1})
    if u is None:
        raise HTTPException(404, "Usuário não encontrado")
    p = {**(u.get("whatsapp_pref") or {}), **{k: v for k, v in (("celular", body.celular), ("computador", body.computador)) if v is not None},
         "origem": body.origem, "atualizado_em": iso(), "atualizado_por": user["name"]}
    await db.users.update_one({"id": uid}, {"$set": {"whatsapp_pref": p}})
    if body.origem != "deteccao":
        await audit(user, "usuario.whatsapp_pref", "user", uid, {k: p.get(k) for k in ("celular", "computador")})
    return p


@router.put("/me/whatsapp-pref")
async def minha(body: PrefIn, user=Depends(get_current_user)):
    return await _salvar(user["id"], body, user)


@router.get("/users/{uid}/whatsapp-pref")
async def ver(uid: str, user=Depends(get_current_user)):
    if uid != user["id"] and "usuarios.whatsapp_pref" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    u = await db.users.find_one({"id": uid}, {"_id": 0, "whatsapp_pref": 1}) or {}
    return u.get("whatsapp_pref") or {}


@router.put("/users/{uid}/whatsapp-pref")
async def ajustar(uid: str, body: PrefIn, user=Depends(get_current_user)):
    if uid != user["id"] and "usuarios.whatsapp_pref" not in user["permissions"]:
        raise HTTPException(403, "Só o Gerente ou o Administrador ajustam a preferência de outro usuário")
    return await _salvar(uid, PrefIn(celular=body.celular, computador=body.computador), user)
