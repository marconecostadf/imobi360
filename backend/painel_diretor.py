"""Etapa 10 – PAINEL DO DIRETOR (funil de vendas). Registros TESTE sempre fora dos números reais.
Acesso: Administrador, Gerente Administrativo e Diretor (visão geral); Gerente só a sua equipe."""
import io
from datetime import date, datetime, timedelta, timezone
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Response

from core import db, get_current_user, subordinate_ids, iso, now

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
GERAL = ("ADMIN", "GERENTE_ADM", "DIRETOR")
ETAPAS = [("recebido", "Lead recebido"), ("contato", "Primeiro contato"), ("agendamento", "Agendamento"), ("visita", "Visita realizada"),
          ("orcamento", "Simulação"), ("proposta", "Proposta"), ("venda", "Venda")]
LBL = dict(ETAPAS)


async def _escopo(user, gerente_id=None):
    """None = empresa toda; lista = corretores visíveis."""
    if user["role"] in GERAL:
        if gerente_id:
            if not await db.users.find_one({"id": gerente_id, "role": "GERENTE"}, {"_id": 1}):
                raise HTTPException(400, "Gerente não encontrado")
            return list(await subordinate_ids(gerente_id) | {gerente_id})
        return None
    if user["role"] == "GERENTE":
        meus = list(await subordinate_ids(user["id"]) | {user["id"]})
        return meus
    raise HTTPException(403, "Painel do Diretor: somente Administrador, Gerente Administrativo, Diretor e Gerente (sua equipe)")


def _dia_utc(s, campo):
    """Data do filtro (dia de São Paulo) → início do dia em UTC, no formato gravado."""
    try:
        d = date.fromisoformat(s)
    except (TypeError, ValueError):
        raise HTTPException(400, f"Data inválida em '{campo}' (use AAAA-MM-DD)")
    return datetime(d.year, d.month, d.day, tzinfo=TZ).astimezone(timezone.utc).isoformat()


def _t(s):
    try:
        return datetime.fromisoformat(s) if s else None
    except (TypeError, ValueError):
        return None


def _dias(a, b):
    a, b = _t(a), _t(b)
    return (b - a).total_seconds() / 86400 if a and b and b >= a else None


async def calcular(user, de=None, ate=None, produto=None, corretor=None, gerente=None, origem=None, so_teste=False, interesse=None):
    if so_teste and user["role"] != "ADMIN" and not user.get("teste"):
        raise HTTPException(403, "Conferência com dados TESTE: somente Administrador (ou usuário TESTE)")
    tst = {"teste": True} if so_teste else {"teste": {"$ne": True}}
    esc = await _escopo(user, gerente)
    q = {**tst}
    if esc is not None:
        q["corretor_id"] = {"$in": esc}
    if corretor:
        if esc is not None and corretor not in esc:
            raise HTTPException(403, "Corretor fora da sua equipe")
        q["corretor_id"] = corretor
    if de or ate:
        if ate:
            _dia_utc(ate, "ate")
        q["created_at"] = {**({"$gte": _dia_utc(de, "de")} if de else {}), **({"$lt": _dia_utc((date.fromisoformat(ate) + timedelta(days=1)).isoformat(), "ate")} if ate else {})}
    if produto:
        q["$or"] = [{"produto.id": produto}, {"produto.nome": produto}, {"produto": produto}]
    if origem:
        q["origem"] = origem
    if interesse:
        q["interesse.id"] = interesse
    leads = await db.leads.find(q, {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "corretor_nome": 1, "origem": 1, "created_at": 1, "cliente_id": 1, "status": 1,
                                    "timer": 1, "contatos": 1, "roleta": 1, "plantao_id": 1, "produto": 1, "proximo_followup": 1, "encerrado": 1}).to_list(50000)
    ids = [x["id"] for x in leads]
    fus = await db.crm_followups.find({**tst, "lead_id": {"$in": ids}}, {"_id": 0, "lead_id": 1, "em": 1, "canal": 1}).to_list(200000)
    ags = await db.agenda.find({**tst, "lead_id": {"$in": ids}}, {"_id": 0, "lead_id": 1, "status": 1, "created_at": 1, "inicio": 1, "realizado_em": 1, "plantao": 1}).to_list(200000)
    orcs = await db.orcamentos.find({**tst, "lead_id": {"$in": ids}}, {"_id": 0, "id": 1, "lead_id": 1, "created_at": 1}).to_list(100000)
    cli = {}
    for x in sorted(leads, key=lambda x: x["created_at"]):
        if x.get("cliente_id"):
            cli.setdefault(x["cliente_id"], []).append(x)
    orc_lead = {o["id"]: o["lead_id"] for o in orcs}
    props = await db.propostas.find({**tst, "$or": [{"orcamento_id": {"$in": list(orc_lead)}}, {"cliente_id": {"$in": list(cli)}}], "status": {"$nin": ["cancelada", "recusada"]}},
                                    {"_id": 0, "orcamento_id": 1, "cliente_id": 1, "created_at": 1, "venda": 1, "venda_em": 1}).to_list(100000)
    m = {i: {} for i in ids}

    def primeiro(lid, k, v):
        if v and (k not in m[lid] or v < m[lid][k]):
            m[lid][k] = v
    for x in leads:
        primeiro(x["id"], "recebido", x["created_at"])
        primeiro(x["id"], "contato", (x.get("timer") or {}).get("atendido_em"))
        for c in x.get("contatos") or []:
            primeiro(x["id"], "contato", c.get("em"))
    for f in fus:
        primeiro(f["lead_id"], "contato", f["em"])
    for a in ags:
        if a.get("status") != "cancelado":
            primeiro(a["lead_id"], "agendamento", a.get("created_at") or a.get("inicio"))
        if a.get("status") == "visitou":
            primeiro(a["lead_id"], "visita", a.get("realizado_em") or a.get("inicio"))
    for o in orcs:
        primeiro(o["lead_id"], "orcamento", o["created_at"])
    for p in props:
        cand = [x["id"] for x in cli.get(p.get("cliente_id")) or [] if x["created_at"] <= p["created_at"]]  # lead mais recente do cliente antes da proposta
        lid = orc_lead.get(p.get("orcamento_id")) or (cand[-1] if cand else None)
        if lid:
            primeiro(lid, "proposta", p["created_at"])
            if p.get("venda"):
                primeiro(lid, "venda", p.get("venda_em") or p["created_at"])
    # um lead conta em todas as etapas anteriores à mais alta que atingiu (funil acumulado)
    ordem = [e for e, _ in ETAPAS]
    for lid, d in m.items():
        top = max((ordem.index(k) for k in d), default=0)
        for k in ordem[1:top]:
            d.setdefault(k, None)
    funil = []
    for i, (k, l) in enumerate(ETAPAS):
        n = sum(1 for d in m.values() if k in d)
        ant = funil[-1]["n"] if funil else None
        funil.append({"etapa": k, "label": l, "n": n, "taxa": round(100 * n / ant, 1) if ant else (100.0 if i == 0 and n else None)})
    tempos = []
    for a, b in zip(ordem, ordem[1:]):
        ds = [x for x in (_dias(d.get(a), d.get(b)) for d in m.values()) if x is not None]
        tempos.append({"de": LBL[a], "para": LBL[b], "dias": round(sum(ds) / len(ds), 1) if ds else None, "horas": round(24 * sum(ds) / len(ds), 1) if ds else None, "n": len(ds)})
    hoje = iso(now())
    sem_contato = [x["id"] for x in leads if "contato" not in m[x["id"]] and not x.get("encerrado")]
    fu_venc = [x["id"] for x in leads if x.get("proximo_followup") and x["proximo_followup"] < hoje and not x.get("encerrado") and x.get("status") != "perdido"]
    canal = {}
    for f in fus:
        c = canal.setdefault(f.get("canal") or "outro", {"followups": 0, "leads": set(), "agendaram": set()})
        c["followups"] += 1
        c["leads"].add(f["lead_id"])
        ag = m[f["lead_id"]].get("agendamento")
        if ag and ag >= f["em"]:
            c["agendaram"].add(f["lead_id"])
    efet = [{"canal": {"ligacao": "Ligação", "whatsapp": "WhatsApp"}.get(k, k), "followups": v["followups"], "leads": len(v["leads"]), "agendaram": len(v["agendaram"]),
             "efetividade": round(100 * len(v["agendaram"]) / len(v["leads"]), 1) if v["leads"] else None} for k, v in sorted(canal.items())]
    roleta = [x["id"] for x in leads if x.get("roleta") or "roleta" in (x.get("origem") or "").lower()]
    plantao_ids = {a["lead_id"] for a in ags if a.get("plantao")}
    plantao = [x["id"] for x in leads if x.get("plantao_id") or "plant" in (x.get("origem") or "").lower() or x["id"] in plantao_ids]
    vis = [a for a in ags if a.get("status") in ("visitou", "no_show")]
    comp = {"compareceu": sum(1 for a in vis if a["status"] == "visitou"), "nao_compareceu": sum(1 for a in vis if a["status"] == "no_show")}
    comp["taxa"] = round(100 * comp["compareceu"] / len(vis), 1) if vis else None
    aq = {**tst, **({"corretor_id": {"$in": esc}} if esc is not None else {}), **({"created_at": q["created_at"]} if "created_at" in q else {})}
    avs = await db.avaliacoes.find(aq, {"_id": 0, "id": 1, "imovel_id": 1, "captacao_aprovada": 1}).to_list(50000)
    imv = [a["imovel_id"] for a in avs if a.get("imovel_id")]
    vendidos = await db.imoveis.count_documents({**tst, "id": {"$in": imv}, "status": "vendido"}) if imv else 0
    cap = {"avaliacoes": len(avs), "captacoes": sum(1 for a in avs if a.get("captacao_aprovada")), "vendidos": vendidos}
    rk = {}
    for x in leads:
        r = rk.setdefault(x.get("corretor_id") or "-", {"corretor_id": x.get("corretor_id"), "corretor": x.get("corretor_nome") or "Sem corretor", "leads": 0, "visitas": 0, "vendas": 0})
        r["leads"] += 1
        r["visitas"] += "visita" in m[x["id"]]
        r["vendas"] += "venda" in m[x["id"]]
    ranking = sorted([{**r, "conversao": round(100 * r["vendas"] / r["leads"], 1), "conv_visita": round(100 * r["visitas"] / r["leads"], 1)} for r in rk.values()],
                     key=lambda r: (-r["conversao"], -r["conv_visita"], -r["leads"]))
    return {"funil": funil, "tempos": tempos, "sem_contato": len(sem_contato), "followups_vencidos": len(fu_venc), "efetividade_canal": efet,
            "por_roleta": len(roleta), "por_plantao": len(plantao), "comparecimento": comp, "avaliacoes": cap, "ranking": ranking,
            "escopo": "empresa" if esc is None else "equipe", "teste": so_teste, "_m": m, "_listas": {"sem_contato": sem_contato, "followups_vencidos": fu_venc, "roleta": roleta, "plantao": plantao},
            "_leads": {x["id"]: x for x in leads}}


def _limpo(r):
    return {k: v for k, v in r.items() if not k.startswith("_")}


@router.get("/painel-diretor")
async def painel(de: str = "", ate: str = "", produto: str = "", corretor: str = "", gerente: str = "", origem: str = "", interesse: str = "", so_teste: bool = False, user=Depends(get_current_user)):
    return _limpo(await calcular(user, de or None, ate or None, produto or None, corretor or None, gerente or None, origem or None, so_teste, interesse or None))


@router.get("/painel-diretor/filtros")
async def filtros(user=Depends(get_current_user)):
    esc = await _escopo(user)
    uq = {"active": True, "teste": {"$ne": True}, **({"id": {"$in": esc}} if esc is not None else {})}
    us = await db.users.find(uq, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(1000)
    return {"corretores": [u for u in us if u["role"] in ("CORRETOR", "SUPERVISOR", "GERENTE")], "gerentes": [u for u in us if u["role"] == "GERENTE"] if esc is None else [],
            "origens": sorted(x for x in await db.leads.distinct("origem", {"teste": {"$ne": True}, **({"corretor_id": {"$in": esc}} if esc is not None else {})}) if x),
            "produtos": [{"id": p["id"], "nome": p["nome"]} for p in await db.loteamentos.find({"teste": {"$ne": True}}, {"_id": 0, "id": 1, "nome": 1}).to_list(500)],
            "interesses": [{"id": i["id"], "nome": i["nome"]} for i in await db.interesses.find({"teste": {"$ne": True}}, {"_id": 0, "id": 1, "nome": 1, "ordem": 1}).sort("ordem", 1).to_list(500)]}


@router.get("/painel-diretor/leads")
async def lista(etapa: str, de: str = "", ate: str = "", produto: str = "", corretor: str = "", gerente: str = "", origem: str = "", interesse: str = "", so_teste: bool = False, user=Depends(get_current_user)):
    r = await calcular(user, de or None, ate or None, produto or None, corretor or None, gerente or None, origem or None, so_teste, interesse or None)
    if etapa in LBL:
        ids = [lid for lid, d in r["_m"].items() if etapa in d]
    elif etapa in r["_listas"]:
        ids = r["_listas"][etapa]
    elif etapa.startswith("corretor:"):
        ids = [lid for lid, x in r["_leads"].items() if (x.get("corretor_id") or "-") == etapa.split(":", 1)[1]]
    else:
        raise HTTPException(400, "Etapa inválida")
    out = [{k: r["_leads"][i].get(k) for k in ("id", "nome", "corretor_nome", "origem", "created_at", "status")} for i in ids]
    return sorted(out, key=lambda x: x.get("created_at") or "", reverse=True)


@router.get("/painel-diretor/exportar")
async def exportar(formato: str = "xlsx", de: str = "", ate: str = "", produto: str = "", corretor: str = "", gerente: str = "", origem: str = "", interesse: str = "", user=Depends(get_current_user)):
    r = await calcular(user, de or None, ate or None, produto or None, corretor or None, gerente or None, origem or None, False, interesse or None)
    per = f"{de or 'início'} a {ate or 'hoje'}"
    linhas = [["FUNIL", "Quantidade", "Conversão da etapa anterior (%)"]] + [[f["label"], f["n"], "" if f["taxa"] is None else f["taxa"]] for f in r["funil"]]
    linhas += [[], ["TEMPO MÉDIO", "Dias", "Leads"]] + [[f"{t['de']} → {t['para']}", "" if t["dias"] is None else t["dias"], t["n"]] for t in r["tempos"]]
    linhas += [[], ["INDICADORES", "Valor", ""], ["Leads sem contato", r["sem_contato"], ""], ["Follow-ups vencidos", r["followups_vencidos"], ""], ["Leads por roleta", r["por_roleta"], ""],
               ["Leads por plantão", r["por_plantao"], ""], ["Compareceram à visita", r["comparecimento"]["compareceu"], ""], ["Não compareceram", r["comparecimento"]["nao_compareceu"], ""],
               ["Avaliações", r["avaliacoes"]["avaliacoes"], ""], ["Captações", r["avaliacoes"]["captacoes"], ""], ["Imóveis vendidos", r["avaliacoes"]["vendidos"], ""]]
    linhas += [[], ["EFETIVIDADE DO FOLLOW-UP", "Leads / agendaram", "Efetividade (%)"]] + [[e["canal"], f"{e['leads']} / {e['agendaram']}", "" if e["efetividade"] is None else e["efetividade"]] for e in r["efetividade_canal"]]
    linhas += [[], ["RANKING (por conversão)", "Leads / vendas", "Conversão (%)"]] + [[x["corretor"], f"{x['leads']} / {x['vendas']}", x["conversao"]] for x in r["ranking"]]
    if formato == "xlsx":
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active; ws.title = "Painel do Diretor"
        ws.append([f"Painel do Diretor – {per} – {'empresa' if r['escopo'] == 'empresa' else 'equipe'}"])
        for ln in linhas:
            ws.append(ln)
        ws.column_dimensions["A"].width = 42; ws.column_dimensions["B"].width = 18; ws.column_dimensions["C"].width = 30
        buf = io.BytesIO(); wb.save(buf)
        return Response(content=buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="painel-diretor.xlsx"'})
    if formato == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        st = getSampleStyleSheet()
        el = [Paragraph(f"<b>Painel do Diretor</b> – {per}", st["Heading2"]), Spacer(1, 6)]
        bloco = []
        for ln in linhas + [[]]:
            if ln:
                bloco.append([str(c) for c in ln])
            elif bloco:
                t = Table(bloco, colWidths=[250, 120, 140]); t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                                                                     ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8)]))
                el += [t, Spacer(1, 8)]; bloco = []
        buf = io.BytesIO(); SimpleDocTemplate(buf, pagesize=A4, leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30).build(el)
        return Response(content=buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="painel-diretor.pdf"'})
    raise HTTPException(400, "Formato: xlsx ou pdf")
