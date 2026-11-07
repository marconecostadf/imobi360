import base64
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Response
from pydantic import BaseModel, ConfigDict

from core import (db, iso, new_id, get_current_user, require, valid_cpf, valid_cnpj, only_digits, audit, notify,
                  store_file, read_file, visible_owner_ids, ai_extract_json)

router = APIRouter()

DOC_TIPOS = ["RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Declaração de união estável",
             "Certidão de casamento com averbação", "Certidão de nascimento", "Comprovante de renda"]
EC_DOC = {"Casado(a)": ("Certidão de casamento", ["Certidão de casamento"]),
          "União estável": ("Declaração de união estável ou certidão de casamento", ["Declaração de união estável", "Certidão de casamento"]),
          "Divorciado(a)": ("Certidão de casamento com averbação do divórcio", ["Certidão de casamento com averbação"])}
NASC_NOTA = "Exigida para Unique, Vale do Sol e Reserva do Vale (não exigida no Botânico)"

AI_PROMPTS = {
    "RG/CNH": 'Extraia do documento de identidade (RG ou CNH) os campos em JSON: {"nome":"","cpf":"","rg":"","orgao_expedidor":"","data_nascimento":"dd/mm/aaaa","naturalidade_cidade":"","naturalidade_uf":"","sexo":"M|F|"}. Campos ausentes como "".',
    "CPF": 'Extraia em JSON: {"nome":"","cpf":"","data_nascimento":"dd/mm/aaaa"}.',
    "Comprovante de residência": 'Extraia o endereço do comprovante em JSON: {"cep":"","logradouro":"","numero":"","complemento":"","bairro":"","cidade":"","uf":"","titular":""}.',
    "Certidão de casamento": 'Extraia da certidão de casamento em JSON: {"conjuge1_nome":"","conjuge2_nome":"","regime_casamento":"","data_casamento":"dd/mm/aaaa","conjuge2_cpf":"","conjuge2_data_nascimento":"dd/mm/aaaa","conjuge2_naturalidade_cidade":"","conjuge2_naturalidade_uf":""}.',
    "Comprovante de renda": 'Extraia em JSON: {"nome":"","empregador":"","profissao":"","renda_mensal":0}.',
    "Boleto": 'Extraia do boleto em JSON: {"valor":0,"vencimento":"dd/mm/aaaa","credor":"","pagador":""}.',
}


class PersonIn(BaseModel):
    model_config = ConfigDict(extra="allow")
    nome: str
    doc_numero: str
    tipos: list = ["cliente"]
    estado_civil: Optional[str] = ""
    conjuge: Optional[dict] = None
    endereco: Optional[dict] = None
    owner_id: Optional[str] = None


async def _scope(user):
    ids = await visible_owner_ids(user)
    return {} if ids is None else {"owner_id": {"$in": ids}}


async def _get_visible(pid, user):
    p = await db.people.find_one({"id": pid, **(await _scope(user))}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Cadastro não encontrado")
    return p


def _validate(body: PersonIn):
    doc = only_digits(body.doc_numero)
    if len(doc) == 11 and not valid_cpf(doc):
        raise HTTPException(400, "CPF inválido")
    if len(doc) == 14 and not valid_cnpj(doc):
        raise HTTPException(400, "CNPJ inválido")
    if len(doc) not in (11, 14):
        raise HTTPException(400, "Informe um CPF ou CNPJ válido")
    if not body.tipos:
        raise HTTPException(400, "Marque Cliente e/ou Proprietário")
    if body.estado_civil in ("Casado(a)", "União estável"):
        c = body.conjuge or {}
        falt = [k for k, lbl in (("nome", "nome"), ("cpf", "CPF"), ("regime_casamento", "regime de casamento")) if not c.get(k)]
        if falt:
            raise HTTPException(400, "Estado civil exige dados do cônjuge/2º proponente: " + ", ".join(falt))
        if not valid_cpf(c.get("cpf")):
            raise HTTPException(400, "CPF do cônjuge inválido")
    return doc


@router.get("/people")
async def list_people(tipo: Optional[str] = None, q: Optional[str] = None, user=Depends(require("pessoas.ver"))):
    f = await _scope(user)
    if tipo:
        f["tipos"] = tipo
    if q:
        f["$or"] = [{"nome": {"$regex": q, "$options": "i"}}, {"doc_numero": {"$regex": only_digits(q) or q}}]
    return await db.people.find(f, {"_id": 0, "historico": 0}).sort("nome", 1).to_list(3000)


async def _motores(pid, loteamento_id=None):
    ids = {loteamento_id} if loteamento_id else set()
    if pid and not loteamento_id:
        for col in (db.orcamentos, db.reservas):
            ids |= set(await col.distinct("loteamento_id", {"cliente_id": pid}))
        ids |= set(await db.propostas.distinct("loteamento.id", {"cliente_id": pid}))
    ids.discard(None)
    return set(await db.loteamentos.distinct("motor", {"id": {"$in": list(ids)}})) if ids else set()


def montar_checklist(estado_civil, docs, motores):
    tipos = {d.get("tipo") for d in docs or []}
    itens = [{"item": t, "descricao": t, "aceita": [t], "condicional": False, "nota": ""} for t in ("RG/CNH", "CPF", "Comprovante de residência", "Comprovante de renda")]
    if estado_civil in EC_DOC:
        desc, aceita = EC_DOC[estado_civil]
        itens.append({"item": "Comprovante de estado civil", "descricao": desc, "aceita": aceita, "condicional": False, "nota": ""})
    elif estado_civil == "Solteiro(a)" and (not motores or motores - {"botanico"}):
        itens.append({"item": "Comprovante de estado civil", "descricao": "Certidão de nascimento", "aceita": ["Certidão de nascimento"],
                      "condicional": not motores, "nota": NASC_NOTA if not motores else ""})
    for i in itens:
        i["ok"] = bool(tipos & set(i["aceita"]))
    return itens


@router.get("/documentos/checklist")
async def checklist_docs(estado_civil: str = "", pessoa_id: str = "", loteamento_id: str = "", user=Depends(require("pessoas.ver"))):
    p = await _get_visible(pessoa_id, user) if pessoa_id else {}
    ec = estado_civil or p.get("estado_civil", "")
    motores = await _motores(pessoa_id, loteamento_id or None)
    return {"estado_civil": ec, "motores": sorted(motores), "itens": montar_checklist(ec, p.get("documentos"), motores)}


@router.get("/people/{pid}")
async def get_person(pid: str, user=Depends(require("pessoas.ver"))):
    p = await _get_visible(pid, user)
    p["checklist_documentos"] = montar_checklist(p.get("estado_civil"), p.get("documentos"), await _motores(pid))
    return p


@router.post("/people")
async def create_person(body: PersonIn, user=Depends(require("pessoas.editar"))):
    doc = _validate(body)
    ex = await db.people.find_one({"doc_numero": doc}, {"_id": 0, "id": 1, "tipos": 1, "owner_id": 1})
    if ex:
        raise HTTPException(400, "CPF/CNPJ já cadastrado na base de pessoas" + (" (pode marcar o cadastro existente como Cliente/Proprietário)" if ex else ""))
    d = body.model_dump()
    d.pop("checklist_documentos", None)
    d.update(id=new_id(), doc_numero=doc, owner_id=body.owner_id if (body.owner_id and user["role"] in ("ADMIN", "GERENTE", "SUPERVISOR")) else user["id"],
             created_by=user["id"], created_at=iso(), documentos=[], historico=[{"data": iso(), "tipo": "cadastro", "descricao": "Cadastro criado", "usuario": user["name"]}],
             funil=d.get("funil") or "Novo")
    await db.people.insert_one(dict(d))
    await audit(user, "pessoa.criada", "person", d["id"], {"nome": d["nome"]})
    if d.get("lead_id"):
        from routes_leads import converter_lead
        await converter_lead(d["lead_id"], d["id"], user)
    if "cliente" in d["tipos"]:
        await notify("cliente.cadastrado", "Cliente cadastrado", f"{user['name']} cadastrou {d['nome']}", user["id"], link=f"/clientes/{d['id']}")
    return {"id": d["id"]}


@router.put("/people/{pid}")
async def update_person(pid: str, body: PersonIn, user=Depends(require("pessoas.editar"))):
    cur = await _get_visible(pid, user)
    doc = _validate(body)
    if await db.people.find_one({"doc_numero": doc, "id": {"$ne": pid}}):
        raise HTTPException(400, "CPF/CNPJ já cadastrado em outro registro")
    d = body.model_dump()
    for k in ("id", "documentos", "historico", "created_at", "created_by", "checklist_documentos"):
        d.pop(k, None)
    d["doc_numero"] = doc
    d["owner_id"] = body.owner_id if (body.owner_id and user["role"] in ("ADMIN", "GERENTE", "SUPERVISOR")) else cur["owner_id"]
    await db.people.update_one({"id": pid}, {"$set": d})
    return {"ok": True}


class HistIn(BaseModel):
    tipo: str
    descricao: str


@router.post("/people/{pid}/historico")
async def add_hist(pid: str, body: HistIn, user=Depends(get_current_user)):
    await _get_visible(pid, user)
    await db.people.update_one({"id": pid}, {"$push": {"historico": {"data": iso(), "tipo": body.tipo, "descricao": body.descricao, "usuario": user["name"]}}})
    return {"ok": True}


@router.post("/people/{pid}/documentos")
async def upload_doc(pid: str, tipo: str = Form(...), file: UploadFile = File(...), user=Depends(require("pessoas.editar"))):
    await _get_visible(pid, user)
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(400, "Arquivo deve ter até 15MB")
    rec = await store_file(data, file.filename, file.content_type, f"pessoas/{pid}", user["id"], {"tipo": tipo})
    item = {"id": rec["id"], "tipo": tipo, "filename": file.filename, "content_type": file.content_type, "uploaded_at": iso()}
    await db.people.update_one({"id": pid}, {"$push": {"documentos": item}})
    return item


@router.delete("/people/{pid}/documentos/{fid}")
async def del_doc(pid: str, fid: str, user=Depends(require("pessoas.editar"))):
    await _get_visible(pid, user)
    await db.people.update_one({"id": pid}, {"$pull": {"documentos": {"id": fid}}})
    await db.files.update_one({"id": fid}, {"$set": {"is_deleted": True}})
    return {"ok": True}


def _pdf_text(data):
    from pypdf import PdfReader
    try:
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return ""


async def ai_read(data, content_type, prompt):
    if (content_type or "").startswith("image/"):
        return await ai_extract_json(prompt, image_b64=base64.b64encode(data).decode())
    if content_type == "application/pdf":
        txt = _pdf_text(data)
        if len(txt.strip()) > 50:
            return await ai_extract_json(prompt, text=txt[:120000])
        return await ai_extract_json(prompt, pdf_b64=base64.b64encode(data).decode())
    raise HTTPException(400, "Envie uma imagem (JPG/PNG/WEBP) ou PDF")


@router.post("/ai/ler-documento")
async def ai_document(tipo: str = Form(...), file: UploadFile = File(...), user=Depends(require("pessoas.ia"))):
    if tipo not in AI_PROMPTS:
        raise HTTPException(400, "Tipo de documento inválido")
    data = await file.read()
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(400, "Arquivo deve ter até 15MB")
    rec = await store_file(data, file.filename, file.content_type, "ia-leituras", user["id"], {"tipo": tipo})
    extracted = await ai_read(data, file.content_type, AI_PROMPTS[tipo])
    await audit(user, "ia.leitura_documento", "file", rec["id"], {"tipo": tipo})
    return {"file_id": rec["id"], "tipo": tipo, "dados": extracted, "content_type": file.content_type, "filename": file.filename}


class AttachIn(BaseModel):
    file_id: str
    tipo: str
    filename: str = ""
    content_type: str = ""


@router.post("/people/{pid}/documentos/anexar")
async def attach_doc(pid: str, body: AttachIn, user=Depends(require("pessoas.editar"))):
    await _get_visible(pid, user)
    item = {"id": body.file_id, "tipo": body.tipo, "filename": body.filename, "content_type": body.content_type, "uploaded_at": iso()}
    await db.people.update_one({"id": pid}, {"$push": {"documentos": item}})
    return item


@router.get("/files/{fid}")
async def get_file(fid: str, user=Depends(get_current_user)):
    rec = await db.files.find_one({"id": fid, "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Arquivo não encontrado")
    folder = rec.get("folder", "")
    if user["role"] != "ADMIN":
        if folder.startswith("pessoas/"):
            await _get_visible(folder.split("/", 1)[1], user)
        elif folder.startswith("leads/"):
            from routes_leads import get_lead
            await get_lead(folder.split("/", 1)[1], user)
        elif folder == "leads-tmp" and rec.get("owner_id") != user["id"]:
            raise HTTPException(404, "Arquivo não encontrado")
        elif folder == "ia-leituras":
            ids = await visible_owner_ids(user)
            if rec.get("owner_id") not in ids:
                raise HTTPException(404, "Arquivo não encontrado")
        elif folder.startswith("imoveis-docs/") and "imoveis.ver" not in user["permissions"]:
            raise HTTPException(404, "Arquivo não encontrado")
        elif folder.startswith("propostas/") and "propostas.emitir" not in user["permissions"]:
            raise HTTPException(404, "Arquivo não encontrado")
        elif folder.startswith("tabelas/") and "loteamentos.ver" not in user["permissions"]:
            raise HTTPException(404, "Arquivo não encontrado")
    rec, data, ct = await read_file(fid)
    return Response(content=data, media_type=ct, headers={"Content-Disposition": f'inline; filename="{rec["filename"]}"'})
