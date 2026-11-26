"""Kanban do CRM: ordem PESSOAL das colunas (cada usuário) e APAGAR COLUNA (Gerente Adm., Diretor, Administrador)."""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import audit, db, get_current_user, iso, require
from routes_leads import hist, require_any

router = APIRouter()
PROTEGIDAS = {"novo": "é a coluna inicial onde entram os leads da roleta e da importação", "vendido": "é usada pelas regras de venda/convertido",
              "proposta": "é usada pelas regras de proposta"}


def protecao(c):
    if c["id"] in PROTEGIDAS:
        return f"A coluna {c['nome']} não pode ser apagada: {PROTEGIDAS[c['id']]}."
    if re.search(r"descart|perdid|encerr|vend|convert|proposta", c.get("nome") or "", re.I):
        return f"A coluna {c['nome']} não pode ser apagada: é usada pelas regras do sistema (vendido/convertido, perdido/descartado, proposta)."
    return None


class OrdemIn(BaseModel):
    ordem: list = []


@router.get("/crm/minha-ordem")
async def minha_ordem(user=Depends(get_current_user)):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "kanban_ordem": 1}) or {}
    return {"ordem": u.get("kanban_ordem") or []}


@router.put("/crm/minha-ordem")
async def salvar_ordem(body: OrdemIn, user=Depends(get_current_user)):
    """Só muda a ORDEM de exibição do kanban deste usuário (lista vazia = ordem padrão)."""
    await db.users.update_one({"id": user["id"]}, {"$set": {"kanban_ordem": [str(x) for x in body.ordem][:100]}})
    return {"ok": True}


async def _coluna(cid):
    from routes_meucrm import crm_cfg
    c = await crm_cfg()
    col = next((x for x in c["colunas"] if x["id"] == cid), None)
    if not col:
        raise HTTPException(404, "Coluna não encontrada")
    return c, col


@router.get("/crm/colunas/{cid}/apagar")
async def previa(cid: str, user=Depends(require("crm.colunas_apagar"))):
    c, col = await _coluna(cid)
    n = await db.leads.count_documents({"crm_etapa": cid})
    return {"id": cid, "nome": col["nome"], "leads": n, "motivo_protegida": protecao(col), "destinos": [{"id": x["id"], "nome": x["nome"]} for x in c["colunas"] if x["id"] != cid]}


class ApagarIn(BaseModel):
    destino: str = ""
    confirmar: bool = False


@router.post("/crm/colunas/{cid}/apagar")
async def apagar(cid: str, body: ApagarIn, user=Depends(require("crm.colunas_apagar"))):
    c, col = await _coluna(cid)
    mot = protecao(col)
    if mot:
        raise HTTPException(400, mot)
    n = await db.leads.count_documents({"crm_etapa": cid})
    dest = next((x for x in c["colunas"] if x["id"] == body.destino and x["id"] != cid), None)
    if n and not dest:
        raise HTTPException(400, f"A coluna {col['nome']} tem {n} lead(s): escolha a coluna de destino")
    if not body.confirmar:
        raise HTTPException(409, {"code": "confirmar_apagar", "message": (f"Apagar a coluna {col['nome']}? {n} leads serão movidos para {dest['nome']}." if n else f"Apagar a coluna {col['nome']}? Ela não tem leads.") + " Essa coluna deixa de aparecer para todos os usuários."})
    if n:
        await db.leads.update_many({"crm_etapa": cid}, {"$set": {"crm_etapa": dest["id"]}, "$push": {"historico": hist(user, f"Movido de {col['nome']} para {dest['nome']} por exclusão da coluna")}})
    fs = c.get("fileiras") or [{**x, "ordem": i + 1, "ativa": True} for i, x in enumerate(c["colunas"])]
    await db.settings.update_one({"id": "crm_cfg"}, {"$set": {"colunas": [x for x in c["colunas"] if x["id"] != cid], "fileiras": [x for x in fs if x["id"] != cid]},
                                                     "$push": {"colunas_apagadas": {"id": cid, "nome": col["nome"], "apagada_em": iso(), "por": user["name"], "leads_movidos": n, "destino": dest and dest["nome"]}}}, upsert=True)
    await db.users.update_many({"kanban_ordem": cid}, {"$pull": {"kanban_ordem": cid}})
    await audit(user, "crm.coluna_apagada", "settings", cid, {"coluna": col["nome"], "leads_movidos": n, "destino": dest and dest["nome"]})
    return {"ok": True, "movidos": n, "destino": dest and dest["nome"]}


# ---------- busca de cliente no kanban (nome ou telefone), feita no servidor ----------
def _norm(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(s or "")) if unicodedata.category(c) != "Mn").lower()


def _variantes(tel):
    """Formas do telefone: E.164, nacional (DDD+número), sem DDD e sem o 9 inicial."""
    d = re.sub(r"\D", "", str(tel or ""))
    if not d:
        return []
    nac = d[2:] if d.startswith("55") and len(d) >= 12 else d
    vs = {d, nac, nac[2:] if len(nac) >= 10 else nac}
    if len(nac) == 11 and nac[2] == "9":
        vs |= {nac[:2] + nac[3:], nac[3:]}
    return [v for v in vs if v]


def _telefones(ld):
    out = [ld.get("telefone"), ld.get("telefone2"), ld.get("telefone_e164")] + list(ld.get("telefones") or []) + list(ld.get("outros_telefones") or [])
    return [t if isinstance(t, str) else (t or {}).get("numero") for t in out if t]


def casar(ld, q):
    """None se não casa; senão {'campo': 'nome'|'telefone', 'trecho': ...}."""
    dig = re.sub(r"\D", "", q)
    letras = re.sub(r"[\d\s()+\-.]", "", q)
    if dig and not letras:
        qd = dig[2:] if dig.startswith("55") and len(dig) >= 12 else dig
        qs = {qd} | ({qd[:2] + qd[3:]} if len(qd) == 11 and qd[2] == "9" else set())
        for t in _telefones(ld):
            if any(x in v for v in _variantes(t) for x in qs):
                x = next(x for x in sorted(qs, key=len, reverse=True) if any(x in v for v in _variantes(t)))
                return {"campo": "telefone", "trecho": x if x in re.sub(r"\D", "", t) else x[-4:]}
        return None
    toks = [t for t in _norm(q).split() if t not in ("da", "de", "do", "dos", "das", "e")]
    base = _norm(f"{ld.get('nome') or ''} {ld.get('apelido') or ''} {ld.get('nome_guerra') or ''}")
    return {"campo": "nome", "trecho": toks} if toks and all(t in base for t in toks) else None


@router.get("/crm/buscar")
async def buscar_cliente(q: str = "", corretor_id: Optional[str] = None, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    """Mesma visibilidade do kanban (/crm); procura em TODOS os leads do escopo, não só nos carregados."""
    from routes_meucrm import _card, crm_cfg
    from routes_leads import lead_scope
    from rodada_crm import mascarar
    q = (q or "").strip()
    if len(q) < 2:
        return {"leads": [], "total": 0}
    f = {**(await lead_scope(user)), "corretor_id": {"$ne": None}, "encerrado": None, "status": {"$nin": ["perdido"]}}
    if user["role"] in ("CORRETOR", "SDR"):
        f["corretor_id"] = user["id"]
    elif corretor_id:
        f = {"$and": [f, {"corretor_id": corretor_id}]}
    ids = [c["id"] for c in (await crm_cfg())["colunas"]]
    out = []
    async for ld in db.leads.find(f, {"_id": 0, "historico": 0}):
        m = casar(ld, q)
        if m:
            out.append({**mascarar(_card(ld, ids), user), "busca": m})
    return {"leads": out, "total": len(out)}
