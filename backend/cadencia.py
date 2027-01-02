"""Cadência de 14 dias (lead que ainda não respondeu), Programação do dia do corretor, plano da equipe, placar,
Mapa da conversa (etapas com portões), objeções e folha de visita.

lead.cadencia = {ativo, status: cad|reat|resp|cong|perd|fech|parada, dia 1..14, data (AAAA-MM-DD do dia a executar),
                 etapa: ligar|wpp_espera|wpp|aguardando, wpp_libera, iniciado_em, resp_dia, resp_em, reativar_em, reativacao 0..2, ult_acao_em}
lead.resp_nivel = 0..4 (silêncio, resposta mínima, interesse, conversa qualificada, ação)
lead.conversa = {portoes: {chave: bool}, temperatura: frio|morno|quente}
agenda.folha = folha de visita (briefing, sinais, dúvida real, próximo passo, pós-visita)
"""
import copy
import re
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

import scripts_dados as SD
from core import db, iso, now, new_id, get_current_user, require, audit, notify, visible_owner_ids, logger
from routes_leads import get_lead, hist, require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
ATIVOS = ("cad", "reat")
FIM_STATUS = ("perdido", "convertido")
CAMPOS = ["[primeiro nome do cliente]", "[nome do corretor]", "[produto]", "[nome da imobiliária]", "[link da simulação]"]


def hoje():
    return datetime.now(TZ).date()


def _d(s):
    return date.fromisoformat(s) if s else None


def _hora(s):
    return datetime.fromisoformat(s).astimezone(TZ).strftime("%H:%M") if s else ""


def _fmt(s):
    return datetime.fromisoformat(s).astimezone(TZ).strftime("%d/%m/%Y %H:%M") if s else ""


def _dia_utc(d=None):
    d = d or hoje()
    ini = datetime(d.year, d.month, d.day, tzinfo=TZ)
    return ini.astimezone(timezone.utc).isoformat(), (ini + timedelta(days=1)).astimezone(timezone.utc).isoformat()


# ---------------- configuração ----------------
def _padrao():
    return {"id": "cadencia", "ativo": True, "auto_iniciar": True, "horas_whats": 2, "pular_domingo": True, "ativado_em": iso(),
            "dias": copy.deepcopy(SD.DIAS), "reativacao": copy.deepcopy(SD.REATIVACAO),
            "respostas": {k: {"cliente": v[0], "resposta": v[1], "orientacao": v[2], "acao": v[3], "nivel": v[4]} for k, v in SD.RESPOSTAS.items()},
            "geral": list(SD.GERAL)}


async def cfg():
    d = await db.settings.find_one({"id": "cadencia"}, {"_id": 0})
    if not d:
        await db.settings.update_one({"id": "cadencia"}, {"$setOnInsert": _padrao()}, upsert=True)
        d = await db.settings.find_one({"id": "cadencia"}, {"_id": 0})
    return d


async def scripts_cfg():
    d = await db.settings.find_one({"id": "scripts_atendimento"}, {"_id": 0})
    if not d:
        d = {"id": "scripts_atendimento", "objecoes": [{"nome": o["nome"], "acao": o["acao"], "risco": o["risco"],
                                                        "leituras": [{"motivo": a, "script": b, "micro": c} for a, b, c in o["leituras"]]} for o in SD.OBJECOES],
             "conversa": copy.deepcopy(SD.CONVERSA), "visita": copy.deepcopy(SD.VISITA)}
        await db.settings.update_one({"id": "scripts_atendimento"}, {"$setOnInsert": d}, upsert=True)
        d = await db.settings.find_one({"id": "scripts_atendimento"}, {"_id": 0})
    return d


@router.get("/config/cadencia")
async def get_cfg(user=Depends(get_current_user)):
    c = await cfg()
    return {**c, "campos": CAMPOS, "acoes": SD.ACOES, "niveis": SD.NIVEIS}


class CfgIn(BaseModel):
    ativo: bool = True
    auto_iniciar: bool = True
    horas_whats: float = 2
    pular_domingo: bool = True
    dias: list
    reativacao: list = []
    respostas: dict = {}
    geral: list = []


@router.put("/config/cadencia")
async def put_cfg(body: CfgIn, user=Depends(require("followup.config"))):
    if len(body.dias) != 14:
        raise HTTPException(400, "A cadência tem 14 dias")
    atual = await cfg()
    dias = []
    for i, d in enumerate(body.dias):
        if not (d.get("titulo") or "").strip() or not (d.get("ligacao") or "").strip():
            raise HTTPException(400, f"Preencha o objetivo e o roteiro da ligação do Dia {i + 1}")
        dias.append({"titulo": d["titulo"].strip(), "porque": (d.get("porque") or "").strip(), "canal": d.get("canal") if d.get("canal") in ("ligar_whats", "ligar_video") else "ligar_whats",
                     "ligacao": d["ligacao"].strip(), "whatsapp": (d.get("whatsapp") or "").strip(), "dica": (d.get("dica") or "").strip(),
                     "respostas": [k for k in (d.get("respostas") or []) if k in (body.respostas or atual["respostas"])]})
    resp = {}
    for k, r in (body.respostas or atual["respostas"]).items():
        if r.get("acao") not in SD.ACOES:
            raise HTTPException(400, f"Ação inválida na resposta \"{r.get('cliente') or k}\"")
        resp[re.sub(r"[^a-z0-9_]", "", k.lower()) or new_id()[:8]] = {"cliente": (r.get("cliente") or "").strip(), "resposta": (r.get("resposta") or "").strip(),
                                                                         "orientacao": (r.get("orientacao") or "").strip(), "acao": r["acao"], "nivel": max(0, min(4, int(r.get("nivel") or 0)))}
    doc = {"ativo": body.ativo, "auto_iniciar": body.auto_iniciar, "horas_whats": max(0.25, min(12, float(body.horas_whats or 2))), "pular_domingo": body.pular_domingo,
           "dias": dias, "reativacao": body.reativacao[:2] if len(body.reativacao) >= 2 else atual["reativacao"], "respostas": resp,
           "geral": [k for k in (body.geral or atual["geral"]) if k in resp]}
    if body.ativo and not atual.get("ativo"):
        doc["ativado_em"] = iso()
    await db.settings.update_one({"id": "cadencia"}, {"$set": doc}, upsert=True)
    await audit(user, "config.cadencia", "settings", "cadencia", {"ativo": body.ativo})
    return {"ok": True}


@router.post("/config/cadencia/restaurar")
async def restaurar_cfg(user=Depends(require("followup.config"))):
    p = _padrao()
    p.pop("ativado_em")
    await db.settings.update_one({"id": "cadencia"}, {"$set": {k: p[k] for k in ("dias", "reativacao", "respostas", "geral")}}, upsert=True)
    await audit(user, "config.cadencia_restaurar", "settings", "cadencia", {})
    return {"ok": True}


@router.get("/scripts-atendimento")
async def get_scripts(user=Depends(get_current_user)):
    s = await scripts_cfg()
    c = await cfg()
    return {"objecoes": s["objecoes"], "conversa": s["conversa"], "visita": s["visita"], "acoes_objecao": SD.ACAO_OBJECAO, "temperaturas": SD.TEMPERATURAS,
            "sinais_visita": SD.SINAIS_VISITA, "dias": c["dias"], "niveis": SD.NIVEIS}


class ScriptsIn(BaseModel):
    objecoes: Optional[list] = None
    conversa: Optional[list] = None
    visita: Optional[list] = None


@router.put("/scripts-atendimento")
async def put_scripts(body: ScriptsIn, user=Depends(require("followup.config"))):
    s = {}
    if body.objecoes is not None:
        for o in body.objecoes:
            if not (o.get("nome") or "").strip() or not o.get("leituras"):
                raise HTTPException(400, "Cada objeção precisa de nome e de pelo menos uma leitura")
        s["objecoes"] = body.objecoes
    if body.conversa is not None:
        if len(body.conversa) != len(SD.CONVERSA):
            raise HTTPException(400, "O mapa da conversa tem 6 etapas")
        s["conversa"] = [{**SD.CONVERSA[i], **{k: c.get(k, SD.CONVERSA[i][k]) for k in ("titulo", "objetivo", "pergunta", "script", "erro")}} for i, c in enumerate(body.conversa)]
    if body.visita is not None:
        if len(body.visita) != len(SD.VISITA):
            raise HTTPException(400, "O mapa da visita tem 7 momentos")
        s["visita"] = [{**SD.VISITA[i], **{k: c.get(k, SD.VISITA[i][k]) for k in ("titulo", "objetivo", "script", "portao")}} for i, c in enumerate(body.visita)]
    await scripts_cfg()
    await db.settings.update_one({"id": "scripts_atendimento"}, {"$set": s})
    await audit(user, "config.scripts_atendimento", "settings", "scripts_atendimento", {"partes": list(s)})
    return {"ok": True}


@router.post("/scripts-atendimento/restaurar")
async def restaurar_scripts(user=Depends(require("followup.config"))):
    await db.settings.delete_one({"id": "scripts_atendimento"})
    await scripts_cfg()
    await audit(user, "config.scripts_atendimento_restaurar", "settings", "scripts_atendimento", {})
    return {"ok": True}


# ---------------- textos ----------------
async def preencher(ld, t):
    if not t:
        return ""
    from rodada_crm import _texto
    out = await _texto(ld, {"texto": t})
    return out.replace(" \n", "\n") if "\n" in t else out


async def _preencher_multilinha(ld, t):
    linhas = [await preencher(ld, x) if x.strip() else "" for x in (t or "").split("\n")]
    return "\n".join(linhas)


def _dia_cfg(c, cad):
    if cad.get("status") == "reat":
        return {**c["reativacao"][min(1, max(0, (cad.get("reativacao") or 1) - 1))], "respostas": ["procurando"], "canal": "ligar_whats"}
    return c["dias"][max(1, min(14, cad.get("dia") or 1)) - 1]


def _prox_data(d: date, c):
    d += timedelta(days=1)
    if c.get("pular_domingo", True) and d.weekday() == 6:
        d += timedelta(days=1)
    return d


def _nivel(ld):
    return int(ld.get("resp_nivel") or 0)


# ---------------- início / tick ----------------
async def iniciar(ld, user=None, motivo="automática"):
    """Coloca o lead no Dia 1 (para o follow-up padrão, se houver, para não duplicar contatos)."""
    agora = iso()
    cad = {"ativo": True, "status": "cad", "dia": 1, "data": hoje().isoformat(), "etapa": "ligar", "wpp_libera": None, "iniciado_em": agora, "iniciado_por": user["name"] if user else None,
           "resp_dia": None, "resp_em": None, "reativar_em": None, "reativacao": 0, "ult_acao_em": None}
    s = {"cadencia": cad}
    if (ld.get("fu_padrao") or {}).get("ativo"):
        s.update({"fu_padrao.ativo": False, "fu_padrao.parado_em": agora})
        if ld.get("fu_origem") == "padrao":
            s.update({"proximo_followup": None, "fu_origem": None})
        await db.agenda.delete_many({"lead_id": ld["id"], "origem": "fu_padrao", "status": {"$in": ["agendado", "confirmado"]}})
    await db.leads.update_one({"id": ld["id"]}, {"$set": s, "$push": {"historico": hist(user, f"Entrou na cadência de 14 dias ({motivo}) · Dia 1 hoje")}})
    return cad


_ULTIMO = {}


async def cadencia_tick(forcar=False):
    from tenant import atual
    chave = atual() or "-"
    if not forcar and _ULTIMO.get(chave) and (now() - _ULTIMO[chave]).total_seconds() < 300:
        return
    _ULTIMO[chave] = now()
    c = await cfg()
    if not c.get("ativo"):
        return
    agora, h = iso(), hoje()
    # para a cadência de lead encerrado, perdido, convertido ou sem corretor
    async for ld in db.leads.find({"cadencia.ativo": True, "$or": [{"encerrado": {"$ne": None}}, {"status": {"$in": list(FIM_STATUS)}}, {"corretor_id": None}]}, {"_id": 0, "id": 1, "status": 1}):
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"cadencia.ativo": False, "cadencia.status": "fech" if ld.get("status") == "convertido" else "parada", "cadencia.parada_em": agora}})
    # entrada automática: só leads novos (depois de a cadência ser ligada), atribuídos e ainda sem contato
    if c.get("auto_iniciar", True):
        f = {"cadencia": {"$exists": False}, "corretor_id": {"$ne": None}, "encerrado": None, "status": {"$in": ["novo", "atribuido"]}, "crm_etapa": {"$in": ["novo", None]},
             "created_at": {"$gte": c.get("ativado_em") or agora}, "descarte_pendente": {"$ne": True}}
        async for ld in db.leads.find(f, {"_id": 0, "id": 1, "fu_padrao": 1, "fu_origem": 1}).limit(500):
            try:
                await iniciar(ld)
            except Exception as e:
                logger.error(f"cadencia iniciar {ld.get('id')}: {e}")
    # WhatsApp liberado (2h depois da ligação sem resposta)
    async for ld in db.leads.find({"cadencia.ativo": True, "cadencia.etapa": "wpp_espera", "cadencia.wpp_libera": {"$lte": agora}},
                                  {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "cadencia": 1}):
        await db.leads.update_one({"id": ld["id"], "cadencia.etapa": "wpp_espera"}, {"$set": {"cadencia.etapa": "wpp"}})
        await notify("crm.followup", "Hora do WhatsApp", f"{ld['nome']}: a ligação de hoje não foi atendida. Mande a mensagem do {_rotulo(ld['cadencia'])}.",
                     None, extra_users=[ld["corretor_id"]], link="/cadencia", admins=False)
    # dia concluído e sem resposta: passa para o próximo dia (no Dia 14, congela por 30 dias)
    async for ld in db.leads.find({"cadencia.ativo": True, "cadencia.status": {"$in": list(ATIVOS)}, "cadencia.etapa": "aguardando", "cadencia.data": {"$lt": h.isoformat()}},
                                  {"_id": 0, "id": 1, "cadencia": 1}):
        await _avancar(ld, None, c, auto=True)
    # reativação: congelado chega na data
    async for ld in db.leads.find({"cadencia.status": "cong", "cadencia.reativar_em": {"$lte": h.isoformat()}, "encerrado": None, "status": {"$nin": list(FIM_STATUS)}, "corretor_id": {"$ne": None}},
                                  {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "cadencia": 1}):
        n = min(2, int(ld["cadencia"].get("reativacao") or 0) + 1)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"cadencia.ativo": True, "cadencia.status": "reat", "cadencia.reativacao": n, "cadencia.etapa": "ligar", "cadencia.data": h.isoformat(),
                                                              "cadencia.reativar_em": None, "cadencia.wpp_libera": None},
                                                     "$push": {"historico": hist(None, f"Cadência: reativação de {30 * n} dias, voltou para a programação do dia")}})
        await notify("crm.followup", "Reativação de lead", f"{ld['nome']} volta hoje para a sua programação (reativação de {30 * n} dias).", None, extra_users=[ld["corretor_id"]], link="/cadencia", admins=False)


def _rotulo(cad):
    return f"reativação de {30 * (cad.get('reativacao') or 1)} dias" if cad.get("status") == "reat" else f"Dia {cad.get('dia')} da cadência"


async def _avancar(ld, user, c, auto=False):
    cad = ld["cadencia"]
    h = hoje()
    if cad.get("status") == "reat":
        if (cad.get("reativacao") or 1) < 2:
            r = (h + timedelta(days=30)).isoformat()
            s, txt = {"cadencia.status": "cong", "cadencia.ativo": False, "cadencia.reativar_em": r, "cadencia.etapa": None}, f"Cadência: reativação de 30 dias sem resposta, nova tentativa em {_d(r).strftime('%d/%m/%Y')}"
        else:
            s, txt = {"cadencia.status": "cong", "cadencia.ativo": False, "cadencia.reativar_em": None, "cadencia.etapa": None}, "Cadência: reativação de 60 dias sem resposta, lead fica congelado"
    elif (cad.get("dia") or 1) >= 14:
        r = (h + timedelta(days=30)).isoformat()
        s, txt = {"cadencia.status": "cong", "cadencia.ativo": False, "cadencia.reativar_em": r, "cadencia.etapa": None}, f"Cadência: Dia 14 sem resposta, lead congelado · reativação em {_d(r).strftime('%d/%m/%Y')}"
    else:
        base = max(h - timedelta(days=1), _d(cad.get("data")) or h) if auto else h
        nd = _prox_data(base, c)
        if nd < h:
            nd = h
        s = {"cadencia.dia": cad["dia"] + 1, "cadencia.data": nd.isoformat(), "cadencia.etapa": "ligar", "cadencia.wpp_libera": None}
        txt = f"Cadência: Dia {cad['dia']} sem resposta · Dia {cad['dia'] + 1} em {nd.strftime('%d/%m/%Y')}"
    await db.leads.update_one({"id": ld["id"]}, {"$set": {**s, "cadencia.ult_acao_em": iso()}, "$push": {"historico": hist(user, txt)}})


# ---------------- tela do lead ----------------
async def estado_lead(ld):
    c = await cfg()
    cad = ld.get("cadencia") or None
    out = {"cadencia": cad, "nivel": _nivel(ld), "niveis": SD.NIVEIS, "ativo_geral": c.get("ativo"), "horas_whats": c.get("horas_whats", 2),
           "conversa": await _conversa_estado(ld), "telefone": re.sub(r"\D", "", ld.get("telefone") or "")}
    if cad and cad.get("status") in ATIVOS:
        d = _dia_cfg(c, cad)
        out["dia"] = {"titulo": d["titulo"], "porque": d.get("porque", ""), "canal": d.get("canal", "ligar_whats"), "dica": d.get("dica", ""),
                      "ligacao": await _preencher_multilinha(ld, d["ligacao"]), "whatsapp": await _preencher_multilinha(ld, d.get("whatsapp", "")),
                      "rotulo": _rotulo(cad), "atrasado": (cad.get("data") or "") < hoje().isoformat()}
        espec = [k for k in d.get("respostas", []) if k in c["respostas"]]
    else:
        espec = []
    out["respostas"] = [{"chave": k, **c["respostas"][k], "resposta": await preencher(ld, c["respostas"][k]["resposta"]), "acao_nome": SD.ACOES[c["respostas"][k]["acao"]],
                         "do_dia": k in espec} for k in dict.fromkeys(espec + c.get("geral", []))]
    return out


@router.get("/crm/leads/{lid}/cadencia")
async def ver(lid: str, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    return await estado_lead(await get_lead(lid, user))


class AcaoIn(BaseModel):
    acao: str
    resultado: str = ""
    resposta: str = ""
    quando: Optional[str] = None
    texto: str = ""
    nivel: Optional[int] = None


async def _contato(ld, user, tipo, txt):
    from routes_crm import parar_timer
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"ultimo_contato": iso(), "alerta_contato": False, "cadencia.ult_acao_em": iso()},
                                                 "$push": {"historico": hist(user, txt), "contatos": {"id": new_id(), "canal": tipo, "resultado": None, "texto": "", "em": iso(), "por": user["name"]}}})
    await parar_timer(ld["id"], user, "ligação" if tipo == "ligacao" else "WhatsApp")


@router.post("/crm/leads/{lid}/cadencia")
async def acao(lid: str, body: AcaoIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    from andamento import registrar_cadencia
    ld = await get_lead(lid, user)
    c = await cfg()
    out = await executar(ld, user, c, body)
    await registrar_cadencia(ld, user, c, body, out)
    return out


async def executar(ld, user, c, body):
    lid = ld["id"]
    cad = ld.get("cadencia") or {}
    ativo = cad.get("status") in ATIVOS and cad.get("ativo")
    if body.acao == "iniciar":
        if ativo:
            raise HTTPException(400, "Este lead já está na cadência")
        if not ld.get("corretor_id") or ld.get("status") in FIM_STATUS or ld.get("encerrado"):
            raise HTTPException(400, "Só entra na cadência lead ativo e com corretor")
        await iniciar(ld, user, "manual")
    elif body.acao == "parar":
        if not ativo:
            raise HTTPException(400, "Este lead não está na cadência")
        await db.leads.update_one({"id": lid}, {"$set": {"cadencia.ativo": False, "cadencia.status": "parada", "cadencia.parada_em": iso()},
                                                "$push": {"historico": hist(user, "Tirou o lead da cadência")}})
    elif body.acao == "ligou":
        if not ativo:
            raise HTTPException(400, "Este lead não está na cadência")
        if body.resultado == "nao_atendeu":
            lib = (now() + timedelta(hours=float(c.get("horas_whats") or 2))).isoformat()
            await _contato(ld, user, "ligacao", f"Cadência {_rotulo(cad)}: ligou, não atendeu · WhatsApp às {_hora(lib)}")
            await db.leads.update_one({"id": lid}, {"$set": {"cadencia.etapa": "wpp_espera", "cadencia.wpp_libera": lib}})
            return {"ok": True, "wpp_libera": lib}
        await _contato(ld, user, "ligacao", f"Cadência {_rotulo(cad)}: ligou e o lead atendeu")
    elif body.acao == "wpp":
        if not ativo:
            raise HTTPException(400, "Este lead não está na cadência")
        await _contato(ld, user, "whatsapp", f"Cadência {_rotulo(cad)}: WhatsApp enviado")
        await db.leads.update_one({"id": lid}, {"$set": {"cadencia.etapa": "aguardando", "cadencia.wpp_libera": None}})
    elif body.acao == "semresp":
        if not ativo:
            raise HTTPException(400, "Este lead não está na cadência")
        await _avancar(ld, user, c)
    elif body.acao == "nivel":
        n = max(0, min(4, int(body.nivel or 0)))
        await db.leads.update_one({"id": lid}, {"$set": {"resp_nivel": n}, "$push": {"historico": hist(user, f"Nível da resposta: {n} · {SD.NIVEIS[n]}")}})
    elif body.acao == "respondeu":
        return await _respondeu(ld, user, c, body)
    else:
        raise HTTPException(400, "Ação inválida")
    return {"ok": True}


async def _respondeu(ld, user, c, body):
    r = c["respostas"].get(body.resposta)
    if not r:
        raise HTTPException(400, "Escolha a resposta do cliente")
    lid, cad = ld["id"], ld.get("cadencia") or {}
    em_cad = cad.get("status") in ATIVOS and cad.get("ativo")
    s, push = {"resp_nivel": max(_nivel(ld), int(r["nivel"]))}, [hist(user, f"Cliente respondeu: \"{r['cliente']}\"" + (f" ({_rotulo(cad)})" if em_cad else ""))]
    if em_cad:
        s.update({"cadencia.ativo": False, "cadencia.status": "resp", "cadencia.resp_dia": cad.get("dia") if cad.get("status") == "cad" else 15, "cadencia.resp_em": iso(),
                  "cadencia.ult_acao_em": iso()})
    a = r["acao"]
    out = {"ok": True, "acao": a}
    if a in ("agendar", "visita"):
        if not body.quando:
            raise HTTPException(400, "Informe a data e o horário")
        from routes_leads import _novo_ag
        ag = await _novo_ag({**ld, "status": ld.get("status")}, body.quando, "visita" if a == "visita" else "retorno", f"Cadência: \"{r['cliente']}\"", user)
        out["agendamento"] = ag["id"]
        if a == "visita":
            s["resp_nivel"] = 4
    elif a == "congelar":
        if not body.quando:
            raise HTTPException(400, "Informe a data da reativação")
        q = body.quando[:10]
        try:
            if date.fromisoformat(q) <= hoje():
                raise HTTPException(400, "A data da reativação precisa ser futura")
        except ValueError:
            raise HTTPException(400, "Data inválida")
        s.update({"cadencia.ativo": False, "cadencia.status": "cong", "cadencia.reativar_em": q, "cadencia.reativacao": 0, "cadencia.etapa": None})
        if not cad:
            s.update({"cadencia.iniciado_em": None, "cadencia.dia": None})
        push.append(hist(user, f"Lead congelado até {date.fromisoformat(q).strftime('%d/%m/%Y')} (volta para a programação do dia)"))
    elif a in ("perdido", "comprou"):
        from routes_crm import parar_timer
        await parar_timer(lid, user, "mudança de status")
        mot = "Comprou em outro lugar" if a == "comprou" else "Sem interesse"
        s.update({"status": "perdido", "motivo_perda": mot + (f" ({body.texto.strip()[:200]})" if body.texto.strip() else ""), "alerta_contato": False})
        if em_cad or cad:
            s.update({"cadencia.status": "perd", "cadencia.ativo": False})
        push.append(hist(user, f"Status: {ld.get('status')} → perdido (motivo: {mot})"))
    from routes_crm import parar_timer
    await parar_timer(lid, user, "resposta do cliente")
    await db.leads.update_one({"id": lid}, {"$set": s, "$push": {"historico": {"$each": push}}})
    return out


# ---------------- mapa da conversa ----------------
async def _conversa_estado(ld):
    sc = await scripts_cfg()
    cv = ld.get("conversa") or {}
    p = cv.get("portoes") or {}
    if ld.get("temperatura_conversa") or cv.get("temperatura"):
        p = {**p, "temperatura": True}
    etapa = len(sc["conversa"])
    for i, e in enumerate(sc["conversa"]):
        if any(not p.get(k) for k, _ in e.get("portoes", [])):
            etapa = i + 1
            break
    return {"etapa": etapa, "portoes": p, "temperatura": cv.get("temperatura"), "temperaturas": SD.TEMPERATURAS,
            "etapas": [{**e, "script": await _preencher_multilinha(ld, e.get("script", ""))} for e in sc["conversa"]]}


def _nivel_conversa(p):
    if p.get("acao"):
        return 4
    if all(p.get(k) for k in ("motivo", "regiao", "prazo", "capacidade")):
        return 3
    if p.get("objetivo"):
        return 2
    if p.get("respondeu"):
        return 1
    return 0


class ConversaIn(BaseModel):
    portao: Optional[str] = None
    valor: bool = True
    temperatura: Optional[str] = None


@router.post("/crm/leads/{lid}/conversa")
async def conversa(lid: str, body: ConversaIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    cv = ld.get("conversa") or {}
    p = dict(cv.get("portoes") or {})
    s, txt = {}, None
    if body.temperatura is not None:
        if body.temperatura not in SD.TEMPERATURAS:
            raise HTTPException(400, "Temperatura inválida")
        s["conversa.temperatura"] = body.temperatura
        p["temperatura"] = True
        txt = f"Mapa da conversa: temperatura {body.temperatura}"
    elif body.portao:
        validos = {k: n for e in SD.CONVERSA for k, n in e["portoes"]}
        if body.portao not in validos:
            raise HTTPException(400, "Portão inválido")
        p[body.portao] = bool(body.valor)
        txt = f"Mapa da conversa: {'✓' if body.valor else 'desmarcou'} {validos[body.portao]}"
    else:
        raise HTTPException(400, "Nada para salvar")
    s["conversa.portoes"] = p
    n = _nivel_conversa(p)
    if n > _nivel(ld):
        s["resp_nivel"] = n
    await db.leads.update_one({"id": lid}, {"$set": s, "$push": {"historico": hist(user, txt)}})
    ld = await db.leads.find_one({"id": lid}, {"_id": 0})
    return {"conversa": await _conversa_estado(ld), "nivel": _nivel(ld)}


# ---------------- objeções ----------------
class ObjecaoIn(BaseModel):
    objecao: int
    leitura: int


@router.get("/crm/leads/{lid}/objecoes")
async def objecoes_lead(lid: str, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    from origem_lead import mascarar_itens
    ld = await get_lead(lid, user)
    sc = await scripts_cfg()
    return {"objecoes": [{**o, "leituras": [{**x, "script": await preencher(ld, x["script"]), "micro": await preencher(ld, x["micro"])} for x in o["leituras"]]} for o in sc["objecoes"]],
            "acoes": SD.ACAO_OBJECAO, "registradas": mascarar_itens(ld.get("objecoes") or [], ld, user)}


@router.post("/crm/leads/{lid}/objecao")
async def registrar_objecao(lid: str, body: ObjecaoIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    sc = await scripts_cfg()
    try:
        o = sc["objecoes"][body.objecao]
        le = o["leituras"][body.leitura]
    except (IndexError, TypeError):
        raise HTTPException(400, "Objeção inválida")
    reg = {"id": new_id(), "objecao": o["nome"], "leitura": le["motivo"], "em": iso(), "por": user["name"], "por_id": user["id"]}
    await db.leads.update_one({"id": lid}, {"$push": {"objecoes": reg, "historico": hist(user, f"Objeção \"{o['nome']}\" · motivo: {le['motivo']}")}})
    return {"ok": True, "acao": o.get("acao"), "acao_nome": SD.ACAO_OBJECAO.get(o.get("acao"))}


# ---------------- folha de visita ----------------
async def _ag_visita(aid, user):
    a = await db.agenda.find_one({"id": aid}, {"_id": 0})
    if not a or a.get("tipo") != "visita":
        raise HTTPException(404, "Visita não encontrada")
    ld = await get_lead(a["lead_id"], user)
    return a, ld


@router.get("/agenda/{aid}/folha")
async def ver_folha(aid: str, user=Depends(require("agenda.ver"))):
    a, ld = await _ag_visita(aid, user)
    sc = await scripts_cfg()
    f = a.get("folha") or {}
    cv = ld.get("conversa") or {}
    if not f.get("briefing"):
        f["briefing"] = {"objetivo": "", "motivo": "", "criterio": "", "faixa": "", "regiao": "", "quem_decide": "", "objecao": (ld.get("objecoes") or [{}])[-1].get("objecao", ""),
                         "proximo_desejado": "", "temperatura": cv.get("temperatura") or ""}
    return {"folha": f, "lead": {"id": ld["id"], "nome": ld["nome"], "produto": (ld.get("produto") or {}).get("nome"), "telefone": re.sub(r"\D", "", ld.get("telefone") or "")},
            "visita": {"id": a["id"], "inicio": a["inicio"], "status": a["status"]}, "sinais": SD.SINAIS_VISITA,
            "momentos": [{**m, "script": await _preencher_multilinha(ld, m.get("script", ""))} for m in sc["visita"]]}


class FolhaIn(BaseModel):
    folha: dict


@router.put("/agenda/{aid}/folha")
async def salvar_folha(aid: str, body: FolhaIn, user=Depends(require("agenda.ver"))):
    a, ld = await _ag_visita(aid, user)
    f = {k: body.folha.get(k) for k in ("briefing", "sinais", "fez_sentido", "duvida", "prometi", "duvida_real", "proximo_passo", "proximo_quando", "pos_enviada_em") if k in body.folha}
    if f.get("duvida_real") not in (None, "", "imovel", "condicao", "momento"):
        raise HTTPException(400, "Dúvida real: imóvel, condição ou momento")
    f = {**(a.get("folha") or {}), **f, "atualizada_em": iso(), "atualizada_por": user["name"]}
    await db.agenda.update_one({"id": aid}, {"$set": {"folha": f}})
    return {"ok": True, "folha": f}


@router.post("/agenda/{aid}/folha/pos-visita")
async def pos_visita(aid: str, user=Depends(require("agenda.ver"))):
    a, ld = await _ag_visita(aid, user)
    f = a.get("folha") or {}
    nome = (ld.get("nome") or "").split(" ")[0].title()
    pontos = (f.get("fez_sentido") or "").strip().rstrip(".")
    duv = {"imovel": "o imóvel em si", "condicao": "a condição de pagamento", "momento": "o momento da compra"}.get(f.get("duvida_real")) or (f.get("duvida") or "").strip()
    prox = (f.get("proximo_passo") or "").strip()
    txt = f"{nome}, gostei da nossa visita hoje."
    if pontos:
        txt += f" Para resumir, vejo que o imóvel fez sentido principalmente por: {pontos}."
    if duv:
        txt += f" O principal ponto para validarmos agora é {duv}."
    if prox:
        txt += f" Como combinado, {prox[0].lower() + prox[1:]}"
        txt += "" if txt.endswith(".") else "."
        if f.get("proximo_quando"):
            txt += f" ({_fmt(f['proximo_quando'])})"
    txt += " Qualquer dúvida, estou por aqui!"
    await db.agenda.update_one({"id": aid}, {"$set": {"folha.pos_enviada_em": iso()}})
    await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": hist(user, "Pós-visita enviada pelo WhatsApp")}})
    return {"texto": txt, "telefone": re.sub(r"\D", "", ld.get("telefone") or "")}


# ---------------- programação do dia ----------------
async def programacao(cid):
    """Lista do dia do corretor, por prioridade: lead novo, visita, retorno com hora, cadência, reativação, follow-up vencido."""
    h = hoje()
    ini, fim = _dia_utc(h)
    agora = iso()
    pend, feitos, vistos = [], [], set()

    def item(ld, motivo, acao, prio, hora=None, tag="", atrasado=False):
        return {"lead_id": ld["id"] if "id" in ld else ld.get("lead_id"), "nome": ld.get("nome") or ld.get("lead_nome"), "produto": (ld.get("produto") or {}).get("nome") if isinstance(ld.get("produto"), dict) else ld.get("produto_nome"),
                "motivo": motivo, "acao": acao, "prio": prio, "hora": hora, "tag": tag, "atrasado": atrasado, "nivel": int(ld.get("resp_nivel") or 0)}

    niveis = {}
    async for a in db.agenda.find({"corretor_id": cid, "inicio": {"$gte": ini, "$lt": fim}}, {"_id": 0}).sort("inicio", 1):
        if a.get("lead_id") not in niveis:
            x = await db.leads.find_one({"id": a.get("lead_id")}, {"_id": 0, "resp_nivel": 1})
            niveis[a.get("lead_id")] = int((x or {}).get("resp_nivel") or 0)
        it = item({"id": a.get("lead_id"), "nome": a.get("lead_nome"), "produto_nome": a.get("produto_nome"), "resp_nivel": niveis[a.get("lead_id")]}, ("Visita " if a["tipo"] == "visita" else "Retorno " if a["tipo"] == "retorno" else "Agendado ") + _hora(a["inicio"]),
                   "Confirmar e conduzir a visita" if a["tipo"] == "visita" else "Contato no horário combinado", 1 if a["tipo"] == "visita" else 2, a["inicio"], "visita" if a["tipo"] == "visita" else "agenda",
                   a["status"] in ("agendado", "confirmado") and a["inicio"] < agora)
        it["agenda_id"] = a["id"]
        (feitos if a["status"] not in ("agendado", "confirmado") else pend).append(it)
        vistos.add(a.get("lead_id"))
    proj = {"_id": 0, "id": 1, "nome": 1, "produto": 1, "cadencia": 1, "resp_nivel": 1, "created_at": 1, "proximo_followup": 1}
    async for ld in db.leads.find({"corretor_id": cid, "cadencia.status": {"$in": list(ATIVOS)}, "cadencia.ativo": True, "encerrado": None}, proj):
        cad = ld["cadencia"]
        if (cad.get("data") or "") > h.isoformat():
            continue
        atras = (cad.get("data") or "") < h.isoformat()
        if cad.get("etapa") in ("ligar", "wpp"):
            novo = cad.get("status") == "cad" and cad.get("dia") == 1 and cad.get("etapa") == "ligar" and (ld.get("created_at") or "") >= (now() - timedelta(hours=2)).isoformat()
            acao = "Ligar" if cad["etapa"] == "ligar" else ("Enviar vídeo no WhatsApp" if (cad.get("dia") == 11 and cad.get("status") == "cad") else "Enviar WhatsApp")
            motivo = "Lead novo" if novo else ("Reativação " if cad.get("status") == "reat" else "Cadência ") + (f"{30 * (cad.get('reativacao') or 1)} dias" if cad.get("status") == "reat" else f"Dia {cad.get('dia')} de 14")
            pend.append(item(ld, motivo, acao, 0 if novo else (4 if cad.get("status") == "reat" else 3), None, "novo" if novo else ("reativacao" if cad.get("status") == "reat" else "cadencia"), atras))
        else:
            txt = f"WhatsApp às {_hora(cad.get('wpp_libera'))}, volta para a lista" if cad.get("etapa") == "wpp_espera" else "Tentativas de hoje feitas, aguardando resposta"
            feitos.append(item(ld, f"Cadência Dia {cad.get('dia')}" if cad.get("status") == "cad" else "Reativação", txt, 9, cad.get("wpp_libera"), "cadencia"))
        vistos.add(ld["id"])
    # respondeu / congelou hoje pela cadência
    async for ld in db.leads.find({"corretor_id": cid, "cadencia.ult_acao_em": {"$gte": ini}, "cadencia.ativo": False}, proj):
        if ld["id"] not in vistos:
            st = ld["cadencia"].get("status")
            feitos.append(item(ld, "Cadência", {"resp": "Respondeu: saiu da cadência", "cong": "Congelado para reativação", "perd": "Encerrado", "parada": "Saiu da cadência"}.get(st, "Feito"), 9, None, "cadencia"))
            vistos.add(ld["id"])
    # follow-ups vencidos ou de hoje fora da cadência
    from rodada_crm import ELEGIVEL
    async for ld in db.leads.find({**ELEGIVEL, "corretor_id": cid, "proximo_followup": {"$ne": None, "$lt": fim}, "cadencia.ativo": {"$ne": True}}, proj).sort("proximo_followup", 1).limit(200):
        if ld["id"] in vistos:
            continue
        atras = ld["proximo_followup"] < agora
        pend.append(item(ld, "Follow-up atrasado" if ld["proximo_followup"] < ini else f"Follow-up {_hora(ld['proximo_followup'])}", "Fazer o follow-up", 5 if atras else 2,
                         ld["proximo_followup"], "followup", atras))
        vistos.add(ld["id"])
    feitos_fu = await db.crm_followups.distinct("lead_id", {"corretor_id": cid, "em": {"$gte": ini}})
    for lid in feitos_fu:
        if lid not in vistos:
            x = await db.leads.find_one({"id": lid}, proj)
            if x:
                feitos.append(item(x, "Follow-up", "Follow-up feito", 9, None, "followup"))
                vistos.add(lid)
    pend.sort(key=lambda i: (i["prio"], i["hora"] or "9"))
    return {"pendentes": pend, "feitos": feitos, "total": len(pend) + len(feitos), "data": h.isoformat()}


@router.get("/cadencia/hoje")
async def hoje_api(corretor_id: Optional[str] = None, user=Depends(get_current_user)):
    cid = user["id"]
    if corretor_id and corretor_id != user["id"]:
        ids = await visible_owner_ids(user)
        if "followup.equipe" not in user["permissions"] or (ids is not None and corretor_id not in ids):
            raise HTTPException(403, "Corretor fora da sua equipe")
        cid = corretor_id
    return await programacao(cid)


async def _equipe(user):
    ids = await visible_owner_ids(user)
    f = {"role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}, "active": True, "pending": {"$ne": True}}
    if ids is not None:
        f["id"] = {"$in": ids}
    return await db.users.find(f, {"_id": 0, "id": 1, "name": 1}).sort("name", 1).to_list(500)


@router.get("/cadencia/equipe")
async def equipe(user=Depends(require("followup.equipe"))):
    rows, fila = [], []
    for u in await _equipe(user):
        p = await programacao(u["id"])
        nv = [0, 0, 0, 0, 0]
        async for x in db.leads.find({"corretor_id": u["id"], "encerrado": None, "status": {"$nin": list(FIM_STATUS)}, "$or": [{"cadencia": {"$exists": True}}, {"resp_nivel": {"$gt": 0}}]},
                                     {"_id": 0, "resp_nivel": 1}):
            nv[max(0, min(4, int(x.get("resp_nivel") or 0)))] += 1
        if not p["total"] and not any(nv):
            continue
        rows.append({"corretor_id": u["id"], "corretor_nome": u["name"], "para_hoje": p["total"], "feitos": len(p["feitos"]), "pendentes": len(p["pendentes"]),
                     "atrasados": sum(1 for i in p["pendentes"] if i["atrasado"]), "niveis": nv})
        fila += [{**i, "corretor_nome": u["name"], "corretor_id": u["id"]} for i in p["pendentes"]]
    fila.sort(key=lambda i: (i["prio"], i["hora"] or "9"))
    return {"corretores": rows, "fila": fila[:60], "niveis": SD.NIVEIS}


class LembrarIn(BaseModel):
    corretor_id: str


@router.post("/cadencia/lembrar")
async def lembrar(body: LembrarIn, user=Depends(require("followup.equipe"))):
    ids = await visible_owner_ids(user)
    if ids is not None and body.corretor_id not in ids:
        raise HTTPException(403, "Corretor fora da sua equipe")
    p = await programacao(body.corretor_id)
    n = len(p["pendentes"])
    await notify("crm.followup", "Programação do dia", f"{user['name']} lembrou: você tem {n} contato(s) para fazer hoje.", user["id"], extra_users=[body.corretor_id], link="/cadencia", admins=False)
    return {"ok": True, "pendentes": n}


# ---------------- placar ----------------
@router.get("/cadencia/placar")
async def placar(de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, user=Depends(require("followup.equipe"))):
    ids = await visible_owner_ids(user)
    if corretor_id:
        if ids is not None and corretor_id not in ids:
            raise HTTPException(403, "Corretor fora da sua equipe")
        ids = [corretor_id]
    de = de or (hoje() - timedelta(days=30)).isoformat()
    ate_x = ((date.fromisoformat(ate) if ate else hoje()) + timedelta(days=1)).isoformat()
    f = {"cadencia.iniciado_em": {"$gte": de, "$lt": ate_x}, **({"corretor_id": {"$in": ids}} if ids is not None else {})}
    por_dia, tot, cor = [0] * 15, {"iniciados": 0, "responderam": 0, "qualificadas": 0, "acao": 0, "congelados": 0, "reativados": 0, "perdidos": 0, "em_cadencia": 0}, {}
    async for ld in db.leads.find(f, {"_id": 0, "corretor_id": 1, "corretor_nome": 1, "cadencia": 1, "resp_nivel": 1}):
        cad, n = ld["cadencia"], int(ld.get("resp_nivel") or 0)
        r = cor.setdefault(ld.get("corretor_id"), {"corretor_nome": ld.get("corretor_nome"), "iniciados": 0, "responderam": 0, "qualificadas": 0, "acao": 0, "congelados": 0})
        for k, ok in (("iniciados", True), ("responderam", bool(cad.get("resp_dia"))), ("qualificadas", n >= 3), ("acao", n >= 4), ("congelados", cad.get("status") == "cong")):
            if ok:
                tot[k] += 1
                r[k] += 1
        tot["reativados"] += 1 if (cad.get("reativacao") or 0) and cad.get("status") == "resp" else 0
        tot["perdidos"] += 1 if cad.get("status") == "perd" else 0
        tot["em_cadencia"] += 1 if cad.get("status") in ATIVOS else 0
        if cad.get("resp_dia"):
            por_dia[min(14, int(cad["resp_dia"])) - 1] += 1
    obj = {}
    async for ld in db.leads.find({"objecoes.em": {"$gte": de, "$lt": ate_x}, **({"corretor_id": {"$in": ids}} if ids is not None else {})}, {"_id": 0, "objecoes": 1}):
        for o in ld.get("objecoes") or []:
            if de <= (o.get("em") or "") < ate_x:
                obj[o["objecao"]] = obj.get(o["objecao"], 0) + 1
    ini_v = de
    vis = {"visitas": 0, "com_folha": 0, "pos_enviada": 0}
    async for a in db.agenda.find({"tipo": "visita", "status": "visitou", "inicio": {"$gte": ini_v, "$lt": ate_x}, **({"corretor_id": {"$in": ids}} if ids is not None else {})}, {"_id": 0, "folha": 1}):
        vis["visitas"] += 1
        vis["com_folha"] += 1 if (a.get("folha") or {}).get("duvida_real") or (a.get("folha") or {}).get("proximo_passo") else 0
        vis["pos_enviada"] += 1 if (a.get("folha") or {}).get("pos_enviada_em") else 0
    return {"de": de, "ate": ate or hoje().isoformat(), "totais": tot, "por_dia": por_dia[:14], "reativacao": por_dia[14], "corretores": sorted(cor.values(), key=lambda r: -r["iniciados"]),
            "objecoes": sorted([{"objecao": k, "n": v} for k, v in obj.items()], key=lambda x: -x["n"]), "visitas": vis}


async def resumo_linha(uid):
    """Linha para o resumo diário das 8h."""
    try:
        p = await programacao(uid)
    except Exception as e:
        logger.warning(f"cadencia resumo {uid}: {e}")
        return ""
    n = len(p["pendentes"])
    if not n:
        return ""
    novos = sum(1 for i in p["pendentes"] if i["tag"] == "novo")
    return f"Programação do dia: {n} contato(s)" + (f", {novos} lead(s) novo(s)" if novos else "") + "."
