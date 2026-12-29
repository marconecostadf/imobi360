import os
import re
import secrets
import string
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File
from pydantic import BaseModel

from core import (nome_guerra, nome_marca, nome_da, db, now, iso, new_id, hash_password, verify_password, create_token, get_current_user, require,
                  valid_cpf, only_digits, audit, notify, send_email, email_template, store_file, role_perms,
                  visible_owner_ids, ROLES, revoke_sessions, issue_session)

router = APIRouter()

USER_PUBLIC = {"_id": 0, "password_hash": 0}


class LoginIn(BaseModel):
    email: str
    password: str
    manter: Optional[bool] = False
    forcar: Optional[bool] = False


class ChangePwIn(BaseModel):
    current_password: Optional[str] = None
    new_password: str


class FirstAccessIn(BaseModel):
    token: str
    new_password: str


class UserIn(BaseModel):
    name: str
    cpf: str
    creci: Optional[str] = ""
    phone: str
    email: str
    birth_date: Optional[str] = ""
    region: Optional[str] = ""
    role: str
    superior_id: Optional[str] = None
    active: bool = True
    photo_id: Optional[str] = None
    genero: Optional[str] = None
    nome_guerra: Optional[str] = None


def _check_pw(pw):
    if len(pw) < 8 or not any(c.isdigit() for c in pw) or not any(c.isalpha() for c in pw):
        raise HTTPException(400, "A senha deve ter ao menos 8 caracteres, com letras e números.")


@router.post("/auth/login")
async def login(body: LoginIn, request: Request):
    email = body.email.strip().lower()
    ident = f"login:{email}"
    att = await db.login_attempts.find_one({"identifier": ident})
    if att and att.get("count", 0) >= 5:
        if att.get("locked_until", "") > iso():
            raise HTTPException(429, "Muitas tentativas. Tente novamente em 15 minutos.")
        await db.login_attempts.delete_one({"identifier": ident})
        att = None
    user = await db.users.find_one({"email": email}, {"_id": 0})
    if user and user.get("teste"):
        import tenant as _tn
        _tn.modo_teste.set(True)  # login de usuário TESTE: o que for gravado nasce TESTE e não avisa usuários reais
        _tn.ver_teste.set(True)
    tmp_ok = bool(user and user.get("temp_password_hash") and user.get("temp_expires", "") > iso()
                  and verify_password(body.password, user["temp_password_hash"]))
    if tmp_ok:
        await db.users.update_one({"id": user["id"]}, {"$set": {"password_hash": user["temp_password_hash"], "must_change_password": True},
                                                       "$unset": {"temp_password_hash": "", "temp_expires": ""}})
        await revoke_sessions(user["id"], "senha_provisoria_usada")
        user["must_change_password"] = True
    elif not user or not verify_password(body.password, user.get("password_hash", "")):
        cnt = (att or {}).get("count", 0) + 1
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {"count": cnt, "locked_until": iso(now() + timedelta(minutes=15))}}, upsert=True)
        raise HTTPException(401, "E-mail ou senha inválidos")
    if not user.get("active", True):
        if user.get("pending"):
            raise HTTPException(403, "Seu cadastro está aguardando aprovação do gerente master.")
        if user.get("recusado"):
            raise HTTPException(403, f"Seu pedido de cadastro foi recusado. Procure a {await nome_da(user.get('imobiliaria_id'))}.")
        raise HTTPException(403, "Usuário inativo. Procure o administrador.")
    if not tmp_ok and user.get("must_change_password") and user.get("temp_access_expires") and user["temp_access_expires"] < iso():
        raise HTTPException(403, "Senha provisória expirada. Peça ao seu gerente um novo acesso.")
    await db.login_attempts.delete_one({"identifier": ident})
    return await issue_session(user, bool(body.manter), request, forcar=bool(body.forcar))


@router.get("/auth/me")
async def me(user=Depends(get_current_user)):
    from core import dono_imobi360
    from core import LUH
    from core import nome_da
    return {**user, "dono_imobi360": await dono_imobi360(user), "imobiliaria_nome": await nome_da(user.get("imobiliaria_id"))}


@router.post("/auth/change-password")
async def change_password(body: ChangePwIn, request: Request, user=Depends(get_current_user)):
    full = await db.users.find_one({"id": user["id"]})
    if not user.get("must_change_password") and not verify_password(body.current_password or "", full["password_hash"]):
        raise HTTPException(400, "Senha atual incorreta")
    if user.get("must_change_password") and body.current_password and not verify_password(body.current_password, full["password_hash"]):
        raise HTTPException(400, "Senha provisória incorreta")
    _check_pw(body.new_password)
    if verify_password(body.new_password, full["password_hash"]):
        raise HTTPException(400, "A nova senha deve ser diferente da atual")
    await db.users.update_one({"id": user["id"]}, {"$set": {"password_hash": hash_password(body.new_password), "must_change_password": False}, "$unset": {"temp_access_expires": ""}})
    sid = getattr(request.state, "sid", None)
    await db.sessions.update_many({"user_id": user["id"], "revoked": False, "id": {"$ne": sid}}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "senha_alterada"}})
    return {"ok": True}


@router.post("/auth/first-access")
async def first_access(body: FirstAccessIn):
    t = await db.password_tokens.find_one({"token": body.token, "used": False}, {"_id": 0})
    if not t or t["expires_at"] < iso():
        raise HTTPException(400, "Link inválido ou expirado. Solicite um novo ao administrador.")
    _check_pw(body.new_password)
    await db.users.update_one({"id": t["user_id"]}, {"$set": {"password_hash": hash_password(body.new_password), "must_change_password": False}})
    await db.password_tokens.update_one({"token": body.token}, {"$set": {"used": True}})
    await revoke_sessions(t["user_id"], "senha_definida")
    return {"ok": True}


async def _temp_exp():
    from routes_sdr import estrutura
    return iso(now() + timedelta(hours=int((await estrutura())["senha_provisoria_h"])))


async def _issue_access(user_id, email, name):
    temp = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(6)) + "@" + str(secrets.randbelow(90) + 10)
    await db.users.update_one({"id": user_id}, {"$set": {"password_hash": hash_password(temp), "must_change_password": True, "temp_access_expires": await _temp_exp()}})
    await revoke_sessions(user_id, "senha_redefinida")
    token = secrets.token_urlsafe(32)
    await db.password_tokens.insert_one({"token": token, "user_id": user_id, "used": False, "expires_at": iso(now() + timedelta(hours=72))})
    url = f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/primeiro-acesso?token={token}"
    html = email_template("Seu acesso à Imobi360", [
        f"Olá, {name.split()[0]}! Seu acesso à Imobi360 da {await nome_marca()} foi criado.",
        f"Seu login é o seu e-mail: <strong>{email}</strong>.",
        "Clique no botão abaixo para definir sua senha (link válido por 72 horas). Você também pode entrar com a senha provisória entregue pelo administrador; a troca será exigida no primeiro acesso."],
        "Definir minha senha", url)
    ok, _ = await send_email(to=email, subject=f"Acesso à Imobi360 - {await nome_marca()}", html=html)
    return temp, ok


async def _validate_user(body: UserIn, uid=None):
    if body.role not in ROLES:
        raise HTTPException(400, "Perfil inválido")
    if not valid_cpf(body.cpf):
        raise HTTPException(400, "CPF inválido")
    cpf = only_digits(body.cpf)
    q = {"id": {"$ne": uid}} if uid else {}
    from contas_vinculadas import checar
    aviso = await checar(cpf, body.phone, body.email.strip().lower(), body.role, uid)
    if body.creci and await db.users.find_one({**q, "creci": body.creci.strip().upper(), "excluido": {"$ne": True}}):
        raise HTTPException(400, "CRECI já cadastrado para outro usuário")
    if await db.users.find_one({**q, "email": body.email.strip().lower()}):
        raise HTTPException(400, "E-mail já cadastrado")
    if body.superior_id == uid and uid:
        raise HTTPException(400, "O usuário não pode ser superior de si mesmo")
    if body.genero not in (None, "", "M", "F", "N"):
        raise HTTPException(400, "Gênero inválido")
    d = body.model_dump()
    d["genero"] = body.genero or None
    d.update(cpf=cpf, email=body.email.strip().lower(), creci=(body.creci or "").strip().upper(), phone=only_digits(body.phone))
    d["_aviso"] = aviso
    return d


@router.get("/users")
async def list_users(user=Depends(get_current_user)):
    ids = await visible_owner_ids(user)
    q = {} if ids is None or "usuarios.gerenciar" in user["permissions"] else {"id": {"$in": ids}}
    us = await db.users.find({**q, "excluido": {"$ne": True}}, {**USER_PUBLIC, "cadastro_rascunho": 0, "temp_password_hash": 0}).sort("name", 1).to_list(2000)
    from core import cadastro_faltando, minimos_faltando
    for u in us:
        if u.get("pending"):
            u["faltando"], u["minimos"] = cadastro_faltando(u), minimos_faltando(u)
    return us


@router.get("/users/options")
async def user_options(role: Optional[str] = None, user=Depends(get_current_user)):
    return await db.users.find({"pending": {"$ne": True}, "excluido": {"$ne": True}, **({"role": role, "active": True} if role else {})}, {"_id": 0, "id": 1, "name": 1, "role": 1, "active": 1, "superior_id": 1}).sort("name", 1).to_list(2000)


@router.post("/users")
async def create_user(body: UserIn, user=Depends(require("usuarios.gerenciar"))):
    d = await _validate_user(body)
    aviso = d.pop("_aviso")
    d["nome_guerra"] = (body.nome_guerra or "").strip() or await nome_guerra(None, d["name"])
    d.update(id=new_id(), created_at=iso(), must_change_password=True, password_hash="", pending=True, cadastro_completo=False, criado_por=user["id"])
    await db.users.insert_one(dict(d))
    temp, sent = await _issue_access(d["id"], d["email"], d["name"])
    await audit(user, "usuario.criado", "user", d["id"], {"email": d["email"], "role": d["role"]})
    return {"id": d["id"], "temp_password": temp, "email_sent": sent, "aviso_vinculo": aviso}


@router.put("/users/{uid}")
async def update_user(uid: str, body: UserIn, user=Depends(require("usuarios.gerenciar"))):
    if not await db.users.find_one({"id": uid, "excluido": {"$ne": True}}):
        raise HTTPException(404, "Usuário não encontrado")
    d = await _validate_user(body, uid)
    aviso = d.pop("_aviso")
    if body.nome_guerra is not None:
        d["nome_guerra"] = body.nome_guerra.strip()
    await db.users.update_one({"id": uid}, {"$set": d})
    if not d["active"]:
        await revoke_sessions(uid, "usuario_desativado")
        import escala_ofertas
        await escala_ofertas.limpar(user)
    await audit(user, "usuario.atualizado", "user", uid, {"active": d["active"], "role": d["role"]})
    return {"ok": True, "aviso_vinculo": aviso}


async def _issue_temp(user_id):
    temp = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(6)) + "@" + str(secrets.randbelow(90) + 10)
    await db.users.update_one({"id": user_id}, {"$set": {"password_hash": hash_password(temp), "must_change_password": True, "temp_access_expires": await _temp_exp()}})
    await db.password_tokens.update_many({"user_id": user_id, "used": False}, {"$set": {"used": True}})
    await revoke_sessions(user_id, "senha_redefinida")
    return temp


class ForgotIn(BaseModel):
    email: str
    birth_date: str


@router.post("/auth/forgot")
async def forgot(body: ForgotIn):
    from calc import parse_date
    email = body.email.strip().lower()
    ident = f"forgot:{email}"
    att = await db.login_attempts.find_one({"identifier": ident})
    if att and att.get("count", 0) >= 5 and att.get("locked_until", "") > iso():
        raise HTTPException(429, "Muitas tentativas. Tente novamente em 15 minutos.")
    u = await db.users.find_one({"email": email, "active": True}, {"_id": 0})
    bd = parse_date(body.birth_date)
    if not u or not bd or parse_date(u.get("birth_date")) != bd:
        cnt = (att or {}).get("count", 0) + 1
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {"count": cnt, "locked_until": iso(now() + timedelta(minutes=15))}}, upsert=True)
        raise HTTPException(400, "Os dados não conferem. Verifique o e-mail e a data de nascimento ou procure seu gerente.")
    await db.login_attempts.delete_one({"identifier": ident})
    temp = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(6)) + "@" + str(secrets.randbelow(90) + 10)
    await db.users.update_one({"id": u["id"]}, {"$set": {"temp_password_hash": hash_password(temp), "temp_expires": iso(now() + timedelta(hours=24))}})
    html = email_template("Senha provisória", [f"Olá, {u['name'].split()[0]}! Recebemos um pedido de nova senha.",
                          f"Sua senha provisória é: <strong>{temp}</strong>", "Ao entrar, o sistema pedirá que você crie uma nova senha imediatamente.",
                          "Se não foi você, ignore este e-mail: sua senha atual continua valendo e a provisória expira em 24 horas."],
                          "Entrar no Imobi360", f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/login")
    ok, _ = await send_email(to=email, subject=f"Senha provisória - Imobi360 {await nome_da(u.get('imobiliaria_id'))}", html=html)
    await audit({"id": u["id"], "name": u["name"]}, "usuario.esqueci_senha", "user", u["id"])
    return {"temp_password": temp, "email_sent": ok}


class SignupIn(BaseModel):
    name: str
    email: str
    password: str
    confirm: Optional[str] = None
    cpf: Optional[str] = None
    phone: Optional[str] = None
    birth_date: Optional[str] = None
    creci: Optional[str] = ""
    perfil: Optional[str] = "CORRETOR"
    aceite_termos: Optional[bool] = None
    convite: Optional[str] = ""


async def _signup_erros(b: SignupIn, email):
    """Crítica de todos os campos obrigatórios do 'Crie a sua conta' (campo → mensagem)."""
    from datetime import date
    er = {}
    if len([p for p in b.name.split() if p]) < 2:
        er["name"] = "Informe nome e sobrenome"
    cpf = only_digits(b.cpf)
    if not valid_cpf(cpf):
        er["cpf"] = "CPF inválido"
    else:
        from contas_vinculadas import avaliar
        erro_v, _ = await avaliar(cpf, b.phone, email, b.perfil if b.perfil in ("CORRETOR", "SDR") else "CORRETOR")
        if erro_v:
            er["cpf"] = erro_v
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        er["email"] = "E-mail inválido"
    elif await db.users.find_one({"email": email}, {"_id": 0, "id": 1}):
        er["email"] = "Este e-mail já possui cadastro"
    ph = (b.phone or "").strip()
    dph = only_digits(ph)
    if ph.startswith("+") and not dph.startswith("55"):
        if not 8 <= len(dph) <= 15:
            er["phone"] = "Telefone inválido para o país escolhido"
    elif not 10 <= len(dph.removeprefix("55") if len(dph) > 11 else dph) <= 11:
        er["phone"] = "WhatsApp inválido (DDD + número)"
    try:
        bd = date.fromisoformat((b.birth_date or "")[:10])
        hoje = date.today()
        if bd.year < 1900 or (hoje.year - bd.year - ((hoje.month, hoje.day) < (bd.month, bd.day))) < 18:
            er["birth_date"] = "É preciso ter 18 anos ou mais"
    except ValueError:
        er["birth_date"] = "Data de nascimento inválida"
    perfil = b.perfil if b.perfil in ("CORRETOR", "SDR") else "CORRETOR"
    creci = (b.creci or "").strip().upper()
    if creci and await db.users.find_one({"creci": creci, "excluido": {"$ne": True}}, {"_id": 0, "id": 1}):
        er["creci"] = "Este CRECI já possui cadastro"
    if len(b.password) < 8 or not any(c.isdigit() for c in b.password) or not any(c.isalpha() for c in b.password):
        er["password"] = "A senha deve ter ao menos 8 caracteres, com letras e números"
    if b.confirm is not None and b.confirm != b.password:
        er["confirm"] = "As senhas não conferem"
    if not b.aceite_termos:
        er["aceite_termos"] = "Aceite os Termos de Uso e a Política de Privacidade (LGPD)"
    return er, {"cpf": cpf, "phone": ph if ph.startswith("+") and not dph.startswith("55") else dph.removeprefix("55") if len(dph) > 11 else dph,
                "birth_date": (b.birth_date or "")[:10], "creci": creci, "role": perfil}


async def _master():
    return await db.users.find_one({"role": "ADMIN", "active": True}, {"_id": 0, "id": 1, "email": 1, "name": 1}, sort=[("created_at", 1)])


@router.post("/auth/signup")
async def signup(body: SignupIn, request: Request):
    if body.convite:  # link de convite: o corretor entra direto na imobiliária certa
        from routes_imobiliarias import imobiliaria_do_convite
        im = await imobiliaria_do_convite(body.convite.strip())
        if not im:
            raise HTTPException(400, "Link de convite inválido ou desativado. Peça um novo link à imobiliária.")
        from tenant import definir as definir_imobiliaria
        definir_imobiliaria(im["id"])
    xff = [x.strip() for x in request.headers.get("x-forwarded-for", "").split(",") if x.strip()]
    ip = request.headers.get("x-real-ip") or (xff[-1] if xff else (request.client.host if request.client else ""))
    ident = f"signup:{ip}"
    att = await db.login_attempts.find_one({"identifier": ident})
    if att and att.get("count", 0) >= 5 and att.get("locked_until", "") > iso():
        raise HTTPException(429, "Muitos cadastros a partir desta conexão. Tente novamente mais tarde.")
    email = body.email.strip().lower()
    er, extra = await _signup_erros(body, email)
    if er:
        raise HTTPException(400, {"code": "campos_invalidos", "erros": er, "message": "Corrija os campos destacados: " + ", ".join(er.values())})
    if att and att.get("locked_until", "") > iso():
        await db.login_attempts.update_one({"identifier": ident}, {"$inc": {"count": 1}})
    else:
        await db.login_attempts.update_one({"identifier": ident}, {"$set": {"count": 1, "locked_until": iso(now() + timedelta(hours=1))}}, upsert=True)
    msg = {"ok": True, "message": "Cadastro enviado para aprovação. Você será avisado quando for liberado."}
    from contas_vinculadas import avaliar
    _, aviso = await avaliar(extra["cpf"], extra["phone"], email, extra["role"])
    if aviso:
        msg["aviso_vinculo"] = aviso
    from termos_padrao import versao_atual
    d = {"id": new_id(), "name": " ".join(body.name.split()), **extra, "email": email, "region": "",
         "superior_id": None, "active": True, "pending": True, "cadastro_completo": False, "self_signup": True,
         "must_change_password": False, "termos_aceitos_em": iso(), "termos_versao_aceita": await versao_atual(), "password_hash": hash_password(body.password), "photo_id": None, "created_at": iso()}
    await db.users.insert_one(dict(d))
    await audit({"id": d["id"], "name": d["name"]}, "usuario.autocadastro", "user", d["id"], {"email": email})
    m = await _master()
    await notify("usuario.autocadastro", "Novo cadastro aguardando aprovação", f"{d['name']} ({email}) criou a conta e aguarda aprovação (pode ser aprovado com cadastro incompleto).",
                 None, extra_users=[m["id"]] if m else [], link="/aprovacoes-usuarios")
    return msg


async def aviso_novo_pedido(u):
    m = await _master()
    await notify("usuario.autocadastro", "Cadastro aguardando aprovação", f"{u['name']} ({u['email']}) completou o cadastro e aguarda aprovação. Confira os dados, o perfil e o superior.",
                 u["id"] if u.get("superior_id") else None, extra_users=[x for x in [m["id"] if m else None, u.get("superior_id")] if x], link="/aprovacoes-usuarios")
    if m:
        await send_email(to=m["email"], subject="Novo pedido de conta - Imobi360", html=email_template(
            "Novo pedido de conta", [f"{u['name']} ({u['email']}, WhatsApp {u.get('phone')}) completou o cadastro e aguarda sua aprovação."],
            "Revisar pedidos", f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/usuarios?pendentes=1"))


class AprovarIn(BaseModel):
    role: str
    superior_id: Optional[str] = None


@router.post("/users/{uid}/aprovar")
async def aprovar_cadastro(uid: str, body: AprovarIn, user=Depends(require("usuarios.aprovar"))):
    from routes_app import _pode_aprovar
    u = await db.users.find_one({"id": uid, "pending": True}, {"_id": 0})
    if not u or not await _pode_aprovar(user, u):
        raise HTTPException(404, "Pedido não encontrado")
    if user["role"] != "ADMIN" and body.role not in ("CORRETOR", "SDR", "SUPERVISOR"):
        raise HTTPException(403, "O gerente aprova corretores, supervisores e SDRs da sua equipe")
    from core import cadastro_faltando, minimos_faltando
    if minimos_faltando(u):
        raise HTTPException(400, "Faltam dados mínimos para aprovar: " + ", ".join(minimos_faltando(u)))
    falta = cadastro_faltando({**u, "role": body.role}) if u.get("cadastro_completo") is not True or u.get("cadastro_status") == "devolvido" else []
    if body.role not in ROLES or body.role == "ADMIN":
        raise HTTPException(400, "Perfil inválido")
    if body.role not in ("GERENTE", "DIRETOR", "GERENTE_ADM") and not body.superior_id:
        raise HTTPException(400, "Defina o superior do novo usuário")
    if body.superior_id:
        sup = await db.users.find_one({"id": body.superior_id, "active": True}, {"_id": 0, "role": 1})
        ok = {"CORRETOR": ["SUPERVISOR", "GERENTE"], "SDR": ["CORRETOR", "SUPERVISOR", "GERENTE"], "SUPERVISOR": ["GERENTE"]}.get(body.role, [])
        if not sup or sup["role"] not in ok:
            raise HTTPException(400, "Superior inválido para este perfil")
    await db.users.update_one({"id": uid}, {"$set": {"role": body.role, "superior_id": body.superior_id, "active": True, "approved_by": user["id"], "approved_at": iso(), "cadastro_status": None,
                                            "cadastro_completo": not falta, "incompleto_aprovado": bool(falta), "lembrete_incompleto": False},
                                            "$unset": {"pending": ""}})
    await notify("usuario.aprovado", "Cadastro aprovado", "Seu acesso à Imobi360 foi liberado. Bom trabalho!", None, extra_users=[uid], link="/", admins=False)
    await send_email(to=u["email"], subject=f"Acesso aprovado - Imobi360 {await nome_marca()}", html=email_template(
        "Acesso aprovado", [f"Olá, {u['name'].split()[0]}! Seu acesso à Imobi360 foi aprovado.", "Entre com o e-mail e a senha que você cadastrou."],
        "Entrar", f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/login"))
    await audit(user, "usuario.autocadastro_aprovado", "user", uid, {"role": body.role, "nome": u["name"], **({"incompleto": True, "faltando": falta} if falta else {})})
    if falta:
        await db.users.update_one({"id": uid}, {"$push": {"historico_cadastro": {"em": iso(), "evento": "Aprovado com cadastro incompleto", "por": user["name"], "faltando": falta}}})
    return {"ok": True, "incompleto": bool(falta)}


@router.post("/users/{uid}/recusar")
async def recusar_cadastro(uid: str, user=Depends(require("usuarios.aprovar"))):
    from routes_app import _pode_aprovar
    u = await db.users.find_one({"id": uid, "pending": True}, {"_id": 0})
    if not u or not await _pode_aprovar(user, u):
        raise HTTPException(404, "Pedido não encontrado")
    await db.users.update_one({"id": uid}, {"$set": {"active": False, "recusado": True, "recusado_em": iso(), "recusado_por": user["id"]}, "$unset": {"pending": ""}})
    await revoke_sessions(uid, "cadastro_recusado")
    await notify("usuario.recusado", "Cadastro recusado", "Seu pedido de acesso à Imobi360 não foi aprovado.", None, extra_users=[uid], admins=False)
    await send_email(to=u["email"], subject=f"Pedido de acesso - Imobi360 {await nome_marca()}", html=email_template(
        "Pedido de acesso não aprovado", [f"Olá, {u['name'].split()[0]}. Seu pedido de acesso à Imobi360 não foi aprovado.", f"Em caso de dúvida, procure a {await nome_marca()}."]))
    await audit(user, "usuario.autocadastro_recusado", "user", uid)
    return {"ok": True}


@router.post("/users/{uid}/reset-senha")
async def reset_senha(uid: str, user=Depends(require("usuarios.resetar_senha"))):
    if uid == user["id"]:
        raise HTTPException(400, "Para trocar a sua própria senha use Meu perfil → Alterar senha")
    u = await db.users.find_one({"id": uid}, {"_id": 0})
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    if user["role"] != "ADMIN":
        ids = await visible_owner_ids(user)
        if uid == user["id"] or (ids is not None and uid not in ids) or u["role"] == "ADMIN":
            raise HTTPException(403, "Você só pode resetar a senha de usuários da sua equipe")
    temp = await _issue_temp(uid)
    await audit(user, "usuario.senha_resetada", "user", uid)
    return {"temp_password": temp, "name": u["name"], "phone": u.get("phone"), "email": u["email"]}


@router.post("/users/{uid}/reset-access")
async def reset_access(uid: str, user=Depends(require("usuarios.gerenciar"))):
    if uid == user["id"]:
        raise HTTPException(400, "Para trocar a sua própria senha use Meu perfil → Alterar senha (reenviar acesso na própria conta desconectaria você)")
    u = await db.users.find_one({"id": uid}, {"_id": 0})
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    temp, sent = await _issue_access(uid, u["email"], u["name"])
    await audit(user, "usuario.acesso_reenviado", "user", uid)
    return {"temp_password": temp, "email_sent": sent}


class TransferIn(BaseModel):
    to_user_id: str


@router.post("/users/{uid}/transfer")
async def transfer(uid: str, body: TransferIn, user=Depends(require("usuarios.transferir"))):
    if not await db.users.find_one({"id": body.to_user_id, "active": True}):
        raise HTTPException(400, "Usuário de destino inválido ou inativo")
    ids = await visible_owner_ids(user)
    if ids is not None and (uid not in ids or body.to_user_id not in ids):
        raise HTTPException(403, "Fora da sua equipe")
    r = await db.people.update_many({"owner_id": uid}, {"$set": {"owner_id": body.to_user_id}})
    await audit(user, "carteira.transferida", "user", uid, {"para": body.to_user_id, "qtd": r.modified_count})
    return {"transferidos": r.modified_count}


class ProfileIn(BaseModel):
    phone: str
    genero: Optional[str] = None
    nome_guerra: Optional[str] = None


@router.put("/me/profile")
async def my_profile(body: ProfileIn, user=Depends(get_current_user)):
    s = {"phone": only_digits(body.phone)}
    if body.genero is not None:
        if body.genero not in ("", "M", "F", "N"):
            raise HTTPException(400, "Gênero inválido")
        s["genero"] = body.genero or None
    if body.nome_guerra is not None:
        s["nome_guerra"] = body.nome_guerra.strip()
    await db.users.update_one({"id": user["id"]}, {"$set": s})
    return {"ok": True}


@router.post("/me/photo")
async def my_photo(file: UploadFile = File(...), user=Depends(get_current_user)):
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Foto deve ter até 5MB")
    rec = await store_file(data, file.filename, file.content_type, "fotos-usuarios", user["id"])
    await db.users.update_one({"id": user["id"]}, {"$set": {"photo_id": rec["id"]}})
    return {"photo_id": rec["id"]}


@router.post("/users/{uid}/photo")
async def user_photo(uid: str, file: UploadFile = File(...), user=Depends(require("usuarios.gerenciar"))):
    rec = await store_file(await file.read(), file.filename, file.content_type, "fotos-usuarios", user["id"])
    await db.users.update_one({"id": uid}, {"$set": {"photo_id": rec["id"]}})
    return {"photo_id": rec["id"]}


PIX_TIPOS = ("cpf", "cnpj", "email", "telefone", "aleatoria")


class PixIn(BaseModel):
    tipo: str
    chave: str
    titular: str
    titular_doc: str


MSG_TITULAR = "O titular do Pix deve ser o próprio cadastrado"


def mesmo_nome(a, b):
    import unicodedata
    n = lambda x: " ".join(unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().upper().split())  # noqa: E731
    return n(a) == n(b)


def _pix_valida(b: PixIn, alvo):
    import re
    t, k = b.tipo, b.chave.strip()
    if t not in PIX_TIPOS:
        raise HTTPException(400, "Tipo de chave Pix inválido")
    if t == "cpf" and not valid_cpf(k):
        raise HTTPException(400, "Chave Pix CPF inválida")
    if t == "cnpj":
        from core import valid_cnpj
        if not valid_cnpj(k):
            raise HTTPException(400, "Chave Pix CNPJ inválida")
    if t == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", k):
        raise HTTPException(400, "Chave Pix e-mail inválida")
    if t == "telefone" and not 10 <= len(only_digits(k).removeprefix("55")) <= 11:
        raise HTTPException(400, "Chave Pix telefone inválida (use +55 DDD número)")
    if t == "aleatoria" and not re.fullmatch(r"[0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12}", k):
        raise HTTPException(400, "Chave aleatória inválida (32 caracteres, formato 8-4-4-4-12)")
    doc = only_digits(b.titular_doc)
    if not only_digits(alvo.get("cpf")) and not only_digits(alvo.get("cnpj")):
        raise HTTPException(400, "Cadastre o CPF do corretor primeiro (Minha Equipe → dados pessoais)")
    lib = bool(alvo.get("pix_liberado"))
    if not lib and doc not in {only_digits(alvo.get("cpf")), only_digits(alvo.get("cnpj"))} - {""}:
        raise HTTPException(400, f"{MSG_TITULAR} (CPF/CNPJ do titular diferente do cadastro)")
    if not lib and b.titular.strip() and not mesmo_nome(b.titular, alvo.get("name")):
        raise HTTPException(400, f"{MSG_TITULAR} (nome do titular diferente do nome do cadastro)")
    if not lib and t == "cpf" and only_digits(k) != only_digits(alvo.get("cpf")):
        raise HTTPException(400, "A chave CPF deve ser o CPF do próprio corretor")
    if not b.titular.strip():
        raise HTTPException(400, "Informe o nome do titular")
    chave = only_digits(k) if t in ("cpf", "cnpj", "telefone") else k.lower() if t == "email" else k
    return {"tipo": t, "chave": chave, "titular": b.titular.strip(), "titular_doc": doc}


def _pix_mask(c):
    return (c[:3] + "***" + c[-2:]) if len(c) > 6 else "***"


def pix_set(alvo, body, user, extra=None):
    """Valida e monta o $set + histórico; o histórico vai na MESMA gravação (só existe se gravou)."""
    pix = _pix_valida(body, {**alvo, **(extra or {})})
    ant = alvo.get("pix") or {}
    if all(ant.get(k) == pix[k] for k in ("tipo", "chave", "titular", "titular_doc")):
        return None, None
    pix.update(atualizado_em=iso(), atualizado_por=user["name"])
    h = {"em": iso(), "por": user["name"], "de": f"{ant.get('tipo', '-')} {_pix_mask(ant.get('chave', ''))}" if ant.get("chave") else "-", "para": f"{pix['tipo']} {_pix_mask(pix['chave'])}"}
    return pix, h


async def pode_editar_pix(user, uid):
    if uid == user["id"] or user["role"] in ("ADMIN", "FINANCEIRO"):
        return True
    from core import subordinate_ids
    return user["role"] in ("GERENTE", "SUPERVISOR", "DIRETOR") and uid in await subordinate_ids(user["id"])


async def _salvar_pix(uid, body, user):
    alvo = await db.users.find_one({"id": uid}, {"_id": 0})
    if not alvo:
        raise HTTPException(404, "Usuário não encontrado")
    pix, h = pix_set(alvo, body, user)
    if not pix:
        return {"ok": True, "pix": alvo.get("pix"), "sem_alteracao": True}
    r = await db.users.update_one({"id": uid}, {"$set": {"pix": pix}, "$push": {"pix_historico": h}})
    if not r.matched_count:
        raise HTTPException(500, "Não foi possível gravar a chave Pix")
    await audit(user, "usuario.pix_alterado", "user", uid, h)
    await notify("usuario.pix", "Chave Pix alterada", f"Chave Pix de {alvo['name']} alterada por {user['name']} ({h['para']}).", actor_id=uid, link="/usuarios")
    return {"ok": True, "pix": pix}


@router.put("/me/pix")
async def my_pix(body: PixIn, user=Depends(get_current_user)):
    return await _salvar_pix(user["id"], body, user)


@router.put("/users/{uid}/pix")
async def user_pix(uid: str, body: PixIn, user=Depends(get_current_user)):
    if not await pode_editar_pix(user, uid):
        raise HTTPException(403, "Só o próprio corretor, o gerente da equipe, o Financeiro ou o Administrador podem alterar a chave Pix")
    return await _salvar_pix(uid, body, user)


@router.get("/users/{uid}/pix-historico")
async def pix_hist(uid: str, user=Depends(get_current_user)):
    if not await pode_editar_pix(user, uid):
        raise HTTPException(403, "Sem permissão")
    u = await db.users.find_one({"id": uid}, {"_id": 0, "pix_historico": 1})
    return list(reversed((u or {}).get("pix_historico") or []))



class PixLiberarIn(BaseModel):
    liberado: bool
    motivo: str = ""


@router.put("/pix-liberacao/{tipo}/{rid}")
async def pix_liberar(tipo: str, rid: str, body: PixLiberarIn, user=Depends(get_current_user)):
    """GERENTE MASTER libera um titular de Pix diferente do cadastro (usuário ou proprietário)."""
    if user["role"] != "ADMIN":
        raise HTTPException(403, "Somente o gerente master pode liberar titular diferente")
    col = {"usuario": db.users, "pessoa": db.people}.get(tipo)
    if col is None or not await col.find_one({"id": rid}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Cadastro não encontrado")
    await col.update_one({"id": rid}, {"$set": {"pix_liberado": body.liberado, "pix_liberado_por": user["name"], "pix_liberado_em": iso(), "pix_liberado_motivo": body.motivo.strip()}})
    await audit(user, "pix.liberacao", tipo, rid, {"liberado": body.liberado, "motivo": body.motivo})
    return {"ok": True}
