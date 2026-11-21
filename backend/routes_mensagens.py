"""Mensagens para a Equipe e Mensagens para Clientes: cadastro, agendamento, envio (app/push/e-mail/lista WhatsApp) e histórico."""
import asyncio
import calendar
import re
import secrets
from datetime import datetime, timedelta
from html import escape
from typing import Optional
from urllib.parse import quote
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel

from core import (db, iso, new_id, get_current_user, require, audit, store_file, read_file, send_email, email_template, send_push,
                  subordinate_ids, only_digits, logger, remetente, wa_num)

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
PUBLIC_URL = __import__("os").environ["APP_PUBLIC_URL"].rstrip("/")
TIPOS_AG = ("aniversario", "datas", "dia_mes", "dia_semana", "unica")
MODELOS = {
    "equipe": [
        {"titulo": "Feliz aniversário!", "texto": "Feliz aniversário, {PRIMEIRO_NOME}! Toda a equipe da LUH Imóveis deseja um ano de muitas conquistas e vendas!",
         "agendamento": {"tipo": "aniversario", "avisar_equipe": False}},
        {"titulo": "Feliz Natal!", "texto": "{PRIMEIRO_NOME}, a LUH Imóveis deseja a você e sua família um Feliz Natal!", "agendamento": {"tipo": "datas", "datas": ["12-24"]}},
        {"titulo": "Feliz Ano Novo!", "texto": "{PRIMEIRO_NOME}, que o novo ano traga muitas conquistas e vendas! Feliz Ano Novo da LUH Imóveis.", "agendamento": {"tipo": "datas", "datas": ["12-31"]}},
    ],
    "clientes": [
        {"titulo": "Aniversário", "tipo_cliente": "aniversario", "texto": "Feliz aniversário, {PRIMEIRO_NOME}! Aqui é {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Desejo a você um ano cheio de realizações.",
         "agendamento": {"tipo": "aniversario"}},
        {"titulo": "Natal", "tipo_cliente": "natal", "texto": "{PRIMEIRO_NOME}, a LUH Imóveis deseja a você e sua família um Feliz Natal!", "agendamento": {"tipo": "datas", "datas": ["12-24"]}},
        {"titulo": "Ano Novo", "tipo_cliente": "ano_novo", "texto": "{PRIMEIRO_NOME}, que o novo ano traga muitas conquistas! Feliz Ano Novo da LUH Imóveis.", "agendamento": {"tipo": "datas", "datas": ["12-31"]}},
    ],
}
COMEMORATIVAS = ["Dia das Mães", "Dia dos Pais", "Dia do Cliente", "Páscoa", "Dia da Mulher"]


def hoje():
    return datetime.now(TZ)


def _perm(publico, user):
    need = "mensagens.equipe" if publico == "equipe" else "mensagens.clientes"
    if need not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")


class MsgIn(BaseModel):
    publico: str
    titulo: str
    texto: str
    fotos: list = []
    link: str = ""
    tipo_cliente: str = "promocional"
    destinatarios: dict = {"modo": "todos"}
    agendamento: dict = {"tipo": "unica"}
    horario: str = "09:00"
    vigencia_ini: str = ""
    vigencia_fim: Optional[str] = ""
    status: str = "ativa"
    canais: dict = {"app": True, "email": True, "whatsapp": True}


def _valida(b: MsgIn):
    if b.publico not in ("equipe", "clientes") or not b.titulo.strip() or not b.texto.strip():
        raise HTTPException(400, "Informe público, título e texto")
    ag = b.agendamento or {}
    if ag.get("tipo") not in TIPOS_AG:
        raise HTTPException(400, "Tipo de agendamento inválido")
    if ag["tipo"] == "datas" and not ag.get("datas"):
        raise HTTPException(400, "Marque ao menos uma data no calendário")
    if ag["tipo"] == "dia_mes" and not ag.get("dias_mes"):
        raise HTTPException(400, "Escolha ao menos um dia do mês")
    if ag["tipo"] == "dia_semana" and not ag.get("dias_semana"):
        raise HTTPException(400, "Escolha ao menos um dia da semana")
    if ag["tipo"] == "unica" and not ag.get("agora") and not ag.get("data"):
        raise HTTPException(400, "Informe a data do envio único ou marque enviar agora")
    if b.status not in ("ativa", "pausada"):
        raise HTTPException(400, "Status inválido")


async def seed_modelos():
    for pub, items in MODELOS.items():
        if await db.mensagens.count_documents({"publico": pub, "modelo": True}):
            continue
        for m in items:
            await db.mensagens.insert_one({"id": new_id(), "publico": pub, "modelo": True, "fotos": [], "link": "", "tipo_cliente": m.get("tipo_cliente", ""),
                                           "destinatarios": {"modo": "todos"}, "horario": "09:00", "vigencia_ini": "", "vigencia_fim": "", "status": "ativa",
                                           "canais": {"app": True, "email": True, "whatsapp": True}, "owner_id": None, "created_by": "Sistema",
                                           "created_at": iso(), "ultimo_envio": {}, **{k: m[k] for k in ("titulo", "texto", "agendamento")}})


async def _scope(user, publico):
    if publico == "clientes" and user["role"] in ("CORRETOR", "SDR"):
        return {"$or": [{"owner_id": user["id"]}, {"modelo": True}]}
    return {}


@router.get("/mensagens")
async def listar(publico: str, user=Depends(get_current_user)):
    _perm(publico, user)
    items = await db.mensagens.find({"publico": publico, **(await _scope(user, publico))}, {"_id": 0}).sort([("modelo", -1), ("created_at", -1)]).to_list(500)
    return {"items": items, "comemorativas": COMEMORATIVAS}


@router.post("/mensagens")
async def criar(body: MsgIn, user=Depends(get_current_user)):
    _perm(body.publico, user)
    _valida(body)
    d = {"id": new_id(), **body.model_dump(), "modelo": False, "owner_id": user["id"] if body.publico == "clientes" and user["role"] in ("CORRETOR", "SDR") else None,
         "created_by": user["name"], "created_by_id": user["id"], "created_at": iso(), "ultimo_envio": {}}
    await db.mensagens.insert_one(dict(d))
    await audit(user, "mensagem.criada", "mensagem", d["id"], {"titulo": d["titulo"], "publico": d["publico"]})
    if (d["agendamento"] or {}).get("agora") and d["status"] == "ativa":
        asyncio.create_task(disparar(d, hoje(), forcar=True))
    d.pop("_id", None)
    return d


async def _get(mid, user):
    m = await db.mensagens.find_one({"id": mid}, {"_id": 0})
    if not m:
        raise HTTPException(404, "Mensagem não encontrada")
    _perm(m["publico"], user)
    if m["publico"] == "clientes" and user["role"] in ("CORRETOR", "SDR") and m.get("owner_id") not in (user["id"], None):
        raise HTTPException(403, "Mensagem de outro corretor")
    return m


@router.put("/mensagens/{mid}")
async def editar(mid: str, body: MsgIn, user=Depends(get_current_user)):
    m = await _get(mid, user)
    if m.get("modelo") and m["publico"] == "clientes" and user["role"] in ("CORRETOR", "SDR"):
        raise HTTPException(403, "Modelos só podem ser editados pelo gerente")
    _valida(body)
    d = body.model_dump()
    d["publico"] = m["publico"]
    await db.mensagens.update_one({"id": mid}, {"$set": d})
    await audit(user, "mensagem.editada", "mensagem", mid, {"titulo": d["titulo"]})
    return {"ok": True}


@router.delete("/mensagens/{mid}")
async def excluir(mid: str, user=Depends(get_current_user)):
    m = await _get(mid, user)
    if m.get("modelo"):
        raise HTTPException(400, "Modelos não podem ser excluídos; pause se não quiser usar")
    await db.mensagens.delete_one({"id": mid})
    return {"ok": True}


@router.post("/mensagens/fotos")
async def upload_foto(file: UploadFile = File(...), user=Depends(get_current_user)):
    data = await file.read()
    if len(data) > 8 * 1024 * 1024 or not (file.content_type or "").startswith("image/"):
        raise HTTPException(400, "Envie uma imagem de até 8MB")
    rec = await store_file(data, file.filename, file.content_type, "mensagens", user["id"])
    return {"id": rec["id"], "url": f"/api/public/msg-foto/{rec['id']}"}


@router.get("/public/msg-foto/{fid}")
async def foto_publica(fid: str):
    rec = await db.files.find_one({"id": fid, "folder": "mensagens", "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Imagem não encontrada")
    _, data, ct = await read_file(fid)
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=86400"})


def render(texto, ctx):
    for k, v in ctx.items():
        texto = texto.replace("{" + k + "}", v or "")
    return texto


def _bday_match(bd, d):
    if not bd or len(bd) < 10:
        return False
    mm, dd = int(bd[5:7]), int(bd[8:10])
    if mm == 2 and dd == 29 and not calendar.isleap(d.year):
        dd = 28
    return (mm, dd) == (d.month, d.day)


def agenda_hoje(m, d):
    ag = m.get("agendamento") or {}
    ds = d.strftime("%Y-%m-%d")
    if m.get("vigencia_ini") and ds < m["vigencia_ini"]:
        return False
    if m.get("vigencia_fim") and ds > m["vigencia_fim"]:
        return False
    t = ag.get("tipo")
    if t == "aniversario":
        return True
    if t == "datas":
        return any(x in (ds, ds[5:]) for x in ag.get("datas", []))
    if t == "dia_mes":
        ult = calendar.monthrange(d.year, d.month)[1]
        return any(min(int(x), ult) == d.day for x in ag.get("dias_mes", []))
    if t == "dia_semana":
        return d.isoweekday() % 7 in [int(x) for x in ag.get("dias_semana", [])]
    if t == "unica":
        return (ag.get("data") or "")[:10] == ds
    return False


async def _equipe_alvos(m):
    dest = m.get("destinatarios") or {}
    q = {"active": True, "pending": {"$ne": True}, "role": {"$ne": "ADMIN"}}
    if dest.get("modo") == "especificos":
        q["id"] = {"$in": dest.get("ids", [])}
    elif dest.get("modo") == "filtro":
        if dest.get("perfis"):
            q["role"] = {"$in": dest["perfis"]}
        if dest.get("equipe_de"):
            q["id"] = {"$in": list(await subordinate_ids(dest["equipe_de"]))}
    return await db.users.find(q, {"_id": 0, "id": 1, "name": 1, "birth_date": 1, "superior_id": 1, "phone": 1, "email": 1}).to_list(2000)


async def _clientes_alvos(m):
    dest = m.get("destinatarios") or {}
    q = {"tipos": "cliente"}
    if m.get("owner_id"):
        q["owner_id"] = m["owner_id"]
    if dest.get("modo") == "especificos":
        q["id"] = {"$in": dest.get("ids", [])}
    elif dest.get("modo") == "filtro":
        f = dest.get("filtros") or {}
        if f.get("corretor_id"):
            q["owner_id"] = f["corretor_id"] if not m.get("owner_id") else m["owner_id"]
        if f.get("cidade"):
            q["endereco.cidade"] = {"$regex": f"^{re.escape(f['cidade'])}$", "$options": "i"}
        if f.get("produto"):
            q["produtos_interesse"] = f["produto"]
        if f.get("loteamento_comprado"):
            ids = await db.propostas.distinct("cliente_id", {"loteamento_id": f["loteamento_comprado"], "status": {"$ne": "cancelada"}})
            q["id"] = {"$in": ids}
        lq = {}
        if f.get("situacao_crm"):
            lq["crm_etapa"] = f["situacao_crm"]
        if f.get("motivo_encerramento"):
            lq["$or"] = [{"motivo_encerramento": f["motivo_encerramento"]}, {"encerramento.motivo": f["motivo_encerramento"]}]
        if lq:
            fones = [only_digits(x) for x in await db.leads.distinct("telefone", lq)]
            q["$or"] = [{"telefone": {"$in": fones}}, {"whatsapp": {"$in": fones}}]
    q["aceita_promocional"] = True
    return await db.people.find(q, {"_id": 0}).to_list(5000)


async def _token_descadastro(p):
    if p.get("descadastro_token"):
        return p["descadastro_token"]
    t = secrets.token_urlsafe(16)
    await db.people.update_one({"id": p["id"]}, {"$set": {"descadastro_token": t}})
    return t


async def disparar(m, d, forcar=False, so_para=None, marcar=True):
    ds = d.strftime("%Y-%m-%d")
    fotos = [f"{PUBLIC_URL}/api/public/msg-foto/{f}" for f in m.get("fotos", [])]
    aniv = (m.get("agendamento") or {}).get("tipo") == "aniversario"
    envios = []
    if m["publico"] == "equipe":
        alvos = so_para or await _equipe_alvos(m)
        if aniv and not so_para:
            alvos = [u for u in alvos if _bday_match(u.get("birth_date"), d)]
        for u in alvos:
            sup = await db.users.find_one({"id": u.get("superior_id")}, {"_id": 0, "name": 1}) if u.get("superior_id") else None
            ctx = {"NOME": u["name"], "PRIMEIRO_NOME": u["name"].split()[0].title(), "DATA": d.strftime("%d/%m/%Y"), "EQUIPE": (sup or {}).get("name", "LUH Imóveis")}
            tit, txt = render(m["titulo"], ctx), render(m["texto"], ctx)
            nid = new_id()
            await db.notifications.insert_one({"id": nid, "user_id": u["id"], "event": "mensagem.equipe", "title": tit, "message": txt, "link": "/atividades",
                                               "read": False, "created_at": iso(), "mensagem_id": m["id"], "fotos": fotos})
            asyncio.create_task(send_push([u["id"]], tit, txt, "/atividades"))
            wa = f"https://wa.me/{wa_num(u.get('phone'))}?text={quote(txt + (' ' + fotos[0] if fotos else ''))}" if u.get("phone") else None
            envios.append({"destinatario_id": u["id"], "destinatario": u["name"], "canal": "app", "status": "entregue", "notification_id": nid, "texto": txt, "whatsapp_url": wa})
            if aniv and (m.get("agendamento") or {}).get("avisar_equipe") and not so_para:
                colegas = [x["id"] for x in await _equipe_alvos({"destinatarios": {"modo": "todos"}}) if x["id"] != u["id"]]
                if colegas:
                    await db.notifications.insert_many([{"id": new_id(), "user_id": c, "event": "mensagem.equipe", "title": "Aniversário na equipe",
                                                         "message": f"Hoje é aniversário de {u['name']}", "link": "/atividades", "read": False, "created_at": iso()} for c in colegas])
    else:
        alvos = so_para or await _clientes_alvos(m)
        if aniv and not so_para:
            alvos = [p for p in alvos if _bday_match(p.get("data_nascimento"), d)]
        cor_cache, lot_cache = {}, {}
        for p in alvos:
            cid = p.get("owner_id")
            if cid not in cor_cache:
                cor_cache[cid] = await db.users.find_one({"id": cid}, {"_id": 0, "id": 1, "name": 1, "phone": 1, "role": 1, "genero": 1}) or {}
            cor = cor_cache[cid]
            lid = (p.get("produtos_interesse") or [""])[0] if isinstance(p.get("produtos_interesse"), list) else ""
            if lid not in lot_cache:
                lot_cache[lid] = ((await db.loteamentos.find_one({"id": lid}, {"_id": 0, "nome": 1})) or {}).get("nome", "") if lid else ""
            lot = lot_cache[lid]
            ctx = {"NOME_CLIENTE": p.get("nome", ""), "PRIMEIRO_NOME": (p.get("nome") or " ").split()[0].title(), "NOME_CORRETOR": cor.get("name", "LUH Imóveis"),
                   "TELEFONE_CORRETOR": cor.get("phone", ""), "LOTEAMENTO": lot, **remetente(cor)}
            txt = render(m["texto"], ctx)
            if m.get("link"):
                txt += f"\n{m['link']}"
            tok = await _token_descadastro(p) if not so_para else "teste"
            desc_url = f"{PUBLIC_URL}/api/public/descadastro/{tok}"
            canais = m.get("canais") or {}
            if canais.get("email") and p.get("email"):
                html = email_template(render(m["titulo"], ctx), [escape(txt).replace("\n", "<br>")] + [f'<img src="{escape(f)}" style="max-width:100%;border-radius:8px">' for f in fotos] +
                                      [f'<a href="{escape(desc_url)}" style="font-size:12px;color:#64748b">Não quero mais receber estas mensagens</a>'])
                ok, _ = await send_email(to=p["email"], subject=render(m["titulo"], ctx), html=html, cliente=True)
                envios.append({"destinatario_id": p["id"], "destinatario": p.get("nome"), "canal": "email", "status": "entregue" if ok else "falhou", "texto": txt})
            fone = only_digits(p.get("whatsapp") or p.get("telefone"))
            if canais.get("whatsapp") and fone:
                wtxt = txt + (f"\n{fotos[0]}" if fotos else "") + "\n\nPara não receber mais, responda SAIR."
                envios.append({"destinatario_id": p["id"], "destinatario": p.get("nome"), "canal": "whatsapp", "status": "pendente", "texto": wtxt, "corretor_id": cid,
                               "whatsapp_url": f"https://wa.me/{wa_num(fone)}?text={quote(wtxt)}", "descadastro_url": desc_url})
            if cid and aniv:
                await db.notifications.insert_one({"id": new_id(), "user_id": cid, "event": "mensagem.cliente_aniversario", "title": "Aniversário de cliente",
                                                   "message": f"Hoje é aniversário do seu cliente {p.get('nome')}", "link": "/mensagens-clientes?aba=whatsapp",
                                                   "read": False, "created_at": iso()})
    if envios:
        await db.mensagens_envios.insert_many([{"id": new_id(), "mensagem_id": m["id"], "titulo": m["titulo"], "publico": m["publico"], "data": ds, "enviado_em": iso(),
                                                "enviado_por": "Teste" if so_para else ("Automático" if not forcar else m.get("created_by", "")), "teste": bool(so_para), **e} for e in envios])
    if not so_para and marcar:
        await db.mensagens.update_one({"id": m["id"]}, {"$set": {"ultimo_envio": {"data": ds, "em": iso(), "qtd": len(envios)}}})
    return len(envios)


async def mensagens_job():
    await seed_modelos()
    while True:
        try:
            d = hoje()
            hm = d.strftime("%H:%M")
            ds = d.strftime("%Y-%m-%d")
            async for m in db.mensagens.find({"status": "ativa", "ultimo_envio.data": {"$ne": ds}}, {"_id": 0}):
                ag = m.get("agendamento") or {}
                hora = ((ag.get("data") or "")[11:16] if ag.get("tipo") == "unica" and len(ag.get("data") or "") > 10 else m.get("horario") or "09:00")
                if agenda_hoje(m, d) and hm >= hora:
                    await disparar(m, d)
                    if ag.get("tipo") == "unica":
                        await db.mensagens.update_one({"id": m["id"]}, {"$set": {"status": "pausada"}})
        except Exception as e:
            logger.exception(f"mensagens_job: {e}")
        await asyncio.sleep(60)


class PreviewIn(BaseModel):
    msg: MsgIn


@router.post("/mensagens/preview")
async def preview(body: PreviewIn, user=Depends(get_current_user)):
    m = body.msg
    ctx = {"NOME": user["name"], "PRIMEIRO_NOME": user["name"].split()[0].title(), "DATA": hoje().strftime("%d/%m/%Y"), "EQUIPE": "LUH Imóveis",
           "NOME_CLIENTE": "Maria da Silva", "NOME_CORRETOR": user["name"], "TELEFONE_CORRETOR": user.get("phone", ""), "LOTEAMENTO": "Residencial Unique", **remetente(user)}
    return {"titulo": render(m.titulo, ctx), "texto": render(m.texto, ctx), "fotos": [f"/api/public/msg-foto/{f}" for f in m.fotos]}


@router.post("/mensagens/{mid}/teste")
async def teste(mid: str, user=Depends(get_current_user)):
    m = await _get(mid, user)
    me = {"id": user["id"], "name": user["name"], "phone": user.get("phone"), "email": user.get("email"), "superior_id": user.get("superior_id")}
    alvo = [me] if m["publico"] == "equipe" else [{"id": "teste", "nome": user["name"], "email": user.get("email"), "telefone": user.get("phone"), "owner_id": user["id"]}]
    n = await disparar(m, hoje(), forcar=True, so_para=alvo)
    if m["publico"] == "clientes":
        await db.notifications.insert_one({"id": new_id(), "user_id": user["id"], "event": "mensagem.teste", "title": f"[Teste] {m['titulo']}", "message": m["texto"][:200],
                                           "link": "/mensagens-clientes", "read": False, "created_at": iso()})
    return {"enviados": n}


@router.post("/mensagens/{mid}/enviar-agora")
async def enviar_agora(mid: str, user=Depends(get_current_user)):
    m = await _get(mid, user)
    proprio = m["publico"] == "clientes" and user["role"] in ("CORRETOR", "SDR")
    n = await disparar({**m, "created_by": user["name"], **({"owner_id": user["id"]} if proprio else {})}, hoje(), forcar=True, marcar=not m.get("modelo"))
    await audit(user, "mensagem.enviada", "mensagem", mid, {"qtd": n})
    return {"enviados": n}


@router.get("/mensagens/{mid}/historico")
async def historico(mid: str, user=Depends(get_current_user)):
    await _get(mid, user)
    env = await db.mensagens_envios.find({"mensagem_id": mid}, {"_id": 0}).sort("enviado_em", -1).to_list(2000)
    nids = [e["notification_id"] for e in env if e.get("notification_id")]
    lidas = {n["id"]: n.get("read_at") or True for n in await db.notifications.find({"id": {"$in": nids}, "read": True}, {"_id": 0, "id": 1, "read_at": 1}).to_list(5000)}
    for e in env:
        e["lida"] = bool(lidas.get(e.get("notification_id")))
    return env


@router.get("/mensagens-whatsapp")
async def lista_whatsapp(publico: str = "clientes", data: str = "", user=Depends(get_current_user)):
    _perm(publico, user)
    q = {"publico": publico, "data": data or hoje().strftime("%Y-%m-%d"), "whatsapp_url": {"$ne": None}, "teste": False}
    if publico == "clientes":
        q["canal"] = "whatsapp"
        if user["role"] in ("CORRETOR", "SDR"):
            q["corretor_id"] = user["id"]
    return await db.mensagens_envios.find(q, {"_id": 0}).sort("destinatario", 1).to_list(2000)


@router.post("/mensagens-whatsapp/{eid}/enviado")
async def marcar_whatsapp(eid: str, user=Depends(get_current_user)):
    await db.mensagens_envios.update_one({"id": eid}, {"$set": {"status": "enviado", "enviado_por": user["name"], "aberto_em": iso()}})
    return {"ok": True}


@router.get("/mensagens-aniversariantes")
async def aniversariantes(publico: str, user=Depends(get_current_user)):
    _perm(publico, user)
    if publico == "equipe":
        us = await db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$ne": "ADMIN"}}, {"_id": 0, "id": 1, "name": 1, "birth_date": 1, "role": 1}).sort("name", 1).to_list(2000)
        return [{"id": u["id"], "nome": u["name"], "perfil": u["role"], "nascimento": u.get("birth_date") or "", "sem_data": not u.get("birth_date")} for u in us]
    q = {"tipos": "cliente"}
    if user["role"] in ("CORRETOR", "SDR"):
        q["owner_id"] = user["id"]
    ps = await db.people.find(q, {"_id": 0, "id": 1, "nome": 1, "data_nascimento": 1, "aceita_promocional": 1}).sort("nome", 1).to_list(5000)
    return [{"id": p["id"], "nome": p["nome"], "nascimento": p.get("data_nascimento") or "", "sem_data": not p.get("data_nascimento"), "aceita": bool(p.get("aceita_promocional"))} for p in ps]


@router.get("/public/descadastro/{token}", response_class=HTMLResponse)
async def descadastro(token: str):
    p = await db.people.find_one({"descadastro_token": token}, {"_id": 0, "id": 1, "nome": 1})
    if p:
        await db.people.update_one({"id": p["id"]}, {"$set": {"aceita_promocional": False, "descadastrado_em": iso()},
                                                     "$push": {"historico": {"data": iso(), "tipo": "lgpd", "descricao": "Descadastro de mensagens (link)", "usuario": "Cliente"}}})
    return f"<html><body style='font-family:sans-serif;padding:40px'><h2>LUH Imóveis</h2><p>{'Pronto! Você não receberá mais nossas mensagens.' if p else 'Link inválido.'}</p></body></html>"
