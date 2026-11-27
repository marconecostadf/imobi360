"""Materiais da imobiliária: cadastro, retirada com selfie e link, transferência entre corretores, devolução e cadeia de posse (sem prazo/cobrança)."""
import io
import json
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from routes_leads import require_any
from core import db, iso, new_id, notify, audit, require, store_file, read_file, purge_file, nome_marca
from chaves import provedor_enviar, wa_link, _e164, _br

router = APIRouter()
CATEGORIAS = ["sinalização", "equipamentos", "mobiliário de stand", "uniformes", "material gráfico", "brindes", "outros"]
MODELOS = {
    "confirmacao": "Olá, [nome]! Você retirou na [nome da imobiliária]:\n[materiais e quantidades]\nConfirme a retirada no link: [link de confirmação]",
    "transferencia": "Olá, [nome]! [origem] enviou para você:\n[materiais e quantidades]\nConfirme o recebimento no sistema da [nome da imobiliária]: [link de confirmação]",
}
CFG_PADRAO = {"categorias": CATEGORIAS, "selfie_recebimento": False, "cargos": ["SDR"], "modelos": MODELOS}
SIT_R = {"aguardando": "Aguardando confirmação", "confirmada": "Retirada confirmada"}
SIT_T = {"em_transito": "EM TRÂNSITO – aguardando recebimento", "recebida": "Recebida", "recebida_parcial": "Recebida com divergência", "recusada": "Recusada"}
MOV = {"cadastro": "Cadastro", "ajuste": "Ajuste de estoque", "retirada": "Retirada", "retirada_confirmada": "Retirada confirmada", "consumo": "Baixa por consumo",
       "transferencia_enviada": "Transferência enviada", "transferencia_recebida": "Transferência recebida", "transferencia_recusada": "Transferência recusada",
       "divergencia": "Divergência na transferência", "divergencia_resolvida": "Divergência resolvida", "devolucao": "Devolução", "avaria": "Avariado", "perda": "Perdido",
       "correcao": "Observação de correção (Administrador)"}
P = {"_id": 0}


async def cfg():
    d = await db.settings.find_one({"id": "materiais_cfg"}, P) or {}
    out = {**CFG_PADRAO, **{k: v for k, v in d.items() if k in CFG_PADRAO}}
    out["modelos"] = {**MODELOS, **(d.get("modelos") or {})}
    return out


async def responsavel(user):
    return user["role"] in ("ADMIN", "GERENTE_ADM", "GERENTE") or (user["role"] in (await cfg())["cargos"] and "materiais.controle" in user["permissions"])


async def _so_resp(user):
    if not await responsavel(user):
        raise HTTPException(403, "Somente os responsáveis pelo controle de materiais")


async def _resp_ids():
    return [u["id"] async for u in db.users.find({"active": True, "role": {"$in": (await cfg())["cargos"]}}, {"_id": 0, "id": 1})]


def _itens_txt(itens):
    return "\n".join(f"• {i['qtd']} × {i['nome']}" for i in itens)


async def _mov(tipo, material, qtd, user, **kw):
    m = {"id": new_id(), "tipo": tipo, "tipo_rotulo": MOV[tipo], "material_id": material["id"], "material_nome": material["nome"], "categoria": material.get("categoria"),
         "qtd": qtd, "em": iso(), "por": user["name"] if user else "Sistema", "por_id": user["id"] if user else None, **kw}
    await db.mat_movs.insert_one(dict(m))
    return m


async def _estoque(mid, delta, user):
    m = await db.materiais.find_one_and_update({"id": mid}, {"$inc": {"disponivel": delta}}, projection=P, return_document=True)
    if delta < 0 and m.get("estoque_min") and m["disponivel"] < m["estoque_min"]:
        await notify("materiais.estoque_min", "Materiais: abaixo do estoque mínimo", f"{m['nome']}: {m['disponivel']} disponível(is) (mínimo {m['estoque_min']}).",
                     None, extra_users=await _resp_ids(), link="/chaves?tab=mat-painel", admins=False)
    return m


async def _posse(mid, cid, cnome, delta):
    await db.mat_posse.update_one({"material_id": mid, "corretor_id": cid}, {"$inc": {"qtd": delta}, "$set": {"corretor_nome": cnome}}, upsert=True)
    await db.mat_posse.delete_many({"material_id": mid, "corretor_id": cid, "qtd": {"$lte": 0}})


async def _posse_de(cid):
    return {p["material_id"]: p["qtd"] async for p in db.mat_posse.find({"corretor_id": cid, "qtd": {"$gt": 0}}, P)}


async def _mensagem(col, doc, tipo, para, extra):
    texto = (await cfg())["modelos"][tipo]
    ctx = {"[nome]": extra.get("nome", ""), "[materiais e quantidades]": _itens_txt(doc["itens"]), "[link de confirmação]": doc.get("link") or "",
           "[nome da imobiliária]": await nome_marca(), "[origem]": extra.get("origem", "")}
    for k, v in ctx.items():
        texto = texto.replace(k, v)
    auto = await provedor_enviar(para, texto)
    m = {"id": new_id(), "tipo": tipo, "criada_em": iso(), "para": para, "texto": texto, "provedor": "automatico" if auto else "manual", "enviada_em": iso() if auto else None}
    await db[col].update_one({"id": doc["id"]}, {"$push": {"mensagens": m}})
    return m


# ---------------- configuração ----------------
@router.get("/materiais/config")
async def get_cfg(user=Depends(require_any("materiais.retirar", "materiais.controle", "chaves.config"))):
    return {**await cfg(), "responsavel": await responsavel(user)}


@router.put("/materiais/config")
async def put_cfg(body: dict, user=Depends(require("chaves.config"))):
    c = await cfg()
    d = {k: body.get(k, c[k]) for k in CFG_PADRAO}
    d["categorias"] = [str(x).strip()[:60] for x in d["categorias"] if str(x).strip()] or CATEGORIAS
    d["selfie_recebimento"] = bool(d["selfie_recebimento"])
    if not d["cargos"]:
        raise HTTPException(400, "Escolha ao menos um cargo responsável")
    d["modelos"] = {k: str((d["modelos"] or {}).get(k) or MODELOS[k])[:2000] for k in MODELOS}
    await db.settings.update_one({"id": "materiais_cfg"}, {"$set": {**d, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.materiais", "settings", "materiais_cfg", {k: v for k, v in d.items() if k != "modelos"})
    return d


# ---------------- cadastro ----------------
class MaterialIn(BaseModel):
    nome: str
    categoria: str = "outros"
    codigo: str = ""
    foto_id: Optional[str] = None
    local_guarda: str = ""
    qtd_total: int
    valor_unit: Optional[float] = None
    observacoes: str = ""
    tipo: str = "retornavel"
    estoque_min: Optional[int] = None


async def _contagens(ms):
    ids = [m["id"] for m in ms]
    posse, trans, agu = {}, {}, {}
    async for p in db.mat_posse.find({"material_id": {"$in": ids}, "qtd": {"$gt": 0}}, P):
        posse.setdefault(p["material_id"], []).append({"corretor_id": p["corretor_id"], "corretor_nome": p["corretor_nome"], "qtd": p["qtd"]})
    async for t in db.mat_transferencias.find({"situacao": "em_transito"}, P):
        for i in t["itens"]:
            trans[i["material_id"]] = trans.get(i["material_id"], 0) + i["qtd"]
    async for r in db.mat_retiradas.find({"situacao": "aguardando"}, P):
        for i in r["itens"]:
            if i["tipo"] == "retornavel":
                agu[i["material_id"]] = agu.get(i["material_id"], 0) + i["qtd"]
    for m in ms:
        m["com_corretores"] = posse.get(m["id"], [])
        m["em_posse"] = sum(x["qtd"] for x in m["com_corretores"])
        m["em_transito"] = trans.get(m["id"], 0)
        m["aguardando"] = agu.get(m["id"], 0)
        m["baixado_total"] = sum((m.get("baixado") or {}).values())
        m["abaixo_minimo"] = bool(m.get("estoque_min")) and m["disponivel"] < m["estoque_min"]
    return ms


@router.get("/materiais")
async def listar(q: str = "", categoria: str = "", user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    f = {**({"categoria": categoria} if categoria else {})}
    ms = await db.materiais.find(f, P).sort("nome", 1).to_list(5000)
    n = q.strip().lower()
    ms = [m for m in ms if not n or any(n in str(m.get(k) or "").lower() for k in ("nome", "codigo", "categoria"))]
    return await _contagens(ms)


def _valida(b: MaterialIn, c):
    if not b.nome.strip() or b.qtd_total < 0:
        raise HTTPException(400, "Informe o nome e a quantidade total")
    if b.tipo not in ("retornavel", "consumivel"):
        raise HTTPException(400, "Tipo inválido")
    if b.categoria not in c["categorias"]:
        raise HTTPException(400, "Categoria inválida")


@router.post("/materiais")
async def criar(b: MaterialIn, user=Depends(require("materiais.controle"))):
    await _so_resp(user)
    _valida(b, await cfg())
    m = {**b.model_dump(), "nome": b.nome.strip(), "id": new_id(), "disponivel": b.qtd_total, "baixado": {"consumido": 0, "avariado": 0, "perdido": 0},
         "criado_em": iso(), "criado_por": user["name"]}
    await db.materiais.insert_one(dict(m))
    await _mov("cadastro", m, b.qtd_total, user, obs=f"Cadastro com {b.qtd_total} unidade(s)")
    return {k: v for k, v in m.items() if k != "_id"}


@router.put("/materiais/{mid}")
async def editar(mid: str, b: MaterialIn, user=Depends(require("materiais.controle"))):
    await _so_resp(user)
    _valida(b, await cfg())
    m = await db.materiais.find_one({"id": mid}, P)
    if not m:
        raise HTTPException(404, "Material não encontrado")
    delta = b.qtd_total - m["qtd_total"]
    if m["disponivel"] + delta < 0:
        raise HTTPException(400, f"Não dá para reduzir: só {m['disponivel']} unidade(s) estão na imobiliária")
    await db.materiais.update_one({"id": mid}, {"$set": {**b.model_dump(), "nome": b.nome.strip()}, "$inc": {"disponivel": delta}})
    if delta:
        await _mov("ajuste", m, delta, user, obs=f"Quantidade total {m['qtd_total']} → {b.qtd_total}")
    if m.get("foto_id") and m["foto_id"] != b.foto_id:
        await purge_file(m["foto_id"], "foto_material_substituida")
    return await db.materiais.find_one({"id": mid}, P)


@router.delete("/materiais/{mid}")
async def excluir(mid: str, user=Depends(require("materiais.controle"))):
    await _so_resp(user)
    if await db.mat_movs.find_one({"material_id": mid, "tipo": {"$nin": ["cadastro", "ajuste"]}}, {"_id": 1}):
        raise HTTPException(409, "Material com movimentações: o histórico não pode ser apagado")
    m = await db.materiais.find_one_and_delete({"id": mid}, P)
    await db.mat_movs.delete_many({"material_id": mid})
    await purge_file((m or {}).get("foto_id"), "material_excluido")
    await audit(user, "materiais.excluido", "material", mid, {"nome": (m or {}).get("nome")})
    return {"ok": True}


@router.post("/materiais/fotos")
async def foto(file: UploadFile = File(...), user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    data = await file.read()
    if len(data) > 8 * 1024 * 1024 or not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Envie uma imagem de até 8MB")
    return {"id": (await store_file(data, file.filename or "foto.jpg", file.content_type, "materiais", user["id"]))["id"]}


@router.get("/materiais/fotos/{fid}")
async def ver_foto(fid: str, user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    rec, data, ct = await read_file(fid)
    if rec.get("folder") != "materiais":
        raise HTTPException(404, "Foto não encontrada")
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


@router.get("/materiais/pessoas")
async def pessoas(user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    return await db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE", "SDR"]}}, {"_id": 0, "id": 1, "name": 1}).sort("name", 1).to_list(1000)


# ---------------- retirada ----------------
def _ret_out(r):
    return {**{k: v for k, v in r.items() if k not in ("token",)}, "situacao_rotulo": SIT_R[r["situacao"]], "tem_selfie": bool(r.get("selfie_id"))}


@router.post("/materiais/retiradas")
async def retirar(dados: str = Form(...), selfie: UploadFile = File(...), user=Depends(require("materiais.retirar"))):
    try:
        b = json.loads(dados)
    except ValueError:
        raise HTTPException(400, "Dados inválidos")
    if b.get("selfie_origem") != "camera":
        raise HTTPException(400, "A selfie deve ser tirada pela câmera no momento da retirada")
    img = await selfie.read()
    if not img or len(img) > 8 * 1024 * 1024 or not (selfie.content_type or "").startswith("image/"):
        raise HTTPException(400, "Selfie obrigatória (imagem de até 8MB)")
    cid = b.get("corretor_id") or user["id"]
    if cid != user["id"] and not await responsavel(user):
        raise HTTPException(403, "Só o responsável pelo controle escolhe outro corretor")
    cor = await db.users.find_one({"id": cid, "active": True}, P)
    tel = _e164((cor or {}).get("phone"))
    if not cor or not tel:
        raise HTTPException(400, f"{(cor or {}).get('name', 'Corretor')} não tem WhatsApp válido no cadastro")
    pedidos = {}
    for i in b.get("itens") or []:
        q = int(i.get("qtd") or 0)
        if q > 0:
            pedidos[i["material_id"]] = pedidos.get(i["material_id"], 0) + q
    if not pedidos:
        raise HTTPException(400, "Escolha ao menos um material e a quantidade")
    ms = {m["id"]: m for m in await db.materiais.find({"id": {"$in": list(pedidos)}}, P).to_list(500)}
    for mid, q in pedidos.items():
        if mid not in ms or q > ms[mid]["disponivel"]:
            raise HTTPException(400, f"{ms.get(mid, {}).get('nome', 'Material')}: só {ms.get(mid, {}).get('disponivel', 0)} disponível(is) na imobiliária")
    rid, tok = new_id(), new_id().replace("-", "")
    rec = await store_file(img, "selfie.jpg", selfie.content_type, "materiais", user["id"], meta={"selfie": True, "retirada_id": rid})
    from routes_rodada2 import link_com_previa
    itens = [{"material_id": mid, "nome": ms[mid]["nome"], "qtd": q, "tipo": ms[mid]["tipo"]} for mid, q in pedidos.items()]
    evento = str(b.get("local_evento") or "").strip()[:120]
    r = {"id": rid, "itens": itens, "corretor_id": cor["id"], "corretor_nome": cor["name"], "telefone_e164": tel, "local_evento": evento, "selfie_id": rec["id"],
         "situacao": "aguardando", "token": tok, "link": link_com_previa(f"/material/{tok}", "Confirme a retirada de materiais"), "registrado_por_id": user["id"],
         "registrado_por": user["name"], "retirada_em": iso(), "confirmada_em": None, "mensagens": []}
    await db.mat_retiradas.insert_one(dict(r))
    for i in itens:
        m = await _estoque(i["material_id"], -i["qtd"], user)
        kw = {"para_id": cor["id"], "para_nome": cor["name"], "local_evento": evento, "ref_id": rid, "selfie_id": rec["id"]}
        if i["tipo"] == "consumivel":
            await db.materiais.update_one({"id": m["id"]}, {"$inc": {"baixado.consumido": i["qtd"]}})
            await _mov("consumo", m, i["qtd"], user, **kw, obs="Consumível: baixa no estoque na retirada")
        else:
            await _mov("retirada", m, i["qtd"], user, **kw)
    await _mensagem("mat_retiradas", r, "confirmacao", tel, {"nome": cor["name"]})
    await audit(user, "materiais.retirada", "mat_retirada", rid, {"corretor": cor["name"], "itens": len(itens)})
    return _ret_out(await db.mat_retiradas.find_one({"id": rid}, P))


async def _confirmar_retirada(r):
    res = await db.mat_retiradas.update_one({"id": r["id"], "situacao": "aguardando"}, {"$set": {"situacao": "confirmada", "confirmada_em": iso()}})
    if not res.modified_count:
        return
    for i in r["itens"]:
        if i["tipo"] == "retornavel":
            await _posse(i["material_id"], r["corretor_id"], r["corretor_nome"], i["qtd"])
            await _mov("retirada_confirmada", {"id": i["material_id"], "nome": i["nome"]}, i["qtd"], None, para_id=r["corretor_id"], para_nome=r["corretor_nome"],
                       local_evento=r.get("local_evento"), ref_id=r["id"], obs=f"EM POSSE de {r['corretor_nome']}")


@router.get("/materiais/retiradas")
async def listar_retiradas(user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    f = {} if await responsavel(user) else {"$or": [{"corretor_id": user["id"]}, {"registrado_por_id": user["id"]}]}
    return [_ret_out(r) for r in await db.mat_retiradas.find(f, P).sort("retirada_em", -1).to_list(500)]


@router.post("/materiais/{col}/{did}/mensagens/{msg}/abrir")
async def abrir_msg(col: str, did: str, msg: str, user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    c = {"retiradas": "mat_retiradas", "transferencias": "mat_transferencias"}.get(col)
    d = await db[c].find_one({"id": did}, P) if c else None
    if not d or not (await responsavel(user) or user["id"] in (d.get("corretor_id"), d.get("registrado_por_id"), d.get("origem_id"))):
        raise HTTPException(404, "Não encontrado")
    m = next((x for x in d.get("mensagens") or [] if x["id"] == msg), None)
    if not m:
        raise HTTPException(404, "Mensagem não encontrada")
    await db[c].update_one({"id": did, "mensagens.id": msg}, {"$set": {"mensagens.$.enviada_em": iso(), "mensagens.$.enviada_por": user["name"]}})
    return {"url": wa_link(m["para"], m["texto"])}


@router.get("/materiais/retiradas/{rid}/selfie")
async def selfie_ret(rid: str, user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    r = await db.mat_retiradas.find_one({"id": rid}, P)
    if not r or not r.get("selfie_id") or not (await responsavel(user) or user["id"] in (r["corretor_id"], r["registrado_por_id"])):
        raise HTTPException(404, "Selfie não encontrada")
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "visualizou", "selfie", rid, "selfie de retirada de materiais")
    _, data, ct = await read_file(r["selfie_id"])
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


@router.get("/public/materiais/{tok}")
async def pub_get(tok: str):
    r = await db.mat_retiradas.find_one({"token": tok}, P)
    if not r:
        raise HTTPException(404, "Link inválido")
    return {"retirante": r["corretor_nome"], "itens": r["itens"], "local_evento": r.get("local_evento"), "retirada_em": r["retirada_em"], "situacao": r["situacao"],
            "situacao_rotulo": SIT_R[r["situacao"]], "confirmada_em": r.get("confirmada_em"), "imobiliaria": await nome_marca()}


@router.get("/public/materiais/{tok}/selfie")
async def pub_selfie(tok: str):
    r = await db.mat_retiradas.find_one({"token": tok}, P)
    if not r or not r.get("selfie_id") or r["situacao"] != "aguardando":
        raise HTTPException(404, "Selfie indisponível")
    _, data, ct = await read_file(r["selfie_id"])
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


@router.post("/public/materiais/{tok}/confirmar")
async def pub_confirmar(tok: str):
    r = await db.mat_retiradas.find_one({"token": tok}, P)
    if not r:
        raise HTTPException(404, "Link inválido")
    await _confirmar_retirada(r)
    r = await db.mat_retiradas.find_one({"id": r["id"]}, P)
    return {"situacao": r["situacao"], "situacao_rotulo": SIT_R[r["situacao"]], "confirmada_em": r.get("confirmada_em")}


# ---------------- transferência ----------------
class TransfIn(BaseModel):
    destino_id: str
    itens: list[dict]
    origem_id: Optional[str] = None
    motivo: str = ""
    foto_id: Optional[str] = None


def _t_out(t):
    return {**t, "situacao_rotulo": SIT_T[t["situacao"]]}


@router.post("/materiais/transferencias")
async def transferir(b: TransfIn, user=Depends(require("materiais.retirar"))):
    oid = b.origem_id or user["id"]
    if oid != user["id"] and not await responsavel(user):
        raise HTTPException(403, "Você só transfere os materiais que estão com você")
    if b.destino_id == oid:
        raise HTTPException(400, "Escolha outro corretor para receber")
    ori, des = await db.users.find_one({"id": oid}, P), await db.users.find_one({"id": b.destino_id, "active": True}, P)
    if not ori or not des:
        raise HTTPException(400, "Corretor inválido")
    tem = await _posse_de(oid)
    pedidos = {}
    for i in b.itens:
        q = int(i.get("qtd") or 0)
        if q > 0:
            pedidos[i["material_id"]] = pedidos.get(i["material_id"], 0) + q
    if not pedidos:
        raise HTTPException(400, "Escolha ao menos um material e a quantidade")
    ms = {m["id"]: m for m in await db.materiais.find({"id": {"$in": list(pedidos)}}, P).to_list(500)}
    for mid, q in pedidos.items():
        if q > tem.get(mid, 0):
            raise HTTPException(400, f"{ms.get(mid, {}).get('nome', 'Material')}: {ori['name']} tem só {tem.get(mid, 0)} em posse (itens em trânsito não podem ser transferidos de novo)")
    tid = new_id()
    itens = [{"material_id": mid, "nome": ms[mid]["nome"], "qtd": q} for mid, q in pedidos.items()]
    from routes_rodada2 import link_com_previa
    t = {"id": tid, "itens": itens, "origem_id": oid, "origem_nome": ori["name"], "destino_id": des["id"], "destino_nome": des["name"], "motivo": b.motivo.strip()[:300],
         "foto_id": b.foto_id, "situacao": "em_transito", "enviada_em": iso(), "registrado_por_id": user["id"], "registrado_por": user["name"], "mensagens": [],
         "link": link_com_previa(f"/chaves?tab=mat-receber&t={tid}", "Confirme o recebimento de materiais"), "divergencia": None}
    await db.mat_transferencias.insert_one(dict(t))
    for i in itens:
        await _posse(i["material_id"], oid, ori["name"], -i["qtd"])
        await _mov("transferencia_enviada", ms[i["material_id"]], i["qtd"], user, de_id=oid, de_nome=ori["name"], para_id=des["id"], para_nome=des["name"],
                   ref_id=tid, obs=t["motivo"], foto_id=b.foto_id)
    resumo = ", ".join(f"{i['qtd']} × {i['nome']}" for i in itens)
    await notify("materiais.transferencia", f"{ori['name']} enviou para você", f"{ori['name']} enviou para você: {resumo}. Confirme o recebimento ou recuse.",
                 None, extra_users=[des["id"]], link=f"/chaves?tab=mat-receber&t={tid}", admins=False)
    tel = _e164(des.get("phone"))
    if tel:
        await _mensagem("mat_transferencias", t, "transferencia", tel, {"nome": des["name"], "origem": ori["name"]})
    return _t_out(await db.mat_transferencias.find_one({"id": tid}, P))


@router.get("/materiais/transferencias")
async def listar_transf(situacao: str = "", user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    f = {} if await responsavel(user) else {"$or": [{"origem_id": user["id"]}, {"destino_id": user["id"]}]}
    if situacao:
        f["situacao"] = situacao
    return [_t_out(t) for t in await db.mat_transferencias.find(f, P).sort("enviada_em", -1).to_list(500)]


@router.post("/materiais/transferencias/{tid}/receber")
async def receber(tid: str, dados: str = Form("{}"), selfie: Optional[UploadFile] = File(None), user=Depends(require("materiais.retirar"))):
    t = await db.mat_transferencias.find_one({"id": tid}, P)
    if not t or t["destino_id"] != user["id"]:
        raise HTTPException(404, "Transferência não encontrada")
    if t["situacao"] != "em_transito":
        raise HTTPException(409, "Transferência já respondida")
    b = json.loads(dados or "{}")
    sel_id = None
    if (await cfg())["selfie_recebimento"]:
        img = await selfie.read() if selfie else b""
        if not img or b.get("selfie_origem") != "camera":
            raise HTTPException(400, "Selfie obrigatória pela câmera no recebimento")
        sel_id = (await store_file(img, "selfie.jpg", selfie.content_type, "materiais", user["id"], meta={"selfie": True, "transferencia_id": tid}))["id"]
    rec = {x["material_id"]: int(x.get("qtd") or 0) for x in b.get("itens") or []}
    div = []
    for i in t["itens"]:
        q = max(0, min(i["qtd"], rec.get(i["material_id"], i["qtd"])))
        i["recebido"] = q
        m = {"id": i["material_id"], "nome": i["nome"]}
        if q:
            await _posse(i["material_id"], user["id"], user["name"], q)
            await _mov("transferencia_recebida", m, q, user, de_id=t["origem_id"], de_nome=t["origem_nome"], para_id=user["id"], para_nome=user["name"], ref_id=tid, selfie_id=sel_id,
                       obs=f"EM POSSE de {user['name']}")
        if q < i["qtd"]:
            div.append({"material_id": i["material_id"], "nome": i["nome"], "qtd": i["qtd"] - q})
            await _mov("divergencia", m, i["qtd"] - q, user, de_id=t["origem_id"], de_nome=t["origem_nome"], para_id=user["id"], para_nome=user["name"], ref_id=tid,
                       obs=f"Enviado {i['qtd']}, recebido {q}")
    sit = "recebida_parcial" if div else "recebida"
    await db.mat_transferencias.update_one({"id": tid}, {"$set": {"situacao": sit, "itens": t["itens"], "recebida_em": iso(), "selfie_id": sel_id,
                                                                   "divergencia": {"itens": div, "situacao": "pendente"} if div else None}})
    await notify("materiais.recebida", "Materiais recebidos", f"{user['name']} confirmou o recebimento do que você enviou" + (" (com divergência)" if div else "") + ".",
                 None, extra_users=[t["origem_id"]], link="/chaves?tab=mat-transferir", admins=False)
    if div:
        await notify("materiais.divergencia", "Materiais: divergência na transferência", f"{t['origem_nome']} → {user['name']}: " + ", ".join(f"faltaram {d['qtd']} × {d['nome']}" for d in div),
                     None, extra_users=await _resp_ids(), link="/chaves?tab=mat-painel", admins=False)
    return _t_out(await db.mat_transferencias.find_one({"id": tid}, P))


class RecusaIn(BaseModel):
    motivo: str = ""


@router.post("/materiais/transferencias/{tid}/recusar")
async def recusar(tid: str, b: RecusaIn, user=Depends(require("materiais.retirar"))):
    t = await db.mat_transferencias.find_one({"id": tid}, P)
    if not t or t["destino_id"] != user["id"]:
        raise HTTPException(404, "Transferência não encontrada")
    if t["situacao"] != "em_transito":
        raise HTTPException(409, "Transferência já respondida")
    await db.mat_transferencias.update_one({"id": tid}, {"$set": {"situacao": "recusada", "recusada_em": iso(), "motivo_recusa": b.motivo.strip()[:300]}})
    for i in t["itens"]:
        await _posse(i["material_id"], t["origem_id"], t["origem_nome"], i["qtd"])
        await _mov("transferencia_recusada", {"id": i["material_id"], "nome": i["nome"]}, i["qtd"], user, de_id=t["origem_id"], de_nome=t["origem_nome"], para_id=user["id"],
                   para_nome=user["name"], ref_id=tid, obs=f"Recusada: {b.motivo.strip() or 'sem motivo'} – posse volta para {t['origem_nome']}")
    await notify("materiais.recusada", "Transferência de materiais recusada", f"{user['name']} recusou o recebimento" + (f": {b.motivo.strip()}" if b.motivo.strip() else "") + ". Os materiais voltaram para você.",
                 None, extra_users=[t["origem_id"]], link="/chaves?tab=mat-transferir", admins=False)
    return _t_out(await db.mat_transferencias.find_one({"id": tid}, P))


class ResolverIn(BaseModel):
    acao: str
    observacao: str = ""


@router.post("/materiais/transferencias/{tid}/divergencia")
async def resolver(tid: str, b: ResolverIn, user=Depends(require("materiais.controle"))):
    """Responsável analisa: volta para a origem, fica com o destino (encontrado) ou baixa como perdido."""
    await _so_resp(user)
    t = await db.mat_transferencias.find_one({"id": tid}, P)
    if not t or not t.get("divergencia") or t["divergencia"]["situacao"] != "pendente" or b.acao not in ("origem", "destino", "perdido"):
        raise HTTPException(400, "Divergência inválida")
    for d in t["divergencia"]["itens"]:
        m = await db.materiais.find_one({"id": d["material_id"]}, P) or {"id": d["material_id"], "nome": d["nome"]}
        if b.acao == "perdido":
            await db.materiais.update_one({"id": d["material_id"]}, {"$inc": {"baixado.perdido": d["qtd"]}})
            await _mov("perda", m, d["qtd"], user, de_id=t["origem_id"], de_nome=t["origem_nome"], ref_id=tid, valor=(m.get("valor_unit") or 0) * d["qtd"] or None,
                       responsavel_nome=f"{t['origem_nome']} / {t['destino_nome']}", obs=b.observacao)
        else:
            cid, cn = (t["origem_id"], t["origem_nome"]) if b.acao == "origem" else (t["destino_id"], t["destino_nome"])
            await _posse(d["material_id"], cid, cn, d["qtd"])
        await _mov("divergencia_resolvida", m, d["qtd"], user, ref_id=tid, obs={"origem": "Volta para a posse de quem enviou", "destino": "Encontrado: fica com quem recebeu",
                                                                           "perdido": "Baixado como perdido"}[b.acao] + (f" – {b.observacao}" if b.observacao else ""))
    await db.mat_transferencias.update_one({"id": tid}, {"$set": {"divergencia.situacao": "resolvida", "divergencia.acao": b.acao, "divergencia.por": user["name"], "divergencia.em": iso()}})
    return {"ok": True}


# ---------------- devolução ----------------
class DevItem(BaseModel):
    material_id: str
    qtd: int
    estado: str = "bom"
    observacao: str = ""


class DevIn(BaseModel):
    corretor_id: str
    itens: list[DevItem]
    foto_id: Optional[str] = None


@router.post("/materiais/devolucoes")
async def devolver(b: DevIn, user=Depends(require("materiais.controle"))):
    await _so_resp(user)
    cor = await db.users.find_one({"id": b.corretor_id}, P)
    tem = await _posse_de(b.corretor_id)
    itens = [i for i in b.itens if i.qtd > 0]
    if not cor or not itens:
        raise HTTPException(400, "Escolha o corretor e as quantidades devolvidas")
    for i in itens:
        if i.estado not in ("bom", "avariado", "perdido") or i.qtd > tem.get(i.material_id, 0):
            raise HTTPException(400, f"Quantidade acima do que {cor['name']} tem em posse")
    did = new_id()
    for i in itens:
        m = await db.materiais.find_one({"id": i.material_id}, P)
        await _posse(i.material_id, cor["id"], cor["name"], -i.qtd)
        kw = {"de_id": cor["id"], "de_nome": cor["name"], "ref_id": did, "foto_id": b.foto_id, "obs": i.observacao.strip()[:300]}
        if i.estado == "bom":
            await _estoque(i.material_id, i.qtd, user)
            await _mov("devolucao", m, i.qtd, user, estado="Em bom estado", **kw)
        else:
            await db.materiais.update_one({"id": i.material_id}, {"$inc": {f"baixado.{i.estado}": i.qtd}})
            await _mov("avaria" if i.estado == "avariado" else "perda", m, i.qtd, user, estado=i.estado.capitalize(), valor=(m.get("valor_unit") or 0) * i.qtd or None,
                       responsavel_nome=cor["name"], **kw)
    await audit(user, "materiais.devolucao", "material", did, {"corretor": cor["name"], "itens": len(itens)})
    return {"ok": True, "id": did}


# ---------------- painel / posse / histórico ----------------
@router.get("/materiais/posse")
async def posse(corretor_id: str = "", user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    cid = corretor_id or user["id"]
    if cid != user["id"] and not await responsavel(user):
        raise HTTPException(403, "Sem acesso")
    tem = await _posse_de(cid)
    ms = {m["id"]: m for m in await db.materiais.find({"id": {"$in": list(tem)}}, P).to_list(500)}
    return [{"material_id": k, "nome": ms.get(k, {}).get("nome", "?"), "categoria": ms.get(k, {}).get("categoria"), "qtd": q} for k, q in tem.items()]


@router.get("/materiais/painel")
async def painel(user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    resp = await responsavel(user)
    ms = await _contagens(await db.materiais.find({}, P).sort("nome", 1).to_list(5000))
    f = {} if resp else {"$or": [{"origem_id": user["id"]}, {"destino_id": user["id"]}]}
    trans = [_t_out(t) for t in await db.mat_transferencias.find({**f, "situacao": "em_transito"}, P).sort("enviada_em", -1).to_list(500)]
    div = [_t_out(t) for t in await db.mat_transferencias.find({**f, "divergencia.situacao": "pendente"}, P).to_list(500)]
    por_cor = {}
    async for p in db.mat_posse.find({"qtd": {"$gt": 0}, **({} if resp else {"corretor_id": user["id"]})}, P):
        por_cor.setdefault(p["corretor_id"], {"corretor_id": p["corretor_id"], "corretor_nome": p["corretor_nome"], "itens": []})["itens"].append(
            {"material_id": p["material_id"], "nome": next((m["nome"] for m in ms if m["id"] == p["material_id"]), "?"), "qtd": p["qtd"]})
    baixas = await db.mat_movs.find({"tipo": {"$in": ["avaria", "perda"]}}, P).sort("em", -1).to_list(200) if resp else []
    return {"materiais": ms, "por_corretor": sorted(por_cor.values(), key=lambda x: x["corretor_nome"]), "em_transito": trans, "divergencias": div, "baixas": baixas,
            "abaixo_minimo": [m for m in ms if m["abaixo_minimo"]], "responsavel": resp,
            "a_receber": [t for t in trans if t["destino_id"] == user["id"]]}


async def _hist(user, material_id="", categoria="", corretor_id="", tipo="", local_evento="", de="", ate=""):
    f = {}
    if not await responsavel(user):
        corretor_id = user["id"]
    if material_id:
        f["material_id"] = material_id
    if categoria:
        f["categoria"] = categoria
    if corretor_id:
        f["$or"] = [{"de_id": corretor_id}, {"para_id": corretor_id}, {"por_id": corretor_id}]
    if tipo:
        f["tipo"] = tipo
    if local_evento:
        f["local_evento"] = {"$regex": local_evento, "$options": "i"}
    if de or ate:
        f["em"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T99"} if ate else {})}
    return await db.mat_movs.find(f, P).sort("em", -1).to_list(5000)


@router.get("/materiais/historico")
async def historico(material_id: str = "", categoria: str = "", corretor_id: str = "", tipo: str = "", local_evento: str = "", de: str = "", ate: str = "",
                    user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    return {"movimentos": await _hist(user, material_id, categoria, corretor_id, tipo, local_evento, de, ate), "tipos": MOV}


@router.get("/materiais/historico/exportar")
async def exportar(formato: str = "xlsx", material_id: str = "", categoria: str = "", corretor_id: str = "", tipo: str = "", local_evento: str = "", de: str = "", ate: str = "",
                   user=Depends(require_any("materiais.retirar", "materiais.controle"))):
    movs = await _hist(user, material_id, categoria, corretor_id, tipo, local_evento, de, ate)
    cab = ["Data/hora", "Movimentação", "Material", "Qtd", "De", "Para", "Local/evento", "Estado", "Valor", "Usuário", "Observação"]
    linhas = [[_br(m["em"]), m["tipo_rotulo"], m["material_nome"], m["qtd"], m.get("de_nome") or "", m.get("para_nome") or "", m.get("local_evento") or "", m.get("estado") or "",
               f"{m['valor']:.2f}" if m.get("valor") else "", m["por"], m.get("obs") or ""] for m in movs]
    buf = io.BytesIO()
    if formato == "pdf":
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        st = getSampleStyleSheet()
        sm = st["BodyText"].clone("sm", fontSize=7, leading=8)
        t = Table([cab] + [[Paragraph(str(c), sm) for c in ln] for ln in linhas], repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, 0), 7), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=20, rightMargin=20).build([Paragraph(f"Histórico de materiais – {await nome_marca()}", st["Heading3"]), t])
        return Response(buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="historico_materiais.pdf"'})
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Histórico"
    ws.append(cab)
    for ln in linhas:
        ws.append(ln)
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="historico_materiais.xlsx"'})


class CorrecaoIn(BaseModel):
    observacao: str


@router.post("/materiais/historico/{mov_id}/correcao")
async def correcao(mov_id: str, b: CorrecaoIn, user=Depends(require("materiais.controle"))):
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o Administrador inclui observação de correção")
    m = await db.mat_movs.find_one({"id": mov_id}, P)
    if not m or not b.observacao.strip():
        raise HTTPException(400, "Informe a observação")
    return await _mov("correcao", {"id": m["material_id"], "nome": m["material_nome"], "categoria": m.get("categoria")}, 0, user, ref_id=mov_id,
                      obs=f"Correção de \"{m['tipo_rotulo']}\" de {_br(m['em'])}: {b.observacao.strip()[:500]}")
