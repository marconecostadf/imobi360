# Central de Notificações: feed, preferências, aparelhos, fila de push, painel do master e avisos importantes
import asyncio
import re
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from routes_leads import require_any
from core import (db, get_current_user, require, iso, now, new_id, logger, NOTIF_TIPOS, NOTIF_CRITICOS, entregar_push, processar_fila_push,
                  relay_push, PUSH_KEY_OK, notify, subordinate_ids)

router = APIRouter()


# ---------- feed ----------
@router.get("/notifications")
async def listar(tipo: str = "", de: str = "", ate: str = "", q: str = "", lidas: str = "", prioridade: str = "", page: int = 1, limit: int = 20, user=Depends(get_current_user)):
    from notif_central import marcar, PRIO_LABEL
    f = {"user_id": user["id"]}
    if tipo:
        f["tipo"] = tipo
    if prioridade in PRIO_LABEL:
        f["prioridade"] = prioridade
    if de or ate:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        sp = ZoneInfo("America/Sao_Paulo")
        try:
            f["created_at"] = {**({"$gte": iso(datetime.fromisoformat(de).replace(tzinfo=sp))} if de else {}),
                               **({"$lt": iso(datetime.fromisoformat(ate).replace(tzinfo=sp) + timedelta(days=1))} if ate else {})}
        except ValueError:
            raise HTTPException(400, "Data inválida")
    if q.strip():
        rx = {"$regex": re.escape(q.strip()), "$options": "i"}
        f["$or"] = [{"title": rx}, {"message": rx}]
    if lidas in ("sim", "nao"):
        f["read"] = lidas == "sim"
    limit = max(1, min(limit, 100))
    items = await db.notifications.find(f, {"_id": 0, "chave": 0}).sort("created_at", -1).skip((max(page, 1) - 1) * limit).to_list(limit)
    pids = [n["plantao_id"] for n in items if n.get("acao") == "presenca" and n.get("plantao_id")]
    if pids:
        feitos = {p["id"] async for p in db.plantoes.find({"id": {"$in": pids}, "presenca": {"$nin": [None]}}, {"_id": 0, "id": 1})}
        for n in items:
            if n.get("plantao_id") in feitos:
                n["presenca_ok"] = True
    for n in items:
        if not n.get("prioridade"):
            marcar(n)
    return {"items": items, "total": await db.notifications.count_documents(f), "unread": await db.notifications.count_documents({"user_id": user["id"], "read": False}),
            "tipos": NOTIF_TIPOS, "prioridades": PRIO_LABEL}


@router.post("/notifications/{nid}/read")
async def ler(nid: str, user=Depends(get_current_user)):
    r = await db.notifications.update_one({"id": nid, "user_id": user["id"]}, {"$set": {"read": True, "lida_em": iso()}})
    if not r.matched_count:
        raise HTTPException(404, "Notificação não encontrada")
    return {"ok": True}


@router.post("/notifications/read-all")
async def ler_todas(user=Depends(get_current_user)):
    await db.notifications.update_many({"user_id": user["id"], "read": False}, {"$set": {"read": True, "lida_em": iso()}})
    return {"ok": True}


# ---------- preferências ----------
class PrefsIn(BaseModel):
    push_off: list = []
    silencio: dict = {}


@router.get("/me/notif-prefs")
async def get_prefs(user=Depends(get_current_user)):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "notif_prefs": 1}) or {}
    p = u.get("notif_prefs") or {}
    from notif_horario import faixa
    u2 = await db.users.find_one({"id": user["id"]}, {"_id": 0, "notif_horario": 1})
    return {"horario": faixa(u2), "push_off": p.get("push_off") or [], "silencio": {"ativo": False, "inicio": "22:00", "fim": "07:00", **(p.get("silencio") or {})},
            "tipos": NOTIF_TIPOS, "criticos": sorted(NOTIF_CRITICOS)}


@router.put("/me/notif-prefs")
async def put_prefs(body: PrefsIn, user=Depends(get_current_user)):
    off = [t for t in body.push_off if t in NOTIF_TIPOS]
    s = body.silencio or {}
    hh = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
    if s.get("ativo") and not (hh.match(s.get("inicio") or "") and hh.match(s.get("fim") or "")):
        raise HTTPException(400, "Horário de silêncio inválido (use HH:MM)")
    from notif_central import CAT
    u0 = await db.users.find_one({"id": user["id"]}, {"_id": 0, "notif_prefs": 1}) or {}
    off += [k for k in ((u0.get("notif_prefs") or {}).get("push_off") or []) if k in CAT and k not in NOTIF_TIPOS and CAT[k]["prioridade"] != "urgente"]
    await db.users.update_one({"id": user["id"]}, {"$set": {"notif_prefs.push_off": off, "notif_prefs.silencio": {"ativo": bool(s.get("ativo")), "inicio": s.get("inicio") or "22:00", "fim": s.get("fim") or "07:00"}}})
    return {"ok": True}


# ---------- aparelhos ----------
class SubIn(BaseModel):
    subscription: dict
    nome: str = ""
    plataforma: str = "navegador"


@router.get("/push/public-key")
async def push_key(user=Depends(get_current_user)):
    import os
    return {"key": os.environ["VAPID_PUBLIC_KEY"]}


@router.post("/push/subscribe")
async def subscribe(body: SubIn, user=Depends(get_current_user)):
    ep = body.subscription.get("endpoint")
    if not ep:
        raise HTTPException(400, "Assinatura inválida")
    old = await db.push_subs.find_one({"endpoint": ep}, {"_id": 0, "id": 1})
    did = (old or {}).get("id") or new_id()
    await db.push_subs.update_one({"endpoint": ep}, {"$set": {"id": did, "endpoint": ep, "user_id": user["id"], "subscription": body.subscription, "nome": body.nome[:80] or "Navegador",
                                                             "plataforma": body.plataforma, "atualizado_em": iso(), "falhas": 0},
                                                    "$setOnInsert": {"created_at": iso()}}, upsert=True)
    await db.users.update_one({"id": user["id"]}, {"$set": {"push_estado": {"permissao": "granted", "plataforma": body.plataforma, "em": iso()}}, "$unset": {"pedir_push": ""}})
    return {"ok": True, "id": did}


class EstadoIn(BaseModel):
    permissao: str
    plataforma: str = "navegador"
    erro: str = ""


@router.post("/push/estado")
async def estado(body: EstadoIn, user=Depends(get_current_user)):
    if body.permissao not in ("granted", "denied", "default", "unsupported", "ios_nao_instalado", "erro"):
        raise HTTPException(400, "Estado inválido")
    tem = await db.push_subs.count_documents({"user_id": user["id"]}) + await db.push_relay_devices.count_documents({"user_id": user["id"], "token": {"$exists": True}}) + await db.expo_push_tokens.count_documents({"user_id": user["id"]})
    if tem and body.permissao != "granted":
        return {"ok": True, "ignorado": "usuário já tem aparelhos ativos"}
    await db.users.update_one({"id": user["id"]}, {"$set": {"push_estado": {"permissao": body.permissao, "plataforma": body.plataforma, "erro": body.erro[:200], "em": iso()}}})
    return {"ok": True}


class RelayIn(BaseModel):
    platform: str
    device_token: str
    nome: str = ""


@router.post("/register-push", status_code=201)
async def register_push(body: RelayIn, user=Depends(get_current_user)):
    """App Android/iOS: guarda o token nativo (FCM) do aparelho para o envio direto pelo Firebase."""
    import hashlib
    if body.platform not in ("android", "ios") or len(body.device_token) < 20:
        raise HTTPException(400, "Aparelho inválido")
    h = hashlib.sha256(body.device_token.encode()).hexdigest()[:24]
    st = "registrado"
    await db.push_relay_devices.update_one({"hash": h}, {"$set": {"hash": h, "token": body.device_token, "user_id": user["id"], "plataforma": body.platform, "nome": body.nome[:80] or f"App {body.platform}",
                                                                  "status": st, "atualizado_em": iso()}, "$setOnInsert": {"id": new_id(), "created_at": iso()}}, upsert=True)
    await db.users.update_one({"id": user["id"]}, {"$set": {"push_estado": {"permissao": "granted", "plataforma": body.platform, "em": iso()}}, "$unset": {"pedir_push": ""}})
    return {"status": st}


async def _aparelhos(uid):
    if not await db.users.find_one({"id": uid}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Usuário não encontrado")
    out = [{"id": s["id"], "tipo": "web", "nome": s.get("nome") or "Navegador", "plataforma": s.get("plataforma") or "navegador", "created_at": s.get("created_at"),
            "ultimo_ok": s.get("ultimo_ok"), "falhas": s.get("falhas", 0)} for s in await db.push_subs.find({"user_id": uid}, {"_id": 0}).to_list(50) if s.get("id")]
    out += [{"id": t["token"][-12:], "tipo": "expo", "nome": f"App {t.get('platform') or ''}".strip(), "plataforma": t.get("platform") or "android", "created_at": t.get("created_at")}
            for t in await db.expo_push_tokens.find({"user_id": uid}, {"_id": 0}).to_list(50)]
    out += [{"id": d["id"], "tipo": "app", "nome": d.get("nome"), "plataforma": d["plataforma"], "created_at": d.get("created_at"), "status": d.get("status")}
            for d in await db.push_relay_devices.find({"user_id": uid}, {"_id": 0}).to_list(50)]
    return out


@router.get("/me/dispositivos")
async def meus_aparelhos(user=Depends(get_current_user)):
    u = await db.users.find_one({"id": user["id"]}, {"_id": 0, "push_estado": 1}) or {}
    return {"aparelhos": await _aparelhos(user["id"]), "estado": u.get("push_estado")}


@router.delete("/me/dispositivos/{did}")
async def remover_aparelho(did: str, user=Depends(get_current_user)):
    n = (await db.push_subs.delete_one({"id": did, "user_id": user["id"]})).deleted_count
    n += (await db.push_relay_devices.delete_one({"id": did, "user_id": user["id"]})).deleted_count
    if not n:
        n = (await db.expo_push_tokens.delete_many({"user_id": user["id"], "token": {"$regex": re.escape(did) + "$"}})).deleted_count
    if not n:
        raise HTTPException(404, "Aparelho não encontrado")
    return {"ok": True}


class TesteIn(BaseModel):
    endpoint: str = ""


@router.post("/push/test")
async def testar(body: TesteIn = TesteIn(), user=Depends(get_current_user)):
    did = None
    if body.endpoint:
        s = await db.push_subs.find_one({"endpoint": body.endpoint, "user_id": user["id"]}, {"_id": 0, "id": 1})
        if not s:
            raise HTTPException(400, "Este aparelho ainda não está inscrito. Toque em \"Ativar notificações\".")
        did = s["id"]
    r = await entregar_push(user["id"], "Imobi360 – LUH Imóveis", "Teste: as notificações estão funcionando neste aparelho.", "/notificacoes", device_id=did)
    if not r["aparelhos"]:
        raise HTTPException(400, "Nenhum aparelho com notificações ativadas")
    await db.notifications.insert_one({"id": new_id(), "user_id": user["id"], "event": "sistema.push_teste", "tipo": "sistema", "title": "Push de teste",
                                       "message": f"Enviado para {r['aparelhos']} aparelho(s); entregue em {r['ok']}.", "link": "/notificacoes", "read": False, "created_at": iso(),
                                       "canais": ["dashboard", "push"], "push_status": "entregue" if r["ok"] else "falhou"})
    return {"aparelhos": r["aparelhos"], "entregues": r["ok"], "erros": r["erros"]}


# ---------- master: status, painel, reenvio do pedido ----------
async def status_push(u, aparelhos):
    if aparelhos:
        return "ativo"
    return "bloqueado" if ((u.get("push_estado") or {}).get("permissao") in ("denied", "erro")) else "sem_aparelho"


@router.get("/push/painel")
async def painel(user=Depends(require("integracoes.gerenciar"))):
    us = await db.users.find({"active": True, "pending": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "push_estado": 1, "pedir_push": 1}).sort("name", 1).to_list(2000)
    out, cont = [], {"ativo": 0, "bloqueado": 0, "sem_aparelho": 0}
    for u in us:
        n = await db.push_subs.count_documents({"user_id": u["id"]}) + await db.expo_push_tokens.count_documents({"user_id": u["id"]}) + await db.push_relay_devices.count_documents({"user_id": u["id"]})
        st = await status_push(u, n)
        cont[st] += 1
        out.append({"id": u["id"], "nome": u["name"], "role": u["role"], "aparelhos": n, "status": st, "estado": u.get("push_estado"), "pedido_reenviado": bool(u.get("pedir_push"))})
    desde = iso(now() - timedelta(days=7))
    ent = {}
    async for g in db.notifications.aggregate([{"$match": {"created_at": {"$gte": desde}}}, {"$group": {"_id": "$push_status", "n": {"$sum": 1}}}]):
        ent[g["_id"] or "sem_registro"] = g["n"]
    return {"contagem": cont, "usuarios": out, "entregas_7d": ent, "fila": {"pendentes": await db.push_fila.count_documents({"status": {"$in": ["pendente", "enviando"]}}),
                                                                          "falhas": await db.push_fila.count_documents({"status": "falhou"})}}


def _erro_txt(e):
    e = str(e or "")
    if "FirebaseApp is not initialized" in e:
        return "App instalado SEM o Firebase (APK gerado sem o google-services.json): instale um build novo (1.0.11 ou mais)"
    return f"Erro ao registrar o aparelho: {e[:160]}" if e else "Erro ao registrar o aparelho"


@router.get("/push/celulares")
async def celulares(user=Depends(require_any("integracoes.gerenciar", "equipe.editar"))):
    """Quais celulares da equipe já aceitaram as notificações (app Android) e quais ainda faltam."""
    us = await db.users.find({"active": True, "pending": {"$ne": True}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "push_estado": 1, "pedir_push": 1}).sort("name", 1).to_list(2000)
    out, cont = [], {"celular": 0, "erro_app": 0, "so_navegador": 0, "bloqueado": 0, "falta": 0}
    for u in us:
        cel = [{"nome": d.get("nome") or "App Android", "status": d.get("status") or "registrado", "em": d.get("atualizado_em") or d.get("created_at")}
               for d in await db.push_relay_devices.find({"user_id": u["id"], "token": {"$exists": True}}, {"_id": 0}).to_list(20)]
        cel += [{"nome": f"App {t.get('platform') or 'android'}", "status": "registrado", "em": t.get("created_at")} for t in await db.expo_push_tokens.find({"user_id": u["id"]}, {"_id": 0}).to_list(20)]
        web = await db.push_subs.count_documents({"user_id": u["id"]})
        est = u.get("push_estado") or {}
        st = "celular" if cel else "erro_app" if est.get("permissao") == "erro" and est.get("plataforma") in ("android", "ios") else "so_navegador" if web else "bloqueado" if est.get("permissao") in ("denied", "erro") else "falta"
        cont[st] += 1
        out.append({"id": u["id"], "nome": u["name"], "role": u["role"], "status": st, "celulares": cel, "navegadores": web,
                    "ultimo_estado": est.get("em"), "erro": _erro_txt(est.get("erro")) if st == "erro_app" else None, "pedido_reenviado": bool(u.get("pedir_push"))})
    return {"contagem": cont, "usuarios": out}


class PedirIn(BaseModel):
    user_ids: list = []


@router.post("/push/pedir-ativacao")
async def pedir(body: PedirIn, user=Depends(require_any("integracoes.gerenciar", "equipe.editar"))):
    alvo = body.user_ids
    if not alvo:
        p = await celulares(user)
        alvo = [u["id"] for u in p["usuarios"] if u["status"] != "celular"]
    if not alvo:
        raise HTTPException(400, "Todos já estão com as notificações ativas")
    await db.users.update_many({"id": {"$in": alvo}}, {"$set": {"pedir_push": True}})
    await notify("sistema.ativar_push", "Ative as notificações", "Ative as notificações neste aparelho para receber leads, visitas, plantões e aprovações na hora.",
                 extra_users=alvo, link="/perfil#notificacoes", admins=False, chave=f"ativar_push|{iso()[:13]}")
    return {"enviados": len(alvo)}


@router.get("/push/status")
async def status(user=Depends(require("integracoes.gerenciar"))):
    import os
    return {"web_push": bool(os.environ.get("VAPID_PUBLIC_KEY") and os.environ.get("VAPID_PRIVATE_KEY")), "vapid_publica": (os.environ.get("VAPID_PUBLIC_KEY") or "")[:12] + "…",
            "app_relay": bool(await db.settings.find_one({"id": "firebase_sa", "cifrado": {"$exists": True}})), "app_firebase": True, "inscritos_web": await db.push_subs.count_documents({}), "app_expo": await db.expo_push_tokens.count_documents({}),
            "app_relay_aparelhos": await db.push_relay_devices.count_documents({}),
            "ultimas_falhas": await db.push_fila.find({"status": {"$in": ["falhou", "pendente"]}, "erro": {"$exists": True}}, {"_id": 0, "title": 1, "erro": 1, "tentativas": 1, "created_at": 1}).sort("created_at", -1).to_list(5)}


# ---------- avisos importantes (pendências que somem quando resolvidas) ----------
def _a(id_, titulo, texto, link, nivel="alerta"):
    return {"id": id_, "titulo": titulo, "texto": texto, "link": link, "nivel": nivel}


@router.get("/avisos-importantes")
async def avisos(versao: str = "", plataforma: str = "web", user=Depends(get_current_user)):
    perms, uid, out = set(user["permissions"]), user["id"], []
    equipe = None if user["role"] in ("ADMIN", "GERENTE_ADM") else list(await subordinate_ids(uid) | {uid})
    eq = {} if equipe is None else {"corretor_id": {"$in": equipe}}
    if "propostas.decidir" in perms:
        n = await db.propostas.count_documents({**eq, "status": "aguardando_aprovacao", **({"corretor_id": {"$in": [x for x in equipe if x != uid]}} if equipe else {})})
        if n:
            out.append(_a("propostas", f"{n} proposta(s) aguardando sua aprovação", "Aprove, devolva ou recuse.", "/propostas", "critico"))
    if "usuarios.aprovar" in perms:
        n = await db.users.count_documents({"pending": True, "recusado": {"$ne": True}, "$or": [{"cadastro_completo": True}, {"self_signup": True}], **({} if equipe is None else {"superior_id": uid})})
        if n:
            out.append(_a("cadastros", f"{n} cadastro(s) aguardando aprovação", "Confira os dados da equipe.", "/aprovacoes-usuarios", "critico"))
    n = await db.imoveis.count_documents({"publicacao": "pendente", **({} if user["role"] == "ADMIN" else {"gerente_id": uid})}) if user["role"] in ("ADMIN", "GERENTE", "GERENTE_ADM") else 0
    if n:
        out.append(_a("imoveis", f"{n} imóvel(is) aguardando aprovação", "Publicação de imóvel de terceiros.", "/imoveis?aba=aprovar", "critico"))
    if "reserva.aprovar" in perms:
        n = await db.reservas.count_documents({**eq, "tipo": "extra", "status": "pendente"})
        if n:
            out.append(_a("reservas_extra", f"{n} pedido(s) de reserva extra", "Aguardando sua decisão.", "/reservas"))
    lim = iso(now() + timedelta(minutes=15))
    for ld in await db.leads.find({"corretor_id": uid, "timer.inicio": {"$exists": True}, "timer.atendido_em": None, "timer.vencido_em": None}, {"_id": 0, "id": 1, "nome": 1, "timer": 1}).to_list(50):
        from datetime import datetime
        fim = datetime.fromisoformat(ld["timer"]["inicio"]) + timedelta(seconds=ld["timer"].get("prazo_s") or 0)
        if iso(fim) <= lim:
            out.append(_a(f"timer_{ld['id']}", f"Timer do lead {ld['nome']} vencendo", "Atenda o lead antes do prazo.", f"/meus-leads?lead={ld['id']}", "critico"))
    for a in await db.agenda.find({"corretor_id": uid, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": iso(), "$lte": iso(now() + timedelta(hours=2))}},
                                  {"_id": 0, "id": 1, "lead_nome": 1, "inicio": 1, "tipo": 1}).to_list(10):
        out.append(_a(f"visita_{a['id']}", f"Visita com {a.get('lead_nome') or 'cliente'} em até 2 horas", a["inicio"][11:16], "/agenda", "critico"))
    for r in await db.reservas.find({"corretor_id": uid, "status": "ativa", "expires_at": {"$gte": iso(), "$lte": iso(now() + timedelta(hours=24))}}, {"_id": 0, "id": 1, "expires_at": 1}).to_list(10):
        out.append(_a(f"reserva_{r['id']}", "Reserva vencendo", "Vence em menos de 24h.", "/reservas"))
    if versao:
        from routes_app import versao_para, vkey, plat_versao, q_publicadas
        vs = await db.app_versoes.find(q_publicadas(user), {"_id": 0}).to_list(200)
        ult = versao_para(vs, user.get("perfil") or user["role"], plat_versao(plataforma))
        if ult and vkey(versao) < vkey(ult["numero"]):
            out.append(_a("versao", f"Nova versão {ult['numero']} do app", "Atualize para continuar recebendo as novidades.", "/sobre", "critico" if ult.get("tipo") == "obrigatoria" else "info"))
    for a in await db.autocadastros.find({"corretor_id": uid, "status": "recebido"}, {"_id": 0, "id": 1, "dados.nome": 1, "reenvio": 1}).to_list(20):
        acao = "reenviou" if a.get("reenvio") else "finalizou"
        out.append(_a(f"autocadastro_{a['id']}", f"{(a.get('dados') or {}).get('nome', 'Cliente')} {acao} o cadastro – confira e valide", "Validar e cadastrar ou devolver ao cliente.", f"/autocadastro/{a['id']}", "critico"))
    u = await db.users.find_one({"id": uid}, {"_id": 0, "pedir_push": 1})
    if (u or {}).get("pedir_push"):
        out.append(_a("push", "Ative as notificações", "Você ainda não ativou as notificações neste aparelho.", "/perfil#notificacoes", "info"))
    return out


async def fila_job():
    from core import tipo_notif
    try:
        async for n in db.notifications.find({"tipo": {"$exists": False}}, {"_id": 0, "id": 1, "event": 1}):
            await db.notifications.update_one({"id": n["id"]}, {"$set": {"tipo": tipo_notif(n.get("event")), "critico": n.get("event") in NOTIF_CRITICOS}})
        from notif_central import classificar
        async for n in db.notifications.find({"prioridade": {"$exists": False}}, {"_id": 0, "id": 1, "event": 1, "critico": 1, "urgente": 1}):
            c = classificar(n.get("event"), n.get("critico"), n)
            await db.notifications.update_one({"id": n["id"]}, {"$set": {"prioridade": c["prioridade"], "categoria": c["chave"]}})
    except Exception as e:
        logger.warning(f"backfill tipo: {e}")
    from notif_central import marcar
    while True:
        await asyncio.sleep(30)
        try:
            async for n in db.notifications.find({"prioridade": {"$exists": False}}, {"_id": 0, "id": 1, "event": 1, "critico": 1, "urgente": 1}).limit(500):
                m = marcar(n)
                await db.notifications.update_one({"id": n["id"]}, {"$set": {"prioridade": m["prioridade"], "categoria": m["categoria"]}})
            await processar_fila_push()
            await db.push_fila.delete_many({"status": {"$nin": ["pendente", "enviando"]}, "created_at": {"$lt": iso(now() - timedelta(days=30))}})
            await db.push_fila.update_many({"status": "enviando", "proxima": {"$lt": iso(now() - timedelta(minutes=10))}}, {"$set": {"status": "pendente"}})
        except Exception as e:
            logger.exception(f"fila_job: {e}")
