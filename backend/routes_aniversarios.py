"""Aniversário da equipe: aviso diário aos Gerentes, Diretores e Administrador + card no dashboard."""
import asyncio
from datetime import date, datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, get_current_user, notify, logger, ROLE_LABEL, only_digits

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
GESTORES = ("GERENTE", "DIRETOR", "ADMIN")
PADRAO = {"ativo": True, "horario": "08:00", "canais": {"push": True, "email": False, "whatsapp": True},
          "modelo_aviso": "🎉 Hoje é aniversário de [Nome] ([cargo] – equipe [equipe]). Não esqueça de dar os parabéns!",
          "modelo_parabens": "Parabéns, [Nome]! 🎉 Toda a equipe LUH IMÓVEIS deseja um feliz aniversário, muita saúde e ótimas vendas!",
          "parabens_automatico": False}


async def cfg():
    c = await db.settings.find_one({"id": "aniversarios_cfg"}, {"_id": 0}) or {}
    return {**PADRAO, **{k: v for k, v in c.items() if k != "id"}, "canais": {**PADRAO["canais"], **(c.get("canais") or {})}}


def _gestor(user):
    if user["role"] not in GESTORES:
        raise HTTPException(403, "Somente Gerente, Diretor e Administrador")


def _md(bd):
    try:
        _, m, d = (int(x) for x in str(bd)[:10].split("-"))
        return (m, d) if 1 <= m <= 12 and 1 <= d <= 31 else None
    except Exception:
        return None


def faz_hoje(bd, d: date):
    """29/02 em ano não bissexto: avisa em 28/02."""
    md = _md(bd)
    if not md:
        return False
    if md == (2, 29) and not (d.year % 4 == 0 and (d.year % 100 != 0 or d.year % 400 == 0)):
        md = (2, 28)
    return md == (d.month, d.day)


async def _equipe(u):
    from core import manager_of
    g = await manager_of(u["id"]) if u["role"] not in ("GERENTE", "DIRETOR", "ADMIN") else None
    return (g or {}).get("name") or ("Direção" if u["role"] in ("DIRETOR", "ADMIN") else u.get("name"))


async def _info(u):
    return {"id": u["id"], "nome": u["name"], "cargo": ROLE_LABEL.get(u["role"], u["role"]), "equipe": await _equipe(u), "telefone": u.get("phone"), "birth_date": u.get("birth_date")}


def _txt(modelo, a):
    return modelo.replace("[Nome]", a["nome"]).replace("[cargo]", a["cargo"]).replace("[equipe]", a["equipe"] or "-")


async def _pessoas():
    """Usuários ativos com nascimento; contas vinculadas (mesmo CPF) contam uma única vez."""
    vistos = set()
    async for u in db.users.find({"active": {"$ne": False}, "pending": {"$ne": True}, "birth_date": {"$nin": [None, ""]}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "phone": 1, "birth_date": 1, "superior_id": 1, "cpf": 1}).sort("created_at", 1):
        if u.get("cpf") and u["cpf"] in vistos:
            continue
        vistos.add(u.get("cpf"))
        u.pop("cpf", None)
        yield u


async def aniversariantes_do_dia(d):
    out = []
    async for u in _pessoas():
        if faz_hoje(u["birth_date"], d):
            out.append(await _info(u))
    return out


async def disparar(d: date, forcar=False):
    c = await cfg()
    ds = d.isoformat()
    if not forcar and await db.aniversarios_envios.find_one({"data": ds}):
        return 0
    lista = await aniversariantes_do_dia(d)
    await db.aniversarios_envios.update_one({"data": ds}, {"$set": {"data": ds, "em": iso(), "qtd": len(lista)}}, upsert=True)
    if not lista:
        return 0
    gestores = await db.users.find({"role": {"$in": list(GESTORES)}, "active": {"$ne": False}}, {"_id": 0, "id": 1, "email": 1, "name": 1}).to_list(500)
    ids_aniv = {a["id"] for a in lista}
    texto = "\n".join(_txt(c["modelo_aviso"], a) for a in lista)
    links = [f"https://wa.me/{('55' + only_digits(a['telefone'])) if len(only_digits(a['telefone'] or '')) in (10, 11) else only_digits(a['telefone'] or '')}?text={quote(_txt(c['modelo_parabens'], a))}" for a in lista if a.get("telefone")]
    n = 0
    for g in gestores:
        outros = [a for a in lista if a["id"] != g["id"]]  # aniversariante gestor não recebe o próprio aviso
        if not outros:
            continue
        msg = "\n".join(_txt(c["modelo_aviso"], a) for a in outros)
        if c["canais"].get("push"):
            await notify("equipe.aniversario", "Aniversário na equipe" if len(outros) == 1 else f"{len(outros)} aniversariantes hoje", msg, None,
                         extra_users=[g["id"]], link="/?aniversarios=1", admins=False)
        if c["canais"].get("email") and g.get("email"):
            from core import send_email
            try:
                await send_email(to=g["email"], subject="Aniversário na equipe", html="<br>".join(msg.split("\n")) + "<br><br>" + "<br>".join(f'<a href="{x}">Enviar parabéns pelo WhatsApp</a>' for x in links))
            except Exception as e:
                logger.error(f"aniversario email: {e}")
        n += 1
    if c.get("parabens_automatico"):
        for a in lista:
            await notify("equipe.parabens", "Feliz aniversário! 🎉", _txt(c["modelo_parabens"], a), None, extra_users=[a["id"]], admins=False)
    await db.aniversarios_envios.update_one({"data": ds}, {"$set": {"avisados": n, "texto": texto, "ids": list(ids_aniv)}})
    return n


async def aniversarios_job():
    while True:
        try:
            c = await cfg()
            agora = datetime.now(TZ)
            if c["ativo"] and agora.strftime("%H:%M") >= (c.get("horario") or "08:00"):
                await disparar(agora.date())
        except Exception as e:
            logger.exception(f"aniversarios_job: {e}")
        await asyncio.sleep(60)


@router.get("/aniversarios")
async def card(user=Depends(get_current_user)):
    """Card do dashboard: do dia (destaque) e próximos do mês."""
    _gestor(user)
    c = await cfg()
    hoje = datetime.now(TZ).date()
    dia, prox = [], []
    async for u in _pessoas():
        md = _md(u["birth_date"])
        if not md:
            continue
        a = await _info(u)
        a.pop("birth_date")
        a["dia"] = f"{md[1]:02d}/{md[0]:02d}"
        if faz_hoje(u["birth_date"], hoje):
            tel = only_digits(a.get("telefone") or "")
            a["whatsapp_url"] = f"https://wa.me/{'55' + tel if len(tel) in (10, 11) else tel}?text={quote(_txt(c['modelo_parabens'], a))}" if tel else None
            dia.append(a)
        elif md[0] == hoje.month and md[1] > hoje.day:
            prox.append(a)
    prox.sort(key=lambda x: x["dia"])
    return {"hoje": dia, "proximos": prox}


@router.get("/config/aniversarios")
async def get_cfg(user=Depends(get_current_user)):
    _gestor(user)
    sem = await db.users.find({"active": {"$ne": False}, "pending": {"$ne": True}, "birth_date": {"$in": [None, ""]}}, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(1000)
    return {**await cfg(), "sem_data": [{"id": u["id"], "nome": u["name"], "cargo": ROLE_LABEL.get(u["role"], u["role"])} for u in sem]}


class CfgIn(BaseModel):
    ativo: bool
    horario: str
    canais: dict
    modelo_aviso: str
    modelo_parabens: str
    parabens_automatico: bool = False


@router.put("/config/aniversarios")
async def put_cfg(body: CfgIn, user=Depends(get_current_user)):
    _gestor(user)
    import re
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", body.horario) or not body.modelo_aviso.strip() or not body.modelo_parabens.strip():
        raise HTTPException(400, "Informe o horário (HH:MM) e os dois modelos de mensagem")
    await db.settings.update_one({"id": "aniversarios_cfg"}, {"$set": body.model_dump()}, upsert=True)
    return {"ok": True}
