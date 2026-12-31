import base64
import io
import os
import re
import secrets
import zipfile
from datetime import datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

import jwt
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import Response
from pydantic import BaseModel

from core import (nome_guerra, db, iso, now, new_id, get_current_user, require, audit, notify, manager_of, only_digits, store_file,
                  send_email, email_template, ai_extract_json, logger, JWT_ALG, wa_num)
from dados_distribuicao import DadosLead, gravar, preparar
from routes_leads import require_any, hist, produtos, get_lead, lead_scope

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
CFG_PADRAO = {"ia_whatsapp_ativo": True, "timer_min_padrao": 120, "timer_por_produto": {}, "timer_por_roleta": {}, "timer_modo": "corrido",
              "horario": {"dias": [1, 2, 3, 4, 5, 6], "hora_ini": "08:00", "hora_fim": "18:00"}, "aviso_pct": 20,
              "orc_reabertura_h": 24, "orc_nao_aberto_h": 24, "timer_lead_proprio": False,
              "noturno": {"ativo": True, "inicio": "18:00", "fim": "09:00"}}
BOTS = re.compile(r"whatsapp|facebookexternalhit|facebot|telegrambot|slackbot|slack-imgproxy|googlebot|google-inspectiontool|bingbot|twitterbot|linkedinbot|discordbot|"
                  r"skypeuripreview|embedly|pinterest|applebot|yandex|duckduckbot|baiduspider|crawler|spider|preview|bot\b|curl|wget|python-requests|headless", re.I)


async def lead_cfg():
    d = await db.settings.find_one({"id": "leads_cfg"}, {"_id": 0}) or {}
    return {**CFG_PADRAO, **{k: v for k, v in d.items() if k != "id"}}


@router.get("/config/leads")
async def get_cfg(user=Depends(get_current_user)):
    return await lead_cfg()


class CfgIn(BaseModel):
    ia_whatsapp_ativo: bool
    timer_min_padrao: int
    timer_por_produto: dict = {}
    timer_por_roleta: dict = {}
    timer_modo: str = "corrido"
    horario: dict = CFG_PADRAO["horario"]
    aviso_pct: int = 20
    orc_reabertura_h: int = 24
    orc_nao_aberto_h: int = 24
    timer_lead_proprio: bool = False
    noturno: dict = CFG_PADRAO["noturno"]


@router.put("/config/leads")
async def put_cfg(body: CfgIn, user=Depends(require("config.gerenciar"))):
    d = body.model_dump()
    if d["timer_modo"] not in ("corrido", "horario") or d["timer_min_padrao"] < 1 or not 1 <= d["aviso_pct"] <= 99:
        raise HTTPException(400, "Parâmetros inválidos")
    if not 1 <= d["orc_nao_aberto_h"] <= 720:
        raise HTTPException(400, "Lembrete de simulação não aberta: informe de 1 a 720 horas")
    n = d["noturno"] or {}
    if not (re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", n.get("inicio") or "") and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", n.get("fim") or "")) or n["inicio"] == n["fim"]:
        raise HTTPException(400, "Horário noturno inválido (HH:MM, início diferente do fim)")
    d["noturno"] = {"ativo": bool(n.get("ativo", True)), "inicio": n["inicio"], "fim": n["fim"]}
    d["timer_por_produto"] = {k: int(v) for k, v in d["timer_por_produto"].items() if v not in ("", None) and int(v) > 0}
    d["timer_por_roleta"] = {k: int(v) for k, v in d["timer_por_roleta"].items() if v not in ("", None) and int(v) > 0}
    await db.settings.update_one({"id": "leads_cfg"}, {"$set": d}, upsert=True)
    await audit(user, "config.leads", "settings", "leads_cfg", d)
    return {"ok": True}


# ---------- timer de atendimento ----------
def _trabalhado(ini, fim, h):
    if fim <= ini:
        return 0
    tot, dia = 0.0, ini.astimezone(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    for _ in range(400):
        if dia > fim:
            break
        if dia.isoweekday() % 7 in h.get("dias", []):
            a = dia.replace(hour=int(h["hora_ini"][:2]), minute=int(h["hora_ini"][3:5]))
            b = dia + timedelta(days=1) if h["hora_fim"] == "24:00" else dia.replace(hour=int(h["hora_fim"][:2]), minute=int(h["hora_fim"][3:5]))
            s, e = max(a, ini), min(b, fim)
            tot += max((e - s).total_seconds(), 0)
        dia = (dia + timedelta(days=1, hours=2)).replace(hour=0)
    return tot


def inicio_contagem(t, noturno):
    """Lead atribuído no horário noturno começa a contar no fim da janela (ex.: 09:00 do dia seguinte)."""
    if not (noturno or {}).get("ativo"):
        return t
    loc = t.astimezone(TZ)
    hm, ini, fim = loc.strftime("%H:%M"), noturno["inicio"], noturno["fim"]
    noite = (hm >= ini or hm < fim) if ini > fim else (ini <= hm < fim)
    if not noite:
        return t
    alvo = loc.replace(hour=int(fim[:2]), minute=int(fim[3:5]), second=0, microsecond=0)
    if alvo <= loc:
        alvo += timedelta(days=1)
    return alvo


def timer_info(tm, t=None):
    """Retorna (restante_s, pausado) do timer ativo."""
    t = t or now()
    ini = datetime.fromisoformat(tm["inicio"])
    if t < ini:
        return tm["prazo_s"], True
    if tm.get("modo") == "horario":
        h = tm["horario"]
        loc = t.astimezone(TZ)
        dentro = loc.isoweekday() % 7 in h.get("dias", []) and h["hora_ini"] <= loc.strftime("%H:%M") < h["hora_fim"]
        return tm["prazo_s"] - _trabalhado(ini, t, h), not dentro
    return tm["prazo_s"] - (t - ini).total_seconds(), False


async def iniciar_timer(lead_id):
    ld = await db.leads.find_one({"id": lead_id}, {"_id": 0, "roleta": 1, "produto": 1})
    cfg = await lead_cfg()
    rid = (ld.get("roleta") or {}).get("id")
    mins = cfg["timer_por_roleta"].get(rid) or cfg["timer_por_produto"].get((ld.get("produto") or {}).get("id")) or cfg["timer_min_padrao"]
    h = cfg["horario"]
    if rid:
        r = await db.roletas.find_one({"id": rid}, {"_id": 0, "dias": 1, "hora_ini": 1, "hora_fim": 1, "h24": 1})
        if r:
            h = {"dias": r["dias"], **({"hora_ini": "00:00", "hora_fim": "24:00"} if r.get("h24") else {"hora_ini": r["hora_ini"], "hora_fim": r["hora_fim"]})}
    t0 = now()
    ini = inicio_contagem(t0, cfg.get("noturno"))
    tm = {"inicio": ini.astimezone(timezone.utc).isoformat(), "atribuido_em": iso(), "noturno": ini != t0, "prazo_s": int(mins) * 60, "modo": cfg["timer_modo"], "horario": h, "aviso": False, "atendido_em": None, "vencido_em": None}
    await db.leads.update_one({"id": lead_id}, {"$set": {"timer": tm}})


async def parar_timer(lead_id, user, como):
    ld = await db.leads.find_one({"id": lead_id}, {"_id": 0, "timer": 1, "corretor_id": 1, "corretor_nome": 1, "status": 1})
    tm = (ld or {}).get("timer")
    if not tm or tm.get("atendido_em") or ld.get("corretor_id") != user["id"]:
        return
    gasto = max((now() - datetime.fromisoformat(tm["inicio"])).total_seconds(), 0)  # atendeu antes de começar a contar (horário noturno): 0
    no_prazo = not tm.get("vencido_em")
    st = {"status": "em_atendimento"} if ld["status"] in ("atribuido", "vencido") else {}
    # o filtro evita contar duas vezes quando dois avisos chegam juntos (ex.: botão e registro do contato)
    await db.leads.update_one({"id": lead_id, "corretor_id": user["id"], "timer.inicio": tm["inicio"], "timer.atendido_em": None}, {"$set": {"timer.atendido_em": iso(), "timer.no_prazo": no_prazo, "timer.tempo_s": gasto, **st},
                                                "$push": {"timer_eventos": {"corretor_id": user["id"], "nome": user["name"], "resultado": "no_prazo" if no_prazo else "atrasado", "tempo_s": gasto, "em": iso()},
                                                          "historico": hist(user, f"Primeiro atendimento ({como}) " + ("dentro do prazo" if no_prazo else "após o vencimento"))}})


def enriquecer(ld):
    tm = ld.get("timer")
    if tm and not tm.get("atendido_em") and ld.get("corretor_id") and ld.get("status") not in ("perdido", "convertido"):
        rest, pausado = timer_info(tm)
        ld["timer_restante_s"], ld["timer_total_s"], ld["timer_pausado"] = max(int(rest), 0), tm["prazo_s"], pausado
        if tm.get("noturno") and tm["inicio"] > iso():
            ld["timer_inicia_em"] = tm["inicio"]
    return ld


class ContatoIn(BaseModel):
    tipo: str


@router.post("/leads/{lid}/contato")
async def registrar_contato(lid: str, body: ContatoIn, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    await get_lead(lid, user)
    if body.tipo not in ("ligacao", "whatsapp"):
        raise HTTPException(400, "Tipo inválido")
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, "Ligação registrada" if body.tipo == "ligacao" else "Contato por WhatsApp registrado")}})
    # aviso "Cliente chamou de novo": sai do card quando o corretor dono retorna o contato
    await db.leads.update_one({"id": lid, "corretor_id": user["id"], "reentrada.contato": True, "transferencia_pendente": None}, {"$set": {"reentrada": None}})
    await parar_timer(lid, user, "ligação" if body.tipo == "ligacao" else "WhatsApp")
    return {"ok": True}


class WhatsAgendadoIn(BaseModel):
    quando: str
    texto: str = ""


@router.post("/leads/{lid}/whatsapp-agendado")
async def whatsapp_agendado(lid: str, body: WhatsAgendadoIn, user=Depends(require_any("leads.gerenciar", "leads.ver"))):
    """Registra no histórico a mensagem que o corretor vai agendar no próprio WhatsApp (o agendamento é feito no app do WhatsApp)."""
    await get_lead(lid, user)
    try:
        q = datetime.fromisoformat(body.quando.replace("Z", "+00:00"))
        q = (q if q.tzinfo else q.replace(tzinfo=TZ)).astimezone(TZ)
    except ValueError:
        raise HTTPException(400, "Data/hora inválida")
    txt = " ".join((body.texto or "").split())
    txt = txt if len(txt) <= 120 else txt[:117] + "..."
    desc = f"Mensagem de WhatsApp agendada para {q.strftime('%d/%m/%Y às %H:%M')}" + (f": \"{txt}\"" if txt else "")
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, desc)}})
    return {"ok": True, "descricao": desc}


class ReRoletaIn(BaseModel):
    lead_ids: list
    motivo: str = ""


@router.post("/leads/reatribuir-roleta")
async def reatribuir_roleta(body: ReRoletaIn, user=Depends(require("leads.gerenciar"))):
    from routes_sdr import roleta_do_produto, enviar_para_roleta
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(500)
    if len(leads) != len(set(body.lead_ids)):
        raise HTTPException(404, "Lead não encontrado")
    checar_transferencia_proprios(leads, user)
    out = []
    for ld in leads:
        r = await roleta_do_produto(ld["produto"]["id"])
        if not r:
            raise HTTPException(400, f"Não há roleta ativa para {ld['produto']['nome']}")
    for ld in leads:
        await transferir_saida(ld, user, "roleta", body.motivo)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "novo", "timer": None, "oferta": None}})
        r = await roleta_do_produto(ld["produto"]["id"])
        m = await enviar_para_roleta({**ld, "corretor_id": None}, r, user)
        out.append({"lead_id": ld["id"], "ofertado_a": m["nome"] if m else None})
    return {"reatribuidos": out}


@router.get("/leads-aguardando")
async def leads_aguardando(user=Depends(require("leads.distribuir"))):
    """Leads sem corretor e sem oferta em andamento: aguardando distribuição (gerente/ADM/SDR decidem)."""
    q = {"corretor_id": {"$in": [None, ""]}, "oferta": {"$in": [None, {}]}, "status": {"$nin": ["convertido", "perdido"]}, "encerrado": {"$in": [None, {}]},
         "descarte_pendente": {"$ne": True}, **(await lead_scope(user))}
    out = []
    async for ld in db.leads.find(q, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "produto": 1, "origem": 1, "created_at": 1, "roleta": 1, "roleta_fila": 1, "aguardando_desde": 1, "alarme_espera_em": 1}).sort("created_at", 1):
        desde = ld.get("aguardando_desde") or ld.get("created_at")
        ld["espera_min"] = int((now() - datetime.fromisoformat(desde)).total_seconds() // 60) if desde else None
        out.append({**ld, "motivo": f"Fora do plantão / fila da roleta {(ld.get('roleta') or {}).get('nome') or ''}".strip() if ld.get("roleta_fila") else "Sem plantão ou roleta para o empreendimento"})
    return out


class EnviarRoletaIn(BaseModel):
    lead_ids: list
    roleta_id: str
    motivo: str = ""
    dados: Optional[DadosLead] = None  # nome, interesse e origem corrigidos na tela (1 lead)


async def _roleta_indicada(leads):
    """Roleta que já vale para os leads (a que o lead aguarda, se ativa, ou a do produto, como no automático). Só quando todos caem na mesma."""
    from routes_sdr import roleta_do_produto
    if not leads or any(ld.get("corretor_id") or ld.get("oferta") for ld in leads):
        return None
    ids = set()
    rs = {}
    for ld in leads:
        rid = (ld.get("roleta") or {}).get("id")
        r = await db.roletas.find_one({"id": rid, "status": "ativa"}, {"_id": 0, "historico": 0}) if rid else None
        if not r and (ld.get("produto") or {}).get("id"):
            r = await roleta_do_produto(ld["produto"]["id"])
        if not r:
            return None
        ids.add(r["id"]); rs[r["id"]] = r
    return rs[ids.pop()] if len(ids) == 1 else None


class LeadIdsIn(BaseModel):
    lead_ids: list
    dados: Optional[DadosLead] = None  # nome, interesse e origem corrigidos na tela (1 lead)


@router.post("/leads/roleta-indicada")
async def roleta_indicada(body: LeadIdsIn, user=Depends(require("leads.distribuir"))):
    """Para a tela Distribuir já abrir com a roleta certa e o botão de envio habilitado."""
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(500)
    if len(leads) != len(set(body.lead_ids)):
        return {"roleta": None}
    await preparar(leads, body.dados, user)  # só em memória: prévia com o interesse escolhido na tela
    r = await _roleta_indicada(leads)
    return {"roleta": {"id": r["id"], "nome": r["nome"], "tipo": r.get("tipo")} if r else None}


@router.post("/leads/enviar-roleta")
async def enviar_roleta_lote(body: EnviarRoletaIn, user=Depends(require("leads.distribuir"))):
    """Distribuição (1 ou vários leads) por uma roleta escolhida, inclusive a Roleta do Plantão."""
    from routes_sdr import enviar_para_roleta, _get_roleta
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(500)
    if not leads or len(leads) != len(set(body.lead_ids)):
        raise HTTPException(404, "Lead não encontrado")
    pend = await preparar(leads, body.dados, user)
    # a roleta indicada do lead (do produto/escala) vale mesmo que o SDR não a veja na lista dele
    ind = await _roleta_indicada(leads)
    livre = bool(ind and ind["id"] == body.roleta_id)
    r = ind if livre else await _get_roleta(body.roleta_id, user)
    if any(ld.get("oferta") for ld in leads):
        raise HTTPException(400, "Há lead aguardando aceite de outro corretor")
    checar_transferencia_proprios(leads, user)
    await gravar(pend, user)
    out = []
    for ld in leads:
        await transferir_saida(ld, user, "roleta", body.motivo)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "novo", "timer": None, "oferta": None}})
        r = await _get_roleta(body.roleta_id, None if livre else user)
        m = await enviar_para_roleta({**ld, "corretor_id": None}, r, user)
        out.append({"lead_id": ld["id"], "ofertado_a": m["nome"] if m else None})
    return {"enviados": out, "roleta": r["nome"]}


async def _destino_interesse(ld, interesse_id=None):
    """Roleta do produto do INTERESSE do lead (pedido do Marcone, 13/12/2026). Interesse sem produto (OUTROS, MCMV) = sem interesse cadastrado."""
    from routes_sdr import roleta_do_produto
    from routes_leads import produtos
    if interesse_id:
        it = await db.interesses.find_one({"id": interesse_id, "ativo": True}, {"_id": 0})
        if not it or not it.get("produto_id"):
            raise HTTPException(400, "Escolha um interesse ligado a um produto")
    else:
        it = ld.get("interesse") or {}
    pid = it.get("produto_id")
    p = next((x for x in await produtos() if x["id"] == pid), None) if pid else None
    out = {"lead_id": ld["id"], "nome": ld["nome"], "interesse": {"id": it.get("id"), "nome": it.get("nome")} if it.get("id") else None,
           "produto": {"id": p["id"], "nome": p["nome"]} if p else None, "roleta": None, "corretor_nome": ld.get("corretor_nome"),
           "oferta": bool(ld.get("oferta")), "_it": it}
    if not p:
        out["situacao"] = "sem_interesse"
        return out
    r = await roleta_do_produto(p["id"])
    out["situacao"] = "ok" if r else "sem_roleta"
    if r:
        out["roleta"] = {"id": r["id"], "nome": r["nome"], "tipo": r.get("tipo")}
        out["_r"] = r
    return out


@router.post("/leads/distribuir-interesse/previa")
async def distribuir_interesse_previa(body: LeadIdsIn, user=Depends(require("leads.distribuir"))):
    """Para a tela Distribuir: para onde cada lead vai pelo interesse cadastrado (roleta do produto) e quem está sem interesse."""
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(500)
    await preparar(leads, body.dados, user)  # só em memória: prévia com o interesse escolhido na tela
    out = []
    for ld in leads:
        d = await _destino_interesse(ld)
        out.append({k: v for k, v in d.items() if not k.startswith("_")})
    return {"leads": out}


class DistInteresseIn(BaseModel):
    lead_ids: list
    motivo: str = ""
    interesses: dict = {}  # lead_id -> interesse_id cadastrado agora pelo SDR (lead sem interesse)
    dados: Optional[DadosLead] = None  # nome, interesse e origem corrigidos na tela (1 lead)


@router.post("/leads/distribuir-interesse")
async def distribuir_interesse(body: DistInteresseIn, user=Depends(require("leads.distribuir"))):
    """Cada lead vai para a roleta do produto do seu interesse, que já o entrega ao corretor da vez (inclusive Roleta do Plantão/escala).
    Lead sem interesse precisa que o SDR cadastre o interesse aqui (body.interesses) ou seja atribuído direto (/leads/atribuir)."""
    from routes_sdr import enviar_para_roleta
    from interesses import selo
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(500)
    if not leads or len(leads) != len(set(body.lead_ids)):
        raise HTTPException(404, "Lead não encontrado")
    if any(ld.get("oferta") for ld in leads):
        raise HTTPException(400, "Há lead aguardando aceite de outro corretor")
    checar_transferencia_proprios(leads, user)
    pend = await preparar(leads, body.dados, user)
    alvos = []
    for ld in leads:
        d = await _destino_interesse(ld, body.interesses.get(ld["id"]))
        if d["situacao"] == "sem_interesse":
            raise HTTPException(400, f"{ld['nome']} está sem interesse cadastrado: cadastre o interesse ou atribua direto a um corretor")
        if d["situacao"] == "sem_roleta":
            raise HTTPException(400, f"Não há roleta ativa para {d['produto']['nome']} (interesse de {ld['nome']}): atribua direto a um corretor")
        alvos.append((ld, d))
    await gravar(pend, user)
    out = []
    for ld, d in alvos:
        st, push = {"corretor_id": None, "corretor_nome": None, "status": "novo", "timer": None, "oferta": None}, []
        it = d["_it"]
        if (ld.get("interesse") or {}).get("id") != it.get("id"):
            st["interesse"] = selo(it)
            push.append(hist(user, f"Interesse cadastrado na distribuição: {(ld.get('interesse') or {}).get('nome') or '—'} → {it['nome']}"))
        if (ld.get("produto") or {}).get("id") != d["produto"]["id"]:
            st["produto"] = {"id": d["produto"]["id"], "nome": d["produto"]["nome"], "imovel_id": None, "imovel_nome": None}
            push.append(hist(user, f"Produto ajustado ao interesse: {(ld.get('produto') or {}).get('nome') or '—'} → {d['produto']['nome']}"))
        await transferir_saida(ld, user, "roleta", body.motivo)
        await db.leads.update_one({"id": ld["id"]}, {"$set": st, **({"$push": {"historico": {"$each": push}}} if push else {})})
        m = await enviar_para_roleta({**ld, **st}, d["_r"], user)
        out.append({"lead_id": ld["id"], "roleta": d["roleta"]["nome"], "ofertado_a": m["nome"] if m else None})
    return {"enviados": out}


def checar_transferencia_proprios(leads, user):
    if user["role"] not in ("ADMIN", "GERENTE") and any(ld.get("proprio") and ld.get("corretor_id") for ld in leads):
        raise HTTPException(403, "Somente o gerente ou o gerente master transferem leads próprios dos corretores")


async def transferir_saida(ld, user, para_nome, motivo=""):
    if not ld.get("corretor_id"):
        return
    tm = ld.get("timer") or {}
    ev = [] if tm.get("atendido_em") or tm.get("vencido_em") or not tm else [{"corretor_id": ld["corretor_id"], "nome": ld["corretor_nome"], "resultado": "transferido", "em": iso()}]
    await db.leads.update_one({"id": ld["id"]}, {"$push": {"transferencias": {"de_id": ld["corretor_id"], "de": ld["corretor_nome"], "para": para_nome, "por": user["name"], "em": iso(), "motivo": motivo},
                                                           "timer_eventos": {"$each": ev},
                                                           "historico": hist(user, f"Transferido de {ld['corretor_nome']} para {para_nome}" + (f" — motivo: {motivo}" if motivo else ""))}})
    # sem destinatário: fica só no feed de Atividades da gerência. O corretor anterior não é avisado de que perdeu o lead (Marcone, 29/12/2026)
    await notify("lead.transferido", "Lead transferido", f"O lead {ld['nome']} foi transferido de {ld['corretor_nome']} para {para_nome} por {user['name']}" + (f" — motivo: {motivo}" if motivo else "") + ".",
                 None, admins=False)
    await audit(user, "lead.transferido", "lead", ld["id"], {"de": ld["corretor_nome"], "para": para_nome, "motivo": motivo})


@router.get("/leads-timer-painel")
async def timer_painel(user=Depends(require_any("leads.gerenciar", "agenda.equipe"))):
    rows = {}
    def row(cid, nome):
        return rows.setdefault(cid, {"corretor_id": cid, "corretor_nome": nome, "em_andamento": 0, "no_prazo": 0, "vencidos": 0, "atrasados": 0, "reatribuidos": 0, "_t": []})
    async for ld in db.leads.find(await lead_scope(user), {"_id": 0, "timer": 1, "timer_eventos": 1, "transferencias": 1, "corretor_id": 1, "corretor_nome": 1}):
        tm = ld.get("timer")
        if tm and ld.get("corretor_id") and not tm.get("atendido_em") and not tm.get("vencido_em"):
            row(ld["corretor_id"], ld["corretor_nome"])["em_andamento"] += 1
        for e in ld.get("timer_eventos", []):
            x = row(e["corretor_id"], e["nome"])
            if e["resultado"] == "no_prazo":
                x["no_prazo"] += 1
            elif e["resultado"] == "vencido":
                x["vencidos"] += 1
            elif e["resultado"] == "atrasado":
                x["atrasados"] += 1
            if e.get("tempo_s") is not None:
                x["_t"].append(e["tempo_s"])
        for t in ld.get("transferencias", []):
            row(t["de_id"], t["de"])["reatribuidos"] += 1
    for x in rows.values():
        t = x.pop("_t")
        x["tempo_medio_min"] = round(sum(t) / len(t) / 60, 1) if t else None
    return sorted(rows.values(), key=lambda r: r["corretor_nome"] or "")


SISTEMA = {"id": None, "name": "Sistema", "role": "SISTEMA"}


async def redistribuir_vencido(ld):
    """Produto com "Lead vencido volta para a roleta" ligado: tira o lead do corretor que deixou vencer e manda de novo para a roleta do produto.
    Lead próprio do corretor não sai dele. Sem roleta ativa, o lead fica vencido com o corretor (como antes). Retorna o nome da roleta ou None."""
    pid = (ld.get("produto") or {}).get("id")
    if ld.get("proprio") or not pid:
        return None
    p = await db.loteamentos.find_one({"id": pid}, {"_id": 0, "redistribuir_vencido": 1})
    if not (p or {}).get("redistribuir_vencido"):
        return None
    from routes_sdr import roleta_do_produto, enviar_para_roleta
    r = await roleta_do_produto(pid)
    if not r:
        await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": hist(SISTEMA, "Lead vencido não voltou para a roleta: não há roleta ativa para o produto")}})
        return None
    # o evento "vencido" já foi gravado: não grava "transferido" em cima
    await transferir_saida({**ld, "timer": {**(ld.get("timer") or {}), "vencido_em": iso()}}, SISTEMA, "roleta", "prazo de atendimento vencido")
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "novo", "timer": None, "oferta": None}})
    await enviar_para_roleta({**ld, "corretor_id": None, "timer": None, "status": "novo"}, r, SISTEMA)
    return r["nome"]


async def timer_tick():
    cfg = await lead_cfg()
    async for ld in db.leads.find({"timer.inicio": {"$exists": True}, "timer.atendido_em": None, "timer.vencido_em": None, "corretor_id": {"$ne": None},
                                   "status": {"$nin": ["perdido", "convertido"]}}, {"_id": 0}):
        tm = ld["timer"]
        rest, _ = timer_info(tm)
        if rest <= 0:
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"status": "vencido", "timer.vencido_em": iso()},
                                                         "$push": {"timer_eventos": {"corretor_id": ld["corretor_id"], "nome": ld["corretor_nome"], "resultado": "vencido", "em": iso()},
                                                                   "historico": {"data": iso(), "usuario": "Sistema", "descricao": f"Lead vencido com {ld['corretor_nome']} (timer de atendimento zerado)"}}})
            g = await manager_of(ld["corretor_id"])
            sdr = (ld.get("roleta") or {}).get("sdr_id") or ld.get("created_by")
            alvo = {x for x in [g["id"] if g else None, sdr] if x and x != ld["corretor_id"]}
            foi = await redistribuir_vencido(ld)
            await notify("lead.vencido", "Lead vencido", f"Lead {ld['nome']} vencido com {ld['corretor_nome']}" + (f" e devolvido para a roleta {foi}" if foi else ""),
                         None, extra_users=list(alvo), link="/leads", admins=False)
        elif not tm.get("aviso") and rest <= tm["prazo_s"] * cfg["aviso_pct"] / 100:
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"timer.aviso": True}})
            await notify("lead.timer", "Atenda o lead agora", f"{ld['nome']}: faltam {int(rest // 3600):02d}:{int(rest % 3600 // 60):02d} para o prazo de atendimento.",
                         None, extra_users=[ld["corretor_id"]], link="/leads", admins=False, telefone=wa_num(ld["telefone"]), extra={"lead_id": ld["id"]})


# ---------- lead a partir do WhatsApp (IA) ----------
PROMPT = """Leia a conversa de WhatsApp abaixo entre um corretor/atendente da LUH Imóveis e um cliente interessado e extraia os dados do LEAD (o cliente, não o atendente).
Produtos cadastrados (use o id exato): {produtos}
Responda com JSON: {{"nome": "", "telefone": "55DDDNUMERO só dígitos ou vazio", "email": "", "produto_id": "id da lista ou vazio", "imovel_ou_lote": "quadra/lote, conjunto ou imóvel citado ou vazio",
"origem": "WhatsApp ou a origem citada (ex.: Anúncio Instagram)", "faixa_valor": "", "entrada_disponivel": "", "parcela_desejada": "", "forma_pagamento": "", "prazo_compra": "", "finalidade": "morar, investir ou vazio",
"resumo": "3 a 5 linhas", "proximo_passo": "texto curto ou vazio", "proximo_passo_data": "YYYY-MM-DDTHH:MM se houver data/hora combinada, senão vazio", "proximo_passo_tipo": "visita|ligacao|reuniao|retorno ou vazio",
"incertos": ["nomes dos campos em que você não tem certeza"]}}
Use vazio quando não houver a informação. Hoje é {hoje}."""
IMG = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def _ler(files_data):
    textos, imgs = [], []
    for nome, data in files_data:
        ext = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
        if ext == "zip":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                inner = [(n, z.read(n)) for n in z.namelist() if not n.endswith("/") and n.rsplit(".", 1)[-1].lower() in ("txt", *IMG)]
            t, i = _ler(inner)
            textos += t
            imgs += i
        elif ext == "txt":
            textos.append(data.decode("utf-8", "ignore"))
        elif ext in IMG:
            imgs.append(data)
        else:
            raise HTTPException(400, f"Formato não suportado: {nome} (use .txt, .zip ou imagens)")
    return textos, imgs


async def _duplicado(tel, email, user):
    conds = ([{"telefone": tel}, {"telefone": tel[2:] if tel.startswith("55") else "55" + tel}] if tel else []) + ([{"email": email}] if email else [])
    if not conds:
        return None
    ld = await db.leads.find_one({"$or": conds}, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "email": 1, "status": 1, "corretor_nome": 1})
    if not ld:
        return None
    visivel = bool(await db.leads.find_one({"id": ld["id"], **(await lead_scope(user))}, {"_id": 0, "id": 1}))
    return {**ld, "visivel": visivel} if visivel else {"id": None, "visivel": False, "nome": ld["nome"]}


@router.post("/leads/whatsapp/extrair")
async def extrair(texto: str = Form(""), files: list[UploadFile] = File(default=[]), user=Depends(require("leads.whatsapp"))):
    if not (await lead_cfg())["ia_whatsapp_ativo"]:
        raise HTTPException(403, "A criação de lead por IA está desligada nas configurações")
    dados = [(f.filename, await f.read()) for f in files]
    if sum(len(d) for _, d in dados) > 25 * 1024 * 1024:
        raise HTTPException(400, "Arquivos muito grandes (máx. 25 MB)")
    textos, imgs = _ler(dados)
    conversa = "\n".join([texto.strip()] + textos).strip()
    if not conversa and not imgs:
        raise HTTPException(400, "Cole a conversa ou envie o arquivo/prints")
    imgs = imgs[:8]
    prods = await produtos()
    res = await ai_extract_json(PROMPT.format(produtos=", ".join(f"{p['id']} = {p['nome']}" for p in prods), hoje=datetime.now(TZ).strftime("%d/%m/%Y %A")),
                                text=conversa[-60000:] or None, images=[base64.b64encode(b).decode() for b in imgs])
    if not isinstance(res, dict):
        raise HTTPException(502, "A IA não retornou os dados do lead")
    tel = only_digits(res.get("telefone") or "")
    if tel and not tel.startswith("55") and len(tel) in (10, 11):
        tel = "55" + tel
    res["telefone"] = tel
    if res.get("produto_id") not in {p["id"] for p in prods}:
        res["produto_id"] = ""
        res.setdefault("incertos", []).append("produto_id")
    anexos = []
    if conversa:
        anexos.append(await store_file(conversa.encode(), "conversa_whatsapp.txt", "text/plain", "leads-tmp", user["id"]))
    for i, b in enumerate(imgs):
        anexos.append(await store_file(b, f"print_{i + 1}.png", "image/png", "leads-tmp", user["id"]))
    return {"campos": res, "conversa": conversa, "anexos": [{"file_id": a["id"], "nome": a["filename"]} for a in anexos],
            "duplicado": await _duplicado(tel[2:] if tel.startswith("55") else tel, (res.get("email") or "").lower(), user)}


async def anexar(lead_id, anexos, user):
    ids = [a["file_id"] for a in anexos or []]
    if ids:
        await db.files.update_many({"id": {"$in": ids}, "owner_id": user["id"], "folder": "leads-tmp"}, {"$set": {"folder": f"leads/{lead_id}"}})
        fs = await db.files.find({"id": {"$in": ids}, "folder": f"leads/{lead_id}"}, {"_id": 0, "id": 1, "filename": 1}).to_list(50)
        await db.leads.update_one({"id": lead_id}, {"$push": {"anexos": {"$each": [{"file_id": f["id"], "nome": f["filename"], "em": iso(), "por": user["name"]} for f in fs]}}})


class MergeIn(BaseModel):
    resumo: str
    info_comercial: dict = {}
    anexos: list = []


@router.post("/leads/{lid}/whatsapp-merge")
async def merge(lid: str, body: MergeIn, user=Depends(require("leads.whatsapp"))):
    ld = await get_lead(lid, user)
    o = {"id": new_id(), "data": iso(), "autor_id": user["id"], "autor": user["name"], "texto": f"[IA · WhatsApp] {body.resumo.strip()}"}
    info = {**(ld.get("info_comercial") or {}), **{k: v for k, v in body.info_comercial.items() if v}}
    await db.leads.update_one({"id": lid}, {"$push": {"observacoes": o, "historico": hist(user, "Atualizado por IA a partir do WhatsApp")}, "$set": {"info_comercial": info}})
    await anexar(lid, body.anexos, user)
    return {"ok": True}


# ---------- simulação com link rastreável ----------
class LinkIn(BaseModel):
    canal: str
    para: str = "cliente"
    destino: str = ""


def _url(tok, o=None):
    from routes_rodada2 import link_com_previa  # prévia (WhatsApp/e-mail/redes) com o logo e o nome da imobiliária
    return link_com_previa(f"/o/{tok}", ("Sua simulação por valor" if o.get("simulacao") else f"Sua simulação QD {o.get('quadra')} LT {o.get('lote')}") if o else "Sua simulação", f"{o['loteamento_nome']}" if o else "")


async def criar_link(o, user, canal, para, destino, sol_id=None):
    tok = secrets.token_urlsafe(16)
    d = {"id": new_id(), "token": tok, "orcamento_id": o["id"], "orcamento_numero": o["numero"], "canal": canal, "para": para, "destino": destino,
         "enviado_por_id": user["id"], "enviado_por_nome": user["name"], "enviado_por_role": user["role"], "corretor_id": o["corretor_id"], "corretor_name": o["corretor_name"],
         "solicitacao_id": sol_id, "created_at": iso(), "qtd": 0, "aberturas": [], "primeira": None, "ultima": None, "ultimo_push": None, "alerta_nao_aberto": False}
    await db.orc_links.insert_one(dict(d))
    await db.orcamentos.update_one({"id": o["id"]}, {"$set": {"envio": {"status": "enviado", "em": iso(), "qtd": 0}}})
    marca = {"ultimo_orc": {"numero": o["numero"], "status": "enviado", "em": iso(), "qtd": 0}}
    if o.get("lead_id"):
        await db.leads.update_one({"id": o["lead_id"]}, {"$set": marca})
        if canal == "whatsapp" and para == "cliente":
            await parar_timer(o["lead_id"], user, "simulação pelo WhatsApp")
    if o.get("cliente_id"):
        await db.people.update_one({"id": o["cliente_id"]}, {"$set": marca, "$push": {"historico": {"data": iso(), "tipo": "orcamento", "descricao": f"Simulação #{o['numero']} enviada por {canal} ({user['name']})", "usuario": user["name"]}}})
    return tok


@router.post("/orcamentos/{oid}/links")
async def novo_link(oid: str, body: LinkIn, user=Depends(require_any("orcamento.criar", "solicitacoes.atender"))):
    from routes_comercial import _orc_scope
    o = await db.orcamentos.find_one({"id": oid, **(await _orc_scope(user))}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Simulação não encontrado")
    if o["status"] != "valido":
        from routes_comercial import MSG_PENDENTE, MSG_RECUSADO
        raise HTTPException(400, MSG_RECUSADO if o["status"] == "desconto_recusado" else MSG_PENDENTE)
    if o["validade"] < iso():
        raise HTTPException(400, "Simulação vencida — gere um novo")
    if body.canal not in ("whatsapp", "email", "link"):
        raise HTTPException(400, "Canal inválido")
    destino = body.destino.strip()
    if body.canal == "email" and "@" not in destino:
        raise HTTPException(400, "Informe o e-mail do cliente")
    tok = await criar_link(o, user, body.canal, body.para, destino)
    if body.canal == "email":
        await send_email(to=destino, subject=f"Simulação - {lote_txt(o)} - {o['loteamento_nome']}", html=email_template(
            "Sua simulação", [f"Olá{', ' + o['cliente_nome'].split()[0] if (o.get('cliente_nome') or '').split() else ''}! Segue a simulação ({lote_txt(o)}) no {o['loteamento_nome']}.",
                              f"Qualquer dúvida, fale com {o['corretor_name']}."], "Ver simulação", _url(tok, o)), cliente=True)
    return {"token": tok, "url": _url(tok, o)}


def _status(links, cfg):
    if not links:
        return None
    qtd = sum(x["qtd"] for x in links)
    if qtd:
        return {"status": "aberto", "qtd": qtd, "ultima": max(x["ultima"] for x in links if x["ultima"]), "primeira": min(x["primeira"] for x in links if x["primeira"])}
    ult = max(x["created_at"] for x in links)
    sem = ult < iso(now() - timedelta(hours=cfg["orc_nao_aberto_h"]))
    return {"status": "sem_abertura" if sem else "enviado", "qtd": 0, "enviado_em": ult}


async def status_envio(orc_ids):
    cfg = await lead_cfg()
    by = {}
    async for x in db.orc_links.find({"orcamento_id": {"$in": orc_ids}}, {"_id": 0, "aberturas": 0}):
        by.setdefault(x["orcamento_id"], []).append(x)
    return {k: _status(v, cfg) for k, v in by.items()}


@router.get("/orcamentos/{oid}/links")
async def links_orc(oid: str, user=Depends(require_any("orcamento.criar", "solicitacoes.atender"))):
    from routes_comercial import _orc_scope
    if not await db.orcamentos.find_one({"id": oid, **(await _orc_scope(user))}, {"_id": 0, "id": 1}):
        raise HTTPException(404, "Simulação não encontrado")
    return await db.orc_links.find({"orcamento_id": oid}, {"_id": 0}).sort("created_at", -1).to_list(100)


async def _link(tok):
    ln = await db.orc_links.find_one({"token": tok}, {"_id": 0}) if tok else None
    o = ln and await db.orcamentos.find_one({"id": ln["orcamento_id"], "excluido": {"$ne": True}}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Link inválido")
    if (o.get("status") or "valido") != "valido":  # editada com desconto ainda não aprovado: o link antigo não mostra a condição nova
        raise HTTPException(409, "Simulação em atualização – fale com seu corretor")
    return ln, o


def lote_txt(o):
    return "SIMULAÇÃO POR VALOR – sem lote definido" if o.get("simulacao") else f"lote {o.get('quadra')}/{o.get('lote')}"


@router.get("/public/orc/{tok}")
async def pub_info(tok: str):
    ln, o = await _link(tok)
    c = await db.users.find_one({"id": o["corretor_id"]}, {"_id": 0, "name": 1, "phone": 1, "email": 1})
    vencido = o["validade"] < iso()
    base = {"vencido": vencido, "corretor": {"nome": await nome_guerra(o["corretor_id"], c["name"]), "telefone": c.get("phone"), "email": c.get("email")} if c else None}
    if vencido:
        return base
    return {**base, "cliente": ((o.get("cliente_nome") or "").split() or [None])[0], "loteamento": o["loteamento_nome"], "quadra": o["quadra"], "lote": o["lote"], "organizacao": o.get("organizacao"),
            "simulacao": bool(o.get("simulacao")), "valor_simulacao": o.get("valor_simulacao"),
            "validade": o["validade"], "numero": o["numero"], "pdf": f"/api/public/orc/{tok}/pdf", "pdf_nome": __import__("routes_comercial").nome_pdf_orc(o)}


@router.get("/public/orc/{tok}/pdf")
async def pub_pdf(tok: str):
    import asyncio
    from routes_comercial import _orc_pdf, _company, sem_divisao, pdf_headers
    _, o = await _link(tok)
    if o["validade"] < iso():
        raise HTTPException(410, "Simulação vencida – fale com seu corretor")
    for c in o["cenarios"]:
        sem_divisao(c.get("resultado"), {"permissions": []})
    company = await _company()
    from routes_comercial import cor_pdf
    await cor_pdf(o)
    pdf = await asyncio.to_thread(_orc_pdf, o, company)
    return Response(pdf, media_type="application/pdf", headers=pdf_headers(o))


def _uid_logado(request):
    h = request.headers.get("authorization", "")
    try:
        return jwt.decode(h.split(" ", 1)[1], os.environ["JWT_SECRET"], algorithms=[JWT_ALG]).get("sub") if h.startswith("Bearer ") else None
    except Exception:
        return None


@router.post("/public/orc/{tok}/aberto")
async def pub_aberto(tok: str, request: Request):
    ln, o = await _link(tok)
    ua = request.headers.get("user-agent", "")
    if not ua or BOTS.search(ua):
        return {"contado": False, "motivo": "robô"}
    uid = _uid_logado(request)
    if uid and uid in (ln["enviado_por_id"], ln["corretor_id"]):
        return {"contado": False, "motivo": "remetente"}
    if o["validade"] < iso():
        return {"contado": False, "motivo": "vencido"}
    t = iso()
    ab = {"em": t, "ua": ua[:200], "ip": (request.headers.get("x-forwarded-for") or (request.client.host if request.client else ""))[:60]}
    await db.orc_links.update_one({"token": tok}, {"$push": {"aberturas": ab}, "$inc": {"qtd": 1}, "$set": {"ultima": t, **({} if ln["primeira"] else {"primeira": t})}})
    cfg = await lead_cfg()
    total = sum([x["qtd"] async for x in db.orc_links.find({"orcamento_id": o["id"]}, {"_id": 0, "qtd": 1})])
    marca = {"ultimo_orc": {"numero": o["numero"], "status": "aberto", "em": t, "qtd": total}}
    await db.orcamentos.update_one({"id": o["id"]}, {"$set": {"envio": {"status": "aberto", "em": t, "qtd": total}}})
    if o.get("lead_id"):
        await db.leads.update_one({"id": o["lead_id"]}, {"$set": marca, "$push": {"historico": {"data": t, "usuario": "Cliente", "descricao": f"Abriu a simulação #{o['numero']}"}}})
    if o.get("cliente_id"):
        await db.people.update_one({"id": o["cliente_id"]}, {"$set": marca})
    ult = ln.get("ultimo_push")
    if not ult or ult < iso(now() - timedelta(hours=cfg["orc_reabertura_h"])):
        await db.orc_links.update_one({"token": tok}, {"$set": {"ultimo_push": t}})
        tel = None
        if o.get("lead_id"):
            tel = (await db.leads.find_one({"id": o["lead_id"]}, {"_id": 0, "telefone": 1}) or {}).get("telefone")
        if not tel and o.get("cliente_id"):
            tel = only_digits((await db.people.find_one({"id": o["cliente_id"]}, {"_id": 0, "whatsapp": 1}) or {}).get("whatsapp") or "")
        alvo = [o["corretor_id"]] + ([ln["enviado_por_id"]] if ln["enviado_por_role"] == "SDR" and ln["enviado_por_id"] != o["corretor_id"] else [])
        await notify("orcamento.aberto", "Simulação aberta", f"{o.get('cliente_nome') or 'O cliente'} abriu a simulação ({lote_txt(o)}) – {o['loteamento_nome']} agora",
                     None, extra_users=alvo, link=f"/orcamentos/{o['id']}", admins=False, telefone=wa_num(tel) if tel else None, extra={"lead_id": o["lead_id"]} if o.get("lead_id") else None)
    return {"contado": True}


@router.get("/orc-links-painel")
async def painel_links(user=Depends(require_any("painel.ver", "solicitacoes.atender", "leads.gerenciar"))):
    from routes_comercial import _orc_scope
    oids = [x["id"] async for x in db.orcamentos.find(await _orc_scope(user, com_excluidos=True), {"_id": 0, "id": 1})]
    cor, sdr = {}, {}
    async for x in db.orc_links.find({"orcamento_id": {"$in": oids}}, {"_id": 0, "aberturas": 0}):
        for d, k in ((cor, x["corretor_name"]), *(((sdr, x["enviado_por_nome"]),) if x["enviado_por_role"] == "SDR" else ())):
            r = d.setdefault(k, {"nome": k, "enviados": 0, "abertos": 0})
            r["enviados"] += 1
            r["abertos"] += x["qtd"] > 0
    fin = lambda d: [{**r, "taxa": round(r["abertos"] / r["enviados"] * 100, 1)} for r in sorted(d.values(), key=lambda r: r["nome"])]
    return {"por_corretor": fin(cor), "por_sdr": fin(sdr)}


async def links_tick():
    from core import _faixa_ok
    cfg = await lead_cfg()
    lim = iso(now() - timedelta(hours=cfg["orc_nao_aberto_h"]))
    async for x in db.orc_links.find({"qtd": 0, "alerta_nao_aberto": False, "created_at": {"$lt": lim}, "canal": {"$ne": "link"}}, {"_id": 0}):
        o = await db.orcamentos.find_one({"id": x["orcamento_id"]}, {"_id": 0, "cliente_nome": 1, "quadra": 1, "lote": 1, "validade": 1, "id": 1, "simulacao": 1, "status": 1, "numero": 1, "excluido": 1})
        if not o:  # simulação de outra imobiliária: o job dela é que trata
            continue
        if (o["validade"] < iso() or o.get("status") != "valido" or o.get("excluido")
                or await db.orc_links.find_one({"orcamento_id": x["orcamento_id"], "$or": [{"qtd": {"$gt": 0}}, {"created_at": {"$gt": x["created_at"]}, "canal": {"$ne": "link"}}]}, {"_id": 0, "id": 1})):
            await db.orc_links.update_one({"id": x["id"]}, {"$set": {"alerta_nao_aberto": True}})
            continue
        u = await db.users.find_one({"id": x["corretor_id"]}, {"_id": 0, "role": 1, "notif_horario": 1, "notif_prefs": 1}) or {}
        if not await _faixa_ok(x["corretor_id"], u):
            continue  # fora do horário de notificações do corretor: lembra quando a faixa abrir
        await db.orc_links.update_one({"id": x["id"]}, {"$set": {"alerta_nao_aberto": True, "alerta_em": iso()}})
        await notify("orcamento.nao_aberto", "Simulação ainda não aberta", f"{o.get('cliente_nome') or 'O cliente'} não abriu a simulação #{o['numero']} ({lote_txt(o)}) enviada há mais de {cfg['orc_nao_aberto_h']}h. Toque para reenviar pelo WhatsApp.",
                     None, extra_users=[x["corretor_id"]], link=f"/orcamentos/{o['id']}?reenviar=1", admins=False)


async def crm_tick():
    for f in (timer_tick, links_tick):
        try:
            await f()
        except Exception as e:
            logger.error(f"crm tick {f.__name__}: {e}")


def _imob_q():
    import tenant
    t = tenant.atual()
    return f"?imob={t}" if t and t != tenant.LUH else ""
