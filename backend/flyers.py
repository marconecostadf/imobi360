"""FLYERS (biblioteca de imagens) + MENSAGENS PADRÃO (título de impacto + texto) + registro do envio no follow-up e métricas."""
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from core import db, iso, new_id, get_current_user, require, store_file, audit, visible_owner_ids
from routes_leads import hist, get_lead

router = APIRouter()
EXEMPLOS = [("🔥 ÚLTIMAS UNIDADES!", "Olá, {nome_cliente}! Aqui é {nome_corretor}. As últimas unidades do {produto} estão saindo. Posso te mandar as condições?"),
            ("💰 CONDIÇÃO ESPECIAL ESTA SEMANA!", "{nome_cliente}, separei uma condição especial no {produto} válida só esta semana. Quer que eu simule para você?"),
            ("🏡 SEU SONHO MAIS PERTO", "Oi, {nome_cliente}! Lembrei de você: temos opções de {interesse} que cabem no seu bolso. Vamos conversar? – {nome_corretor}")]


def otimizar(data):
    """JPG/PNG → JPEG até 1600px, qualidade 85 (bom para WhatsApp sem perda visível)."""
    from PIL import Image, ImageOps
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    except Exception:  # noqa: BLE001
        raise HTTPException(400, "Envie uma imagem JPG ou PNG")
    if im.format not in ("JPEG", "PNG", "MPO", None) and im.format != "WEBP":
        raise HTTPException(400, "Envie uma imagem JPG ou PNG")
    im.thumbnail((1600, 1600))
    if im.mode in ("RGBA", "LA", "P"):
        fundo = Image.new("RGB", im.size, "white")
        im = im.convert("RGBA"); fundo.paste(im, mask=im.split()[-1]); im = fundo
    out = io.BytesIO()
    im.convert("RGB").save(out, "JPEG", quality=85, optimize=True)
    return out.getvalue(), im.size


def _gestor(user):
    return "flyers.empresa" in user["permissions"]


def _visivel(user):
    return {"$or": [{"escopo": "empresa"}, {"escopo": "meu", "owner_id": user["id"]}]}


async def _interesse(iid):
    if not iid:
        return None
    i = await db.interesses.find_one({"id": iid}, {"_id": 0})
    if not i:
        raise HTTPException(400, "Interesse inválido")
    return {"id": i["id"], "nome": i["nome"], "cor": i.get("cor")}


# ---------- FLYERS ----------
@router.get("/flyers")
async def listar_flyers(interesse_id: Optional[str] = None, escopo: Optional[str] = None, estado: str = "ativos", user=Depends(get_current_user)):
    f = _visivel(user)
    if escopo in ("empresa", "meu"):
        f = {"escopo": escopo, **({"owner_id": user["id"]} if escopo == "meu" else {})}
    if interesse_id:
        f["interesse.id"] = interesse_id
    hoje = date.today().isoformat()
    out = await db.flyers.find(f, {"_id": 0}).sort("created_at", -1).to_list(2000)
    venc = lambda x: bool(x.get("validade")) and x["validade"] < hoje  # noqa: E731
    if estado == "ativos":
        out = [x for x in out if x.get("ativo") and not venc(x)]
    elif estado == "vencidos":
        out = [x for x in out if venc(x) or not x.get("ativo")]
    for x in out:
        x["vencido"] = venc(x)
        x["pode_editar"] = x["owner_id"] == user["id"] or (x["escopo"] == "empresa" and _gestor(user))
    return out


@router.post("/flyers")
async def subir_flyer(file: UploadFile = File(...), titulo: str = Form(...), escopo: str = Form("meu"), interesse_id: str = Form(""), validade: str = Form(""),
                      user=Depends(get_current_user)):
    if escopo not in ("empresa", "meu"):
        raise HTTPException(400, "Escopo inválido")
    if escopo == "empresa" and not _gestor(user):
        raise HTTPException(403, "Flyer da empresa: somente Gerente, Gerente Administrativo/Diretor e Administrador")
    if not titulo.strip():
        raise HTTPException(400, "Informe o título do flyer")
    if validade:
        try:
            date.fromisoformat(validade)
        except ValueError:
            raise HTTPException(400, "Informe uma data válida para a validade")
    bruto = await file.read()
    if len(bruto) > 15 * 1024 * 1024:
        raise HTTPException(400, "Imagem muito grande (máx. 15 MB)")
    data, (w, h) = otimizar(bruto)
    nome = (file.filename or "flyer").rsplit(".", 1)[0] + ".jpg"
    rec = await store_file(data, nome, "image/jpeg", "flyers", user["id"])
    x = {"id": new_id(), "titulo": titulo.strip(), "file_id": rec["id"], "largura": w, "altura": h, "tamanho": len(data), "tamanho_original": len(bruto),
         "escopo": escopo, "interesse": await _interesse(interesse_id), "validade": validade or None, "ativo": True,
         "owner_id": user["id"], "owner_nome": user["name"], "created_at": iso()}
    await db.flyers.insert_one(dict(x))
    await audit(user, "flyer.criado", "flyer", x["id"], {"titulo": x["titulo"], "escopo": escopo})
    x.pop("_id", None)
    return x


class FlyerEd(BaseModel):
    titulo: str
    interesse_id: Optional[str] = None
    validade: Optional[str] = None
    ativo: bool = True


async def _meu_ou_gestor(col, xid, user):
    x = await db[col].find_one({"id": xid}, {"_id": 0})
    if not x or not (x["owner_id"] == user["id"] or (x["escopo"] == "empresa" and _gestor(user))):
        raise HTTPException(404, "Não encontrado")
    return x


@router.put("/flyers/{fid}")
async def editar_flyer(fid: str, body: FlyerEd, user=Depends(get_current_user)):
    await _meu_ou_gestor("flyers", fid, user)
    s = {"titulo": body.titulo.strip(), "interesse": await _interesse(body.interesse_id), "validade": body.validade or None, "ativo": body.ativo}
    await db.flyers.update_one({"id": fid}, {"$set": s})
    return {**(await db.flyers.find_one({"id": fid}, {"_id": 0}))}


@router.delete("/flyers/{fid}")
async def excluir_flyer(fid: str, user=Depends(get_current_user)):
    await _meu_ou_gestor("flyers", fid, user)
    if await db.fu_envios.count_documents({"flyer_id": fid}):
        await db.flyers.update_one({"id": fid}, {"$set": {"ativo": False}})
        return {"ok": True, "desativado": True}
    await db.flyers.delete_one({"id": fid})
    return {"ok": True}


# ---------- MENSAGENS PADRÃO ----------
async def garantir_exemplos():
    if not await db.mensagens_padrao.count_documents({"exemplo": True}):
        for t, x in EXEMPLOS:
            await db.mensagens_padrao.insert_one({"id": new_id(), "titulo": f"[TESTE] {t}", "texto": x, "interesse": None, "ativo": True, "escopo": "empresa",
                                                  "exemplo": True, "owner_id": "sistema", "owner_nome": "Exemplo (TESTE)", "created_at": iso()})


@router.get("/mensagens-padrao")
async def listar_msgs(interesse_id: Optional[str] = None, escopo: Optional[str] = None, todas: bool = False, user=Depends(get_current_user)):
    await garantir_exemplos()
    f = _visivel(user)
    if escopo in ("empresa", "meu"):
        f = {"escopo": escopo, **({"owner_id": user["id"]} if escopo == "meu" else {})}
    if not todas:
        f["ativo"] = True
    out = await db.mensagens_padrao.find(f, {"_id": 0}).sort("created_at", -1).to_list(2000)
    if interesse_id:
        out = [m for m in out if not m.get("interesse") or m["interesse"]["id"] == interesse_id]
    for m in out:
        m["pode_editar"] = m["owner_id"] == user["id"] or (m["escopo"] == "empresa" and _gestor(user))
    return out


class MsgIn(BaseModel):
    titulo: str
    texto: str
    interesse_id: Optional[str] = None
    ativo: bool = True
    escopo: str = "meu"


@router.post("/mensagens-padrao")
async def criar_msg(body: MsgIn, user=Depends(get_current_user)):
    if body.escopo not in ("empresa", "meu"):
        raise HTTPException(400, "Escopo inválido")
    if body.escopo == "empresa" and not _gestor(user):
        raise HTTPException(403, "Mensagem da empresa: somente Gerente, Gerente Administrativo/Diretor e Administrador")
    if not body.titulo.strip() or not body.texto.strip():
        raise HTTPException(400, "Informe o título de impacto e o texto")
    m = {"id": new_id(), "titulo": body.titulo.strip()[:120], "texto": body.texto.strip()[:3000], "interesse": await _interesse(body.interesse_id), "ativo": body.ativo,
         "escopo": body.escopo, "owner_id": user["id"], "owner_nome": user["name"], "created_at": iso()}
    await db.mensagens_padrao.insert_one(dict(m))
    m.pop("_id", None)
    return m


@router.put("/mensagens-padrao/{mid}")
async def editar_msg(mid: str, body: MsgIn, user=Depends(get_current_user)):
    await _meu_ou_gestor("mensagens_padrao", mid, user)
    s = {"titulo": body.titulo.strip()[:120], "texto": body.texto.strip()[:3000], "interesse": await _interesse(body.interesse_id), "ativo": body.ativo}
    await db.mensagens_padrao.update_one({"id": mid}, {"$set": s})
    return await db.mensagens_padrao.find_one({"id": mid}, {"_id": 0})


@router.delete("/mensagens-padrao/{mid}")
async def excluir_msg(mid: str, user=Depends(get_current_user)):
    await _meu_ou_gestor("mensagens_padrao", mid, user)
    await db.mensagens_padrao.delete_one({"id": mid})
    return {"ok": True}


# ---------- ENVIO NO FOLLOW-UP ----------
class EnvioIn(BaseModel):
    flyer_id: Optional[str] = None
    mensagem_id: Optional[str] = None
    titulo: str = ""
    texto: str = ""
    canal: str = "whatsapp"
    plataforma: str = ""


@router.post("/leads/{lid}/fu-envio")
async def registrar_envio(lid: str, body: EnvioIn, user=Depends(get_current_user)):
    ld = await get_lead(lid, user)
    fl = await db.flyers.find_one({"id": body.flyer_id, **_visivel(user)}, {"_id": 0}) if body.flyer_id else None
    if body.flyer_id and not fl:
        raise HTTPException(400, "Flyer não encontrado")
    mp = await db.mensagens_padrao.find_one({"id": body.mensagem_id, **_visivel(user)}, {"_id": 0}) if body.mensagem_id else None
    titulo = (mp or {}).get("titulo") or body.titulo.strip() or "Mensagem própria"
    e = {"id": new_id(), "lead_id": lid, "lead_nome": ld.get("nome"), "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"),
         "por_id": user["id"], "por": user["name"], "flyer_id": (fl or {}).get("id"), "flyer_titulo": (fl or {}).get("titulo"), "mensagem_id": (mp or {}).get("id"),
         "mensagem_titulo": titulo, "texto": body.texto[:3000], "canal": body.canal, "plataforma": body.plataforma[:20], "etapa_no_envio": ld.get("crm_etapa"),
         "interesse_id": (ld.get("interesse") or {}).get("id"), "em": iso()}
    await db.fu_envios.insert_one(dict(e))
    desc = f"Follow-up enviado ({body.canal}): " + (f"flyer \"{e['flyer_titulo']}\" + " if fl else "") + f"mensagem \"{titulo}\""
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, desc)}})
    if body.canal == "whatsapp":
        from routes_crm import parar_timer
        await parar_timer(lid, user, "WhatsApp")
    e.pop("_id", None)
    return e


@router.get("/followups/efetividade-flyers")
async def metricas(de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require("followup.metricas_flyer"))):
    de = de or (date.today() - timedelta(days=30)).isoformat()
    ate = ate or date.today().isoformat()
    ids = await visible_owner_ids(user)
    f = {"em": {"$gte": de, "$lt": (date.fromisoformat(ate) + timedelta(days=1)).isoformat()}, **({"corretor_id": {"$in": list(ids)}} if ids is not None else {})}
    envs = await db.fu_envios.find(f, {"_id": 0}).to_list(50000)
    leads = {x["id"]: x for x in await db.leads.find({"id": {"$in": list({e["lead_id"] for e in envs})}}, {"_id": 0, "id": 1, "crm_etapa": 1, "crm_etapa_em": 1}).to_list(50000)}
    por_lead = {}
    for c in await db.fu_contatos.find({"lead_id": {"$in": list(leads)}, "efetivo": True}, {"_id": 0, "lead_id": 1, "em": 1}).to_list(100000):
        por_lead.setdefault(c["lead_id"], []).append(c["em"])

    def resultado(e):
        fim = (datetime.fromisoformat(e["em"]) + timedelta(days=7)).isoformat()
        resp = any(e["em"] < x <= fim for x in por_lead.get(e["lead_id"], []))
        ld = leads.get(e["lead_id"]) or {}
        av = bool(ld.get("crm_etapa_em")) and e["em"] < ld["crm_etapa_em"] <= fim and ld.get("crm_etapa") != e.get("etapa_no_envio")
        return resp, av

    def agrupar(chave, nome):
        g = {}
        for e in envs:
            k = e.get(chave)
            if not k and chave == "flyer_id":
                continue
            k = k or f"proprio:{e.get('mensagem_titulo')}"
            r, a = resultado(e)
            x = g.setdefault(k, {"id": k, "nome": e.get(nome) or "—", "envios": 0, "responderam": 0, "avancaram": 0})
            x["envios"] += 1; x["responderam"] += r; x["avancaram"] += a
        for x in g.values():
            x["pct_responderam"] = round(100 * x["responderam"] / x["envios"], 1)
            x["pct_avancaram"] = round(100 * x["avancaram"] / x["envios"], 1)
        return sorted(g.values(), key=lambda x: (-x["pct_responderam"], -x["envios"]))
    return {"de": de, "ate": ate, "envios": len(envs), "por_flyer": agrupar("flyer_id", "flyer_titulo"), "por_mensagem": agrupar("mensagem_id", "mensagem_titulo")}
