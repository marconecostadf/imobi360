"""Correção/complemento do telefone na importação de planilha (E.164) e correção de telefones de importações anteriores."""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, get_current_user, audit

router = APIRouter()

# código, nome, tamanhos válidos do número nacional
PAISES = [("55", "Brasil", (10, 11)), ("351", "Portugal", (9,)), ("1", "Estados Unidos / Canadá", (10,)), ("54", "Argentina", (10, 11)), ("595", "Paraguai", (9,)),
          ("598", "Uruguai", (8,)), ("56", "Chile", (9,)), ("591", "Bolívia", (8,)), ("51", "Peru", (9,)), ("57", "Colômbia", (10,)), ("58", "Venezuela", (10,)),
          ("52", "México", (10,)), ("34", "Espanha", (9,)), ("39", "Itália", (9, 10, 11)), ("33", "França", (9,)), ("49", "Alemanha", (10, 11)),
          ("44", "Reino Unido", (10,)), ("41", "Suíça", (9,)), ("353", "Irlanda", (9,)), ("81", "Japão", (10,)), ("244", "Angola", (9,)), ("258", "Moçambique", (9,))]
DDDS = {11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 24, 27, 28, 31, 32, 33, 34, 35, 37, 38, 41, 42, 43, 44, 45, 46, 47, 48, 49, 51, 53, 54, 55,
        61, 62, 63, 64, 65, 66, 67, 68, 69, 71, 73, 74, 75, 77, 79, 81, 82, 83, 84, 85, 86, 87, 88, 89, 91, 92, 93, 94, 95, 96, 97, 98, 99}
CFG_TEL = {"pais": "55", "ddd": "61", "nove": True}


def fmt(e164):
    if not e164:
        return ""
    d = e164.lstrip("+")
    if d.startswith("55") and len(d) in (12, 13):
        n = d[4:]
        return f"+55 ({d[2:4]}) {n[:-4]}-{n[-4:]}"
    cc = next((p[0] for p in sorted(PAISES, key=lambda p: -len(p[0])) if d.startswith(p[0])), "")
    return f"+{cc} {d[len(cc):]}" if cc else e164


def corrigir(v, cfg=None):
    """→ {ok, telefone (formato interno do lead), e164, exibir, ajustes, erro}"""
    c = {**CFG_TEL, **(cfg or {})}
    pais, ddd, nove = str(c["pais"]), re.sub(r"\D", "", str(c["ddd"] or "")), bool(c["nove"])
    s = str(v if v is not None else "").strip()
    if isinstance(v, float) and v.is_integer():
        s = str(int(v))
    mais = s.startswith("+")
    d = re.sub(r"\D", "", s)
    out = {"ok": False, "telefone": None, "e164": None, "exibir": "", "ajustes": [], "erro": None}
    if not d:
        out["erro"] = "Telefone em branco"
        return out
    if d.startswith("00"):  # prefixo internacional
        d, mais = d[2:], True
    elif d.startswith("0"):  # zero de operadora/longa distância: 061…, 0 XX 61…, 0 15 61…
        d = d.lstrip("0")
        out["ajustes"].append("zero inicial retirado")
        if pais == "55" and len(d) in (12, 13) and not d.startswith("55"):
            d = d[2:]
    if mais and not d.startswith("55"):  # já veio com outro código de país (+351…)
        p = next((p for p in sorted(PAISES, key=lambda p: -len(p[0])) if d.startswith(p[0]) and len(d) - len(p[0]) in p[2]), None)
        if p:
            out.update(ok=True, telefone=d, e164=f"+{d}", exibir=fmt(f"+{d}"))
            return out
        if pais != "55":
            out["erro"] = "Telefone inválido"
            return out
        # "+" ou "00" na frente de um número brasileiro sem o 55 (+61 98123-4567): trata como nacional e corrige
        mais = False
        out["ajustes"].append("+ ou 00 inicial retirado")
    if pais != "55" and not (mais and d.startswith("55")):
        tam = next((p[2] for p in PAISES if p[0] == pais), (6, 7, 8, 9, 10, 11, 12))
        if d.startswith(pais) and len(d) - len(pais) in tam:
            nac = d[len(pais):]
        elif len(d) in tam:
            nac = d
            out["ajustes"].append("código do país incluído")
        else:
            out["erro"] = "Telefone inválido para o país"
            return out
        out.update(ok=True, telefone=pais + nac, e164=f"+{pais}{nac}")
        out["exibir"] = fmt(out["e164"])
        return out
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    elif mais:
        out["erro"] = "Telefone inválido"
        return out
    else:
        out["ajustes"].append("código do país incluído")
    if len(d) == 8:
        if not ddd:
            out["erro"] = "Telefone sem DDD"
            return out
        if d[0] in "6789" and nove:
            d = "9" + d
            out["ajustes"].append("9 incluído")
        d = ddd + d
        out["ajustes"].insert(0, "DDD incluído")
    elif len(d) == 9:
        if d[0] != "9" or not ddd:
            out["erro"] = "Telefone inválido"
            return out
        d = ddd + d
        out["ajustes"].insert(0, "DDD incluído")
    elif len(d) == 10:
        if d[2] in "6789" and nove:
            d = d[:2] + "9" + d[2:]
            out["ajustes"].append("9 incluído")
    elif len(d) != 11:
        out["erro"] = "Telefone inválido"
        return out
    if int(d[:2]) not in DDDS:
        out["erro"] = "DDD inexistente"
        return out
    n = d[2:]
    if (len(n) == 9 and n[0] != "9") or (len(n) == 8 and n[0] not in "2345" + ("" if nove else "6789")):
        out["erro"] = "Telefone inválido"
        return out
    out.update(ok=True, telefone=d, e164=f"+55{d}")
    out["exibir"] = fmt(out["e164"])
    out["ajustes"] = sorted(out["ajustes"], key=["zero inicial retirado", "+ ou 00 inicial retirado", "DDD incluído", "9 incluído", "código do país incluído"].index)
    return out


async def ddd_padrao():
    cfg = await db.settings.find_one({"id": "importacao_cfg"}, {"_id": 0, "ddd_padrao": 1}) or {}
    if cfg.get("ddd_padrao"):
        return str(cfg["ddd_padrao"])
    emp = await db.settings.find_one({"id": "company"}, {"_id": 0, "telefone": 1, "whatsapp": 1}) or {}
    for k in ("telefone", "whatsapp"):
        d = re.sub(r"\D", "", emp.get(k) or "")
        d = d[2:] if d.startswith("55") and len(d) >= 12 else d.lstrip("0")
        if len(d) >= 10 and int(d[:2]) in DDDS:
            return d[:2]
    return "61"


async def achar_tel(r):
    """Duplicidade pelo telefone CORRIGIDO: formato interno (com/sem 55) e E.164 (leads importados)."""
    from lead_reentrada import achar
    return await achar(r["telefone"], "") or await db.leads.find_one({"telefone_e164": r["e164"]}, {"_id": 0}, sort=[("created_at", -1)])


@router.get("/importacao/telefone/opcoes")
async def opcoes(user=Depends(get_current_user)):
    return {"paises": [{"codigo": c, "nome": n} for c, n, _ in PAISES], "ddd_padrao": await ddd_padrao(), "nove": True, "pais": "55"}


# ---------------- telefones de importações anteriores ----------------
class AnterioresIn(BaseModel):
    corretor_id: Optional[str] = None
    pais: str = "55"
    ddd: str = ""
    nove: bool = True
    edicoes: dict = {}
    ignorar: list = []


async def _corretor(body, user):
    cid = body.corretor_id or user["id"]
    if "leads.importar" not in user["permissions"] and "leads.corrigir_tel_equipe" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    if cid != user["id"] and "leads.corrigir_tel_equipe" not in user["permissions"]:
        raise HTTPException(403, "Só gestores corrigem os leads de outro corretor")
    return cid


async def _previa(body, user):
    cid = await _corretor(body, user)
    cfg = {"pais": body.pais, "ddd": body.ddd or await ddd_padrao(), "nove": body.nove}
    out = []
    async for ld in db.leads.find({"corretor_id": cid, "importacao_id": {"$ne": None}}, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "telefone_e164": 1}).sort("nome", 1):
        orig = ld.get("telefone") or ""
        ed = (body.edicoes or {}).get(ld["id"])
        r = corrigir(ed if ed not in (None, "") else orig, cfg)
        x = {"lead_id": ld["id"], "nome": ld["nome"], "original": orig, "original_e164": ld.get("telefone_e164"), "corrigido": r["e164"], "exibir": r["exibir"],
             "ajustes": r["ajustes"], "editado": ed not in (None, ""), "erro": r["erro"]}
        if ld["id"] in (body.ignorar or []):
            x["status"] = "ignorado"
        elif not r["ok"]:
            x["status"] = "invalido"
        elif r["telefone"] == orig and r["e164"] == ld.get("telefone_e164"):
            x["status"] = "ok"
        else:
            conds = [{"telefone": r["telefone"]}, {"telefone": "55" + r["telefone"]}, {"telefone_e164": r["e164"]}]
            outro = await db.leads.find_one({"id": {"$ne": ld["id"]}, "$or": conds}, {"_id": 0, "id": 1, "nome": 1, "corretor_nome": 1})
            if outro:
                x.update(status="conflito", conflito={"lead_id": outro["id"], "nome": outro["nome"], "corretor": outro.get("corretor_nome")})
            else:
                x.update(status="corrigir", _tel=r["telefone"])
        out.append(x)
    cont = {k: sum(1 for x in out if x["status"] == k) for k in ("corrigir", "ok", "invalido", "conflito", "ignorado")}
    return out, cont


@router.post("/importacao/telefones-anteriores/previa")
async def previa_anteriores(body: AnterioresIn, user=Depends(get_current_user)):
    out, cont = await _previa(body, user)
    return {"linhas": [{k: v for k, v in x.items() if not k.startswith("_")} for x in out if x["status"] != "ok"], "contagem": cont}


@router.post("/importacao/telefones-anteriores/aplicar")
async def aplicar_anteriores(body: AnterioresIn, user=Depends(get_current_user)):
    from routes_leads import hist
    out, cont = await _previa(body, user)
    n = 0
    for x in out:
        if x["status"] != "corrigir":
            continue
        txt = f"Telefone corrigido (importações anteriores): {x['original'] or '-'} → {x['exibir']}" + (" (editado manualmente)" if x["editado"] else "") + f" – por {user['name']}"
        await db.leads.update_one({"id": x["lead_id"]}, {"$set": {"telefone": x["_tel"], "telefone_e164": x["corrigido"]}, "$push": {"historico": hist(user, txt)}})
        n += 1
    await audit(user, "leads.telefones_corrigidos", "leads", body.corretor_id or user["id"], {"corrigidos": n, **cont})
    return {"corrigidos": n, "conflitos": [{k: v for k, v in x.items() if not k.startswith("_")} for x in out if x["status"] == "conflito"],
            "invalidos": [{k: v for k, v in x.items() if not k.startswith("_")} for x in out if x["status"] == "invalido"], "contagem": cont}
