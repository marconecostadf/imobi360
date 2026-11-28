"""Diagnóstico de datas (somente leitura, Administrador): agendamentos reais com data/hora vazia ou inválida."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from core import db, get_current_user

router = APIRouter()


def _ok(v):
    try:
        datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return bool(v)
    except (ValueError, TypeError):
        return False


@router.get("/diagnostico/datas")
async def diagnostico_datas(user=Depends(get_current_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador")
    out = {}
    for col, nome, cliente in (("avaliacoes", "Avaliações", lambda d: (d.get("proprietario") or {}).get("nome")), ("agenda", "Agenda (visitas/reuniões)", lambda d: d.get("lead_nome"))):
        docs = await db[col].find({}, {"_id": 0, "id": 1, "inicio": 1, "proprietario": 1, "lead_nome": 1, "corretor_nome": 1, "origem": 1, "tipo": 1, "status": 1, "situacao": 1, "created_at": 1}).to_list(20000)
        ruins = [{"id": d.get("id"), "cliente": cliente(d), "corretor": d.get("corretor_nome"), "valor_gravado": d.get("inicio"), "origem": d.get("origem") or d.get("tipo") or col,
                  "situacao": d.get("situacao") or d.get("status"), "criado_em": d.get("created_at")} for d in docs if not _ok(d.get("inicio"))]
        out[col] = {"nome": nome, "total": len(docs), "invalidos": len(ruins), "lista": ruins}
    return out
