"""Captação Etapa 2: LINKS DE CONTATO (WhatsApp) – página do Imobi360 que cria o lead antes da conversa e abre o WhatsApp do corretor sorteado."""
import io
import os
import re
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

import tenant
from core import db, iso, new_id, require, audit, store_file, read_file

router = APIRouter()


def _url(slug):
    return f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/contato/{slug}"


def _wa(tel, msg):
    d = re.sub(r"\D", "", tel or "")
    if not d:
        return None
    if not d.startswith("55") or len(d) <= 11:
        d = "55" + d
    return f"https://wa.me/{d}?text={quote(msg or '')}"


class LinkIn(BaseModel):
    nome: str
    produto_id: str = ""
    mensagem: str = ""
    titulo: str = ""
    ativo: bool = True


async def _doc(b: LinkIn):
    if not b.nome.strip():
        raise HTTPException(400, "Informe o nome da campanha")
    prod = None
    if b.produto_id:
        from routes_leads import produtos
        prod = next((p for p in await produtos() if p["id"] == b.produto_id), None)
        if not prod:
            raise HTTPException(400, "Produto inválido")
    msg = b.mensagem.strip() or (f"Olá! Quero saber mais sobre o {prod['nome']}." if prod else "Olá! Quero saber mais.")
    return {"nome": b.nome.strip(), "produto_id": (prod or {}).get("id"), "produto_nome": (prod or {}).get("nome"), "mensagem": msg[:500], "titulo": b.titulo.strip()[:120], "ativo": b.ativo}


def _saida(x):
    return {**{k: v for k, v in x.items() if k != "_id"}, "url": _url(x["slug"])}


@router.get("/captacao/links")
async def listar(user=Depends(require("captacao.links"))):
    return [_saida(x) for x in await db.links_contato.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)]


@router.post("/captacao/links")
async def criar(body: LinkIn, user=Depends(require("captacao.links"))):
    d = {**await _doc(body), "id": new_id(), "slug": secrets.token_urlsafe(6).replace("-", "a").replace("_", "b"), "acessos": 0, "leads": 0,
         "created_by": user["id"], "created_by_nome": user["name"], "created_at": iso()}
    await db.links_contato.insert_one(dict(d))
    await audit(user, "captacao.link_criado", "link_contato", d["id"], {"nome": d["nome"], "produto": d["produto_nome"]})
    return _saida(d)


@router.put("/captacao/links/{lid}")
async def editar(lid: str, body: LinkIn, user=Depends(require("captacao.links"))):
    r = await db.links_contato.update_one({"id": lid}, {"$set": {**await _doc(body), "updated_at": iso()}})
    if not r.matched_count:
        raise HTTPException(404, "Link não encontrado")
    return {"ok": True}


@router.delete("/captacao/links/{lid}")
async def excluir(lid: str, user=Depends(require("captacao.links"))):
    x = await db.links_contato.find_one({"id": lid}, {"_id": 0})
    if not x:
        raise HTTPException(404, "Link não encontrado")
    await db.links_contato.delete_one({"id": lid})
    await audit(user, "captacao.link_excluido", "link_contato", lid, {"nome": x["nome"]})
    return {"ok": True}


@router.post("/captacao/links/{lid}/imagem")
async def imagem(lid: str, file: UploadFile = File(...), user=Depends(require("captacao.links"))):
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Envie uma imagem")
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Imagem acima de 5 MB")
    rec = await store_file(data, file.filename, file.content_type, f"links_contato/{lid}", user["id"])
    await db.links_contato.update_one({"id": lid}, {"$set": {"imagem_id": rec["id"]}})
    return {"imagem_id": rec["id"]}


def _qr(url):
    import qrcode
    buf = io.BytesIO()
    qrcode.make(url, box_size=10, border=2).save(buf, format="PNG")
    return buf.getvalue()


# ---------- página pública ----------
async def _pub(slug):
    tok = tenant.ver_teste.set(True)
    try:
        x = await db.links_contato.find_one({"slug": slug, "ativo": True}, {"_id": 0})
    finally:
        tenant.ver_teste.reset(tok)
    if not x:
        raise HTTPException(404, "Link de contato indisponível")
    if x.get("teste"):  # link de TESTE: o lead nasce TESTE e só usuários TESTE são avisados
        tenant.modo_teste.set(True)
        tenant.ver_teste.set(True)
    return x


@router.get("/public/contato/{slug}")
async def pub_ver(slug: str):
    x = await _pub(slug)
    await db.links_contato.update_one({"id": x["id"]}, {"$inc": {"acessos": 1}})
    return {"titulo": x.get("titulo") or x.get("produto_nome") or x["nome"], "produto": x.get("produto_nome"), "tem_imagem": bool(x.get("imagem_id"))}


@router.get("/public/contato/{slug}/imagem")
async def pub_imagem(slug: str):
    x = await _pub(slug)
    if not x.get("imagem_id"):
        raise HTTPException(404, "Sem imagem")
    _, data, ct = await read_file(x["imagem_id"])
    return Response(data, media_type=ct, headers={"Cache-Control": "public, max-age=3600"})


@router.get("/public/contato/{slug}/qr.png")
async def pub_qr(slug: str):
    tok = tenant.ver_teste.set(True)
    try:
        x = await db.links_contato.find_one({"slug": slug}, {"_id": 0, "slug": 1})
    finally:
        tenant.ver_teste.reset(tok)
    if not x:
        raise HTTPException(404, "Link não encontrado")
    return Response(_qr(_url(slug)), media_type="image/png")


class ContatoIn(BaseModel):
    nome: str
    whatsapp: str
    lgpd: bool = False
    site: str = ""  # honeypot


@router.post("/public/contato/{slug}")
async def pub_enviar(slug: str, body: ContatoIn):
    """Cria o lead (entrada comum da captação) e devolve o WhatsApp a abrir: corretor sorteado/responsável ou número central."""
    from captacao import entrada, cfg, _tel
    x = await _pub(slug)
    if body.site:
        raise HTTPException(400, "Não foi possível enviar")
    tel = _tel(body.whatsapp)
    if not body.nome.strip() or len(tel) < 10:
        raise HTTPException(400, "Informe seu nome e o WhatsApp com DDD")
    if not body.lgpd:
        raise HTTPException(400, "Para continuar, aceite o uso dos seus dados para o atendimento (LGPD)")
    r = await entrada("link", {"nome": body.nome, "telefone": tel, "mensagem": x["mensagem"], "link": {"id": x["id"], "nome": x["nome"]},
                               **({"produto_id": x["produto_id"]} if x.get("produto_id") else {})})
    if not r.get("duplicado"):
        await db.links_contato.update_one({"id": x["id"]}, {"$inc": {"leads": 1}})
    ld = await db.leads.find_one({"id": r["lead_id"]}, {"_id": 0, "corretor_id": 1, "oferta": 1, "represado": 1, "status": 1, "lgpd": 1})
    await db.leads.update_one({"id": r["lead_id"]}, {"$set": {"lgpd_aceite": {"em": iso(), "canal": "WhatsApp – Link de contato"}}})
    cid = None if (ld or {}).get("represado") or (ld or {}).get("status") == "triagem" else (ld or {}).get("corretor_id") or ((ld or {}).get("oferta") or {}).get("corretor_id")
    cor = await db.users.find_one({"id": cid, "active": True}, {"_id": 0, "phone": 1, "name": 1}) if cid else None
    central = (await cfg())["numero_central"]
    destino = "corretor" if cor and cor.get("phone") else "central"
    wa = _wa(cor["phone"], x["mensagem"]) if destino == "corretor" else _wa(central, x["mensagem"])
    return {"whatsapp": wa, "destino": destino, "corretor": (cor or {}).get("name", "").split(" ")[0] if destino == "corretor" else None, "teste": bool(tenant.modo_teste.get())}
