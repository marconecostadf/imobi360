"""Horário de recebimento de notificações do corretor + religação/bloqueio no plantão (escala E roleta)."""
import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, get_current_user, notify, manager_of, audit

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
PADRAO = {"inicio": "08:00", "fim": "18:00"}
HH = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def faixa(u):
    return {**PADRAO, **((u or {}).get("notif_horario") or {})}


def dentro(f, t=None):
    h = (t or now()).astimezone(TZ).strftime("%H:%M")
    ini, fim = f["inicio"], f["fim"]
    return (ini <= h or h < fim) if ini > fim else (ini <= h < fim)


def inicio_proxima_faixa(u, t=None):
    """Início da faixa (hoje se ainda não começou, senão amanhã)."""
    f = faixa(u)
    t = (t or now()).astimezone(TZ)
    hh, mm = map(int, f["inicio"].split(":"))
    alvo = t.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return alvo if alvo > t else alvo + timedelta(days=1)


def valida(f):
    f = f or {}
    if not (HH.match(f.get("inicio") or "") and HH.match(f.get("fim") or "")) or f["inicio"] == f["fim"]:
        raise HTTPException(400, "Horário de notificações inválido (use HH:MM, início diferente do fim)")
    return {"inicio": f["inicio"], "fim": f["fim"]}


async def em_plantao_roleta(uid):
    """Escalado na escala de plantão AGORA e participando de uma roleta ativa."""
    t = now().astimezone(TZ)
    hm, dia = t.strftime("%H:%M"), t.date().isoformat()
    pub = [e["id"] async for e in db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1})]
    pl = await db.plantoes.find_one({"data": dia, "escala_id": {"$in": pub}, "corretor_id": uid, "status": {"$nin": ["cancelado", "cancelada", "vago"]},
                                     "inicio": {"$lte": hm}, "fim": {"$gt": hm}, "ausente": {"$ne": True}}, {"_id": 0, "id": 1, "fim": 1})
    if not pl:
        return None
    if await db.roletas.find_one({"status": "ativa", "$or": [{"tipo": "plantao"}, {"membros.user_id": uid}]}, {"_id": 0, "id": 1}):
        return {"fim": pl["fim"], "data": dia}
    return None


async def notif_ligada(uid):
    n = await db.push_subs.count_documents({"user_id": uid}) + await db.expo_push_tokens.count_documents({"user_id": uid}) \
        + await db.push_relay_devices.count_documents({"user_id": uid, "token": {"$exists": True}})
    return n > 0


async def verificar(uid, abriu=False):
    """Religa preferências desligadas e bloqueia/desbloqueia o corretor nas roletas conforme o estado das notificações."""
    u = await db.users.find_one({"id": uid}, {"_id": 0, "id": 1, "name": 1, "role": 1, "notif_prefs": 1, "notif_bloqueio": 1})
    if not u or u.get("role") != "CORRETOR":
        return {"em_plantao": False, "bloqueado": False}
    pl = await em_plantao_roleta(uid)
    if not pl:
        if u.get("notif_bloqueio"):
            await db.users.update_one({"id": uid}, {"$set": {"notif_bloqueio": None}})
        return {"em_plantao": False, "bloqueado": False}
    religou = False
    p = u.get("notif_prefs") or {}
    if p.get("push_off") or (p.get("silencio") or {}).get("ativo"):
        await db.users.update_one({"id": uid}, {"$set": {"notif_prefs.push_off": [], "notif_prefs.silencio.ativo": False},
                                                "$push": {"notif_historico": {"em": iso(), "descricao": "Notificações religadas automaticamente (plantão + roleta)"}}})
        await audit({"id": uid, "name": "Sistema", "role": "SISTEMA"}, "notif.religada", "user", uid, {})
        religou = True
    ok = await notif_ligada(uid)
    bloq = u.get("notif_bloqueio")
    if not ok and not bloq:
        await db.users.update_one({"id": uid}, {"$set": {"notif_bloqueio": {"desde": iso(), "data": pl["data"]}}})
        g = await manager_of(uid)
        sdrs = [x["id"] async for x in db.users.find({"role": "SDR", "active": True}, {"_id": 0, "id": 1})]
        await notify("plantao.notif_off", "Corretor sem notificações no plantão", f"O corretor {u['name']} está de plantão com as notificações desligadas e não está recebendo leads.",
                     None, extra_users=([g["id"]] if g else []) + sdrs, admins=not g, link="/roleta")
    elif ok and bloq:
        await db.users.update_one({"id": uid}, {"$set": {"notif_bloqueio": None}})
    return {"em_plantao": True, "bloqueado": not ok, "religado": religou, "fim_turno": pl["fim"]}


async def bloqueados(ids):
    return {u["id"] async for u in db.users.find({"id": {"$in": list(ids)}, "notif_bloqueio": {"$type": "object"}}, {"_id": 0, "id": 1})}


def permite_push(u, critico=False):
    """Push só dentro da faixa do corretor (fora dela: fica no sino e entra no resumo)."""
    return (u or {}).get("role") != "CORRETOR" or dentro(faixa(u))


async def tick():
    # religação/bloqueio de quem está no plantão agora
    t = now().astimezone(TZ)
    hm, dia = t.strftime("%H:%M"), t.date().isoformat()
    uids = {p["corretor_id"] async for p in db.plantoes.find({"data": dia, "inicio": {"$lte": hm}, "fim": {"$gt": hm}, "corretor_id": {"$nin": [None, ""]}}, {"_id": 0, "corretor_id": 1})}
    uids |= {u["id"] async for u in db.users.find({"notif_bloqueio": {"$type": "object"}}, {"_id": 0, "id": 1})}
    for uid in uids:
        await verificar(uid)
    # resumo no início da faixa
    pend = await db.notifications.aggregate([{"$match": {"push_status": "fora_horario", "resumo_enviado": {"$ne": True}}},
                                             {"$group": {"_id": "$user_id", "n": {"$sum": 1}}}]).to_list(5000)
    from core import entregar_push
    for x in pend:
        u = await db.users.find_one({"id": x["_id"]}, {"_id": 0, "id": 1, "role": 1, "notif_horario": 1})
        if u and permite_push(u):
            await db.notifications.update_many({"user_id": u["id"], "push_status": "fora_horario", "resumo_enviado": {"$ne": True}}, {"$set": {"resumo_enviado": True}})
            try:
                await entregar_push(u["id"], "Notificações", f"Você tem {x['n']} notificações novas", "/notificacoes")
            except Exception:
                pass


@router.get("/me/plantao-notif")
async def meu_estado(user=Depends(get_current_user)):
    r = await verificar(user["id"], abriu=True)
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "notif_horario": 1})
    return {**r, "horario": faixa(u)}


class HorarioIn(BaseModel):
    inicio: str
    fim: str


@router.put("/me/notif-horario")
async def meu_horario(body: HorarioIn, user=Depends(get_current_user)):
    f = valida(body.model_dump())
    await db.users.update_one({"id": user["id"]}, {"$set": {"notif_horario": f}})
    return {"ok": True, "horario": f}


# Preferências individuais do usuário gravadas no servidor (ex.: cores do Kanban) — valem em qualquer aparelho.
PREFS_OK = {"kanban", "roleta", "menu", "menu_ordem"}


@router.get("/me/prefs/{chave}")
async def get_pref(chave: str, user=Depends(get_current_user)):
    if chave not in PREFS_OK:
        raise HTTPException(404, "Preferência desconhecida")
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "prefs": 1}) or {}
    return (u.get("prefs") or {}).get(chave) or {}


@router.put("/me/prefs/{chave}")
async def put_pref(chave: str, body: dict, user=Depends(get_current_user)):
    if chave not in PREFS_OK:
        raise HTTPException(404, "Preferência desconhecida")
    if chave == "roleta" and body.get("view") not in ("fila", "caixinhas"):
        raise HTTPException(400, "Visualização inválida")
    if len(json.dumps(body)) > 4000:
        raise HTTPException(400, "Preferência grande demais")
    await db.users.update_one({"id": user["id"]}, {"$set": {f"prefs.{chave}": body}})
    return body
