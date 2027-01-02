"""Corretor pede para participar de uma roleta EM ANDAMENTO; o gerente autoriza e ele entra só até o fim do plantão.

Fonte da verdade: roletas.temporarios = {user_id: {nome, ate, plantao, por, pedido_id}}. Os membros da roleta são derivados dela a cada
leitura (aplicar / roleta_plantao.sync), então quem venceu não recebe lead mesmo que o job do minuto ainda não tenha rodado.
Fim da participação: fim do turno da escala ligada à roleta; sem turno agora: começo do próximo plantão do dia ou fim do horário da
roleta; roleta 24 horas sem escala: 12 horas a partir da autorização.
Prova de disponibilidade: o pedido exige uma selfie tirada na hora. Só quem pode decidir o pedido vê a foto (pasta PASTA é negada em
GET /files) e ela é apagada quando o pedido é recusado, cancelado ou expira, ou quando a participação termina (tick)."""
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from core import audit, db, get_current_user, iso, new_id, notify, now, purge_file, read_file, require, store_file, subordinate_ids

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}
HORAS_24H = 12
LINK = "/escala?aba=roleta"
PASTA = "roleta-selfies"
FOTO_TIPOS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
logger = logging.getLogger(__name__)


# ---------- participação temporária ----------
def ativos(r, t=None):
    t = t or now()
    return {u: x for u, x in ((r or {}).get("temporarios") or {}).items() if datetime.fromisoformat(x["ate"]) > t}


def hora(ate):
    d = datetime.fromisoformat(ate).astimezone(TZ)
    return d.strftime("%H:%M") + ("" if d.date() == now().astimezone(TZ).date() else d.strftime(" de %d/%m"))


def origem_pedido(m):
    return f"Autorizado pelo gerente até {hora(m['temporario']['ate'])}" if m.get("temporario") else None


def aplicar(r, t=None):
    """Roleta comum: põe e tira os temporários de r['membros'] (in-place). Quem já era membro (desmarcado ou fora do turno) volta a ser como era."""
    at, pos, novos, mudou = ativos(r, t), r.get("pos") or 0, [], False
    for i, m in enumerate(r.get("membros") or []):
        uid, marca = m["user_id"], m.get("temporario")
        if marca and uid not in at:
            mudou = True
            if not marca.get("membro"):
                pos -= i < (r.get("pos") or 0)
                continue
            m = {**{k: v for k, v in m.items() if k != "temporario"}, "ausente": bool(m.get("ausente") or marca.get("era_ausente"))}
        elif uid in at and (marca or {}).get("pedido_id") != at[uid]["pedido_id"]:
            mudou = True
            x = marca or {"membro": not m.get("via_escala"), "era_ausente": bool(m.get("ausente"))}
            m = {**{k: v for k, v in m.items() if k != "via_escala"}, "ausente": False, "temporario": {**x, "ate": at[uid]["ate"], "plantao": at[uid]["plantao"], "pedido_id": at[uid]["pedido_id"]}}
        novos.append(m)
    na = {m["user_id"] for m in novos}
    for uid, x in at.items():
        if uid not in na:
            mudou = True
            novos.append({"user_id": uid, "nome": x["nome"], "photo_id": x.get("photo_id"), "qtd": None, "ausente": False, "excecao": None,
                          "temporario": {"ate": x["ate"], "plantao": x["plantao"], "pedido_id": x["pedido_id"], "membro": False, "era_ausente": False}})
    if mudou:
        r["membros"], r["pos"] = novos, max(0, min(pos, len(novos)))
    return mudou


async def garantir(r):
    if r.get("tipo") != "plantao" and aplicar(r):
        await db.roletas.update_one({"id": r["id"]}, {"$set": {"membros": r["membros"], "pos": r["pos"]}})


def _as(hm, t):
    h, m = map(int, hm.split(":"))
    return t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(hours=h, minutes=m)


async def periodo(r):
    """Roleta em andamento agora: {"ate": datetime, "plantao": bool}; senão None. Sincroniza a roleta com a escala."""
    from routes_sdr import dentro_horario
    from roleta_plantao import eh_plantao, sync
    from roleta_escala import ligada, proxima_troca, sync_escala
    if r.get("status") != "ativa":
        return None
    t = now().astimezone(TZ)
    if eh_plantao(r):
        await sync(r)
        tur = r.get("turno") or {}
        return {"ate": _as(tur["fim"], t), "plantao": True} if tur.get("key") else None
    if not dentro_horario(r, t):
        return None
    h24 = bool(r.get("h24"))
    fim = t.replace(second=0, microsecond=0) + timedelta(hours=HORAS_24H) if h24 else _as(r.get("hora_fim") or "23:59", t)
    if ligada(r):
        await sync_escala(r)
        if r["_modo"] != "roleta":
            return {"ate": _as(r["escala_turno"]["fim"], t), "plantao": True}
        prox = await proxima_troca(r, t)
        if prox:  # começa um plantão: dali em diante recebem os escalados
            p = _as(prox["hora"], t)
            fim, h24 = min(fim, p), h24 and fim < p
    else:
        await garantir(r)
    return {"ate": fim, "plantao": False, "h24": h24} if fim > t else None


async def situacao(r, u):
    """(estado, motivo) do corretor nesta roleta: participando | bloqueada | livre. Chamar depois de periodo(r)."""
    from routes_sdr import _atende
    m = next((x for x in r["membros"] if x["user_id"] == u["id"]), None)
    if m and not m.get("ausente") and not m.get("fora_plantao"):
        return "participando", f"Autorizado até {hora(m['temporario']['ate'])}" if m.get("temporario") else None
    tur = (r.get("turno") if r.get("tipo") == "plantao" else r.get("escala_turno")) or {}
    e = next((x for x in tur.get("escalados") or [] if x["user_id"] == u["id"]), None) if tur.get("key") else None
    if e and not e.get("presenca"):
        return "bloqueada", "Você saiu deste plantão: toque em \"Voltar ao plantão\" na tela inicial" if e.get("saiu") else "Você está escalado(a) neste plantão: toque em \"Estou no plantão\" na tela inicial"
    if not _atende(u, r["produto_id"]):
        return "bloqueada", "Seu cadastro não atende este produto. Fale com o gerente"
    return "livre", None


# ---------- corretor ----------
def _so_corretor(user):
    if user["role"] not in ("CORRETOR", "SUPERVISOR"):
        raise HTTPException(403, "Só corretores participam da roleta")


@router.get("/roleta-pedidos/roletas")
async def roletas_em_andamento(user=Depends(require("leads.ver"))):
    from routes_sdr import _atende
    _so_corretor(user)
    pend = {p["roleta_id"]: p async for p in db.roleta_pedidos.find({"corretor_id": user["id"], "status": {"$in": ["pendente", "aprovado"]}}, P)}
    out = []
    async for r in db.roletas.find({"status": "ativa"}, P).sort("nome", 1):
        per = await periodo(r)
        if not per:
            continue
        est, mot = await situacao(r, user)
        if est != "participando" and not _atende(user, r["produto_id"]):
            continue  # só as roletas dos produtos em que o corretor está habilitado (roleta de todos os produtos: qualquer corretor)
        p = pend.get(r["id"])
        if p and p["status"] == "pendente" and est == "livre":
            est = "pendente"
        out.append({"id": r["id"], "nome": r["nome"], "produto_nome": r.get("produto_nome"), "ate": hora(iso(per["ate"])), "h24": bool(per.get("h24")), "situacao": est, "motivo": mot,
                    "pedido_id": p["id"] if p and (est == "pendente" or (p["status"] == "aprovado" and user["id"] in ativos(r))) else None})
    return out


async def _aprovadores(uid):
    """Acima do corretor na hierarquia, quem tem a função de autorizar (administrador e gerente administrativo já recebem todos)."""
    from clonar_acesso import perms_efetivas
    out, vistos = [], set()
    u = await db.users.find_one({"id": uid}, {"_id": 0, "superior_id": 1})
    while u and u.get("superior_id") and u["superior_id"] not in vistos:
        vistos.add(u["superior_id"])
        u = await db.users.find_one({"id": u["superior_id"]}, P)
        if u and u.get("active") and "roleta.autorizar" in await perms_efetivas(u):
            out.append(u["id"])
    return out


async def _ler_selfie(selfie, origem):
    if selfie is None or origem != "camera":
        raise HTTPException(400, "Tire uma selfie agora, pela câmera, para pedir a entrada na roleta. Se a câmera não aparecer, atualize a página")
    img = await selfie.read(8 * 1024 * 1024 + 1)
    if not img or len(img) > 8 * 1024 * 1024 or selfie.content_type not in FOTO_TIPOS:
        raise HTTPException(400, "A selfie precisa ser uma foto de até 8 MB. Tire outra")
    return img


@router.post("/roleta-pedidos")
async def pedir(roleta_id: str = Form(""), motivo: str = Form(""), selfie_origem: str = Form(""), selfie: UploadFile = File(None), user=Depends(require("leads.ver"))):
    from routes_sdr import trava
    _so_corretor(user)
    img = await _ler_selfie(selfie, selfie_origem)
    async with trava(f"pedido|{user['id']}"):  # toque duplo não gera dois pedidos
        r = await db.roletas.find_one({"id": roleta_id}, P)
        per = await periodo(r) if r else None
        if not per:
            raise HTTPException(400, "Esta roleta não está em andamento agora")
        est, mot = await situacao(r, user)
        if est != "livre":
            raise HTTPException(400, mot if est == "bloqueada" else "Você já está participando desta roleta")
        if await db.roleta_pedidos.find_one({"roleta_id": r["id"], "corretor_id": user["id"], "status": "pendente"}, {"_id": 0, "id": 1}):
            raise HTTPException(400, "Você já pediu para entrar nesta roleta: aguarde o gerente")
        try:
            foto = await store_file(img, f"selfie.{FOTO_TIPOS[selfie.content_type]}", selfie.content_type, PASTA, user["id"])
        except Exception as e:
            logger.error(f"roleta_pedidos selfie: {e}")
            raise HTTPException(503, "Não foi possível guardar a selfie agora. Tente de novo em instantes")
        p = {"id": new_id(), "roleta_id": r["id"], "roleta_nome": r["nome"], "corretor_id": user["id"], "corretor_nome": user["name"], "motivo": motivo.strip()[:300],
             "selfie_id": foto["id"], "status": "pendente", "pedido_em": iso(), "vale_ate": iso(per["ate"])}
        await db.roleta_pedidos.insert_one(dict(p))
    await notify("roleta.pedido", "Pedido para entrar na roleta", f"{user['name']} pede para participar da roleta {r['nome']} até {hora(p['vale_ate'])}." + (f" Motivo: {p['motivo']}" if p["motivo"] else ""),
                 None, extra_users=await _aprovadores(user["id"]), link=LINK, chave=f"roleta_pedido|{p['id']}", critico=True)
    return {"id": p["id"]}


# ---------- gerente ----------
async def _na_equipe(user, uid=None):
    """ids da equipe (None = todos), ou se uid é da equipe."""
    ids = None if user["role"] in ("ADMIN", "GERENTE_ADM") else await subordinate_ids(user["id"])
    return ids if uid is None else ids is None or uid in ids


@router.get("/roleta-pedidos")
async def listar(user=Depends(require("roleta.autorizar"))):
    ids = await _na_equipe(user)
    ps = await db.roleta_pedidos.find({"status": {"$in": ["pendente", "aprovado"]}, **({} if ids is None else {"corretor_id": {"$in": list(ids)}})}, P).sort("pedido_em", 1).to_list(300)
    ps = [{**{k: v for k, v in p.items() if k != "selfie_id"}, "tem_selfie": bool(p.get("selfie_id")), "ate": hora(p["vale_ate"])} for p in ps if datetime.fromisoformat(p["vale_ate"]) > now()]
    return {"pendentes": [p for p in ps if p["status"] == "pendente"], "na_roleta": [p for p in ps if p["status"] == "aprovado"]}


async def _pedido(pid):
    p = await db.roleta_pedidos.find_one({"id": pid}, P)
    if not p:
        raise HTTPException(404, "Pedido não encontrado")
    return p


@router.get("/roleta-pedidos/{pid}/selfie")
async def ver_selfie(pid: str, request: Request, user=Depends(require("roleta.autorizar"))):
    """Só quem pode decidir este pedido vê a foto; cada visualização fica registrada."""
    p = await _pedido(pid)
    if not p.get("selfie_id") or not await _na_equipe(user, p["corretor_id"]):
        raise HTTPException(404, "Selfie não encontrada")
    _, data, ct = await read_file(p["selfie_id"])
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "visualizou", "selfie", pid, "selfie do pedido de entrada na roleta", request)
    return Response(content=data, media_type=ct, headers={"Cache-Control": "no-store"})


async def _apagar_selfies():
    """A foto só existe enquanto o pedido espera resposta ou a participação está valendo."""
    async for p in db.roleta_pedidos.find({"selfie_id": {"$ne": None}}, P):
        if p["status"] in ("pendente", "aprovado") and datetime.fromisoformat(p["vale_ate"]) > now():
            continue
        try:
            await purge_file(p["selfie_id"], "lgpd_retencao")
        except Exception as e:  # armazenamento fora do ar: tenta de novo no próximo minuto
            logger.error(f"roleta_pedidos apagar selfie {p['id']}: {e}")
            continue
        await db.roleta_pedidos.update_one({"id": p["id"]}, {"$set": {"selfie_id": None, "selfie_apagada_em": iso()}})


async def _fechar(p, de, status, user=None, **x):
    """Muda o status uma única vez (dois gerentes decidindo juntos: vale o primeiro)."""
    r = await db.roleta_pedidos.update_one({"id": p["id"], "status": de}, {"$set": {"status": status, "decidido_em": iso(), **({"decidido_por": user["name"], "decidido_por_id": user["id"]} if user else {}), **x}})
    return bool(r.modified_count)


async def _avisar(p, titulo, msg, chave):
    await notify("roleta.pedido_resposta", titulo, msg, None, extra_users=[p["corretor_id"]], link=LINK, admins=False, chave=f"roleta_pedido|{p['id']}|{chave}", critico=True, extra={"qualquer_hora": True})


class DecidirIn(BaseModel):
    aprovar: bool
    motivo: str = ""


@router.post("/roleta-pedidos/{pid}/decidir")
async def decidir(pid: str, body: DecidirIn, user=Depends(require("roleta.autorizar"))):
    from routes_sdr import processar_fila, trava
    p = await _pedido(pid)
    if not await _na_equipe(user, p["corretor_id"]):
        raise HTTPException(403, "Corretor fora da sua equipe")
    if p["status"] != "pendente":
        raise HTTPException(400, "Este pedido já foi respondido" + (f" por {p['decidido_por']}" if p.get("decidido_por") else " ou encerrado"))
    if not body.aprovar:
        if not await _fechar(p, "pendente", "recusado", user, resposta=body.motivo.strip()[:300]):
            raise HTTPException(400, "Este pedido já foi respondido")
        await _avisar(p, "Pedido para a roleta não autorizado", f"{user['name']} não autorizou sua entrada na roleta {p['roleta_nome']}." + (f" Motivo: {body.motivo.strip()}" if body.motivo.strip() else ""), "recusado")
        return {"ok": True}
    async with trava(p["roleta_id"]):  # não cruza com uma distribuição em andamento
        r = await db.roletas.find_one({"id": p["roleta_id"]}, P)
        u = await db.users.find_one({"id": p["corretor_id"], "active": True, "pending": {"$ne": True}}, P)
        per = await periodo(r) if r and datetime.fromisoformat(p["vale_ate"]) > now() else None
        if not per or not u:
            await _fechar(p, "pendente", "expirado")
            raise HTTPException(400, "A roleta não está mais em andamento: o pedido foi encerrado" if u else "Corretor inativo: o pedido foi encerrado")
        est, mot = await situacao(r, u)
        if est == "participando":
            await _fechar(p, "pendente", "encerrado")
            raise HTTPException(400, f"{u['name']} já está participando desta roleta")
        if est == "bloqueada":
            raise HTTPException(400, f"{u['name']} está escalado(a) neste plantão e ainda não marcou presença: a entrada é pelo botão \"Estou no plantão\"" if "plantão" in mot else f"{u['name']} não atende o produto desta roleta")
        ate = iso(per["ate"])
        if not await _fechar(p, "pendente", "aprovado", user, vale_ate=ate):
            raise HTTPException(400, "Este pedido já foi respondido")
        # foi autorizado antes, retirado do turno e pediu de novo: vale só o pedido atual
        await db.roleta_pedidos.update_many({"roleta_id": r["id"], "corretor_id": u["id"], "status": "aprovado", "id": {"$ne": pid}}, {"$set": {"status": "encerrado"}})
        desc = f"{u['name']} autorizado(a) a participar da roleta até {hora(ate)} (pedido do corretor)"
        await db.roletas.update_one({"id": r["id"]}, {"$set": {f"temporarios.{u['id']}": {"nome": u["name"], "photo_id": u.get("photo_id"), "ate": ate, "plantao": per["plantao"], "por": user["name"], "pedido_id": pid}},
                                                      "$unset": {f"turno.retirados.{u['id']}": ""}, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
        await periodo(await db.roletas.find_one({"id": r["id"]}, P))  # já entra na lista de membros
    await audit(user, "roleta.pedido_aprovado", "roleta", r["id"], {"corretor": u["name"], "ate": ate})
    await _avisar(p, "Você está na roleta", f"{user['name']} autorizou: você participa da roleta {r['nome']} até {hora(ate)}.", "aprovado")
    await processar_fila(r["id"])
    return {"ok": True, "ate": hora(ate)}


async def _tirar(rid, uid, quem, desc):
    from routes_sdr import trava
    async with trava(rid):
        await db.roletas.update_one({"id": rid}, {"$unset": {f"temporarios.{uid}": ""}, "$push": {"historico": {"data": iso(), "usuario": quem, "descricao": desc}}})
        r = await db.roletas.find_one({"id": rid}, P)
        if r:
            from roleta_plantao import eh_plantao, sync
            await (sync(r) if eh_plantao(r) else garantir(r))


@router.post("/roleta-pedidos/{pid}/sair")
async def sair(pid: str, user=Depends(get_current_user)):
    """Corretor desiste do pedido ou sai antes; gerente retira antes do fim."""
    p = await _pedido(pid)
    proprio = p["corretor_id"] == user["id"]
    if not proprio and not ("roleta.autorizar" in user["permissions"] and await _na_equipe(user, p["corretor_id"])):
        raise HTTPException(403, "Sem permissão para esta ação")
    if proprio and await _fechar(p, "pendente", "cancelado", user):
        return {"ok": True}
    if not await _fechar(p, "aprovado", "encerrado", saiu_por=user["name"]):
        raise HTTPException(400, "Este pedido já foi encerrado")
    await _tirar(p["roleta_id"], p["corretor_id"], user["name"], f"{p['corretor_nome']} saiu da roleta antes do fim do plantão" if proprio else f"{p['corretor_nome']} retirado(a) da roleta (participação temporária)")
    if not proprio:
        await _avisar(p, "Você saiu da roleta", f"{user['name']} encerrou sua participação na roleta {p['roleta_nome']}.", "retirado")
    return {"ok": True}


async def tick():
    """A cada minuto: encerra quem chegou ao fim do plantão e os pedidos que ninguém respondeu."""
    async for p in db.roleta_pedidos.find({"status": "pendente"}, P):
        if datetime.fromisoformat(p["vale_ate"]) <= now() and await _fechar(p, "pendente", "expirado"):
            await _avisar(p, "Pedido para a roleta encerrado", f"O plantão da roleta {p['roleta_nome']} terminou sem resposta do gerente.", "expirado")
    async for r in db.roletas.find({"temporarios": {"$exists": True, "$ne": {}}}, P):
        at = ativos(r)
        for uid, x in r["temporarios"].items():
            if uid in at:
                continue
            await _tirar(r["id"], uid, "Sistema", f"{x['nome']} saiu da roleta: fim do plantão (participação temporária)")
            p = await db.roleta_pedidos.find_one({"id": x["pedido_id"]}, P)
            if p and await _fechar(p, "aprovado", "encerrado"):
                await _avisar(p, "Sua participação na roleta terminou", f"O plantão terminou: você saiu da roleta {r['nome']}.", "fim")
    await _apagar_selfies()
