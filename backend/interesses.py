"""Cadastro de INTERESSES (filtros do kanban) e atributo Interesse no lead. Não mexe na roleta (continua usando o PRODUTO)."""
import unicodedata
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, get_current_user, require, audit
from routes_leads import produtos, hist, get_lead

router = APIRouter()
FIXOS = [("MCMV", "#0ea5e9", 900), ("OUTROS", "#64748b", 999)]
CORES = ["#166534", "#b45309", "#7c3aed", "#be123c", "#0f766e", "#1d4ed8", "#a16207", "#9d174d"]
SUPERIORES = ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn").strip().lower()


def selo(i):
    return {"id": i["id"], "nome": i["nome"], "cor": i.get("cor"), "produto_id": i.get("produto_id")} if i else None


async def sincronizar():
    """Idempotente: interesse por produto ativo, MCMV/OUTROS, desativa os de produto inativo e preenche leads sem interesse."""
    prods = await produtos()
    ids = {p["id"] for p in prods}
    exist = await db.interesses.find({}, {"_id": 0}).to_list(1000)
    por_prod = {i["produto_id"]: i for i in exist if i.get("produto_id")}
    n = len(exist)
    for k, p in enumerate(prods):
        i = por_prod.get(p["id"])
        if not i:
            i = {"id": new_id(), "nome": p["nome"], "cor": CORES[(n + k) % len(CORES)], "ordem": (n + k + 1) * 10, "ativo": True, "produto_id": p["id"], "created_at": iso()}
            await db.interesses.insert_one(dict(i)); exist.append(i)
        elif not i.get("ativo") and not i.get("desativado_manual"):
            await db.interesses.update_one({"id": i["id"]}, {"$set": {"ativo": True}})
        elif i.get("nome") != p["nome"]:
            await db.interesses.update_one({"id": i["id"]}, {"$set": {"nome": p["nome"]}})
    for i in exist:
        if i.get("produto_id") and i["produto_id"] not in ids and i.get("ativo"):
            await db.interesses.update_one({"id": i["id"]}, {"$set": {"ativo": False}})
    nomes = {norm(i["nome"]) for i in exist}
    for nome, cor, ordem in FIXOS:
        if norm(nome) not in nomes:
            await db.interesses.insert_one({"id": new_id(), "nome": nome, "cor": cor, "ordem": ordem, "ativo": True, "produto_id": None, "created_at": iso()})
    todos = await db.interesses.find({}, {"_id": 0}).to_list(1000)
    if await db.leads.count_documents({"interesse": {"$exists": False}}):
        for i in todos:
            if i.get("produto_id"):
                await db.leads.update_many({"interesse": {"$exists": False}, "produto.id": i["produto_id"]}, {"$set": {"interesse": selo(i)}})
        outros = next((i for i in todos if norm(i["nome"]) == "outros"), None)
        await db.leads.update_many({"interesse": {"$exists": False}}, {"$set": {"interesse": selo(outros)}})
    return todos


async def interesse_do_produto(pid):
    i = await db.interesses.find_one({"produto_id": pid}, {"_id": 0}) if pid else None
    return i or await db.interesses.find_one({"nome": "OUTROS"}, {"_id": 0})


async def ao_mudar_produto(ld, novo_pid):
    """Produto do lead mudou: o interesse acompanha SOMENTE se estava ligado ao produto anterior."""
    atual = ld.get("interesse") or {}
    if atual.get("produto_id") and atual["produto_id"] == (ld.get("produto") or {}).get("id"):
        i = await db.interesses.find_one({"produto_id": novo_pid}, {"_id": 0})
        if i:
            return selo(i)
    return None


async def achar_por_nome(nome):
    n = norm(nome)
    if not n:
        return None
    for i in await db.interesses.find({"ativo": True}, {"_id": 0}).to_list(1000):
        if norm(i["nome"]) == n:
            return i
    return None


@router.get("/interesses")
async def listar(user=Depends(get_current_user)):
    out = sorted(await sincronizar(), key=lambda i: (i.get("ordem") or 0, i["nome"]))
    for i in out:
        i["leads"] = await db.leads.count_documents({"interesse.id": i["id"]})
    return out


class IntIn(BaseModel):
    nome: str
    cor: str = "#64748b"
    ordem: int = 100
    ativo: bool = True


@router.post("/interesses")
async def criar(body: IntIn, user=Depends(require("interesses.gerenciar"))):
    if not body.nome.strip():
        raise HTTPException(400, "Informe o nome")
    if await achar_por_nome(body.nome):
        raise HTTPException(400, "Já existe um interesse com esse nome")
    i = {"id": new_id(), "nome": body.nome.strip().upper(), "cor": body.cor, "ordem": body.ordem, "ativo": body.ativo, "produto_id": None, "created_at": iso()}
    await db.interesses.insert_one(dict(i))
    await audit(user, "interesse.criado", "interesse", i["id"], {"nome": i["nome"]})
    i.pop("_id", None)
    return i


@router.put("/interesses/{iid}")
async def editar(iid: str, body: IntIn, user=Depends(require("interesses.gerenciar"))):
    i = await db.interesses.find_one({"id": iid}, {"_id": 0}) or {}
    if not i:
        raise HTTPException(404, "Interesse não encontrado")
    s = {"cor": body.cor, "ordem": body.ordem, "ativo": body.ativo, "desativado_manual": not body.ativo}
    if not i.get("produto_id"):
        s["nome"] = body.nome.strip().upper() or i["nome"]
    await db.interesses.update_one({"id": iid}, {"$set": s})
    i.update(s)
    await db.leads.update_many({"interesse.id": iid}, {"$set": {"interesse": selo(i)}})
    return i


@router.delete("/interesses/{iid}")
async def excluir(iid: str, user=Depends(require("interesses.gerenciar"))):
    i = await db.interesses.find_one({"id": iid}, {"_id": 0})
    if not i:
        raise HTTPException(404, "Interesse não encontrado")
    n = await db.leads.count_documents({"interesse.id": iid})
    if n or i.get("produto_id") or norm(i["nome"]) == "outros":
        raise HTTPException(409, f"Este interesse tem {n} lead(s)" + (" ou está ligado a um produto" if i.get("produto_id") else "") + ": não pode ser excluído, só desativado.")
    await db.interesses.delete_one({"id": iid})
    return {"ok": True}


class LeadIntIn(BaseModel):
    interesse_id: str


@router.put("/leads/{lid}/interesse")
async def mudar_do_lead(lid: str, body: LeadIntIn, user=Depends(get_current_user)):
    ld = await get_lead(lid, user)
    if ld.get("corretor_id") != user["id"] and user["role"] not in SUPERIORES:
        raise HTTPException(403, "Só o corretor responsável e a gerência mudam o interesse")
    i = await db.interesses.find_one({"id": body.interesse_id, "ativo": True}, {"_id": 0})
    if not i:
        raise HTTPException(400, "Interesse inválido")
    ant = (ld.get("interesse") or {}).get("nome") or "—"
    if (ld.get("interesse") or {}).get("id") == i["id"]:
        return {"interesse": selo(i), "sugerir_produto": None}
    await db.leads.update_one({"id": lid}, {"$set": {"interesse": selo(i)}, "$push": {"historico": hist(user, f"Interesse: {ant} → {i['nome']}")}})
    await audit(user, "lead.interesse", "lead", lid, {"de": ant, "para": i["nome"]})
    sug = None
    if i.get("produto_id") and not (ld.get("produto") or {}).get("id"):
        sug = next(({"id": p["id"], "nome": p["nome"]} for p in await produtos() if p["id"] == i["produto_id"]), None)
    return {"interesse": selo(i), "sugerir_produto": sug}
