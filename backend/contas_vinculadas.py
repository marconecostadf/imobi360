"""Contas vinculadas: mesmo CPF/telefone permitido para no máximo 2 usuários, um de gerência (GERENTE/GERENTE_ADM) + um de outro cargo."""
from fastapi import APIRouter, Depends, HTTPException
from core import db, only_digits, ROLE_LABEL, get_current_user

router = APIRouter()
GER = ("GERENTE", "GERENTE_ADM")
CAMPOS = {"_id": 0, "id": 1, "name": 1, "role": 1, "email": 1, "active": 1, "pending": 1, "cpf": 1, "phone": 1}


def _fone(phone):
    """Variantes do mesmo número (com e sem o 55 do Brasil)."""
    d = only_digits(phone or "")
    if len(d) < 10:
        return None
    n = d[2:] if d.startswith("55") and len(d) > 11 else d
    return list({n, "55" + n})


def _q(cpf, phone, uid):
    ors = ([{"cpf": cpf}] if cpf else []) + ([{"phone": {"$in": _fone(phone)}}] if _fone(phone) else [])
    return {"$or": ors, "id": {"$ne": uid}, "recusado": {"$ne": True}, "excluido": {"$ne": True}} if ors else None


def _cargo(u):
    return ROLE_LABEL.get(u.get("role"), u.get("role") or "—")


async def avaliar(cpf, phone, email, role, uid=None):
    """Retorna (erro, aviso). erro: bloqueia o salvamento; aviso: conta adicional permitida."""
    q = _q(cpf, phone, uid)
    outros = await db.users.find(q, CAMPOS).to_list(10) if q else []
    if not outros:
        return None, None
    if email and any((o.get("email") or "").lower() == email.lower() for o in outros):
        return "Este e-mail já está em uso – use um e-mail diferente para a conta adicional", None
    if len(outros) >= 2:
        return f"Este CPF/telefone já possui o limite de 2 usuários ({' e '.join(o['name'] + ' – ' + _cargo(o) for o in outros[:2])}).", None
    o = outros[0]
    if role and ((role in GER) != (o.get("role") in GER)):
        if uid:
            return None, f"Conta vinculada a {o['name']} ({_cargo(o)}) – mesma pessoa (mesmo CPF/telefone)."
        return None, f"Já existe o usuário {o['name']} ({_cargo(o)}) com este CPF/telefone. Este novo usuário será vinculado como conta adicional da mesma pessoa."
    return (f"Já existe um usuário com este CPF/telefone ({o['name']} – {_cargo(o)}). Só é permitido repetir CPF/telefone quando um dos cargos for Gerente, "
            "com cargos diferentes e e-mail diferente."), None


async def checar(cpf, phone, email, role, uid=None):
    erro, aviso = await avaliar(cpf, phone, email, role, uid)
    if erro:
        raise HTTPException(400, erro)
    return aviso


async def vinculadas(uid):
    u = await db.users.find_one({"id": uid}, CAMPOS)
    q = _q(u.get("cpf"), u.get("phone"), uid) if u else None
    return [{k: o.get(k) for k in ("id", "name", "role", "email", "active", "pending")} | {"cargo": _cargo(o)} for o in await db.users.find(q, CAMPOS).to_list(5)] if q else []


@router.get("/users/vinculo-check")
async def vinculo_check(cpf: str = "", phone: str = "", email: str = "", role: str = "", uid: str = "", user=Depends(get_current_user)):
    if not {"usuarios.gerenciar", "equipe.editar", "usuarios.aprovar"} & set(user["permissions"]):
        raise HTTPException(403, "Sem permissão")
    erro, aviso = await avaliar(only_digits(cpf), phone, email.strip().lower(), role, uid or None)
    return {"erro": erro, "aviso": aviso}


@router.get("/users/{uid}/vinculadas")
async def contas_vinculadas(uid: str, user=Depends(get_current_user)):
    if uid != user["id"] and not {"usuarios.gerenciar", "equipe.editar", "usuarios.aprovar"} & set(user["permissions"]):
        raise HTTPException(403, "Sem permissão")
    return await vinculadas(uid)
