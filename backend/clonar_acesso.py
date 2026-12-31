"""Clonar acessos e licenças (permissões): sempre LEVANDO da origem para o destino, nunca trazendo."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, subordinate_ids, PERMISSIONS, ROLE_LABEL, role_perms

router = APIRouter()


async def _perfis():
    d = await db.settings.find_one({"id": "permissions"}, {"_id": 0, "perfis": 1}) or {}
    return d.get("perfis") or []


async def perms_efetivas(u):
    """Permissões do perfil (ou do acesso personalizado) mais as liberadas só para a pessoa (permissoes_extras)."""
    return list(dict.fromkeys(await _perms_base(u) + [p for p in u.get("permissoes_extras") or [] if p in PERMISSIONS]))


async def _perms_base(u):
    if u.get("perfil_acesso_id"):
        p = next((x for x in await _perfis() if x["id"] == u["perfil_acesso_id"]), None)
        if p:
            return list(p["permissions"])
    if isinstance(u.get("permissoes_proprias"), list):
        return list(u["permissoes_proprias"])
    return list(await role_perms(u["role"]))


class ClonarPerfilIn(BaseModel):
    origem: str
    nome: str


@router.post("/perfis-acesso/clonar")
async def clonar_perfil(body: ClonarPerfilIn, user=Depends(require("config.gerenciar"))):
    nome = " ".join(body.nome.split())
    if len(nome) < 3:
        raise HTTPException(400, "Informe o nome do novo perfil")
    ps = await _perfis()
    if any(p["nome"].lower() == nome.lower() for p in ps) or nome.lower() in [v.lower() for v in ROLE_LABEL.values()]:
        raise HTTPException(400, "Já existe um perfil com esse nome")
    src = next((p for p in ps if p["id"] == body.origem), None)
    if src:
        base, perms, de = src["base_role"], src["permissions"], src["nome"]
    elif body.origem in ROLE_LABEL:
        if body.origem in ("ADMIN", "GERENTE_ADM"):
            raise HTTPException(400, "O perfil Administrador não pode ser clonado")
        base, perms, de = body.origem, await role_perms(body.origem), ROLE_LABEL[body.origem]
    else:
        raise HTTPException(404, "Perfil de origem não encontrado")
    novo = {"id": new_id(), "nome": nome, "base_role": base, "permissions": [p for p in perms if p in PERMISSIONS], "clonado_de": de, "criado_por": user["name"], "criado_em": iso()}
    await db.settings.update_one({"id": "permissions"}, {"$push": {"perfis": novo}}, upsert=True)
    await audit(user, "perfil.clonado", "settings", novo["id"], {"de": de, "para": nome, "qtd": len(novo["permissions"])})
    return novo


@router.delete("/perfis-acesso/{pid}")
async def excluir_perfil(pid: str, user=Depends(require("config.gerenciar"))):
    n = await db.users.count_documents({"perfil_acesso_id": pid})
    if n:
        raise HTTPException(400, f"Há {n} usuário(s) com este perfil. Leve outro acesso para eles antes de excluir.")
    await db.settings.update_one({"id": "permissions"}, {"$pull": {"perfis": {"id": pid}}})
    await audit(user, "perfil.excluido", "settings", pid)
    return {"ok": True}


class DestinosIn(BaseModel):
    destino_ids: List[str]


async def _destinos(ids, user, origem_id=None):
    if not ids:
        raise HTTPException(400, "Escolha ao menos um usuário de destino")
    us = await db.users.find({"id": {"$in": ids}}, {"_id": 0, "id": 1, "name": 1, "role": 1}).to_list(500)
    for u in us:
        if u["id"] in (origem_id, user["id"]) or u["role"] in ("ADMIN", "GERENTE_ADM"):
            raise HTTPException(400, f"Não é possível levar acesso para {u['name']}")
    return us


@router.post("/perfis-acesso/{pid}/levar")
async def levar_perfil(pid: str, body: DestinosIn, user=Depends(require("config.gerenciar"))):
    p = next((x for x in await _perfis() if x["id"] == pid), None)
    if not p:
        raise HTTPException(404, "Perfil não encontrado")
    us = await _destinos(body.destino_ids, user)
    await db.users.update_many({"id": {"$in": [u["id"] for u in us]}}, {"$set": {"perfil_acesso_id": pid}, "$unset": {"permissoes_proprias": ""}})
    await audit(user, "perfil.levado", "settings", pid, {"perfil": p["nome"], "usuarios": [u["name"] for u in us]})
    return {"ok": True, "alterados": len(us)}


@router.post("/users/{uid}/clonar-acesso")
async def clonar_usuario(uid: str, body: DestinosIn, user=Depends(require("config.gerenciar"))):
    o = await db.users.find_one({"id": uid}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Usuário de origem não encontrado")
    perms = await perms_efetivas(o)
    us = await _destinos(body.destino_ids, user, uid)
    sets = {"perfil_acesso_id": o["perfil_acesso_id"]} if o.get("perfil_acesso_id") else {"permissoes_proprias": perms, "acesso_clonado_de": {"id": uid, "nome": o["name"], "em": iso()}}
    await db.users.update_many({"id": {"$in": [u["id"] for u in us]}}, {"$set": sets, **({"$unset": {"permissoes_proprias": ""}} if o.get("perfil_acesso_id") else {"$unset": {"perfil_acesso_id": ""}})})
    await audit(user, "usuario.acesso_clonado", "user", uid, {"de": o["name"], "para": [u["name"] for u in us], "qtd": len(perms)})
    return {"ok": True, "alterados": len(us), "permissoes": len(perms)}


class AutorizarIn(BaseModel):
    ligado: bool


@router.put("/users/{uid}/autorizar-simulacao")
async def autorizar_simulacao(uid: str, body: AutorizarIn, user=Depends(require("config.gerenciar"))):
    """Liga/desliga só para esta pessoa: autorizar simulação fora das regras (o perfil dela não muda)."""
    r = await db.users.update_one({"id": uid, "excluido": {"$ne": True}}, {("$addToSet" if body.ligado else "$pull"): {"permissoes_extras": "orcamento.autorizar"}})
    if not r.matched_count:
        raise HTTPException(404, "Usuário não encontrado")
    await audit(user, "usuario.autorizar_simulacao", "user", uid, {"ligado": body.ligado})
    return {"ok": True}


@router.put("/users/{uid}/desconto-especial")
async def liberar_desconto_especial(uid: str, body: AutorizarIn, user=Depends(require("orcamento.autorizar"))):
    """Liga/desliga só para esta pessoa: dar desconto especial sem pedir. O gerente altera quem está abaixo dele na equipe."""
    if user["role"] != "ADMIN" and uid not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "Você só pode alterar usuários da sua equipe")
    r = await db.users.update_one({"id": uid, "excluido": {"$ne": True}}, {("$addToSet" if body.ligado else "$pull"): {"permissoes_extras": "desconto.especial"}})
    if not r.matched_count:
        raise HTTPException(404, "Usuário não encontrado")
    await audit(user, "usuario.desconto_especial", "user", uid, {"ligado": body.ligado})
    return {"ok": True}


@router.post("/users/{uid}/acesso-padrao")
async def acesso_padrao(uid: str, user=Depends(require("config.gerenciar"))):
    await db.users.update_one({"id": uid}, {"$unset": {"permissoes_proprias": "", "perfil_acesso_id": "", "acesso_clonado_de": ""}})
    await audit(user, "usuario.acesso_padrao", "user", uid)
    return {"ok": True}
