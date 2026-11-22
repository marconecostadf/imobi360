"""Sessões ativas (Meu perfil e cadastro do usuário), "Não fui eu" e regra de sessões por perfil."""
from fastapi import APIRouter, Depends, HTTPException

from core import db, iso, get_current_user, require, audit, aparelho_label, tipo_aparelho, ROLE_LABEL

router = APIRouter()


async def _lista(uid):
    ss = await db.sessions.find({"user_id": uid, "revoked": False, "expires_at": {"$gt": iso()}}, {"_id": 0, "refresh_hash": 0, "prev_hashes": 0}).sort("created_at", -1).to_list(50)
    return [{"id": s["id"], "tipo": tipo_aparelho(s.get("user_agent")), "aparelho": aparelho_label(s.get("user_agent")), "login_em": s.get("created_at"), "ultimo_uso": s.get("last_used"),
             "cidade": s.get("cidade")} for s in ss]


@router.get("/me/sessoes/ativas")
async def minhas(user=Depends(get_current_user)):
    return [{**s, "atual": s["id"] == user.get("sid")} for s in await _lista(user["id"])]


@router.get("/users/{uid}/sessoes")
async def do_usuario(uid: str, user=Depends(require("usuarios.gerenciar"))):
    return await _lista(uid)


async def _encerrar(uid, sids, user, motivo):
    await db.sessions.update_many({"user_id": uid, "id": {"$in": sids}, "revoked": False}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": motivo, "encerrada_por": user["name"]}})
    await audit(user, "sessao.encerrada", "user", uid, {"sessoes": len(sids), "motivo": motivo})


@router.delete("/me/sessoes/{sid}")
async def encerrar_minha(sid: str, user=Depends(get_current_user)):
    await _encerrar(user["id"], [sid], user, "encerrada_pelo_usuario")
    return {"ok": True}


@router.delete("/users/{uid}/sessoes/{sid}")
async def encerrar_do_usuario(uid: str, sid: str, user=Depends(require("usuarios.gerenciar"))):
    await _encerrar(uid, [sid], user, "admin_encerrou")
    return {"ok": True}


@router.post("/me/sessoes/nao-fui-eu")
async def nao_fui_eu(user=Depends(get_current_user)):
    """Encerra todas as outras sessões (mantém só a atual)."""
    sids = [s["id"] for s in await _lista(user["id"]) if s["id"] != user.get("sid")]
    if not sids:
        raise HTTPException(400, "Não há outras sessões ativas")
    await _encerrar(user["id"], sids, user, "nao_fui_eu")
    return {"encerradas": len(sids)}


@router.get("/config/sessoes-regra")
async def regra(user=Depends(get_current_user)):
    return {"regras": [{"perfil": ROLE_LABEL[r], "limite": "1 computador + 1 celular" if r == "CORRETOR" else "Sem limite", "aviso_novo_acesso": True}
                       for r in ("CORRETOR", "SDR", "SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")]}
