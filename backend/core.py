import os
import re
import uuid
import ipaddress
import logging
import asyncio
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from pathlib import Path

import bcrypt
import jwt
import httpx
import requests
from dotenv import load_dotenv
from fastapi import HTTPException, Request, Depends
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv(Path(__file__).parent / ".env")
logger = logging.getLogger("central")

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]

ROLES = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR"]
ROLE_LABEL = {"ADMIN": "Administrador", "GERENTE_ADM": "Gerente Administrativo", "DIRETOR": "Diretor", "GERENTE": "Gerente", "SUPERVISOR": "Supervisor", "CORRETOR": "Corretor", "SDR": "SDR"}

PERMISSIONS = {
    "painel.ver": "Ver painel",
    "painel.gestor": "Painel de gestão (equipe)",
    "usuarios.gerenciar": "Cadastrar/editar usuários",
    "usuarios.transferir": "Transferir clientes/leads",
    "usuarios.resetar_senha": "Resetar senha da equipe (senha provisória via WhatsApp)",
    "pessoas.ver": "Ver clientes/proprietários",
    "pessoas.editar": "Cadastrar/editar pessoas",
    "pessoas.ia": "Leitura de documentos por IA",
    "loteamentos.ver": "Ver loteamentos",
    "loteamentos.entrada_min": "Editar o Percentual mínimo de entrada do loteamento",
    "loteamentos.gerenciar": "Cadastrar/editar loteamentos e regras",
    "tabelas.gerenciar": "Importar/publicar tabelas de preços",
    "espelho.ver": "Ver espelho de lotes",
    "card.enviar": "Enviar card de apresentação",
    "orcamento.criar": "Criar orçamentos",
    "desconto.aprovar": "Aprovar descontos acima do limite",
    "reserva.criar": "Reservar lotes",
    "reserva.aprovar": "Aprovar reservas extras",
    "reserva.prorrogar": "Prorrogar reservas",
    "lote.status": "Marcar vendido/cancelar reserva por contrato",
    "notificacoes.ver": "Ver feed e notificações",
    "mensagens.equipe": "Mensagens para a Equipe (cadastrar e enviar)",
    "mensagens.clientes": "Mensagens para Clientes (corretor: só os seus clientes)",
    "extracao.usar": "Extração de clientes e leads (Excel, CSV, PDF)",
    "propostas.emitir": "Emitir propostas/contratos",
    "propostas.aprovar": "Aprovar/cancelar propostas (loteadora)",
    "imoveis.ver": "Ver carteira de imóveis de terceiros",
    "imoveis.editar": "Cadastrar/captar imóveis",
    "imoveis.aprovar": "Aprovar publicação e transferir captação",
    "leads.gerenciar": "Cadastrar, consultar e atribuir leads",
    "leads.ver": "Ver os próprios leads",
    "leads.cadastrar": "Cadastrar lead à mão (fica atribuído a si mesmo, com o timer iniciado)",
    "agenda.ver": "Agenda (próprios agendamentos)",
    "agenda.equipe": "Agenda e indicadores da equipe",
    "equipe.editar": "Editar cadastro dos corretores da equipe",
    "leads.whatsapp": "Criar lead a partir do WhatsApp (IA)",
    "roleta.gerenciar": "Montar e gerenciar roletas de leads",
    "orcamento.solicitar": "Solicitar orçamento ao SDR",
    "solicitacoes.atender": "Atender solicitações de orçamento",
    "comissao.ver": "Ver divisão interna da comissão",
    "auditoria.ver": "Ver log de auditoria",
    "config.gerenciar": "Configurações do sistema",
    "escala.ver": "Ver a própria escala e a escala geral; trocar, ceder, avisar ausência e solicitar alterações",
    "escala.equipe": "Acompanhar a escala e as solicitações da equipe",
    "escala.gerenciar": "Cadastrar locais, montar, publicar e alterar escalas e decidir solicitações",
    "propostas.decidir": "Aprovar (emitir = venda), devolver ou recusar propostas da equipe",
    "boletos.solicitar": "Solicitar geração de boletos (financeiro)",
    "boletos.aprovar": "Aprovar/recusar geração de boletos",
    "comissao.regras": "Regras de comissão por produto",
    "comissoes.gerenciar": "Contas a Pagar – Comissões de todos e montagem dos lotes",
    "comissoes.equipe": "Ver vendas e comissões da equipe/estrutura",
    "lotes.aprovar": "Aprovar e pagar lotes de comissão",
    "integracoes.gerenciar": "Integrações (Asaas, Push) – somente Gerente Master",
    "vendas.minhas": "Minhas Vendas e extrato de comissões",
    "versoes.gerenciar": "Versões do App (.apk): cadastrar, testar, publicar, avisar e acompanhar",
    "usuarios.aprovar": "Aprovar, devolver ou recusar cadastros de usuários da equipe",
}
FIN_PERMS = {"CORRETOR_LEADS": [], "GERENTE": ["usuarios.aprovar", "propostas.decidir", "boletos.solicitar", "boletos.aprovar", "comissoes.equipe", "vendas.minhas"],
             "DIRETOR": ["comissoes.equipe", "vendas.minhas"], "SUPERVISOR": ["vendas.minhas"], "CORRETOR": ["vendas.minhas"]}

ALL = list(PERMISSIONS.keys())
DEFAULT_ROLE_PERMS = {
    "ADMIN": ALL,
    "GERENTE_ADM": ALL,
    "GERENTE": [p for p in ALL if p not in ("usuarios.gerenciar", "config.gerenciar", "loteamentos.gerenciar", "tabelas.gerenciar", "comissao.regras", "comissoes.gerenciar", "lotes.aprovar", "integracoes.gerenciar", "versoes.gerenciar")],
    # novas permissões também entram nos perfis salvos (migrar_permissoes_msg)
    "SUPERVISOR": ["escala.ver", "escala.equipe", "leads.whatsapp", "orcamento.solicitar", "comissao.ver", "leads.gerenciar", "leads.ver", "agenda.ver", "agenda.equipe", "propostas.emitir", "imoveis.ver", "imoveis.editar", "painel.ver", "painel.gestor", "usuarios.transferir", "pessoas.ver", "pessoas.editar", "pessoas.ia", "loteamentos.ver", "espelho.ver", "card.enviar", "orcamento.criar", "reserva.criar", "notificacoes.ver", "mensagens.clientes", "extracao.usar"],
    "CORRETOR": ["escala.ver", "leads.whatsapp", "orcamento.solicitar", "comissao.ver", "leads.ver", "agenda.ver", "propostas.emitir", "imoveis.ver", "imoveis.editar", "painel.ver", "pessoas.ver", "pessoas.editar", "pessoas.ia", "loteamentos.ver", "espelho.ver", "card.enviar", "orcamento.criar", "reserva.criar", "notificacoes.ver", "mensagens.clientes", "extracao.usar"],
    "SDR": ["leads.whatsapp", "roleta.gerenciar", "solicitacoes.atender", "orcamento.criar", "agenda.ver", "leads.gerenciar", "imoveis.ver", "painel.ver", "pessoas.ver", "pessoas.editar", "loteamentos.ver", "espelho.ver", "card.enviar", "notificacoes.ver", "extracao.usar"],
}
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["GERENTE"] if p not in ("propostas.decidir", "boletos.solicitar", "boletos.aprovar")]
FIN_PERMS.pop("CORRETOR_LEADS")
for _r, _ps in FIN_PERMS.items():
    DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + _ps))
DEFAULT_ROLE_PERMS["CORRETOR"].append("leads.cadastrar")


def now():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now()).isoformat()


def new_id():
    return str(uuid.uuid4())


def only_digits(s):
    return re.sub(r"\D", "", s or "")


def valid_cpf(cpf):
    c = only_digits(cpf)
    if len(c) != 11 or c == c[0] * 11:
        return False
    for i in (9, 10):
        s = sum(int(c[n]) * ((i + 1) - n) for n in range(i))
        d = (s * 10) % 11 % 10
        if d != int(c[i]):
            return False
    return True


def valid_cnpj(cnpj):
    c = only_digits(cnpj)
    if len(c) != 14 or c == c[0] * 14:
        return False
    def dig(base, w):
        s = sum(int(a) * b for a, b in zip(base, w))
        r = s % 11
        return "0" if r < 2 else str(11 - r)
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6] + w1
    return c[12] == dig(c[:12], w1) and c[13] == dig(c[:13], w2)


# ---------- auth ----------
JWT_ALG = "HS256"


def hash_password(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p, h):
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except Exception:
        return False


def create_token(user_id, email, sid=None):
    payload = {"sub": user_id, "email": email, "exp": now() + timedelta(minutes=30 if sid else 12 * 60), "type": "access", **({"sid": sid} if sid else {})}
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALG)


async def revoke_sessions(user_id, motivo):
    await db.sessions.update_many({"user_id": user_id, "revoked": False}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": motivo}})
    await db.users.update_one({"id": user_id}, {"$set": {"sessions_valid_after": iso()}})


async def session_days():
    s = await db.settings.find_one({"id": "sessao"}, {"_id": 0})
    return int((s or {}).get("dias") or 30)


def _hash_rt(rt):
    import hashlib
    return hashlib.sha256(rt.encode()).hexdigest()


async def issue_session(user, persistent, request, via="senha"):
    import secrets as _s
    rt = _s.token_urlsafe(48)
    exp = now() + (timedelta(days=await session_days()) if persistent else timedelta(hours=12))
    ua = (request.headers.get("user-agent") or "")[:200] if request else ""
    sid = new_id()
    await db.sessions.insert_one({"id": sid, "user_id": user["id"], "refresh_hash": _hash_rt(rt), "persistent": bool(persistent), "via": via,
                                  "user_agent": ua, "created_at": iso(), "last_used": iso(), "expires_at": iso(exp), "revoked": False})
    u = {k: v for k, v in user.items() if k not in ("password_hash", "temp_password_hash", "sessions_valid_after")}
    u["cadastro_status"] = await cadastro_status(u)
    if u["role"] == "GERENTE_ADM":
        u["perfil"], u["role"] = "GERENTE_ADM", "ADMIN"
    u["permissions"] = [] if u["cadastro_status"] else (ALL if u.get("perfil") == "GERENTE_ADM" else await role_perms(u["role"]))
    return {"token": create_token(u["id"], u["email"], sid), "refresh_token": rt, "persistent": bool(persistent), "user": u}


async def role_perms(role):
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    roles = (doc or {}).get("roles") or DEFAULT_ROLE_PERMS
    return roles.get(role, [])


def cadastro_faltando(u):
    """Campos obrigatórios do primeiro acesso que ainda faltam."""
    e = u.get("endereco") or {}
    f = []
    for k, l in (("name", "nome completo"), ("cpf", "CPF"), ("birth_date", "data de nascimento"), ("phone", "WhatsApp"), ("email", "e-mail")):
        if not u.get(k):
            f.append(l)
    if not (e.get("cep") and e.get("logradouro") and e.get("numero") and e.get("bairro") and e.get("cidade") and e.get("uf")):
        f.append("endereço completo")
    if u.get("role") in ("CORRETOR", "SUPERVISOR", "GERENTE", "DIRETOR") and not u.get("creci"):
        f.append("CRECI")
    if not u.get("produto"):
        f.append("produto")
    if not u.get("perfil_atendimento"):
        f.append("perfil de atendimento")
    if not (u.get("pix") or {}).get("chave"):
        f.append("chave Pix")
    if not u.get("termos_aceitos_em"):
        f.append("aceite dos Termos de Uso e da Política de Privacidade")
    return f


_ADMIN_PRINCIPAL = {}


async def admin_principal_id():
    if "id" not in _ADMIN_PRINCIPAL:
        a = await db.users.find_one({"role": "ADMIN"}, {"_id": 0, "id": 1}, sort=[("created_at", 1)])
        _ADMIN_PRINCIPAL["id"] = (a or {}).get("id")
    return _ADMIN_PRINCIPAL["id"]


async def cadastro_status(user):
    if user.get("must_change_password"):
        return "senha"
    if user["id"] == await admin_principal_id():
        return None
    if user.get("cadastro_status") == "devolvido":
        return "completar"
    if user.get("pending"):
        return "completar" if user.get("cadastro_completo") is not True else "analise"
    if user.get("cadastro_completo") is not True:
        return "completar"
    return None


LIBERADO_SEM_CADASTRO = ("/api/auth/", "/api/me/completar-cadastro", "/api/me/cadastro-opcoes", "/api/produtos", "/api/public/", "/api/files/", "/api/me/photo", "/api/meta", "/api/push/")


async def get_current_user(request: Request):
    token = None
    h = request.headers.get("Authorization", "")
    if h.startswith("Bearer "):
        token = h[7:]
    token = token or request.cookies.get("access_token") or request.query_params.get("auth")
    if not token:
        raise HTTPException(401, "Não autenticado")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sessão expirada")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")
    user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0, "temp_password_hash": 0})
    if not user or not user.get("active", True):
        raise HTTPException(401, "Usuário inativo ou inexistente")
    if payload.get("sid"):
        if not await db.sessions.find_one({"id": payload["sid"], "revoked": False}, {"_id": 0, "id": 1}):
            raise HTTPException(401, "Sessão encerrada")
    elif user.get("sessions_valid_after") and datetime.fromtimestamp(payload["exp"], timezone.utc) - timedelta(hours=12) < datetime.fromisoformat(user["sessions_valid_after"]):
        raise HTTPException(401, "Sessão encerrada")
    user.pop("sessions_valid_after", None)
    request.state.sid = payload.get("sid")
    if user["role"] == "GERENTE_ADM":
        user["perfil"], user["role"] = "GERENTE_ADM", "ADMIN"
    user["cadastro_status"] = await cadastro_status(user)
    if user["cadastro_status"] and not request.url.path.startswith(LIBERADO_SEM_CADASTRO):
        raise HTTPException(403, {"code": "cadastro_pendente", "message": "Conclua o primeiro acesso (senha, cadastro e aprovação) para usar o sistema."})
    user["permissions"] = [] if user["cadastro_status"] else (ALL if user.get("perfil") == "GERENTE_ADM" else await role_perms(user["role"]))
    return user


def require(perm):
    async def dep(user=Depends(get_current_user)):
        if perm not in user["permissions"]:
            raise HTTPException(403, "Sem permissão para esta ação")
        return user
    return dep


async def subordinate_ids(user_id):
    ids, frontier = set(), [user_id]
    while frontier:
        subs = await db.users.find({"superior_id": {"$in": frontier}}, {"_id": 0, "id": 1}).to_list(5000)
        frontier = [s["id"] for s in subs if s["id"] not in ids]
        ids.update(frontier)
    return ids


async def visible_owner_ids(user):
    """None = everything."""
    if user["role"] == "ADMIN":
        return None
    if user["role"] in ("GERENTE", "SUPERVISOR", "DIRETOR"):
        return list(await subordinate_ids(user["id"]) | {user["id"]})
    return [user["id"]]


async def manager_of(user_id):
    """Walk up the hierarchy to find the GERENTE."""
    seen = set()
    cur = await db.users.find_one({"id": user_id}, {"_id": 0})
    while cur and cur.get("superior_id") and cur["id"] not in seen:
        seen.add(cur["id"])
        cur = await db.users.find_one({"id": cur["superior_id"]}, {"_id": 0})
        if cur and cur["role"] == "GERENTE":
            return cur
    return None


# ---------- audit & notifications ----------
async def audit(user, action, entity, entity_id, details=None):
    await db.audit.insert_one({
        "id": new_id(), "actor_id": user.get("id") if user else None,
        "actor_name": user.get("name") if user else "Sistema", "action": action,
        "entity": entity, "entity_id": entity_id, "details": details or {}, "created_at": iso(),
    })


async def notify(event, title, message, actor_id=None, extra_users=None, link=None, admins=True, telefone=None):
    targets = set(extra_users or [])
    if admins:
        adm = await db.users.find({"role": {"$in": ["ADMIN", "GERENTE_ADM"]}, "active": True}, {"_id": 0, "id": 1}).to_list(100)
        targets.update(a["id"] for a in adm)
    if actor_id:
        g = await manager_of(actor_id)
        if g:
            targets.add(g["id"])
    created = iso()
    feed_id = new_id()
    await db.activities.insert_one({"id": feed_id, "event": event, "title": title, "message": message,
                                    "actor_id": actor_id, "link": link, "created_at": created})
    docs = [{"id": new_id(), "user_id": t, "event": event, "title": title, "message": message,
             "link": link, "read": False, "created_at": created, **({"telefone": telefone} if telefone else {})} for t in targets]
    if docs:
        await db.notifications.insert_many(docs)
        asyncio.create_task(send_push(list(targets), title, message, link))


async def send_push(user_ids, title, body, link=None):
    import json
    from pywebpush import webpush, WebPushException
    subs = await db.push_subs.find({"user_id": {"$in": user_ids}}, {"_id": 0}).to_list(1000)
    payload = json.dumps({"title": title, "body": body, "link": link or "/"})
    for s in subs:
        try:
            await asyncio.to_thread(webpush, subscription_info=s["subscription"], data=payload,
                                    vapid_private_key=os.environ["VAPID_PRIVATE_KEY"],
                                    vapid_claims={"sub": os.environ["VAPID_SUBJECT"]})
        except WebPushException as e:
            if e.response is not None and e.response.status_code in (404, 410):
                await db.push_subs.delete_one({"endpoint": s["endpoint"]})
            logger.warning(f"push falhou: {e}")
        except Exception as e:
            logger.warning(f"push erro: {e}")
    await send_expo_push(user_ids, title, body, link)


async def send_expo_push(user_ids, title, body, link=None):
    """Push para o app móvel (Expo push tokens)."""
    import httpx
    toks = await db.expo_push_tokens.find({"user_id": {"$in": user_ids}}, {"_id": 0}).to_list(1000)
    if not toks:
        return
    msgs = [{"to": t["token"], "title": title, "body": body, "sound": "default", "data": {"link": link or "/"}} for t in toks]
    try:
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.post("https://exp.host/--/api/v2/push/send", json=msgs, headers={"Accept": "application/json"})
            for t, res in zip(toks, (r.json() or {}).get("data", [])):
                if res.get("status") == "error" and (res.get("details") or {}).get("error") == "DeviceNotRegistered":
                    await db.expo_push_tokens.delete_one({"token": t["token"]})
    except Exception as e:
        logger.warning(f"expo push erro: {e}")


# ---------- storage (S3-compatible proxy, endpoint configurable) ----------
STORAGE_BASE = (os.environ.get("STORAGE_ENDPOINT") or os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
STORAGE_PREFIX = os.environ.get("STORAGE_APP_PREFIX", "central-vendas")
_storage_key = None


def init_storage(force=False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": os.environ.get("EMERGENT_LLM_KEY")}, timeout=30)
    r.raise_for_status()
    _storage_key = r.json()["storage_key"]
    return _storage_key


def _put(path, data, ct):
    r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(), "Content-Type": ct}, data=data, timeout=120)
    if r.status_code == 404:
        r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(True), "Content-Type": ct}, data=data, timeout=120)
    r.raise_for_status()
    return r.json()


def _get(path):
    r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage()}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


async def store_file(data, filename, content_type, folder, owner_id, meta=None):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    path = f"{STORAGE_PREFIX}/{folder}/{new_id()}.{ext}"
    res = await asyncio.to_thread(_put, path, data, content_type or "application/octet-stream")
    rec = {"id": new_id(), "storage_path": res["path"], "filename": filename, "content_type": content_type,
           "size": res.get("size", len(data)), "owner_id": owner_id, "folder": folder, "is_deleted": False,
           "meta": meta or {}, "created_at": iso()}
    await db.files.insert_one(dict(rec))
    return rec


async def read_file(file_id):
    rec = await db.files.find_one({"id": file_id, "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Arquivo não encontrado")
    data, ct = await asyncio.to_thread(_get, rec["storage_path"])
    return rec, data, rec.get("content_type") or ct


# ---------- email (Emergent managed Resend) ----------
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host):
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown, real):
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject, html):
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


async def _rodape_email():
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    end = c.get("endereco")
    end = ", ".join(str(v) for v in end.values() if v) if isinstance(end, dict) else (end or "")
    partes = [escape(c.get("nome") or c.get("razao_social") or "LUH Imóveis")] + [escape(x) for x in (f"Tel. {c['telefone']}" if c.get("telefone") else "", f"WhatsApp {c['whatsapp']}" if c.get("whatsapp") else "", end) if x]
    return " · ".join(partes)


async def send_email(*, to, subject, html):
    """Returns (ok, message). Never raises to callers."""
    try:
        if "{{RODAPE_EMPRESA}}" in html:
            html = html.replace("{{RODAPE_EMPRESA}}", await _rodape_email())
        _assert_safe_email(subject, html)
        payload = {"to": [to], "subject": subject, "html": html, "from_name": os.environ["EMAIL_FROM_NAME"]}
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(f"{EMAIL_BASE_URL}/api/v1/email/send", headers={"X-Email-Key": os.environ["EMERGENT_EMAIL_KEY"]}, json=payload)
        r.raise_for_status()
        return True, r.json().get("id")
    except httpx.HTTPStatusError as e:
        logger.warning(f"Email falhou: {e.response.status_code} {e.response.text}")
        return False, "Falha no envio de e-mail"
    except Exception as e:
        logger.error(f"Email erro: {e}")
        return False, str(e)


def email_template(title, paragraphs, button_text=None, button_url=None):
    name = escape(os.environ["EMAIL_FROM_NAME"])
    body = "".join(f'<p style="margin:0 0 14px;font-size:15px;color:#1e293b">{p}</p>' for p in paragraphs)
    btn = ""
    if button_url:
        btn = (f'<p style="margin:22px 0"><a href="{escape(button_url)}" style="background:#0D5C3A;color:#fff;'
               f'padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold">{escape(button_text)}</a></p>')
    logo = f'{os.environ["APP_PUBLIC_URL"].rstrip("/")}/api/public/logo'
    return (f'<table role="presentation" width="100%" style="background:#f8fafc"><tr><td style="padding:28px;font-family:Arial,sans-serif">'
            f'<table role="presentation" width="560" align="center" style="background:#fff;border-radius:12px;border:1px solid #e2e8f0"><tr><td align="center" style="padding:24px 28px 0">'
            f'<img src="{logo}" alt="LUH Imóveis" width="160" style="display:block;max-width:160px;height:auto;border:0"></td></tr><tr><td style="padding:20px 28px 28px">'
            f'<h2 style="margin:0 0 18px;color:#0D5C3A">{escape(title)}</h2>{body}{btn}'
            f'<p style="font-size:12px;color:#64748b;margin-top:24px">Enviado por {name}. Nunca pedimos sua senha por e-mail.</p>'
            f'<p style="font-size:12px;color:#64748b;margin:8px 0 0;border-top:1px solid #e2e8f0;padding-top:10px;text-align:center">{{{{RODAPE_EMPRESA}}}}</p>'
            f'</td></tr></table></td></tr></table>')


# ---------- AI (Claude) ----------
async def ai_settings():
    doc = await db.settings.find_one({"id": "ai"}, {"_id": 0}) or {}
    key = doc.get("anthropic_key") or os.environ.get("EMERGENT_LLM_KEY")
    model = doc.get("model") or "claude-sonnet-5-5"
    return key, model


async def ai_extract_json(instruction, text=None, image_b64=None, pdf_b64=None, images=None):
    import json
    from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent, FileContent
    key, model = await ai_settings()
    chat = LlmChat(api_key=key, session_id=new_id(),
                   system_message="Você extrai dados de documentos brasileiros. Responda SOMENTE com JSON válido, sem comentários nem markdown.").with_model("anthropic", model)
    files = [ImageContent(image_base64=b) for b in (images or [])]
    if image_b64:
        files.append(ImageContent(image_base64=image_b64))
    if pdf_b64:
        files.append(FileContent("application/pdf", pdf_b64))
    prompt = instruction + (f"\n\nCONTEÚDO:\n{text}" if text else "")
    resp = await chat.send_message(UserMessage(text=prompt, file_contents=files))
    raw = resp if isinstance(resp, str) else str(resp)
    m = re.search(r"(\{.*\}|\[.*\])", raw, re.S)
    if not m:
        raise HTTPException(502, "A IA não retornou dados estruturados")
    try:
        return json.loads(m.group(1))
    except Exception:
        raise HTTPException(502, "Não foi possível interpretar a resposta da IA")
