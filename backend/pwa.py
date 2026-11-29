"""PWA: avaliações não sincronizadas no aparelho (aviso por push enquanto houver pendência) e aviso aos gerentes de corretor sem notificações ativas."""
import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from core import db, iso, now, get_current_user, notify, manager_of

router = APIRouter()
logger = logging.getLogger("central")
TZ = ZoneInfo("America/Sao_Paulo")
INTERVALO_H = 3


class PendIn(BaseModel):
    n: int
    ids: list[str] = []
    aparelho: str = ""


@router.post("/pwa/pendencias")
async def pendencias(body: PendIn, user=Depends(get_current_user)):
    """O aparelho informa quantas fichas estão guardadas sem enviar (0 = tudo sincronizado)."""
    if body.n > 0:
        await db.users.update_one({"id": user["id"]}, {"$set": {"fichas_pendentes.n": body.n, "fichas_pendentes.ids": body.ids[:50], "fichas_pendentes.em": iso(), "fichas_pendentes.aparelho": body.aparelho[:80]}})
    else:
        await db.users.update_one({"id": user["id"]}, {"$unset": {"fichas_pendentes": ""}})
    return {"ok": True}


async def avisar_pendencias():
    """Push ao corretor a cada 3h enquanto o aparelho tiver avaliação não enviada (informada nos últimos 7 dias)."""
    agora = now()
    async for u in db.users.find({"fichas_pendentes.n": {"$gt": 0}, "active": True}, {"_id": 0, "id": 1, "fichas_pendentes": 1}):
        f = u["fichas_pendentes"]
        if f.get("em", "") < iso(agora - timedelta(days=7)) or f.get("avisado_em", "") > iso(agora - timedelta(hours=INTERVALO_H)):
            continue
        n = f["n"]
        await notify("avaliacao.nao_sincronizada", f"Você tem {n} avaliação(ões) não enviada(s)", "Conecte-se à internet e abra o Imobi360 para enviar. Não desinstale o app nem apague os dados do navegador.",
                     None, extra_users=[u["id"]], admins=False, link="/avaliacoes")
        await db.users.update_one({"id": u["id"]}, {"$set": {"fichas_pendentes.avisado_em": iso()}})


async def corretores_sem_push():
    from notif_horario import notif_ligada
    return [u async for u in db.users.find({"role": "CORRETOR", "active": True}, {"_id": 0, "id": 1, "name": 1}) if not await notif_ligada(u["id"])]


def _txt(nomes):
    return ", ".join(sorted(nomes)[:15]) + (f" e mais {len(nomes) - 15}" if len(nomes) > 15 else "")


async def _com_perm(ids):
    """Só quem tem a permissão "equipe.aviso_sem_push" no perfil."""
    from core import role_perms
    out = []
    async for u in db.users.find({"id": {"$in": list(ids)}, "active": True}, {"_id": 0, "id": 1, "role": 1}):
        if "equipe.aviso_sem_push" in await role_perms(u["role"]):
            out.append(u["id"])
    return out


async def avisar_sem_push():
    """Uma vez por dia: o Gerente recebe os corretores da equipe sem notificações em nenhum aparelho; Ger. Adm./Diretor/Administrador recebem a lista completa."""
    grupos, todos = {}, []
    for u in await corretores_sem_push():
        g = await manager_of(u["id"])
        grupos.setdefault(g["id"] if g else None, []).append(u["name"])
        todos.append(u["name"])
    msg = "Sem notificações em nenhum aparelho (podem perder aviso de plantão e lead da roleta): "
    for gid, nomes in grupos.items():
        if gid and (dest := await _com_perm([gid])):
            await notify("equipe.sem_push", f"{len(nomes)} corretor(es) da sua equipe sem notificações ativas", msg + _txt(nomes) + ".", None, extra_users=dest, admins=False, link="/equipe")
    if todos:
        gest = [u["id"] async for u in db.users.find({"role": {"$in": ["GERENTE_ADM", "DIRETOR", "ADMIN"]}, "active": True}, {"_id": 0, "id": 1})]
        if dest := await _com_perm(gest):
            await notify("equipe.sem_push", f"{len(todos)} corretor(es) sem notificações ativas", msg + _txt(todos) + ".", None, extra_users=dest, admins=False, link="/equipe")
    return grupos


async def job():
    while True:
        await asyncio.sleep(1800)
        try:
            await avisar_pendencias()
            hoje = datetime.now(TZ)
            if hoje.hour >= 9:
                r = await db.settings.find_one({"id": "aviso_sem_push"}, {"_id": 0}) or {}
                if r.get("data") != hoje.date().isoformat():
                    await db.settings.update_one({"id": "aviso_sem_push"}, {"$set": {"data": hoje.date().isoformat()}}, upsert=True)
                    await avisar_sem_push()
        except Exception as e:  # noqa: BLE001
            logger.exception(f"pwa.job: {e}")
