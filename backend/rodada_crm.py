"""Rodada: follow-up padrão do Gerente, transferir lead, coluna TODOS do CRM e excluir/desativar produto."""
import re
from datetime import date, datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, get_current_user, require, audit, notify, manager_of, visible_owner_ids, nome_marca, logger
from routes_leads import get_lead, lead_scope, hist, require_any

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
SUPERIOR = ("SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
CANAIS = {"whatsapp": "WhatsApp", "ligacao": "Ligação", "email": "E-mail"}
PARA_STATUS = ["perdido", "convertido"]
PARA_ETAPA = ["proposta", "vendido"]
SEQ_INICIAL = [
    (1, "Olá, [primeiro nome do cliente]! Aqui é [nome do corretor], da [nome da imobiliária]. Conseguiu ver as informações sobre o [produto]? Posso te ajudar com alguma dúvida ou simular uma condição de pagamento?"),
    (3, "Oi, [primeiro nome do cliente], tudo bem? Separei algumas opções de lotes no [produto] que combinam com o que você procura. Quer que eu te envie?"),
    (7, "[primeiro nome do cliente], que tal conhecer o [produto] pessoalmente? Posso agendar uma visita no dia e horário que for melhor para você."),
    (15, "Oi, [primeiro nome do cliente]! Passando para saber se você ainda tem interesse no [produto]. Temos condições especiais neste mês. Posso te mostrar?"),
    (30, "[primeiro nome do cliente], tudo bem? Continuo à disposição para te ajudar a encontrar o lote ideal. Me diga o melhor momento para conversarmos."),
]


# ---------------- FOLLOW-UP PADRÃO: configuração ----------------
def _seq_geral():
    return {"id": new_id(), "nome": "Sequência geral", "produto_id": None, "etapa": None, "ativo": True,
            "etapas": [{"id": new_id(), "dias": d, "hora": "09:00", "canal": "whatsapp", "texto": t, "ativo": True} for d, t in SEQ_INICIAL]}


async def fu_cfg():
    d = await db.settings.find_one({"id": "followup_padrao"}, {"_id": 0})
    if not d:
        d = {"id": "followup_padrao", "sequencias": [_seq_geral()]}
        await db.settings.update_one({"id": "followup_padrao"}, {"$setOnInsert": d}, upsert=True)
        d = await db.settings.find_one({"id": "followup_padrao"}, {"_id": 0})
    return d


@router.get("/config/followup-padrao")
async def get_fu_cfg(user=Depends(get_current_user)):
    return {"sequencias": (await fu_cfg())["sequencias"], "canais": CANAIS,
            "campos": ["[primeiro nome do cliente]", "[nome do corretor]", "[produto]", "[nome da imobiliária]", "[link da simulação]"]}


class FuCfgIn(BaseModel):
    sequencias: list


@router.put("/config/followup-padrao")
async def put_fu_cfg(body: FuCfgIn, user=Depends(require("followup.config"))):
    seqs = []
    for s in body.sequencias:
        etapas = []
        for e in s.get("etapas") or []:
            try:
                dias = int(e.get("dias"))
            except (TypeError, ValueError):
                raise HTTPException(400, "Informe o prazo em dias de cada etapa")
            hora = (e.get("hora") or "09:00").strip()
            if dias < 0 or not re.match(r"^([01]\d|2[0-3]):[0-5]\d$", hora):
                raise HTTPException(400, "Prazo ou horário inválido (use HH:MM)")
            if e.get("canal") not in CANAIS or not (e.get("texto") or "").strip():
                raise HTTPException(400, "Escolha o canal e escreva o texto de cada etapa")
            etapas.append({"id": e.get("id") or new_id(), "dias": dias, "hora": hora, "canal": e["canal"], "texto": e["texto"].strip(), "ativo": e.get("ativo", True) is not False})
        seqs.append({"id": s.get("id") or new_id(), "nome": (s.get("nome") or "Sequência").strip(), "produto_id": s.get("produto_id") or None, "etapa": s.get("etapa") or None,
                     "ativo": s.get("ativo", True) is not False, "etapas": etapas})
    if not any(s["produto_id"] is None and s["etapa"] is None for s in seqs):
        raise HTTPException(400, "Mantenha a sequência geral (sem produto e sem etapa do kanban)")
    await db.settings.update_one({"id": "followup_padrao"}, {"$set": {"sequencias": seqs}}, upsert=True)
    await audit(user, "config.followup_padrao", "settings", "followup_padrao", {"sequencias": len(seqs)})
    return {"ok": True}


def _seq_do_lead(cfg, ld):
    pid, et = (ld.get("produto") or {}).get("id"), ld.get("crm_etapa") or "novo"
    ativas = [s for s in cfg["sequencias"] if s.get("ativo") and any(e.get("ativo") for e in s["etapas"])]
    for ok in (lambda s: s["produto_id"] == pid and s["etapa"] == et, lambda s: s["produto_id"] == pid and not s["etapa"],
               lambda s: not s["produto_id"] and s["etapa"] == et, lambda s: not s["produto_id"] and not s["etapa"]):
        s = next((x for x in ativas if ok(x)), None)
        if s:
            return s
    return None


def _etapas(seq):
    return sorted([e for e in seq["etapas"] if e.get("ativo")], key=lambda e: e["dias"]) if seq else []


def _quando(dia: date, hora: str):
    from datetime import timezone
    h, m = map(int, hora.split(":"))
    return datetime(dia.year, dia.month, dia.day, h, m, tzinfo=TZ).astimezone(timezone.utc).isoformat()


def _util_seguinte(d: date):
    d += timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


async def _evento(ld, tipo, origem, previsto=None, extra=None):
    await db.fu_eventos.insert_one({"id": new_id(), "lead_id": ld["id"], "lead_nome": ld.get("nome"), "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"),
                                    "tipo": tipo, "origem": origem, "previsto_para": previsto, "em": iso(), **(extra or {})})


async def _ag_fu(ld, fp=None):
    """Item automático na Agenda do corretor para a etapa do follow-up padrão (não conta como follow-up próprio)."""
    await db.agenda.delete_many({"lead_id": ld["id"], "origem": "fu_padrao", "status": {"$in": ["agendado", "confirmado"]}})
    if not fp:
        return
    c = await db.leads.find_one({"id": ld["id"]}, {"_id": 0, "nome": 1, "telefone": 1, "produto": 1, "corretor_id": 1, "corretor_nome": 1})
    if not c or not c.get("corretor_id"):
        return
    await db.agenda.insert_one({"id": new_id(), "lead_id": ld["id"], "lead_nome": c["nome"], "lead_telefone": c.get("telefone"), "produto_nome": (c.get("produto") or {}).get("nome"),
                                "corretor_id": c["corretor_id"], "corretor_nome": c.get("corretor_nome"), "inicio": fp["previsto"], "tipo": "retorno", "origem": "fu_padrao",
                                "descricao": f"Follow-up padrão – etapa {fp['etapa_n']} ({CANAIS.get(fp.get('canal'), '')})", "status": "agendado", "alertas": [],
                                "remarcado_de": None, "created_by": None, "created_at": iso(), "historico": [hist(None, "Criado pelo follow-up padrão")]})


async def _agendar(ld, fp, seq):
    ets = _etapas(seq)
    if fp["idx"] >= len(ets):
        await _ag_fu(ld)
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"fu_padrao": {**fp, "ativo": False, "concluido_em": iso()}},
                                                    "$push": {"historico": hist(None, "Follow-up padrão: sequência concluída")}})
        return None
    e = ets[fp["idx"]]
    dia = date.fromisoformat(fp["inicio"]) + timedelta(days=max(e["dias"] - fp.get("base_dias", 0), 1))
    prev = _quando(dia, e["hora"])
    if prev < iso():
        prev = _quando(datetime.now(TZ).date() + timedelta(days=1), e["hora"])
    fp = {**fp, "seq_id": seq["id"], "etapa_id": e["id"], "etapa_n": fp["idx"] + 1, "canal": e["canal"], "previsto": prev, "ativo": True, "suspenso": False}
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"fu_padrao": fp, "proximo_followup": prev, "fu_origem": "padrao", "fu_avisos": []},
                                                "$push": {"historico": hist(None, f"Follow-up padrão: etapa {fp['etapa_n']} ({CANAIS[e['canal']]}) em {_fmt(prev)}")}})
    await _evento(ld, "previsto", "padrao", prev, {"etapa_n": fp["etapa_n"]})
    await _ag_fu(ld, fp)
    return fp


def _fmt(s):
    return datetime.fromisoformat(s).astimezone(TZ).strftime("%d/%m/%Y %H:%M") if s else ""


ELEGIVEL = {"encerrado": None, "corretor_id": {"$ne": None}, "status": {"$nin": PARA_STATUS}, "crm_etapa": {"$nin": PARA_ETAPA}, "descarte_pendente": {"$ne": True}}
_ULTIMO = {}


async def fu_padrao_tick(forcar=False):
    from tenant import atual
    chave = atual() or "-"
    if not forcar and _ULTIMO.get(chave) and (now() - _ULTIMO[chave]).total_seconds() < 600:
        return
    _ULTIMO[chave] = now()
    # sequência para: encerrado, descartado/perdido, convertido, proposta/venda
    parar = {"fu_padrao.ativo": True, "$or": [{"encerrado": {"$ne": None}}, {"status": {"$in": PARA_STATUS}}, {"crm_etapa": {"$in": PARA_ETAPA}}, {"corretor_id": None}]}
    parados = [x["id"] async for x in db.leads.find(parar, {"_id": 0, "id": 1})]
    if parados:
        await db.leads.update_many({"id": {"$in": parados}}, {"$set": {"fu_padrao.ativo": False, "fu_padrao.parado_em": iso()}})
        await db.agenda.delete_many({"lead_id": {"$in": parados}, "origem": "fu_padrao", "status": {"$in": ["agendado", "confirmado"]}})
    await db.leads.update_many({"fu_origem": "padrao", "fu_padrao.ativo": False, "proximo_followup": {"$ne": None}}, {"$set": {"proximo_followup": None, "fu_origem": None}})
    cfg = await fu_cfg()
    agora = iso()
    hoje = datetime.now(TZ).date().isoformat()
    proprios = {a["lead_id"] async for a in db.agenda.find({"status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gt": agora}, "origem": {"$ne": "fu_padrao"}}, {"_id": 0, "lead_id": 1})}
    async for ld in db.leads.find({**ELEGIVEL, "cadencia.ativo": {"$ne": True}, "$or": [{"fu_padrao": None}, {"fu_padrao.ativo": True}, {"fu_padrao.suspenso": True}]},
                                  {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "corretor_nome": 1, "produto": 1, "crm_etapa": 1, "proximo_followup": 1, "fu_origem": 1, "fu_padrao": 1}):
        try:
            fp = ld.get("fu_padrao")
            own = ld["id"] in proprios or (ld.get("fu_origem") == "corretor" and (ld.get("proximo_followup") or "") > agora)
            if own:
                if fp and fp.get("ativo") and not fp.get("suspenso"):
                    await _ag_fu(ld)
                    await db.leads.update_one({"id": ld["id"]}, {"$set": {"fu_padrao.suspenso": True, "fu_padrao.suspenso_em": agora},
                                                                "$push": {"historico": hist(None, "Follow-up padrão suspenso: o corretor agendou o próprio follow-up")}})
                continue
            if fp and fp.get("ativo") and not fp.get("suspenso"):
                continue
            seq = _seq_do_lead(cfg, ld)
            if not seq:
                continue
            if not fp:
                await _agendar(ld, {"inicio": hoje, "idx": 0, "base_dias": 0, "iniciado_em": agora}, seq)
            else:  # retomada: a contagem recomeça hoje, a partir da próxima etapa
                ets = _etapas(seq)
                idx = min(fp.get("idx", 0), len(ets))
                base = ets[idx - 1]["dias"] if 0 < idx <= len(ets) else 0
                await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": hist(None, "Follow-up padrão retomado")}})
                await _agendar(ld, {**fp, "inicio": hoje, "idx": idx, "base_dias": base, "retomado_em": agora}, seq)
        except Exception as e:
            logger.error(f"fu_padrao lead {ld.get('id')}: {e}")


async def _texto(ld, e):
    from routes_crm import _url
    u = await db.users.find_one({"id": ld.get("corretor_id")}, {"_id": 0, "name": 1}) or {}
    link = ""
    lk = await db.orc_links.find_one({"lead_id": ld["id"]}, {"_id": 0}, sort=[("created_at", -1)])
    if not lk:
        o = await db.orcamentos.find_one({"lead_id": ld["id"], "excluido": {"$ne": True}}, {"_id": 0, "id": 1}, sort=[("created_at", -1)])
        lk = await db.orc_links.find_one({"orcamento_id": o["id"]}, {"_id": 0}, sort=[("created_at", -1)]) if o else None
    if lk and (lk.get("token") or lk.get("tok")):
        o = await db.orcamentos.find_one({"id": lk.get("orcamento_id")}, {"_id": 0}) or None
        if not (o or {}).get("excluido"):  # simulação excluída (vencida/virou venda): o link não abre mais, não manda
            link = _url(lk.get("token") or lk.get("tok"), o)
    t = e["texto"]
    for k, v in {"[primeiro nome do cliente]": (ld.get("nome") or "").split(" ")[0].title(), "[nome do corretor]": (u.get("name") or "").split(" ")[0].title(),
                 "[produto]": (ld.get("produto") or {}).get("nome") or "", "[nome da imobiliária]": await nome_marca(), "[link da simulação]": link, "[link do orçamento]": link}.items():
        t = t.replace(k, v)
    return re.sub(r"\s{2,}", " ", t).strip()


@router.get("/crm/leads/{lid}/fu-padrao")
async def ver_fu(lid: str, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    ld = await get_lead(lid, user)
    fp = ld.get("fu_padrao") or {}
    if not fp.get("ativo"):
        return {"ativo": False, "suspenso": bool(fp.get("suspenso"))}
    seq = next((s for s in (await fu_cfg())["sequencias"] if s["id"] == fp.get("seq_id")), None)
    e = next((x for x in (seq or {}).get("etapas", []) if x["id"] == fp.get("etapa_id")), None)
    if not e:
        return {"ativo": False}
    tel = re.sub(r"\D", "", ld.get("telefone") or "")
    return {"ativo": True, "etapa_n": fp["etapa_n"], "canal": e["canal"], "canal_nome": CANAIS[e["canal"]], "previsto": fp["previsto"], "atrasado": fp["previsto"] < iso(),
            "texto": await _texto(ld, e), "telefone": tel, "email": ld.get("email"), "sequencia": seq["nome"]}


class FuAcaoIn(BaseModel):
    acao: str
    data: Optional[str] = None
    texto: str = ""
    canal: str = ""
    resultado: str = ""


@router.post("/crm/leads/{lid}/fu-padrao")
async def acao_fu(lid: str, body: FuAcaoIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    """Pelos botões do follow-up: Concluído e Não consegui contato exigem canal + resultado (gravados em fu_contatos)."""
    ld = await get_lead(lid, user)
    if body.acao in ("concluido", "sem_contato"):
        from fu_efetividade import validar, registrar
        if body.acao == "sem_contato":
            body.resultado = "nao_atendeu"
        cn, rs = await validar(body.canal, body.resultado)
        if body.resultado == "nao_atendeu":
            body.acao = "sem_contato"
        previsto = (ld.get("fu_padrao") or {}).get("previsto")
        r = await fu_acao(ld, user, body, canal_rot=f"canal {cn['nome']} · resultado {rs['nome']}")
        c = await registrar(ld, user, body.canal, body.resultado, body.texto, "padrao", previsto)
        return {**r, "contato_id": c["id"]}
    return await fu_acao(ld, user, body)


async def fu_acao(ld, user, body: FuAcaoIn, canal_rot=None):
    lid = ld["id"]
    fp = ld.get("fu_padrao") or {}
    if not fp.get("ativo"):
        raise HTTPException(400, "Este lead não está no follow-up padrão")
    seq = next((s for s in (await fu_cfg())["sequencias"] if s["id"] == fp.get("seq_id")), None)
    n, canal = fp.get("etapa_n"), body.canal or fp.get("canal") or "whatsapp"
    if body.acao == "concluido":
        await db.leads.update_one({"id": lid}, {"$set": {"ultimo_contato": iso(), "alerta_contato": False},
                                                "$push": {"historico": hist(user, f"Follow-up padrão etapa {n} concluído ({canal_rot or CANAIS.get(canal, canal)})" + (f" — {body.texto.strip()[:300]}" if body.texto.strip() else "")),
                                                          "contatos": {"id": new_id(), "canal": canal, "resultado": body.resultado or None, "texto": body.texto.strip(), "em": iso(), "por": user["name"]}}})
        await db.crm_followups.insert_one({"id": new_id(), "lead_id": lid, "lead_nome": ld["nome"], "corretor_id": ld.get("corretor_id"), "por_id": user["id"], "canal": canal,
                                           "previsto_para": fp.get("previsto"), "em": iso(), "origem": "padrao"})
        await _evento(ld, "realizado", "padrao", fp.get("previsto"), {"etapa_n": n})
        await _ag_fu(ld)
        from routes_crm import parar_timer
        await parar_timer(lid, user, "follow-up padrão")
        nxt = await _agendar(ld, {**fp, "idx": fp.get("idx", 0) + 1}, seq) if seq else None
        return {"ok": True, "proximo": (nxt or {}).get("previsto")}
    if body.acao == "sem_contato":
        prev = _quando(_util_seguinte(datetime.now(TZ).date()), next((e["hora"] for e in (seq or {}).get("etapas", []) if e["id"] == fp.get("etapa_id")), "09:00"))
        await db.leads.update_one({"id": lid}, {"$set": {"fu_padrao.previsto": prev, "proximo_followup": prev, "fu_avisos": []},
                                                "$push": {"historico": hist(user, f"Follow-up padrão etapa {n}: não consegui contato" + (f" ({canal_rot})" if canal_rot else "") + (f" — {body.texto.strip()[:300]}" if canal_rot and body.texto.strip() else "") + f" · nova tentativa {_fmt(prev)}")}})
        await _evento(ld, "sem_contato", "padrao", prev, {"etapa_n": n})
        await _ag_fu(ld, {**fp, "previsto": prev})
        return {"ok": True, "proximo": prev}
    if body.acao == "reagendar":
        from routes_leads import to_utc
        if not body.data:
            raise HTTPException(400, "Informe a nova data e horário")
        prev = to_utc(body.data)
        if prev < iso():
            raise HTTPException(400, "A nova data já passou")
        await db.leads.update_one({"id": lid}, {"$set": {"fu_padrao.previsto": prev, "proximo_followup": prev, "fu_avisos": []},
                                                "$push": {"historico": hist(user, f"Follow-up padrão etapa {n} reagendado para {_fmt(prev)}")}})
        await _evento(ld, "reagendado", "padrao", prev, {"etapa_n": n})
        await _ag_fu(ld, {**fp, "previsto": prev})
        return {"ok": True, "proximo": prev}
    raise HTTPException(400, "Ação inválida")


async def _escopo_ids(user, corretor_id=None):
    ids = await visible_owner_ids(user)
    if corretor_id:
        if ids is not None and corretor_id not in ids:
            raise HTTPException(403, "Corretor fora da sua equipe")
        return [corretor_id]
    return ids


@router.get("/followups/atrasados")
async def atrasados(user=Depends(require("followup.equipe"))):
    ids = await _escopo_ids(user)
    f = {**ELEGIVEL, "proximo_followup": {"$ne": None, "$lt": iso()}, **({"corretor_id": {"$in": ids}} if ids is not None else {})}
    out = {}
    async for ld in db.leads.find(f, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "corretor_id": 1, "corretor_nome": 1, "proximo_followup": 1, "fu_origem": 1, "fu_padrao.etapa_n": 1}).sort("proximo_followup", 1):
        r = out.setdefault(ld["corretor_id"], {"corretor_id": ld["corretor_id"], "corretor_nome": ld.get("corretor_nome"), "leads": []})
        r["leads"].append({**ld, "origem": "padrao" if ld.get("fu_origem") == "padrao" else "corretor"})
    return sorted(out.values(), key=lambda r: (r["corretor_nome"] or ""))


@router.get("/followups/relatorio")
async def relatorio(de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, user=Depends(require("followup.equipe"))):
    ids = await _escopo_ids(user, corretor_id)
    per = {**({"$gte": de} if de else {}), **({"$lt": (date.fromisoformat(ate) + timedelta(days=1)).isoformat()} if ate else {})}
    esc = {"corretor_id": {"$in": ids}} if ids is not None else {}
    rows = {}

    def row(cid, nome):
        return rows.setdefault(cid, {"corretor_id": cid, "corretor_nome": nome, "previstos": 0, "realizados": 0, "atrasados": 0, "reagendados": 0, "sem_contato": 0,
                                     "realizados_padrao": 0, "realizados_corretor": 0})
    async for e in db.fu_eventos.find({**esc, **({"em": per} if per else {})}, {"_id": 0}):
        r = row(e["corretor_id"], e.get("corretor_nome"))
        r["previstos"] += e["tipo"] == "previsto"
        r["reagendados"] += e["tipo"] == "reagendado"
        r["sem_contato"] += e["tipo"] == "sem_contato"
        if e["tipo"] == "realizado":
            r["realizados"] += 1
            r["realizados_padrao"] += 1
    async for c in db.crm_followups.find({**esc, "origem": {"$ne": "padrao"}, **({"em": per} if per else {})}, {"_id": 0, "corretor_id": 1}):
        if c.get("corretor_id"):
            u = rows.get(c["corretor_id"]) or row(c["corretor_id"], None)
            u["realizados"] += 1
            u["realizados_corretor"] += 1
            u["previstos"] += 1
    async for ld in db.leads.find({**ELEGIVEL, **esc, "proximo_followup": {"$ne": None, "$lt": iso()}}, {"_id": 0, "corretor_id": 1, "corretor_nome": 1}):
        row(ld["corretor_id"], ld.get("corretor_nome"))["atrasados"] += 1
    nomes = {u["id"]: u["name"] async for u in db.users.find({"id": {"$in": list(rows)}}, {"_id": 0, "id": 1, "name": 1})}
    for r in rows.values():
        r["corretor_nome"] = nomes.get(r["corretor_id"]) or r["corretor_nome"] or "-"
    linhas = sorted(rows.values(), key=lambda r: r["corretor_nome"])
    tot = {k: sum(r[k] for r in linhas) for k in ("previstos", "realizados", "atrasados", "reagendados", "sem_contato", "realizados_padrao", "realizados_corretor")}
    return {"linhas": linhas, "total": tot}


# ---------------- TRANSFERIR LEAD ----------------
class TransfIn(BaseModel):
    lead_ids: list
    corretor_id: str
    motivo: str = ""
    levar_agenda: bool = True


@router.get("/leads-transferir/destinos")
async def destinos(user=Depends(require("leads.transferir"))):
    ids = await visible_owner_ids(user)
    f = {"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR", "GERENTE"]}, **({"id": {"$in": ids}} if ids is not None else {})}
    us = await db.users.find(f, {"_id": 0, "id": 1, "name": 1, "role": 1, "produto": 1}).sort("name", 1).to_list(2000)
    prods = {p["id"]: p["nome"] async for p in db.loteamentos.find({}, {"_id": 0, "id": 1, "nome": 1})}
    for u in us:
        pr = u.get("produto") or {"modo": "todos"}
        u["produtos"] = "Todos os produtos" if pr.get("modo") != "focado" else ", ".join(prods.get(i, "") for i in pr.get("itens") or []) or "Nenhum produto"
        u["gerente_id"] = ((await manager_of(u["id"])) or {}).get("id")
    return us


def _vende(u, pid):
    pr = u.get("produto") or {"modo": "todos"}
    return pr.get("modo") != "focado" or pid in (pr.get("itens") or [])


@router.post("/leads/transferir")
async def transferir(body: TransfIn, user=Depends(require("leads.transferir"))):
    c = await db.users.find_one({"id": body.corretor_id, "active": True, "pending": {"$ne": True}}, {"_id": 0})
    if not c:
        raise HTTPException(400, "Corretor de destino inválido ou inativo")
    ids = await visible_owner_ids(user)
    if ids is not None and c["id"] not in ids:
        raise HTTPException(403, "Corretor fora da sua equipe")
    leads = await db.leads.find({"id": {"$in": body.lead_ids}, **(await lead_scope(user))}, {"_id": 0}).to_list(1000)
    if not leads or len(leads) != len(set(body.lead_ids)):
        raise HTTPException(404, "Lead não encontrado")
    g_dest = ((await manager_of(c["id"])) or {}).get("id")
    from routes_crm import transferir_saida, iniciar_timer
    mesma, outra = 0, 0
    for ld in leads:
        if ld.get("corretor_id") == c["id"]:
            continue
        de_id, de_nome = ld.get("corretor_id"), ld.get("corretor_nome")
        mesma_eq = bool(de_id) and g_dest is not None and ((await manager_of(de_id)) or {}).get("id") == g_dest
        reg = {"id": new_id(), "por_id": user["id"], "por": user["name"], "de_id": de_id, "de": de_nome, "para_id": c["id"], "para": c["name"], "em": iso(),
               "motivo": body.motivo.strip(), "mesma_equipe": mesma_eq, "levar_agenda": body.levar_agenda}
        if mesma_eq:
            mesma += 1
        else:
            outra += 1
            if de_id:
                await transferir_saida(ld, user, c["name"], body.motivo.strip())
        st = ld["status"] if ld["status"] in ("convertido", "perdido") else "atribuido"
        sets = {"corretor_id": c["id"], "corretor_nome": c["name"], "status": st, "atribuido_em": iso(), "visto": False, "oferta": None,
                **({"proprio": False} if ld.get("proprio") else {}), **({"anterior_ate": iso()} if mesma_eq else {})}
        await db.leads.update_one({"id": ld["id"]}, {"$set": sets, "$push": {"historico_superior": reg, **({} if mesma_eq else {"historico": hist(user, f"Transferido para {c['name']}")})}})
        fut = {"lead_id": ld["id"], "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gt": iso()}}
        if body.levar_agenda:
            await db.agenda.update_many(fut, {"$set": {"corretor_id": c["id"], "corretor_nome": c["name"]}})
        else:
            await db.agenda.update_many(fut, {"$set": {"status": "cancelado", "status_por": user["name"], "status_em": iso(), "observacao": "Lead transferido sem os agendamentos"}})
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"proximo_followup": None, "fu_origem": None, "fu_padrao": None}})
        if st == "atribuido":
            await iniciar_timer(ld["id"])
        await audit(user, "lead.transferencia", "lead", ld["id"], reg)
        if mesma_eq:
            await notify("lead.atribuido", f"Novo lead recebido: {ld['nome']}", f"Você recebeu o lead {ld['nome']} ({(ld.get('produto') or {}).get('nome') or ''}).",
                         None, extra_users=[c["id"]], link="/leads", admins=False)
        else:
            await notify("lead.transferido", "Lead transferido para você", f"O lead {ld['nome']} foi transferido para você por {user['name']}" + (f" (antes com {de_nome})" if de_nome else "") + ".",
                         None, extra_users=[c["id"]], link="/leads", admins=False)
    return {"transferidos": mesma + outra, "mesma_equipe": mesma, "outra_equipe": outra}


def mascarar(ld, user):
    """Corretor que recebeu por transferência na mesma equipe não vê a origem: anotações anteriores = "Atendimento anterior"."""
    if user["role"] in SUPERIOR:
        return ld
    ld.pop("historico_superior", None)
    lim = ld.get("anterior_ate")
    if lim and ld.get("corretor_id") == user["id"]:
        ld.pop("transferencias", None)
        for o in ld.get("observacoes") or []:
            if (o.get("data") or "") < lim:
                o["autor"], o["autor_id"] = "Atendimento anterior", None
        for h in ld.get("historico") or []:
            if (h.get("data") or "") < lim:
                h["usuario"] = "Atendimento anterior"
                h["descricao"] = re.sub(r"(Transferido|Reatribuído|Atribuído)[^—]*", "Atendimento anterior ", h["descricao"]) if re.search(r"Transferido|Reatribuído|Atribuído a", h["descricao"]) else h["descricao"]
        for c in ld.get("contatos") or []:
            if (c.get("em") or "") < lim:
                c["por"] = "Atendimento anterior"
        ld["atendimento_anterior"] = True
    return ld


# ---------------- MEU CRM: coluna TODOS ----------------
@router.get("/crm/todos")
async def crm_todos(user=Depends(require("crm.todos"))):
    f = {**(await lead_scope(user)), "status": {"$nin": ["perdido"]}, "encerrado": None}
    leads = await db.leads.find(f, {"_id": 0, "historico": 0, "historico_superior": 0}).sort("created_at", -1).to_list(5000)
    from routes_meucrm import crm_cfg, _card
    ids = [c["id"] for c in (await crm_cfg())["colunas"]]
    return [_card(x, ids) for x in leads]


# ---------------- PRODUTOS: desativar / excluir ----------------
class MotivoIn(BaseModel):
    motivo: str = ""
    confirmacao: str = ""


async def _ids_produto(lid):
    return [lid] + [x["id"] async for x in db.loteamentos.find({"parent_id": lid}, {"_id": 0, "id": 1})]


async def _vinculos_plantao(lid, ids):
    """Roletas/escalas ligadas SÓ a este produto (apagar) × ligadas a mais produtos (manter, tirando o vínculo)."""
    pais = {x["id"]: x.get("parent_id") or x["id"] async for x in db.loteamentos.find({}, {"_id": 0, "id": 1, "parent_id": 1})}
    nomes = {x["id"]: x["nome"] async for x in db.loteamentos.find({}, {"_id": 0, "id": 1, "nome": 1})}
    emp = {x["id"]: pais.get(x.get("empreendimento_id"), x.get("empreendimento_id")) async for x in db.plantao_locais.find({}, {"_id": 0, "id": 1, "empreendimento_id": 1})}
    loc = [k for k, v in emp.items() if v in ids]
    out = {"locais": loc, "roletas_so": [], "roletas_mant": [], "escalas_so": [], "escalas_mant": []}
    async for r in db.roletas.find({"$or": [{"produto_id": lid}, {"locais": {"$in": loc}}]}, {"_id": 0, "id": 1, "produto_id": 1, "locais": 1, "nome": 1}):
        outros = {emp.get(x) for x in r.get("locais") or [] if x not in loc} - {None}
        if r.get("produto_id") not in (lid, None, ""):
            outros.add(r["produto_id"])
        if not outros:
            out["roletas_so"].append(r)
        else:
            so1 = [p for p in outros if p not in ("todos", "imoveis")]
            r["novo_produto"] = {"id": so1[0], "nome": nomes.get(so1[0], "")} if len(outros) == 1 and so1 else {"id": "todos", "nome": "Todos os produtos"}
            out["roletas_mant"].append(r)
    async for e in db.escalas.find({"local_ids": {"$in": loc}}, {"_id": 0, "id": 1, "local_ids": 1}):
        out["escalas_so" if all(x in loc for x in e.get("local_ids") or []) else "escalas_mant"].append(e)
    return out


async def impacto(lid):
    ids = await _ids_produto(lid)
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0})
    if not l:
        raise HTTPException(404, "Produto não encontrado")
    vendas = await db.propostas.count_documents({"$or": [{"loteamento.id": {"$in": ids}}, {"loteamento_id": {"$in": ids}}]})
    leads = await db.leads.find({"$or": [{"produto.id": lid}, {"produtos_interesse.id": lid}]}, {"_id": 0, "id": 1, "produto": 1, "produtos_interesse": 1}).to_list(10000)
    so = [x["id"] for x in leads if not [p for p in [x.get("produto") or {}] + (x.get("produtos_interesse") or []) if p.get("id") and p["id"] != lid]]
    orcs = [o["id"] async for o in db.orcamentos.find({"loteamento_id": {"$in": ids}}, {"_id": 0, "id": 1})]
    vr = await _vinculos_plantao(lid, ids)
    locais = len(vr["locais"])
    arqs = sum([len(x.get("arquivos") or []) async for x in db.loteamentos.find({"id": {"$in": ids}}, {"_id": 0, "arquivos": 1})])
    c = {"subdivisoes": len(ids) - 1, "lotes": await db.lots.count_documents({"loteamento_id": {"$in": ids}}),
         "tabelas": await db.price_tables.count_documents({"loteamento_id": {"$in": ids}}), "historico_regras": await db.regras_historico.count_documents({"loteamento_id": {"$in": ids}}),
         "documentos_fotos": arqs, "orcamentos": len(orcs), "links_orcamento": await db.orc_links.count_documents({"orcamento_id": {"$in": orcs}}) if orcs else 0,
         "leads_so_deste_produto": len(so), "leads_mantidos": len(leads) - len(so),
         "agendamentos": await db.agenda.count_documents({"lead_id": {"$in": so}}) if so else 0,
         "roletas": len(vr["roletas_so"]), "roletas_mantidas": len(vr["roletas_mant"]), "escalas": len(vr["escalas_so"]), "escalas_mantidas": len(vr["escalas_mant"]),
         "locais_plantao": locais, "envios_card": await db.card_envios.count_documents({"loteamento_id": {"$in": ids}}),
         "corretores_vinculados": await db.users.count_documents({"$or": [{"produto.itens": lid}, {"produto_preferencial": lid}]})}
    return l, ids, c, vendas, so, [x["id"] for x in leads if x["id"] not in so], orcs


@router.get("/loteamentos/{lid}/impacto")
async def ver_impacto(lid: str, user=Depends(require("produtos.excluir"))):
    l, _, c, vendas, so, mant, orcs = await impacto(lid)
    vinc = bool(so or mant or orcs)
    pode = not vendas and (not vinc or "produtos.excluir_vinculados" in user["permissions"])
    msg = ("Este produto possui vendas e não pode ser excluído. Use 'Desativar produto'." if vendas else
           "Este produto possui leads/simulações vinculadas – somente o Gerente Administrativo pode excluir" if not pode else None)
    return {"nome": l["nome"], "contagem": c, "vendas": vendas, "vinculos": vinc, "pode_excluir": pode, "bloqueio": msg, "desativado": l.get("desativado") is not None and bool(l.get("desativado"))}


@router.post("/loteamentos/{lid}/desativar")
async def desativar(lid: str, body: MotivoIn, user=Depends(require("produtos.excluir"))):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "nome": 1})
    if not l:
        raise HTTPException(404, "Produto não encontrado")
    reg = {"acao": "desativado", "por_id": user["id"], "por": user["name"], "em": iso(), "motivo": body.motivo.strip()}
    await db.loteamentos.update_many({"id": {"$in": await _ids_produto(lid)}}, {"$set": {"desativado": reg}, "$push": {"ativacao_historico": reg}})
    await audit(user, "produto.desativado", "loteamento", lid, reg)
    return {"ok": True}


@router.post("/loteamentos/{lid}/reativar")
async def reativar(lid: str, body: MotivoIn, user=Depends(require("produtos.excluir"))):
    reg = {"acao": "reativado", "por_id": user["id"], "por": user["name"], "em": iso(), "motivo": body.motivo.strip()}
    await db.loteamentos.update_many({"id": {"$in": await _ids_produto(lid)}}, {"$set": {"desativado": None}, "$push": {"ativacao_historico": reg}})
    await audit(user, "produto.reativado", "loteamento", lid, reg)
    return {"ok": True}


@router.post("/loteamentos/{lid}/excluir")
async def excluir_produto(lid: str, body: MotivoIn, user=Depends(require("produtos.excluir"))):
    l, ids, c, vendas, so, mant, orcs = await impacto(lid)
    if vendas:
        raise HTTPException(400, "Este produto possui vendas e não pode ser excluído. Use 'Desativar produto'.")
    if (so or mant or orcs) and "produtos.excluir_vinculados" not in user["permissions"]:
        raise HTTPException(403, "Este produto possui leads/simulações vinculadas – somente o Gerente Administrativo pode excluir")
    if not body.motivo.strip() or body.confirmacao.strip() != "EXCLUIR":
        raise HTTPException(400, "Informe o motivo e digite EXCLUIR para confirmar")
    from lead_exclusao import excluir_um, ExcluirIn
    afet = {u["id"] async for u in db.users.find({"$or": [{"produto.itens": lid}, {"produto_preferencial": lid}]}, {"_id": 0, "id": 1})}
    afet |= {x["corretor_id"] async for x in db.leads.find({"id": {"$in": so + mant}}, {"_id": 0, "corretor_id": 1}) if x.get("corretor_id")}
    for x in so:
        ld = await db.leads.find_one({"id": x}, {"_id": 0})
        if ld:
            await excluir_um(ld, ExcluirIn(lead_ids=[x], motivo=f"Produto {l['nome']} excluído", motivo_texto=body.motivo.strip()), user)
    for x in mant:  # mantido: tira só o vínculo; o produto principal passa a ser o próximo de interesse
        ld = await db.leads.find_one({"id": x}, {"_id": 0, "produto": 1, "produtos_interesse": 1})
        resto = [p for p in [ld.get("produto") or {}] + (ld.get("produtos_interesse") or []) if p.get("id") and p["id"] != lid]
        await db.leads.update_one({"id": x}, {"$set": {"produto": {**resto[0], **{k: resto[0].get(k) for k in ("imovel_id", "imovel_nome")}}, "produtos_interesse": resto[1:]},
                                              "$push": {"historico": hist(user, f"Produto {l['nome']} excluído pela administração; interesse mantido em {resto[0].get('nome')}")}})
    if orcs:
        await db.orc_links.delete_many({"orcamento_id": {"$in": orcs}})
        await db.orcamentos.delete_many({"id": {"$in": orcs}})
    arqs = [a.get("id") or a.get("file_id") async for x in db.loteamentos.find({"id": {"$in": ids}}, {"_id": 0, "arquivos": 1}) for a in (x.get("arquivos") or []) if isinstance(a, dict)]
    if arqs:
        await db.files.delete_many({"id": {"$in": [a for a in arqs if a]}})
    for col, f in (("lots", {"loteamento_id": {"$in": ids}}), ("price_tables", {"loteamento_id": {"$in": ids}}), ("regras_historico", {"loteamento_id": {"$in": ids}}),
                   ("card_envios", {"loteamento_id": {"$in": ids}}), ("reservas", {"loteamento_id": {"$in": ids}})):
        await db[col].delete_many(f)
    vr = await _vinculos_plantao(lid, ids)
    loc = vr["locais"]
    if vr["roletas_so"]:
        await db.roletas.delete_many({"id": {"$in": [r["id"] for r in vr["roletas_so"]]}})
    for r in vr["roletas_mant"]:  # roleta de mais produtos: só sai o vínculo com o produto excluído
        sets = {"locais": [x for x in (r.get("locais") or []) if x not in loc]}
        if r.get("produto_id") == lid:
            sets.update(produto_id=r["novo_produto"]["id"], produto_nome=r["novo_produto"]["nome"])
        await db.roletas.update_one({"id": r["id"]}, {"$set": sets, "$push": {"historico": hist(user, f"Produto {l['nome']} excluído: vínculo removido")}})
    so_e = [e["id"] for e in vr["escalas_so"]]
    if so_e:
        for col in ("plantoes", "escala_snapshots", "escala_log"):
            await db[col].delete_many({"escala_id": {"$in": so_e}})
        await db.escalas.delete_many({"id": {"$in": so_e}})
    for e in vr["escalas_mant"]:
        await db.plantoes.delete_many({"escala_id": e["id"], "local_id": {"$in": loc}})
        await db.escalas.update_one({"id": e["id"]}, {"$set": {"local_ids": [x for x in e.get("local_ids") or [] if x not in loc]}})
    for col, f in (("plantao_locais", {"empreendimento_id": {"$in": ids}}),):
        await db[col].delete_many(f)
    await db.users.update_many({"produto.itens": lid}, {"$pull": {"produto.itens": lid}})
    await db.users.update_many({"produto_preferencial": lid}, {"$set": {"produto_preferencial": None, "produto_preferencial_aviso": True}})
    await db.loteamentos.delete_many({"id": {"$in": ids}})
    log = {"id": new_id(), "produto_id": lid, "nome": l["nome"], "motivo": body.motivo.strip(), "por_id": user["id"], "por": user["name"], "em": iso(), "apagados": c, "leads_mantidos": mant}
    await db.produtos_excluidos.insert_one(dict(log))
    await audit(user, "produto.excluido", "loteamento", lid, {"nome": l["nome"], "motivo": log["motivo"], "apagados": c})
    gerentes = [u["id"] async for u in db.users.find({"role": {"$in": ["GERENTE", "GERENTE_ADM", "ADMIN"]}, "active": True}, {"_id": 0, "id": 1})]
    if mant:
        await notify("produto.excluido_leads", f"Produto {l['nome']} excluído: {len(mant)} lead(s) mantido(s)",
                     f"O produto {l['nome']} foi excluído. {len(mant)} leads tinham interesse também em outros produtos e foram mantidos. Atribua-os aos corretores que atendem esses produtos.",
                     None, extra_users=gerentes, link=f"/loteamentos?mantidos={log['id']}", admins=False)
    await notify("produto.excluido", "Produto excluído", f"O produto {l['nome']} foi excluído pela administração", None,
                 extra_users=list(afet | set(gerentes)), link="/loteamentos", admins=False)
    log.pop("_id", None)
    return log


@router.get("/produtos-excluidos/{eid}/leads")
async def leads_mantidos(eid: str, user=Depends(require("produtos.excluir"))):
    lg = await db.produtos_excluidos.find_one({"id": eid}, {"_id": 0})
    if not lg:
        raise HTTPException(404, "Registro não encontrado")
    out = []
    for ld in await db.leads.find({"id": {"$in": lg.get("leads_mantidos") or []}}, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "produto": 1, "corretor_id": 1, "corretor_nome": 1}).to_list(5000):
        c = await db.users.find_one({"id": ld.get("corretor_id")}, {"_id": 0, "produto": 1}) if ld.get("corretor_id") else None
        ld["corretor_nao_vende"] = bool(c) and not _vende(c, (ld.get("produto") or {}).get("id"))
        out.append(ld)
    return {"produto": lg["nome"], "em": lg["em"], "leads": out}


# ---------------- FILEIRAS DO KANBAN ----------------
SISTEMA = ("novo", "proposta", "vendido")


def _eh_sistema(c):
    return c["id"] in SISTEMA or bool(re.search(r"descart|encerr|proposta|venda", c.get("nome") or "", re.I))


@router.get("/crm/fileiras")
async def get_fileiras(user=Depends(require("crm.fileiras"))):
    from routes_meucrm import crm_cfg
    c = await crm_cfg()
    fs = c.get("fileiras") or [{**x, "ordem": i + 1, "ativa": True} for i, x in enumerate(c["colunas"])]
    cont = {x["_id"]: x["n"] async for x in db.leads.aggregate([{"$match": {"encerrado": None}}, {"$group": {"_id": "$crm_etapa", "n": {"$sum": 1}}}])}
    return [{**f, "cor": f.get("cor") or "#0D5C3A", "sistema": _eh_sistema(f), "leads": cont.get(f["id"], 0)} for f in sorted(fs, key=lambda f: f["ordem"])]


class FileirasIn(BaseModel):
    fileiras: list
    confirmar: bool = False


@router.put("/crm/fileiras")
async def put_fileiras(body: FileirasIn, user=Depends(require("crm.fileiras"))):
    antigas = {f["id"]: f for f in await get_fileiras(user)}
    novas = []
    for f in body.fileiras:
        if not (f.get("nome") or "").strip():
            raise HTTPException(400, "Informe o nome de cada fileira")
        try:
            ordem = float(f.get("ordem"))
        except (TypeError, ValueError):
            raise HTTPException(400, "Ordem inválida")
        novas.append({"id": f.get("id") or new_id()[:8], "nome": f["nome"].strip(), "cor": f.get("cor") or "#0D5C3A", "ordem": ordem, "ativa": f.get("ativa", True) is not False})
    novas.sort(key=lambda f: f["ordem"])
    ids = {f["id"] for f in novas}
    removidas = [a for a in antigas.values() if a["id"] not in ids]
    if any(a["sistema"] for a in removidas):
        raise HTTPException(400, "Fileiras do sistema não podem ser removidas (renomeie ou reordene)")
    if len([f for f in novas if f["ativa"]]) < 2:
        raise HTTPException(400, "Mantenha ao menos 2 fileiras ativas")
    seq = sorted(antigas.values(), key=lambda f: f["ordem"])
    mig = []
    for r in removidas:
        i = seq.index(r)
        dest = next((x for x in reversed(seq[:i]) if x["id"] in ids), None) or next((x for x in seq[i + 1:] if x["id"] in ids), None)
        mig.append({"de": r, "para": next(f for f in novas if f["id"] == dest["id"]), "leads": r["leads"]})
    if any(m["leads"] for m in mig) and not body.confirmar:
        raise HTTPException(409, {"code": "confirmar_migracao", "message": "; ".join(f"{m['leads']} leads serão movidos para {m['para']['nome']}" for m in mig), "migracoes": [{"de": m["de"]["nome"], "para": m["para"]["nome"], "leads": m["leads"]} for m in mig]})
    for m in mig:
        await db.leads.update_many({"crm_etapa": m["de"]["id"]}, {"$set": {"crm_etapa": m["para"]["id"]},
                                                                 "$push": {"historico": hist(user, f"Fileira {m['de']['nome']} removida: lead movido para {m['para']['nome']}")}})
    for i, f in enumerate(novas):
        f["ordem"] = i + 1
    ativas = [{"id": f["id"], "nome": f["nome"], "cor": f["cor"]} for f in novas if f["ativa"]]
    await db.settings.update_one({"id": "crm_cfg"}, {"$set": {"fileiras": novas, "colunas": ativas}}, upsert=True)
    await audit(user, "config.fileiras_kanban", "settings", "crm_cfg", {"fileiras": [f["nome"] for f in novas], "migracoes": len(mig)})
    return {"ok": True, "migrados": sum(m["leads"] for m in mig)}
