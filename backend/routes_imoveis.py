from calc import num
import asyncio
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Response
from pydantic import BaseModel, ConfigDict

from core import db, now, iso, new_id, get_current_user, require, audit, notify, store_file, read_file, visible_owner_ids, manager_of, logger
from routes_people import ai_read, AI_PROMPTS

router = APIRouter()

DOC_TIPOS = ["Certidão de matrícula", "Certidão de ônus", "Contrato de exclusividade", "Boleto do financiamento"]
COM_VENC = ("Certidão de ônus", "Contrato de exclusividade")


class ImovelIn(BaseModel):
    model_config = ConfigDict(extra="allow")
    titulo: str
    tipo: str
    status: str = "disponivel"
    dados: dict = {}
    endereco: dict = {}
    situacao: dict = {}
    proprietarios: list = []
    comissao: dict = {}
    descricao: str = ""


def _valores(i):
    s = i.get("situacao") if isinstance(i.get("situacao"), dict) else {}
    f = lambda k: num(s.get(k))
    if s.get("tipo") == "agio":
        total = f("valor_agio") + f("saldo_devedor")
    else:
        total = f("valor_venda")
    return total


def _comissao(i, cfg):
    from routes_rodada11b import divisao_do, PARTES
    c = i.get("comissao") if isinstance(i.get("comissao"), dict) else {}
    total_neg = _valores(i)
    base = num(c.get("valor"))
    modo = c.get("modo") or "pct"
    total = total_neg * base / 100 if modo == "pct" else base
    div, pers = divisao_do(i, cfg)
    div = div if isinstance(div, dict) else {}
    partes = [{"key": k, "label": lb, "pct": num(div.get(k)), "pct_venda": round(base * num(div.get(k)) / 100, 4) if modo == "pct" else None,
               "valor": round(total * num(div.get(k)) / 100, 2)} for k, lb in PARTES if num(div.get(k))]
    v = {p["key"]: p["valor"] for p in partes}
    return {"total": round(total, 2), "captador": v.get("captador", 0), "vendedor": v.get("vendedor", 0), "imobiliaria": v.get("imobiliaria", 0), "partes": partes,
            "personalizada": pers, "modo": modo, "base": base,
            "mesmo_corretor": bool(i.get("vendedor_id") and i.get("vendedor_id") == i.get("captador_id")), "valor_negocio": round(total_neg, 2)}


async def _validate(body: ImovelIn):
    if not body.titulo.strip() or not body.tipo.strip():
        raise HTTPException(400, "Informe o título e o tipo do imóvel")
    if body.status not in ("disponivel", "reservado", "vendido", "suspenso", "aguardando_autorizacao"):
        raise HTTPException(400, "Status inválido")
    tot = 0
    props = []
    for p in body.proprietarios:
        pes = await db.people.find_one({"id": p.get("pessoa_id")}, {"_id": 0, "id": 1, "nome": 1})
        if not pes:
            raise HTTPException(400, "Proprietário não encontrado na base de pessoas")
        await db.people.update_one({"id": pes["id"]}, {"$addToSet": {"tipos": "proprietario"}})
        props.append({"pessoa_id": pes["id"], "nome": pes["nome"], "pct": float(p.get("pct") or 0)})
        tot += float(p.get("pct") or 0)
    if props and abs(tot - 100) > 0.01:
        raise HTTPException(400, "A soma dos percentuais dos proprietários deve ser 100%")
    return props


PUB_LABEL = {"pendente": "Aguardando aprovação", "ajuste": "Devolvido para ajuste", "recusado": "Recusado", "aprovado": "Aprovado"}


async def _visible(user):
    if user["role"] == "ADMIN":
        return {}
    ids = await visible_owner_ids(user)
    return {"$or": [{"publicacao": "aprovado"}, {"captador_id": {"$in": ids}}, {"gerente_id": user["id"]}]}


async def _get(iid, user):
    i = await db.imoveis.find_one({"id": iid, **(await _visible(user))}, {"_id": 0})
    if not i:
        raise HTTPException(404, "Imóvel não encontrado")
    return i


def _can_edit(i, user):
    return user["role"] in ("ADMIN", "GERENTE") or i["captador_id"] == user["id"]


@router.get("/imoveis")
async def listar(codigo: Optional[str] = None, tipo: Optional[str] = None, status: Optional[str] = None, publicacao: Optional[str] = None, escopo: Optional[str] = None,
                 user=Depends(require("imoveis.ver"))):
    q = await _visible(user)
    if escopo == "meus":
        q = {"captador_id": user["id"]}
    elif escopo == "aprovar":
        if "imoveis.aprovar" not in user["permissions"]:
            raise HTTPException(403, "Sem permissão para aprovar imóveis")
        q = {**q, "publicacao": "pendente"}
    elif escopo == "carteira":
        q = {**q, "$and": [{"$or": [{"publicacao": "aprovado", "status": {"$in": ["disponivel", "reservado", "vendido"]}}, {"publicacao": {"$ne": "aprovado"}}]}]}
    if codigo:
        import re as _re
        q = {**q, "codigo": {"$regex": _re.escape(codigo.strip()), "$options": "i"}}
    if tipo:
        q["tipo"] = tipo
    if status:
        q["status"] = status
    if publicacao:
        q["publicacao"] = publicacao
    from routes_rodada11b import divisao_cfg
    g = await divisao_cfg()
    items = await db.imoveis.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)
    from imoveis_terceiros import garantir_codigo, enriquecer
    for i in items:
        await garantir_codigo(i)
        enriquecer(i)
        i["valor_negocio"] = _valores(i)
        i["comissao_calc"] = _comissao(i, g)
        i["publicacao_label"] = PUB_LABEL.get(i.get("publicacao"), i.get("publicacao"))
    return items


@router.get("/imoveis/{iid}")
async def detalhe(iid: str, user=Depends(require("imoveis.ver"))):
    i = await _get(iid, user)
    from routes_rodada11b import divisao_cfg
    i["comissao_calc"] = _comissao(i, await divisao_cfg())
    i["pode_editar"] = _can_edit(i, user)
    i["pode_dividir"] = user["role"] in ("ADMIN", "GERENTE")
    i["proprietarios"] = [x for x in (i.get("proprietarios") or []) if isinstance(x, dict)]
    incomp = {p["id"] for p in await db.people.find({"id": {"$in": [x.get("pessoa_id") for x in i["proprietarios"] if x.get("pessoa_id")]}, "cadastro_incompleto": True}, {"_id": 0, "id": 1}).to_list(20)}
    for x in i["proprietarios"]:
        x.setdefault("pessoa_id", "")
        x["pct"] = num(x.get("pct"))
        x["cadastro_incompleto"] = x["pessoa_id"] in incomp
    i["publicacao_label"] = PUB_LABEL.get(i.get("publicacao"), i.get("publicacao"))
    from imoveis_terceiros import garantir_codigo, enriquecer, descricao_sugerida
    await garantir_codigo(i)
    enriquecer(i)
    if not i.get("descricao_curta"):
        f = await db.aval_fichas.find_one({"avaliacao_id": i.get("avaliacao_id")}, {"_id": 0, "dados": 1}) if i.get("avaliacao_id") else None
        i["descricao_sugerida"] = descricao_sugerida(i, f)
    return i


@router.post("/imoveis")
async def criar(body: ImovelIn, user=Depends(require("imoveis.editar"))):
    props = await _validate(body)
    g = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
    d = body.model_dump()
    ger = await manager_of(user["id"])
    d.update(id=new_id(), proprietarios=props, captador_id=user["id"], captador_name=user["name"], vendedor_id=None, fotos=[], documentos=[],
             foto_principal_id=None, publicacao="pendente" if g.get("imovel_requer_aprovacao", True) and user["role"] not in ("ADMIN", "GERENTE") else "aprovado",
             gerente_id=ger["id"] if ger else None, gerente_nome=ger["name"] if ger else None, aprovacao_notificada=True, created_at=iso())
    c = {k: v for k, v in (d.get("comissao") or {}).items() if k in ("modo", "valor")}
    c.setdefault("modo", "pct")
    d["comissao"] = c
    await db.imoveis.insert_one(dict(d))
    await audit(user, "imovel.cadastrado", "imovel", d["id"], {"titulo": d["titulo"]})
    if d["publicacao"] == "pendente":
        await notify("aprovacao.imovel", "Imóvel aguardando aprovação", f"{user['name']} cadastrou {d['titulo']} — publicação pendente" + ("" if ger else " (corretor sem gerente vinculado: enviado ao gerente master)"),
                     user["id"], link=f"/imoveis/{d['id']}")
    else:
        await notify("imovel.cadastrado", "Imóvel cadastrado", f"{user['name']} cadastrou {d['titulo']}", user["id"], link=f"/imoveis/{d['id']}")
    return {"id": d["id"], "publicacao": d["publicacao"]}


@router.put("/imoveis/{iid}")
async def atualizar(iid: str, body: ImovelIn, user=Depends(require("imoveis.editar"))):
    i = await _get(iid, user)
    if not _can_edit(i, user):
        raise HTTPException(403, "Somente o captador ou o gerente podem editar")
    props = await _validate(body)
    d = body.model_dump()
    for k in ("id", "captador_id", "captador_name", "fotos", "documentos", "publicacao", "created_at", "comissao_calc", "pode_editar", "foto_principal_id", "valor_negocio"):
        d.pop(k, None)
    d["proprietarios"] = props
    if i.get("publicacao") in ("recusado", "ajuste") and i["captador_id"] == user["id"]:
        d.update(publicacao="pendente", publicacao_motivo="", reenviado_em=iso())
        await notify("aprovacao.imovel", "Imóvel reenviado para aprovação", f"{user['name']} atualizou {i['titulo']}", user["id"], link=f"/imoveis/{iid}")
    d["comissao"] = {**i.get("comissao", {}), **{k: v for k, v in (d.get("comissao") or {}).items() if k in ("modo", "valor")}}
    d.pop("historico", None)
    if d.get("status") == "vendido" and i["status"] != "vendido":
        from routes_rodada11b import divisao_cfg
        d["divisao_venda"] = {**_comissao({**i, **d}, await divisao_cfg()), "em": iso()}
    await db.imoveis.update_one({"id": iid}, {"$set": d})
    if d.get("status") != i["status"]:
        await audit(user, "imovel.status", "imovel", iid, {"de": i["status"], "para": d.get("status")})
    return {"ok": True}


class DecisaoIn(BaseModel):
    aprovar: Optional[bool] = None
    decisao: Optional[str] = None
    motivo: str = ""


@router.post("/imoveis/{iid}/publicacao")
async def publicar(iid: str, body: DecisaoIn, user=Depends(require("imoveis.aprovar"))):
    i = await _get(iid, user)
    if user["role"] != "ADMIN":
        ids = await visible_owner_ids(user)
        if i.get("gerente_id") != user["id"] and i.get("captador_id") not in ids:
            raise HTTPException(403, "Imóvel de outra equipe")
        if i.get("publicacao") != "pendente":
            raise HTTPException(400, "O imóvel não está aguardando aprovação")
    dec = body.decisao or ("aprovar" if body.aprovar else "recusar")
    st = {"aprovar": "aprovado", "devolver": "ajuste", "recusar": "recusado"}.get(dec)
    if not st:
        raise HTTPException(400, "Decisão inválida")
    if st != "aprovado" and not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo")
    upd = {"publicacao": st, "publicacao_por": user["name"], "publicacao_em": iso(), "publicacao_motivo": body.motivo.strip()}
    if st == "aprovado" and i.get("status") not in ("reservado", "vendido"):
        upd["status"] = "disponivel"
    await db.imoveis.update_one({"id": iid}, {"$set": upd, "$push": {"decisoes": {"decisao": st, "motivo": body.motivo.strip(), "por": user["name"], "em": iso()}}})
    await audit(user, f"imovel.publicacao_{st}", "imovel", iid, {"motivo": body.motivo})
    txt = {"aprovado": "aprovado e publicado na carteira", "ajuste": "devolvido para ajuste", "recusado": "recusado"}[st]
    await notify("aprovacao.imovel", f"Imóvel {txt}", f"{i['titulo']}: {txt} por {user['name']}" + (f" — motivo: {body.motivo.strip()}" if body.motivo.strip() else ""),
                 extra_users=[i["captador_id"]], link=f"/imoveis/{iid}", admins=False)
    return {"ok": True, "publicacao": st}


class TransfIn(BaseModel):
    captador_id: Optional[str] = None
    vendedor_id: Optional[str] = None
    comissao: Optional[dict] = None


@router.post("/imoveis/{iid}/gestao")
async def gestao(iid: str, body: TransfIn, user=Depends(require("imoveis.aprovar"))):
    await _get(iid, user)
    upd = {}
    if body.captador_id:
        u = await db.users.find_one({"id": body.captador_id, "active": True}, {"_id": 0, "id": 1, "name": 1})
        if not u:
            raise HTTPException(400, "Captador inválido")
        upd.update(captador_id=u["id"], captador_name=u["name"])
    if body.vendedor_id is not None:
        u = await db.users.find_one({"id": body.vendedor_id}, {"_id": 0, "id": 1, "name": 1}) if body.vendedor_id else None
        upd.update(vendedor_id=u["id"] if u else None, vendedor_name=u["name"] if u else None)
    await db.imoveis.update_one({"id": iid}, {"$set": upd})
    await audit(user, "imovel.gestao", "imovel", iid, {k: v for k, v in upd.items() if k != "comissao"})
    return {"ok": True}


@router.post("/imoveis/{iid}/fotos")
async def foto(iid: str, file: UploadFile = File(...), user=Depends(require("imoveis.editar"))):
    i = await _get(iid, user)
    if not _can_edit(i, user):
        raise HTTPException(403, "Sem permissão")
    rec = await store_file(await file.read(), file.filename, file.content_type, f"imoveis/{iid}", user["id"], {"public": True})
    upd = {"$push": {"fotos": rec["id"]}}
    if not i.get("foto_principal_id"):
        upd["$set"] = {"foto_principal_id": rec["id"]}
    await db.imoveis.update_one({"id": iid}, upd)
    return {"id": rec["id"]}


@router.put("/imoveis/{iid}/foto-principal/{fid}")
async def principal(iid: str, fid: str, user=Depends(require("imoveis.editar"))):
    i = await _get(iid, user)
    if not _can_edit(i, user) or fid not in i.get("fotos", []):
        raise HTTPException(403, "Sem permissão ou foto inválida")
    await db.imoveis.update_one({"id": iid}, {"$set": {"foto_principal_id": fid}})
    return {"ok": True}


@router.post("/imoveis/{iid}/documentos")
async def documento(iid: str, tipo: str = Form(...), validade: str = Form(""), ler_ia: bool = Form(False), file: UploadFile = File(...), user=Depends(require("imoveis.editar"))):
    i = await _get(iid, user)
    if not _can_edit(i, user):
        raise HTTPException(403, "Sem permissão")
    if tipo not in DOC_TIPOS:
        raise HTTPException(400, "Tipo inválido")
    data = await file.read()
    rec = await store_file(data, file.filename, file.content_type, f"imoveis-docs/{iid}", user["id"], {"tipo": tipo})
    item = {"id": rec["id"], "tipo": tipo, "filename": file.filename, "content_type": file.content_type, "validade": validade or None, "uploaded_at": iso(), "alertado": False}
    await db.imoveis.update_one({"id": iid}, {"$push": {"documentos": item}})
    extraido = None
    if ler_ia and tipo == "Boleto do financiamento":
        extraido = await ai_read(data, file.content_type, AI_PROMPTS["Boleto"])
        await audit(user, "ia.leitura_boleto", "imovel", iid)
    return {"documento": item, "extraido": extraido}


@router.delete("/imoveis/{iid}/documentos/{fid}")
async def del_doc(iid: str, fid: str, user=Depends(require("imoveis.editar"))):
    i = await _get(iid, user)
    if not _can_edit(i, user):
        raise HTTPException(403, "Sem permissão")
    await db.imoveis.update_one({"id": iid}, {"$pull": {"documentos": {"id": fid}}})
    return {"ok": True}


@router.get("/public/imoveis/{iid}")
async def publico(iid: str, c: Optional[str] = None):
    i = await db.imoveis.find_one({"id": iid, "publicacao": "aprovado"}, {"_id": 0, "documentos": 0, "proprietarios": 0, "comissao": 0})
    if not i:
        raise HTTPException(404, "Imóvel não encontrado")
    e = i.get("endereco") or {}
    i["endereco"] = {k: e.get(k) for k in ("bairro", "cidade", "uf", "condominio")}
    cor = await db.users.find_one({"id": c, "active": True}, {"_id": 0, "name": 1, "phone": 1, "creci": 1}) if c else None
    return {"imovel": i, "valor_negocio": _valores(i), "corretor": cor}


async def documentos_job():
    while True:
        try:
            g = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
            lim = (now() + timedelta(days=int(g.get("alerta_documentos_dias", 15)))).date().isoformat()
            async for i in db.imoveis.find({"documentos": {"$elemMatch": {"tipo": {"$in": list(COM_VENC)}, "alertado": False, "validade": {"$ne": None, "$lte": lim}}}}, {"_id": 0}):
                for d in i["documentos"]:
                    if d["tipo"] in COM_VENC and not d.get("alertado") and d.get("validade") and d["validade"] <= lim:
                        await db.imoveis.update_one({"id": i["id"], "documentos.id": d["id"]}, {"$set": {"documentos.$.alertado": True}})
                        await notify("documento.vencendo", "Documento vencendo", f"{d['tipo']} do imóvel {i['titulo']} vence em {d['validade'][8:10]}/{d['validade'][5:7]}/{d['validade'][:4]}",
                                     i["captador_id"], extra_users=[i["captador_id"]], link=f"/imoveis/{i['id']}")
        except Exception as e:
            logger.error(f"documentos_job: {e}")
        await asyncio.sleep(3600)
