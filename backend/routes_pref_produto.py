"""Produto preferencial do usuário no espelho (somente um), gravado no cadastro do usuário."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, require

router = APIRouter()
AVISO = "Seu produto preferencial não está mais disponível. Escolha outro."


async def _permitidos(user):
    """None = qualquer produto ativo (perfis de gestão); corretor: só os que vende."""
    ls = await db.loteamentos.find({"status": "ativo"}, {"_id": 0, "id": 1, "parent_id": 1}).to_list(2000)
    ativos = {x["id"] for x in ls}
    if user["role"] != "CORRETOR":
        return ativos, None
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "produto": 1}) or {}
    p = u.get("produto") or {"modo": "todos"}
    if p.get("modo") != "focado":
        return ativos, None
    itens = set(p.get("itens") or [])
    return ativos, {x["id"] for x in ls if x["id"] in itens or x.get("parent_id") in itens}


async def _estado(user):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "produto_preferencial": 1, "produto_preferencial_aviso": 1}) or {}
    ativos, perm = await _permitidos(user)
    pid, aviso = u.get("produto_preferencial"), u.get("produto_preferencial_aviso")
    if pid and (pid not in ativos or (perm is not None and pid not in perm)):
        await db.users.update_one({"id": user["id"]}, {"$set": {"produto_preferencial": None, "produto_preferencial_aviso": True}})
        pid, aviso = None, True
    return {"id": pid, "permitidos": sorted(perm) if perm is not None else None, "aviso": AVISO if aviso else None}


@router.get("/me/produto-preferencial")
async def obter(user=Depends(require("espelho.ver"))):
    st = await _estado(user)
    if st["aviso"]:
        await db.users.update_one({"id": user["id"]}, {"$unset": {"produto_preferencial_aviso": ""}})  # aviso aparece uma vez
    return st


class PrefIn(BaseModel):
    id: Optional[str] = None


@router.put("/me/produto-preferencial")
async def salvar(body: PrefIn, user=Depends(require("espelho.ver"))):
    if body.id:
        ativos, perm = await _permitidos(user)
        if body.id not in ativos:
            raise HTTPException(400, "Produto inativo ou inexistente")
        if perm is not None and body.id not in perm:
            raise HTTPException(400, "Só é possível escolher um produto que você vende")
    await db.users.update_one({"id": user["id"]}, {"$set": {"produto_preferencial": body.id or None}, "$unset": {"produto_preferencial_aviso": ""}})
    return {**(await _estado(user)), "aviso": None}
