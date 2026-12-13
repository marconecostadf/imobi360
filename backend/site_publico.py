"""SITE DA IMOBILIÁRIA: vitrine pública alimentada direto pelo cadastro do IMOBI360.

Regras (pedido do Marcone, 13/12/2026):
- Aparece no site o que estiver marcado "Publicar no site" (imóvel de terceiros ou produto).
- Marcou como vendido no sistema: no site a foto ganha a faixa VENDIDO.
- Desmarcou "Publicar no site", suspendeu, desativou ou excluiu do sistema: sai do site na hora
  (o site lê o cadastro a cada visita, não guarda cópia).
- O site é de cada imobiliária: a imobiliária vem do domínio (Configurações → Site) ou de ?imob=.
"""
import re
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

import tenant
from core import db, iso, require, audit, get_current_user

router = APIRouter()
STATUS_SITE = ["disponivel", "reservado", "vendido"]


def _host(h):
    h = (h or "").strip().lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


async def _imob(h: Optional[str], imob: Optional[str]):
    """Descobre a imobiliária do site e fixa o contexto (as páginas públicas não têm usuário logado)."""
    tid = None
    if imob and await db.bruto.imobiliarias.find_one({"id": imob, "status": "ativa"}, {"_id": 1}):
        tid = imob
    elif h:
        s = await db.bruto.settings.find_one({"id": "site", "dominios": _host(h)}, {"_id": 0, "imobiliaria_id": 1})
        if s:
            tid = s.get("imobiliaria_id") or tenant.LUH
    tid = tid or tenant.LUH
    tenant.definir(tid)
    (tenant.origem.get() or {})["tid"] = tid
    return tid


def slug(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:80] or "imovel"


def _num(v):
    try:
        return float(str(v).replace(",", ".")) if v not in (None, "") else None
    except ValueError:
        return None


# ---------- imóveis de terceiros ----------
Q_IMOVEL = {"site.on": True, "publicacao": "aprovado", "status": {"$in": STATUS_SITE}, "excluido": {"$in": [None, False]}}


def card_imovel(i):
    from imoveis_terceiros import preco
    e, d = i.get("endereco") or {}, i.get("dados") or {}
    fotos = i.get("fotos_site") or i.get("fotos") or []
    capa = i.get("foto_principal_id") or (fotos[0] if fotos else None)
    area = next((_num(d.get(k)) for k in ("area_construida", "area_util", "area", "area_m2") if _num(d.get(k))), None)
    titulo = i.get("descricao_curta") or i.get("titulo") or i.get("tipo") or "Imóvel"
    return {"tipo_item": "imovel", "id": i["id"], "codigo": i.get("codigo"), "slug": slug(f"{i.get('tipo') or ''} {e.get('bairro') or ''} {e.get('cidade') or ''}"),
            "titulo": titulo, "tipo": i.get("tipo"), "bairro": e.get("bairro"), "cidade": e.get("cidade"), "uf": e.get("uf"),
            "valor": preco(i) or None, "foto_id": capa, "vendido": i.get("status") == "vendido", "reservado": i.get("status") == "reservado",
            "destaque": bool((i.get("site") or {}).get("destaque")), "quartos": _num(d.get("quartos")), "suites": _num(d.get("suites")), "vagas": _num(d.get("vagas")), "area": area, "em": i.get("site", {}).get("em") or i.get("created_at")}


# ---------- produtos (loteamentos / empreendimentos) ----------
Q_PRODUTO = {"site.on": True, "desativado": {"$in": [None, False]}}


async def card_produto(l, com_minimos=True):
    from routes_loteamentos import stats_for, minimos
    st = await stats_for(l["id"])
    subs = await db.loteamentos.find({"parent_id": l["id"], "desativado": {"$in": [None, False]}}, {"_id": 0}).to_list(50)
    mins = []
    for x in [l] + subs:
        if com_minimos:
            m = await minimos(x) if x.get("motor") else None
            if m:
                mins.append(m)
        if x is not l:
            s2 = await stats_for(x["id"])
            st = {k: st.get(k, 0) + s2.get(k, 0) for k in set(st) | set(s2)}
    m = min(mins, key=lambda z: z["a_partir_de"]) if mins else None
    total = sum(st.values())
    return {"tipo_item": "produto", "id": l["id"], "slug": slug(l["nome"]), "titulo": l["nome"], "tipo": (l.get("site") or {}).get("tipo") or "Loteamento",
            "descricao_curta": l.get("descricao_curta"), "bairro": (l.get("endereco") or {}).get("bairro") if isinstance(l.get("endereco"), dict) else None,
            "cidade": l.get("cidade"), "uf": l.get("uf"), "valor": (m or {}).get("a_partir_de"), "a_partir_de": True,
            "entrada_minima": (m or {}).get("entrada_minima"), "parcela_minima": (m or {}).get("parcela_minima"),
            "foto_id": l.get("foto_principal_id"), "vendido": bool(total) and not st.get("disponivel") and not st.get("reservado"),
            "etiqueta": (l.get("site") or {}).get("etiqueta"), "destaque": bool((l.get("site") or {}).get("destaque")), "previsao_entrega": l.get("previsao_entrega"), "em": (l.get("site") or {}).get("em")}


async def _empresa():
    from core import nome_marca
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    s = await db.settings.find_one({"id": "site"}, {"_id": 0}) or {}
    end = c.get("endereco")
    if isinstance(end, dict):
        end = ", ".join(str(end.get(k)) for k in ("logradouro", "numero", "bairro", "cidade", "uf") if end.get(k))
    return {"imobiliaria_id": tenant.atual() or tenant.LUH, "nome": await nome_marca(), "logo_id": c.get("logo_id"), "creci": c.get("creci"), "telefone": c.get("telefone"), "whatsapp": s.get("whatsapp") or c.get("whatsapp") or c.get("telefone"),
            "email": c.get("email"), "endereco": end or "", "sobre": s.get("sobre") or "", "titulo": s.get("titulo") or "", "cor": s.get("cor") or ""}


@router.get("/public/site")
async def site_inicio(h: Optional[str] = None, imob: Optional[str] = None):
    tid = await _imob(h, imob)
    imoveis = [card_imovel(i) for i in await db.imoveis.find(Q_IMOVEL, {"_id": 0}).sort("created_at", -1).to_list(500)]
    produtos = [await card_produto(l) for l in await db.loteamentos.find({**Q_PRODUTO, "parent_id": {"$in": [None, ""]}}, {"_id": 0}).sort("nome", 1).to_list(100)]
    itens = produtos + imoveis
    itens.sort(key=lambda x: (x["vendido"], not x["destaque"], x["tipo_item"] != "produto"))
    return {"imobiliaria_id": tid, "empresa": await _empresa(), "itens": itens}


@router.get("/public/site/imovel/{ref}")
async def site_imovel(ref: str, h: Optional[str] = None, imob: Optional[str] = None):
    await _imob(h, imob)
    i = await db.imoveis.find_one({**Q_IMOVEL, "$or": [{"id": ref}, {"codigo": ref.upper()}]}, {"_id": 0})
    if not i:
        raise HTTPException(404, "Este imóvel não está mais disponível no site")
    c = card_imovel(i)
    fotos = [f for f in (i.get("fotos_site") or i.get("fotos") or [])]
    if c["foto_id"] and c["foto_id"] in fotos:
        fotos.remove(c["foto_id"])
    return {"empresa": await _empresa(), "item": {**c, "fotos": ([c["foto_id"]] if c["foto_id"] else []) + fotos, "descricao": i.get("descricao") or "", "dados": i.get("dados") or {},
                                                   "condominio": (i.get("endereco") or {}).get("condominio")}}


@router.get("/public/site/produto/{pid}")
async def site_produto(pid: str, h: Optional[str] = None, imob: Optional[str] = None):
    await _imob(h, imob)
    l = await db.loteamentos.find_one({**Q_PRODUTO, "id": pid}, {"_id": 0})
    if not l:
        raise HTTPException(404, "Este empreendimento não está mais disponível no site")
    c = await card_produto(l)
    fotos = [a["id"] for a in l.get("arquivos", []) if a.get("pasta") in ("Fotos e vídeos", "Mapa/implantação") and str(a.get("content_type") or a.get("tipo") or "image").startswith("image")]
    if c["foto_id"] in fotos:
        fotos.remove(c["foto_id"])
    return {"empresa": await _empresa(), "item": {**c, "fotos": ([c["foto_id"]] if c["foto_id"] else []) + fotos,
                                                   **{k: l.get(k) for k in ("descricao", "diferenciais", "infraestrutura", "area_total", "lat", "lng")}}}


class ContatoSiteIn(BaseModel):
    nome: str
    whatsapp: str
    mensagem: str = ""
    tipo_item: str = ""
    item_id: str = ""
    lgpd: bool = False
    site: str = ""  # honeypot


@router.post("/public/site/contato")
async def site_contato(body: ContatoSiteIn, h: Optional[str] = None, imob: Optional[str] = None):
    """Formulário do site: vira lead no CRM (origem Site) e devolve o WhatsApp do corretor sorteado ou o número central."""
    from captacao import entrada, cfg, _tel
    from captacao_links import _wa
    await _imob(h, imob)
    if body.site:
        raise HTTPException(400, "Não foi possível enviar")
    tel = _tel(body.whatsapp)
    if not body.nome.strip() or len(tel) < 10:
        raise HTTPException(400, "Informe seu nome e o WhatsApp com DDD")
    if not body.lgpd:
        raise HTTPException(400, "Para continuar, aceite o uso dos seus dados para o atendimento (LGPD)")
    sobre, pid = "", None
    if body.tipo_item == "produto" and body.item_id:
        l = await db.loteamentos.find_one({"id": body.item_id}, {"_id": 0, "id": 1, "nome": 1, "parent_id": 1})
        if l:
            sobre, pid = l["nome"], l.get("parent_id") or l["id"]
    elif body.tipo_item == "imovel" and body.item_id:
        i = await db.imoveis.find_one({"id": body.item_id}, {"_id": 0, "codigo": 1, "titulo": 1, "descricao_curta": 1})
        if i:
            sobre = f"imóvel {i.get('codigo') or ''} – {i.get('descricao_curta') or i.get('titulo') or ''}".strip(" –")
    msg = (f"Olá! Vi no site o {sobre} e quero mais informações." if sobre else "Olá! Vim pelo site e quero mais informações.") + (f"\n{body.mensagem.strip()}" if body.mensagem.strip() else "")
    r = await entrada("site", {"nome": body.nome, "telefone": tel, "mensagem": msg[:2000], **({"produto_id": pid} if pid else {})})
    await db.leads.update_one({"id": r["lead_id"]}, {"$set": {"lgpd_aceite": {"em": iso(), "canal": "Site da imobiliária"}}})
    ld = await db.leads.find_one({"id": r["lead_id"]}, {"_id": 0, "corretor_id": 1, "oferta": 1, "represado": 1, "status": 1})
    cid = None if (ld or {}).get("represado") or (ld or {}).get("status") == "triagem" else (ld or {}).get("corretor_id") or ((ld or {}).get("oferta") or {}).get("corretor_id")
    cor = await db.users.find_one({"id": cid, "active": True}, {"_id": 0, "phone": 1, "name": 1}) if cid else None
    numero = cor["phone"] if cor and cor.get("phone") else (await cfg())["numero_central"] or (await _empresa())["whatsapp"]
    return {"ok": True, "whatsapp": _wa(numero, msg), "corretor": (cor or {}).get("name", "").split(" ")[0] if cor and cor.get("phone") else None}


# ---------- área logada: publicar produto e configurar o site ----------
class PubIn(BaseModel):
    on: bool
    etiqueta: Optional[str] = None  # ex.: Lançamento, Em obras, Pronto para construir


@router.post("/loteamentos/{lid}/site")
async def publicar_produto(lid: str, body: PubIn, user=Depends(require("tabelas.gerenciar"))):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "site": 1, "nome": 1})
    if not l:
        raise HTTPException(404, "Produto não encontrado")
    s = {**(l.get("site") or {}), "on": body.on, "por": user["name"], "em": iso()}
    if body.etiqueta is not None:
        s["etiqueta"] = body.etiqueta.strip()[:30]
    await db.loteamentos.update_one({"id": lid}, {"$set": {"site": s}})
    await audit(user, "produto.site", "loteamento", lid, {"on": body.on})
    return {"ok": True, "site": s}


class DestaqueIn(BaseModel):
    tipo_item: str  # imovel | produto
    id: str
    on: bool


@router.post("/site/destaque")
async def destaque(body: DestaqueIn, user=Depends(get_current_user)):
    """Marca o imóvel ou o produto para aparecer em DESTAQUE no site (topo da página inicial)."""
    if body.tipo_item == "produto":
        if "tabelas.gerenciar" not in (user.get("permissions") or []):
            raise HTTPException(403, "Sem permissão")
        col = db.loteamentos
    elif body.tipo_item == "imovel":
        if "imoveis.ver" not in (user.get("permissions") or []):
            raise HTTPException(403, "Sem permissão")
        from imoveis_terceiros import _imovel
        await _imovel(body.id, user)
        col = db.imoveis
    else:
        raise HTTPException(400, "Tipo inválido")
    x = await col.find_one({"id": body.id}, {"_id": 0, "id": 1, "site": 1})
    if not x:
        raise HTTPException(404, "Não encontrado")
    if body.on and not (x.get("site") or {}).get("on"):
        raise HTTPException(400, "Publique no site antes de colocar em destaque")
    await col.update_one({"id": body.id}, {"$set": {"site.destaque": body.on, "site.destaque_por": user["name"], "site.destaque_em": iso()}})
    await audit(user, "site.destaque", body.tipo_item, body.id, {"on": body.on})
    return {"ok": True}


class SiteCfgIn(BaseModel):
    dominios: list = []
    whatsapp: str = ""
    titulo: str = ""
    sobre: str = ""
    cor: str = ""


@router.get("/config/site")
async def ver_cfg(user=Depends(require("config.gerenciar"))):
    s = await db.settings.find_one({"id": "site"}, {"_id": 0}) or {}
    return {"dominios": s.get("dominios") or [], "whatsapp": s.get("whatsapp") or "", "titulo": s.get("titulo") or "", "sobre": s.get("sobre") or "", "cor": s.get("cor") or "",
            "imobiliaria_id": tenant.atual() or tenant.LUH}


@router.put("/config/site")
async def salvar_cfg(body: SiteCfgIn, user=Depends(require("config.gerenciar"))):
    doms = sorted({_host(d.replace("https://", "").replace("http://", "").split("/")[0]) for d in body.dominios if str(d).strip()})
    tid = tenant.atual() or tenant.LUH
    for d in doms:
        if await db.bruto.settings.find_one({"id": "site", "dominios": d, "imobiliaria_id": {"$ne": tid}}, {"_id": 1}):
            raise HTTPException(400, f"O domínio {d} já está em uso por outra imobiliária")
    await db.settings.update_one({"id": "site"}, {"$set": {"dominios": doms, "whatsapp": body.whatsapp.strip(), "titulo": body.titulo.strip()[:80],
                                                           "sobre": body.sobre.strip()[:3000], "cor": body.cor.strip()[:20]}}, upsert=True)
    await audit(user, "config.site", "settings", "site", {"dominios": doms})
    return {"ok": True, "dominios": doms}


@router.get("/public/site/dominio")
async def e_site(request: Request, h: Optional[str] = None):
    """O front pergunta, ao abrir em '/', se o endereço é o site de uma imobiliária (e não o sistema)."""
    return {"site": bool(await db.bruto.settings.find_one({"id": "site", "dominios": _host(h or request.headers.get("host"))}, {"_id": 1}))}
