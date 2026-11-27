"""Dados de TESTE (campo teste=True): ver, marcar/desmarcar (com confirmação) e apagar SOMENTE os marcados, com registro."""
import re
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, require, audit
from tenant import GLOBAIS, SEM_TESTE, atual, LUH

router = APIRouter()
CAMPOS = ("name", "nome", "email", "titulo", "cliente_nome")
# Indícios de registro de teste (só para LEVANTAMENTO; nada é marcado sem confirmação do usuário)
SUSPEITO = re.compile(r"^\s*(TEST|E2E|QA[_ ])|\bTESTE?\b|example\.(com|invalid|org)|@(teste?|exemplo)\.|^TEST_", re.I)
REAIS = ("users", "leads", "pessoas", "imoveis", "roletas", "escalas", "plantao_locais", "plantoes", "autocadastros", "loteamentos", "lotes", "propostas", "orcamentos",
         "agenda", "tabelas", "vendas", "crm_cfg", "campanhas", "convites_corretor")


def _raw(c):
    return db.bruto[c]


def _t():
    return atual() or LUH


async def _colecoes():
    return [c for c in await db.bruto.list_collection_names() if c not in GLOBAIS and c not in SEM_TESTE and not c.startswith("system.")]


def _rot(d):
    return next((str(d[k]) for k in CAMPOS if d.get(k)), d.get("id") or "")


async def _marcados(c, n=50):
    q = {"teste": True, "imobiliaria_id": _t()}
    tot = await _raw(c).count_documents(q)
    docs = await _raw(c).find(q, {"_id": 0, "id": 1, "created_at": 1, **{k: 1 for k in CAMPOS}}).to_list(n) if tot else []
    return tot, [{"id": d.get("id"), "rotulo": _rot(d), "created_at": d.get("created_at")} for d in docs]


@router.get("/dados-teste")
async def resumo(user=Depends(require("dados_teste.gerenciar"))):
    out = []
    for c in sorted(await _colecoes()):
        tot, itens = await _marcados(c)
        if tot:
            out.append({"colecao": c, "total": tot, "itens": itens})
    hist = await db.dados_teste_log.find({}, {"_id": 0}).sort("data", -1).to_list(30)
    return {"colecoes": out, "total": sum(x["total"] for x in out), "historico": hist}


@router.get("/dados-teste/levantamento")
async def levantamento(user=Depends(require("dados_teste.gerenciar"))):
    """Registros que PARECEM de teste e ainda NÃO estão marcados. Só lista; não altera nada."""
    cols = set(await _colecoes())
    out = []
    for c in REAIS:
        if c not in cols:
            continue
        ors = [{k: {"$regex": SUSPEITO.pattern, "$options": "i"}} for k in CAMPOS] + [{"id": {"$regex": "^TEST", "$options": "i"}}]
        q = {"imobiliaria_id": _t(), "teste": {"$ne": True}, "$or": ors}
        docs = await _raw(c).find(q, {"_id": 0, "id": 1, "created_at": 1, "role": 1, **{k: 1 for k in CAMPOS}}).to_list(500)
        if docs:
            out.append({"colecao": c, "total": len(docs), "itens": [{"id": d.get("id"), "rotulo": _rot(d), "email": d.get("email"), "created_at": d.get("created_at")} for d in docs]})
    return {"colecoes": out, "total": sum(x["total"] for x in out)}


class MarcarIn(BaseModel):
    colecao: str
    ids: List[str]
    teste: bool = True
    confirmar: bool = False


@router.post("/dados-teste/marcar")
async def marcar(body: MarcarIn, user=Depends(require("dados_teste.gerenciar"))):
    if body.colecao not in await _colecoes():
        raise HTTPException(400, "Coleção inválida")
    if not body.confirmar:
        raise HTTPException(400, "Confirme para marcar/desmarcar")
    if body.colecao == "users" and user["id"] in body.ids:
        raise HTTPException(400, "Você não pode marcar o seu próprio usuário como TESTE")
    q = {"id": {"$in": body.ids}, "imobiliaria_id": _t()}
    r = await _raw(body.colecao).update_many(q, {"$set": {"teste": True, "teste_marcado_em": iso(), "teste_marcado_por": user["name"]}} if body.teste else {"$unset": {"teste": "", "teste_marcado_em": "", "teste_marcado_por": ""}})
    log = {"id": new_id(), "data": iso(), "acao": "marcar" if body.teste else "desmarcar", "por": user["name"], "colecoes": {body.colecao: r.modified_count}, "ids": body.ids[:500]}
    await db.dados_teste_log.insert_one(dict(log))
    await audit(user, f"dados_teste.{log['acao']}", body.colecao, ",".join(body.ids[:20]), {"qtd": r.modified_count})
    return {"ok": True, "alterados": r.modified_count}


class ApagarIn(BaseModel):
    colecoes: Optional[List[str]] = None  # None = todos os tipos
    confirmar: bool = False


@router.post("/dados-teste/apagar")
async def apagar(body: ApagarIn, user=Depends(require("dados_teste.gerenciar"))):
    """Sem confirmar: PRÉVIA do que será apagado. Confirmado: apaga SOMENTE teste=True e registra o que foi apagado."""
    cols = await _colecoes()
    alvo = [c for c in (body.colecoes or cols) if c in cols]
    previa = []
    for c in alvo:
        tot, itens = await _marcados(c, 500)
        if tot:
            previa.append({"colecao": c, "total": tot, "itens": itens})
    if not body.confirmar:
        return {"previa": previa, "total": sum(x["total"] for x in previa)}
    feitos = {}
    for p in previa:
        if p["colecao"] == "files":  # apaga também o arquivo guardado (não só o registro)
            from core import wipe_object
            import asyncio
            for fr in await _raw("files").find({"teste": True, "imobiliaria_id": _t()}, {"_id": 0, "storage_path": 1}).to_list(5000):
                for tent in (1, 2):
                    try:
                        await asyncio.to_thread(wipe_object, fr["storage_path"])
                        break
                    except Exception as e:  # noqa: BLE001
                        if tent == 2:
                            import logging
                            logging.getLogger("central").warning("dados de teste: arquivo %s não apagado no armazenamento: %s", fr["storage_path"], e)
        r = await _raw(p["colecao"]).delete_many({"teste": True, "imobiliaria_id": _t()})
        feitos[p["colecao"]] = r.deleted_count
    log = {"id": new_id(), "data": iso(), "acao": "apagar", "por": user["name"], "colecoes": feitos, "ids": [i["id"] for p in previa for i in p["itens"]][:2000]}
    await db.dados_teste_log.insert_one(dict(log))
    await audit(user, "dados_teste.apagar", "dados_teste", log["id"], {"colecoes": feitos})
    return {"ok": True, "apagados": feitos, "total": sum(feitos.values())}
