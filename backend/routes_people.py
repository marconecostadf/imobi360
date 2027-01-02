import base64
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Response, Request
from pydantic import BaseModel, ConfigDict, field_validator

from core import (db, iso, new_id, get_current_user, require, valid_cpf, valid_cnpj, only_digits, audit, notify,
                  store_file, read_file, visible_owner_ids, ai_extract_json)

router = APIRouter()

DOC_TIPOS = ["RG/CNH", "CPF", "Comprovante de residência", "Certidão de casamento", "Declaração de união estável",
             "Certidão de casamento com averbação", "Certidão de nascimento", "Certidão de óbito do cônjuge", "Comprovante de renda"]
ESTADOS = ["Solteiro(a)", "Casado(a)", "Divorciado(a)", "Viúvo(a)", "União estável"]
EC_DOC = {"Solteiro(a)": ("Certidão de nascimento", ["Certidão de nascimento"]),
          "Casado(a)": ("Certidão de casamento", ["Certidão de casamento"]),
          "União estável": ("Declaração ou escritura de união estável", ["Declaração de união estável"]),
          "Divorciado(a)": ("Certidão de casamento com averbação do divórcio", ["Certidão de casamento com averbação"]),
          "Viúvo(a)": ("Certidão de óbito do cônjuge", ["Certidão de óbito do cônjuge"])}
DOCS_BASE = [{"id": "identidade", "nome": "CNH ou RG", "aceita": ["RG/CNH"], "pessoal": True},
             {"id": "cpf", "nome": "CPF", "aceita": ["CPF"], "pessoal": True},
             {"id": "endereco", "nome": "Comprovante de endereço", "aceita": ["Comprovante de residência"], "pessoal": True},
             {"id": "estado_civil", "nome": "Comprovante de estado civil", "aceita": [], "pessoal": False},
             {"id": "renda", "nome": "Comprovante de renda", "aceita": ["Comprovante de renda"], "pessoal": True}]


def docs_padrao(motor):
    no = lambda i, **k: {"id": i, "necessario": True, "obrigatorio": True, "estados": [], "conjuge": i != "estado_civil", **k}  # noqa: E731
    ec = no("estado_civil", estados=["Casado(a)", "Divorciado(a)", "União estável"]) if motor == "botanico" else no("estado_civil")
    return [no("identidade"), no("cpf"), no("endereco"), ec, {"id": "renda", "necessario": False, "obrigatorio": False, "estados": [], "conjuge": True}]


def docs_exigidos(l):
    """Configuração 'Documentos exigidos' do loteamento (padrão por motor quando não configurado)."""
    base = {d["id"]: d for d in DOCS_BASE}
    out = []
    for c in (l.get("regras") or {}).get("documentos_exigidos") or docs_padrao(l.get("motor")):
        b = base.get(c["id"]) or {"id": c["id"], "nome": c.get("nome") or c["id"], "aceita": [c.get("nome") or c["id"]], "pessoal": True}
        out.append({**b, **c, "nome": c.get("nome") or b["nome"], "aceita": b["aceita"]})
    return out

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
    aceita_promocional: Optional[bool] = None

    @field_validator("aceita_promocional", mode="before")
    @classmethod
    def _consent(cls, v):
        return v in (True, "Sim", "sim", "true", 1) if v not in (None, "") else None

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
    body.nome = (body.nome or "").strip().upper()
    if body.conjuge and body.conjuge.get("nome"):
        body.conjuge["nome"] = body.conjuge["nome"].strip().upper()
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
    if tipo == "ambos":
        f["tipos"] = {"$all": ["cliente", "proprietario"]}
    elif tipo:
        f["tipos"] = tipo
    if q:
        import re as _re
        dig = only_digits(q)
        f["$or"] = [{"nome": {"$regex": _re.escape(q), "$options": "i"}}] + ([{"doc_numero": {"$regex": dig}}, {"telefone": {"$regex": dig}}, {"whatsapp": {"$regex": dig}}] if dig else [])
    items = await db.people.find(f, {"_id": 0, "historico": 0}).collation({"locale": "pt", "strength": 1}).sort("nome", 1).to_list(3000)
    for p in items:
        p["nome"] = (p.get("nome") or "").strip() or p.get("nome_completo") or p.get("razao_social") or "(nome não informado)"
        p["rotulo"] = rotulo_cliente(p)
        p["doc_numero"] = _mask_doc(p.get("doc_numero"))  # LGPD: lista só mascarado; completo ao abrir o registro (acesso registrado)
        if isinstance(p.get("conjuge"), dict) and p["conjuge"].get("cpf"):
            p["conjuge"]["cpf"] = _mask_doc(p["conjuge"]["cpf"])
        p.pop("rg", None)
    return items


def _mask_doc(d):
    d = only_digits(d)
    return f"***.{d[3:6]}.{d[6:9]}-**" if len(d) == 11 else (f"**.***.{d[5:8]}/{d[8:12]}-**" if len(d) == 14 else "")


def _mask_tel(t):
    t = only_digits(t)
    if t.startswith("+"):
        return f"{t[:4]} ****-{t[-4:]}"
    t = t[2:] if t.startswith("55") and len(t) > 11 else t
    return f"({t[:2]}) {t[2]}****-{t[-4:]}" if len(t) >= 10 else ""


def rotulo_cliente(p):
    return " – ".join(x for x in [p.get("nome"), f"CPF {_mask_doc(p.get('doc_numero'))}" if _mask_doc(p.get("doc_numero")) else "", _mask_tel(p.get("whatsapp") or p.get("telefone"))] if x)


async def _loteamentos(p, loteamento_id=None):
    ids = set(p.get("produtos_interesse") or [])
    if loteamento_id:
        ids.add(loteamento_id)
    elif p.get("id"):
        for col in (db.orcamentos, db.reservas):
            ids |= set(await col.distinct("loteamento_id", {"cliente_id": p["id"]}))
        ids |= set(await db.propostas.distinct("loteamento.id", {"cliente_id": p["id"]}))
    ids.discard(None)
    return await db.loteamentos.find({"id": {"$in": list(ids)}}, {"_id": 0, "id": 1, "nome": 1, "motor": 1, "regras.documentos_exigidos": 1}).to_list(50) if ids else []


def montar_checklist(estado_civil, docs, lots):
    """Checklist pela configuração dos produtos (junta exigências de todos). Status: Pendente, Anexado, Dispensado."""
    docs = docs or []
    tipos = {d.get("tipo") for d in docs}
    casal = estado_civil in ("Casado(a)", "União estável")
    reg = {}
    for l in lots:
        for c in docs_exigidos(l):
            if not c.get("necessario") or (c.get("estados") and estado_civil not in c["estados"]):
                continue
            if c["id"] == "estado_civil" and estado_civil not in EC_DOC:
                continue
            r = reg.setdefault(c["id"], {**c, "obrigatorio": False, "conjuge": False, "produtos": []})
            r["obrigatorio"] = r["obrigatorio"] or bool(c.get("obrigatorio"))
            r["conjuge"] = r["conjuge"] or bool(c.get("conjuge"))
            r["produtos"].append(l["nome"])
    rg_cpf = any(d.get("tipo") == "RG/CNH" and ((d.get("dados") or {}).get("cpf") or d.get("traz_cpf", True)) for d in docs)
    itens = []
    for c in reg.values():
        desc, aceita = (EC_DOC[estado_civil] if c["id"] == "estado_civil" else (c["nome"], c["aceita"]))
        alvos = [("", "")] + ([(" (cônjuge)", " – cônjuge/2º proponente")] if casal and c["conjuge"] and c.get("pessoal") else [])
        for suf, rot in alvos:
            ac = [a + suf for a in aceita]
            st = "Anexado" if tipos & set(ac) else ("Dispensado" if c["id"] == "cpf" and not suf and rg_cpf else "Pendente")
            if c["id"] == "cpf" and suf and any(d.get("tipo") == "RG/CNH (cônjuge)" for d in docs):
                st = "Anexado" if st == "Anexado" else "Dispensado"
            itens.append({"id": c["id"] + ("_conjuge" if suf else ""), "item": (c["nome"] if c["id"] != "estado_civil" else "Comprovante de estado civil") + rot,
                          "descricao": desc + rot, "aceita": ac, "necessario": True, "obrigatorio": c["obrigatorio"], "produtos": c["produtos"],
                          "status": st, "ok": st != "Pendente", "condicional": False, "nota": ""})
    return itens


def tipos_documento():
    return DOC_TIPOS + [t + " (cônjuge)" for t in ("RG/CNH", "CPF", "Comprovante de residência", "Comprovante de renda")]


@router.get("/documentos/checklist")
async def checklist_docs(estado_civil: str = "", pessoa_id: str = "", loteamento_id: str = "", produtos: str = "", user=Depends(require("pessoas.ver"))):
    p = await _get_visible(pessoa_id, user) if pessoa_id else {}
    if produtos:
        p = {**p, "produtos_interesse": [x for x in produtos.split(",") if x]}
    ec = estado_civil or p.get("estado_civil", "")
    lots = await _loteamentos(p, loteamento_id or None)
    return {"estado_civil": ec, "produtos": [x["nome"] for x in lots], "itens": montar_checklist(ec, p.get("documentos"), lots), "tipos_documento": tipos_documento()}


@router.get("/people/{pid}")
async def get_person(pid: str, request: Request, user=Depends(require("pessoas.ver"))):
    p = await _get_visible(pid, user)
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "visualizou", "pessoa", pid, f"CPF/RG e dados de {p.get('nome')}", request)
    p["checklist_documentos"] = montar_checklist(p.get("estado_civil"), p.get("documentos"), await _loteamentos(p))
    return p


@router.get("/people-por-doc/{doc}")
async def por_doc(doc: str, user=Depends(require("pessoas.ver"))):
    p = await db.people.find_one({"doc_numero": only_digits(doc)}, {"_id": 0, "id": 1, "nome": 1, "tipos": 1, "owner_id": 1})
    if not p:
        return {"existe": False}
    vis = await db.people.find_one({"id": p["id"], **(await _scope(user))}, {"_id": 0, "id": 1})
    return {"existe": True, "id": p["id"], "nome": p["nome"], "tipos": p.get("tipos") or [], "visivel": bool(vis)}


class PapelIn(BaseModel):
    papel: str
    ativo: bool


@router.post("/people/{pid}/papel")
async def set_papel(pid: str, body: PapelIn, user=Depends(require("pessoas.editar"))):
    if body.papel not in ("cliente", "proprietario"):
        raise HTTPException(400, "Papel inválido")
    p = await db.people.find_one({"id": pid}, {"_id": 0, "tipos": 1, "owner_id": 1, "nome": 1})
    if not p:
        raise HTTPException(404, "Cadastro não encontrado")
    if not await db.people.find_one({"id": pid, **(await _scope(user))}, {"_id": 0, "id": 1}):
        raise HTTPException(403, "Cadastro de outro corretor: peça ao gerente/ADMINISTRADOR para ativar o papel")
    tipos = set(p.get("tipos") or [])
    tipos = tipos | {body.papel} if body.ativo else tipos - {body.papel}
    if not tipos:
        raise HTTPException(400, "Mantenha pelo menos um papel ativo (Cliente ou Proprietário)")
    rot = "Cliente" if body.papel == "cliente" else "Proprietário"
    await db.people.update_one({"id": pid}, {"$set": {"tipos": sorted(tipos)}, "$push": {"historico": {"data": iso(), "tipo": "papel", "descricao": f"{'Ativado' if body.ativo else 'Desativado'} como {rot}", "usuario": user["name"]}}})
    return {"ok": True, "tipos": sorted(tipos)}


def _pix_pessoa(body, doc, cur=None):
    """Dados do Pix do proprietário: titular = o próprio cadastrado, exceto pessoa jurídica ou liberado pelo gerente master."""
    from routes_users import mesmo_nome, MSG_TITULAR
    b = body.bancario if isinstance(getattr(body, "bancario", None), dict) else {}
    if not (b.get("pix") or "").strip():
        return None
    td = only_digits(b.get("pix_titular_doc"))
    if b.get("pix_tipo") == "cpf" and not valid_cpf(only_digits(b["pix"])):
        raise HTTPException(400, "Chave Pix CPF inválida")
    if len(doc) == 14 or (cur or {}).get("pix_liberado"):
        return b
    if (td and td != doc) or (b.get("pix_tipo") == "cpf" and only_digits(b["pix"]) != doc):
        raise HTTPException(400, f"{MSG_TITULAR} (CPF/CNPJ diferente do cadastro)")
    if (b.get("pix_titular") or "").strip() and not mesmo_nome(b["pix_titular"], body.nome):
        raise HTTPException(400, f"{MSG_TITULAR} (nome do titular diferente do cadastro)")
    return b


async def _pix_mudou(pid, nome, antes, depois, user):
    k = lambda b: ((b or {}).get("pix_tipo"), (b or {}).get("pix"), (b or {}).get("pix_titular"), only_digits((b or {}).get("pix_titular_doc")))  # noqa: E731
    if k(antes) == k(depois):
        return
    from routes_users import _pix_mask
    desc = f"Dados do Pix alterados: {(antes or {}).get('pix_tipo') or '-'} {_pix_mask((antes or {}).get('pix') or '')} → {(depois or {}).get('pix_tipo') or '-'} {_pix_mask((depois or {}).get('pix') or '')}"
    await db.people.update_one({"id": pid}, {"$push": {"historico": {"data": iso(), "tipo": "pix", "descricao": desc, "usuario": user["name"]}}})
    await audit(user, "pessoa.pix_alterado", "person", pid, {"descricao": desc})
    await notify("usuario.pix", "Pix de proprietário alterado", f"Pix de {nome} alterado por {user['name']}.", actor_id=user["id"], link=f"/proprietarios/{pid}")


@router.post("/people")
async def create_person(body: PersonIn, request: Request, user=Depends(require("pessoas.editar"))):
    if not getattr(body, "aceite_lgpd", None):
        raise HTTPException(400, "Marque o aceite LGPD: o titular autorizou o uso dos dados para cadastro, negociação e contrato")
    doc = _validate(body)
    _pix_pessoa(body, doc)
    ex = await db.people.find_one({"doc_numero": doc}, {"_id": 0, "id": 1, "tipos": 1, "owner_id": 1, "nome": 1})
    if ex:
        raise HTTPException(409, {"code": "cpf_existente", "message": f"CPF/CNPJ já cadastrado: {ex['nome']}. Abra o cadastro existente e ative o outro papel.",
                                  "id": ex["id"], "nome": ex["nome"], "tipos": ex.get("tipos") or []})
    d = body.model_dump()
    d.pop("checklist_documentos", None)
    d.pop("pix_liberado", None)
    from lgpd_backup import texto_aceite, aceite
    d.pop("aceite_lgpd", None)
    d["lgpd_aceite"] = aceite(request, (await texto_aceite())[0], user["name"])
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
async def update_person(pid: str, body: PersonIn, request: Request, user=Depends(require("pessoas.editar"))):
    cur = await _get_visible(pid, user)
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "alterou", "pessoa", pid, f"dados de {cur.get('nome')}", request)
    doc = _validate(body)
    full = await db.people.find_one({"id": pid}, {"_id": 0, "pix_liberado": 1, "bancario": 1})
    novo_pix = _pix_pessoa(body, doc, full)
    if await db.people.find_one({"doc_numero": doc, "id": {"$ne": pid}}):
        raise HTTPException(400, "CPF/CNPJ já cadastrado em outro registro")
    d = body.model_dump()
    for k in ("id", "documentos", "historico", "created_at", "created_by", "checklist_documentos", "lgpd_aceite", "lgpd_excluido_em", "aceite_lgpd"):
        d.pop(k, None)
    d["doc_numero"] = doc
    d["owner_id"] = body.owner_id if (body.owner_id and user["role"] in ("ADMIN", "GERENTE", "SUPERVISOR")) else cur["owner_id"]
    d.pop("pix_liberado", None)
    await db.people.update_one({"id": pid}, {"$set": d})
    await _pix_mudou(pid, body.nome, (full or {}).get("bancario"), novo_pix or (body.bancario if isinstance(getattr(body, "bancario", None), dict) else {}), user)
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
    await db.people.update_one({"id": pid}, {"$push": {"documentos": item}, "$unset": {"documentacao_pendente": ""}})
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
    await db.people.update_one({"id": pid}, {"$push": {"documentos": item}, "$unset": {"documentacao_pendente": ""}})
    return item


@router.get("/files/{fid}")
async def get_file(fid: str, request: Request, download: bool = False, user=Depends(get_current_user)):
    rec = await db.files.find_one({"id": fid, "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Arquivo não encontrado")
    folder = rec.get("folder", "")
    if folder == "roleta-selfies":  # só pela rota do pedido, para quem decide (roleta_pedidos.ver_selfie)
        raise HTTPException(404, "Arquivo não encontrado")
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
    if folder.startswith(("pessoas/", "leads/", "imoveis-docs/", "imoveis_docs", "autocadastro", "propostas/", "ia-leituras")):
        from lgpd_backup import registrar_acesso
        await registrar_acesso(user, "baixou", "arquivo", fid, f"documento {rec['filename']} ({folder.split('/')[0]})", request)
    return Response(content=data, media_type=ct, headers={"Content-Disposition": disposicao(rec.get("filename") or fid, download)})


def disposicao(nome: str, baixar: bool = False) -> str:
    """Content-Disposition seguro para qualquer nome (acentos, emoji, aspas). baixar=True força o download."""
    from urllib.parse import quote
    nome = str(nome).replace("\r", " ").replace("\n", " ")
    ascii_nome = nome.encode("ascii", "ignore").decode().replace('"', "").replace("\\", "").strip() or "arquivo"
    return f'{"attachment" if baixar else "inline"}; filename="{ascii_nome}"; filename*=UTF-8\'\'{quote(nome, safe="")}'


@router.get("/loteamentos/{lid}/documentos-exigidos")
async def get_docs_exigidos(lid: str, user=Depends(require("loteamentos.ver"))):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1, "motor": 1, "regras.documentos_exigidos": 1})
    if not l:
        raise HTTPException(404, "Loteamento não encontrado")
    return {"itens": docs_exigidos(l), "estados": ESTADOS, "personalizado": bool((l.get("regras") or {}).get("documentos_exigidos"))}


class DocsExigIn(BaseModel):
    itens: list


@router.put("/loteamentos/{lid}/documentos-exigidos")
async def put_docs_exigidos(lid: str, body: DocsExigIn, user=Depends(require("config.gerenciar"))):
    if not await db.loteamentos.find_one({"id": lid}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Loteamento não encontrado")
    base = {d["id"] for d in DOCS_BASE}
    itens = []
    for c in body.itens:
        nome = (c.get("nome") or "").strip()
        cid = c.get("id") or ("doc_" + new_id()[:8])
        if cid not in base and not nome:
            raise HTTPException(400, "Informe o nome do documento")
        est = [e for e in c.get("estados") or [] if e in ESTADOS]
        itens.append({"id": cid, **({"nome": nome} if nome else {}), "necessario": bool(c.get("necessario")), "obrigatorio": bool(c.get("obrigatorio")) and bool(c.get("necessario")),
                      "estados": est, "conjuge": bool(c.get("conjuge"))})
    await db.loteamentos.update_one({"id": lid}, {"$set": {"regras.documentos_exigidos": itens}})
    await audit(user, "loteamento.documentos_exigidos", "loteamento", lid, {"itens": itens})
    return {"ok": True}


@router.get("/people/{pid}/vinculos")
async def vinculos(pid: str, user=Depends(require("pessoas.ver"))):
    await _get_visible(pid, user)
    orc = await db.orcamentos.find({"cliente_id": pid, "excluido": {"$ne": True}}, {"_id": 0, "id": 1, "numero": 1, "loteamento_nome": 1, "quadra": 1, "lote": 1, "status": 1, "created_at": 1, "validade": 1}).sort("created_at", -1).to_list(200)
    prop = await db.propostas.find({"cliente_id": pid}, {"_id": 0, "id": 1, "numero": 1, "status": 1, "created_at": 1, "loteamento.nome": 1, "lote.quadra": 1, "lote.lote": 1}).sort("created_at", -1).to_list(200)
    imv = await db.imoveis.find({"proprietarios.pessoa_id": pid}, {"_id": 0, "id": 1, "codigo": 1, "titulo": 1, "status": 1, "documentos": 1}).to_list(200)
    return {"orcamentos": orc, "propostas": prop, "compras": [p for p in prop if p.get("status") in ("assinada", "aprovada", "concluida")], "imoveis": imv}
