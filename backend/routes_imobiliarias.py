"""Imobiliárias no Imobi360: cadastro público (a própria imobiliária se cadastra) e área do dono (aprovar/suspender/reativar)."""
import re
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from core import db, iso, new_id, get_current_user, audit, hash_password, send_email, email_template, dono_imobi360, LUH, notify, admin_principal_id, require
from routes_leads import require_any
import tenant

router = APIRouter()
P = {"_id": 0}


class CadastroIn(BaseModel):
    nome: str
    cnpj: str = ""
    email: str
    telefone: str = ""
    cidade: str = ""
    uf: str = ""
    resp_nome: str
    resp_email: str
    resp_whatsapp: str
    senha: str


@router.post("/public/imobiliarias/cadastro")
async def cadastrar(b: CadastroIn, request: Request):
    from core import now
    from datetime import timedelta
    ip = (request.headers.get("x-forwarded-for") or "").split(",")[-1].strip() or (request.client.host if request.client else "")
    ident = f"cad_imob:{ip}"
    att = await db.login_attempts.find_one({"identifier": ident}) or {}
    if att.get("locked_until", "") <= iso():
        att = {}
    if att.get("count", 0) >= 5:
        raise HTTPException(429, "Muitas tentativas. Tente novamente mais tarde.")
    await db.login_attempts.update_one({"identifier": ident}, {"$set": {"count": att.get("count", 0) + 1, "locked_until": att.get("locked_until") or iso(now() + timedelta(hours=1))}}, upsert=True)
    em = b.resp_email.strip().lower()
    if not b.nome.strip() or not b.resp_nome.strip() or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", em) or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", b.email.strip()):
        raise HTTPException(400, "Preencha nome da imobiliária, e-mail e os dados do responsável")
    if len(b.senha) < 8 or not re.search(r"[A-Za-z]", b.senha) or not re.search(r"\d", b.senha):
        raise HTTPException(400, "A senha deve ter ao menos 8 caracteres, com letras e números")
    if await db.bruto.users.find_one({"email": em}):
        raise HTTPException(400, "Este e-mail já tem acesso ao Imobi360")
    tid = new_id()
    im = {"id": tid, "nome": b.nome.strip().upper(), "cnpj": re.sub(r"\D", "", b.cnpj), "email": b.email.strip().lower(), "telefone": b.telefone, "cidade": b.cidade, "uf": b.uf.upper()[:2],
          "responsavel": {"nome": b.resp_nome.strip(), "email": em, "whatsapp": b.resp_whatsapp}, "status": "pendente", "origem": "autocadastro", "created_at": iso(), "historico": []}
    await db.bruto.imobiliarias.insert_one(dict(im))
    await db.bruto.users.insert_one({"id": new_id(), "imobiliaria_id": tid, "name": b.resp_nome.strip().upper(), "email": em, "phone": b.resp_whatsapp, "role": "ADMIN",
                                     "password_hash": hash_password(b.senha), "active": True, "pending": False, "cadastro_completo": True, "must_change_password": False, "created_at": iso()})
    await db.bruto.settings.insert_one({"id": "company", "imobiliaria_id": tid, "razao_social": im["nome"], "cnpj": im["cnpj"], "email": im["email"]})
    tok = tenant.definir(LUH)
    try:
        dono = await admin_principal_id()
        await notify("imobiliaria.cadastro", "Nova imobiliária aguardando aprovação", f"{im['nome']} se cadastrou no Imobi360 ({em}).", None, extra_users=[dono] if dono else [], link="/imobiliarias")
    finally:
        tenant._atual.reset(tok)
    return {"ok": True, "message": "Cadastro recebido! Você receberá um e-mail quando a imobiliária for aprovada."}


async def _dono(user=Depends(get_current_user)):
    if not await dono_imobi360(user):
        raise HTTPException(403, "Somente o dono do Imobi360")
    return user


@router.get("/imobiliarias")
async def listar(user=Depends(_dono)):
    raw = db.bruto
    out = []
    async for i in raw.imobiliarias.find({}, P).sort("created_at", 1):
        i["usuarios"] = await raw.users.count_documents({"imobiliaria_id": i["id"]})
        i["produtos"] = await raw.loteamentos.count_documents({"imobiliaria_id": i["id"]})
        out.append(i)
    return out


class StatusIn(BaseModel):
    status: str
    motivo: str = ""


@router.post("/imobiliarias/{tid}/status")
async def mudar(tid: str, b: StatusIn, user=Depends(_dono)):
    if b.status not in ("ativa", "suspensa"):
        raise HTTPException(400, "Situação inválida")
    if tid == LUH:
        raise HTTPException(400, "A LUH IMÓVEIS é a imobiliária principal e não pode ser suspensa")
    raw = db.bruto
    im = await raw.imobiliarias.find_one({"id": tid}, P)
    if not im:
        raise HTTPException(404, "Imobiliária não encontrada")
    if b.status == "suspensa" and not b.motivo.strip():
        raise HTTPException(400, "Informe o motivo da suspensão")
    acao = "aprovada" if im["status"] == "pendente" and b.status == "ativa" else ("reativada" if b.status == "ativa" else "suspensa")
    await raw.imobiliarias.update_one({"id": tid}, {"$set": {"status": b.status, f"{acao}_em": iso(), f"{acao}_por": user["name"]},
                                                    "$push": {"historico": {"em": iso(), "acao": acao, "por": user["name"], "motivo": b.motivo.strip()}}})
    import server
    if b.status == "ativa":
        tok = tenant.definir(tid)
        try:
            from routes_origens import seed_origens
            await seed_origens()  # padrões da imobiliária nova (origens de lead)
        finally:
            tenant._atual.reset(tok)
        server.iniciar_jobs_imobiliaria(tid)
    else:
        server.parar_jobs_imobiliaria(tid)
        await raw.sessions.update_many({"user_id": {"$in": [u["id"] async for u in raw.users.find({"imobiliaria_id": tid}, {"_id": 0, "id": 1})]}}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "imobiliaria_suspensa"}})
    await audit(user, f"imobiliaria.{acao}", "imobiliaria", tid, {"nome": im["nome"], "motivo": b.motivo.strip()})
    r = im.get("responsavel") or {}
    if r.get("email"):
        import os
        txt = {"aprovada": "Sua imobiliária foi aprovada! Já pode entrar e configurar logo, produtos e usuários.", "reativada": "Sua imobiliária foi reativada no Imobi360.",
               "suspensa": f"Sua imobiliária foi suspensa no Imobi360. Motivo: {b.motivo.strip()}"}[acao]
        try:
            await send_email(to=r["email"], subject=f"Imobi360 – imobiliária {acao}", html=email_template(f"Imobiliária {acao}", [txt], "Entrar", os.environ["APP_PUBLIC_URL"] + "/login"))
        except Exception:
            pass
    return {"ok": True, "status": b.status}


# ---------- Convite de corretores: link próprio de cada imobiliária ----------
async def _convite(tid, novo=False):
    import secrets
    im = await db.bruto.imobiliarias.find_one({"id": tid}, P) or {}
    if novo or not im.get("convite"):
        im["convite"] = secrets.token_urlsafe(9)
        await db.bruto.imobiliarias.update_one({"id": tid}, {"$set": {"convite": im["convite"]}})
    return im


async def _nome(im):
    from core import nome_marca
    return im.get("nome") if im["id"] == LUH else await nome_marca()


def _link_convite(code):
    import os
    return f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/criar-conta?convite={code}"


@router.get("/imobiliaria/convite")
async def meu_convite(user=Depends(require_any("usuarios.gerenciar", "usuarios.aprovar"))):
    im = await _convite(user.get("imobiliaria_id") or LUH)
    return {"codigo": im["convite"], "link": _link_convite(im["convite"]), "nome": await _nome(im)}


@router.post("/imobiliaria/convite/novo")
async def novo_convite(user=Depends(require("usuarios.gerenciar"))):
    im = await _convite(user.get("imobiliaria_id") or LUH, novo=True)
    await audit(user, "imobiliaria.convite_novo", "imobiliaria", im["id"], {})
    return {"codigo": im["convite"], "link": _link_convite(im["convite"]), "nome": await _nome(im)}


async def imobiliaria_do_convite(code):
    if not code:
        return None
    return await db.bruto.imobiliarias.find_one({"convite": code, "status": "ativa"}, {"_id": 0, "id": 1, "nome": 1})


@router.get("/public/convite/{code}")
async def ver_convite(code: str):
    im = await imobiliaria_do_convite(code)
    if not im:
        raise HTTPException(404, "Link de convite inválido ou desativado. Peça um novo link à imobiliária.")
    tenant.definir(im["id"])
    tenant.origem.get()["tid"] = im["id"]
    return {"id": im["id"], "imobiliaria_id": im["id"], "nome": await _nome(im)}
