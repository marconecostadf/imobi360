"""Follow-up: canal utilizado + resultado do contato, e relatório "Efetividade do follow-up"."""
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, visible_owner_ids, subordinate_ids, nome_marca
from routes_leads import hist, require_any

router = APIRouter()
P = {"_id": 0}
CANAIS_PADRAO = [{"id": "ligacao", "nome": "Ligação"}, {"id": "whatsapp", "nome": "WhatsApp"}]
RESULTADOS_PADRAO = [
    {"id": "conversou", "nome": "Conversou/respondeu", "efetivo": True},
    {"id": "nao_atendeu", "nome": "Não atendeu / sem resposta", "efetivo": False},
    {"id": "agendou_visita", "nome": "Agendou visita", "efetivo": True},
    {"id": "orcamento", "nome": "Pediu/enviou simulação", "efetivo": True},
    {"id": "sem_interesse", "nome": "Sem interesse no momento", "efetivo": True},
    {"id": "retorno", "nome": "Pediu retorno em outra data", "efetivo": True},
]
FIXOS_C, FIXOS_R = {"ligacao", "whatsapp"}, {"nao_atendeu", "conversou"}
ORDEM_T = {"frio": 1, "morno": 2, "quente": 3}


async def cfg():
    d = await db.settings.find_one({"id": "fu_canal_cfg"}, P) or {}
    return {"canais": d.get("canais") or CANAIS_PADRAO, "resultados": d.get("resultados") or RESULTADOS_PADRAO, "dias_conversao": int(d.get("dias_conversao") or 30)}


async def validar(canal, resultado):
    c = await cfg()
    cn = next((x for x in c["canais"] if x["id"] == canal), None)
    rs = next((x for x in c["resultados"] if x["id"] == resultado), None)
    if not cn:
        raise HTTPException(400, "Informe o CANAL UTILIZADO")
    if not rs:
        raise HTTPException(400, "Informe o RESULTADO DO CONTATO")
    return cn, rs


async def registrar(ld, user, canal, resultado, texto="", origem="contato", previsto=None):
    cn, rs = await validar(canal, resultado)
    em = iso()
    doc = {"id": new_id(), "lead_id": ld["id"], "lead_nome": ld.get("nome"), "corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome"),
           "por_id": user["id"], "por": user["name"], "canal": cn["id"], "canal_nome": cn["nome"], "resultado": rs["id"], "resultado_nome": rs["nome"],
           "efetivo": bool(rs.get("efetivo")), "texto": (texto or "").strip()[:2000], "em": em, "origem": origem, "previsto_para": previsto,
           "atrasado": bool(previsto and previsto < em), "termometro_antes": (ld.get("termometro") or {}).get("valor") or "nao_avaliado", "termometro_depois": None,
           "produto_id": (ld.get("produto") or {}).get("id"), "produto_nome": (ld.get("produto") or {}).get("nome"), "origem_lead": ld.get("origem"), "interesse_id": (ld.get("interesse") or {}).get("id"), "interesse_nome": (ld.get("interesse") or {}).get("nome"), "atualizacoes": []}
    await db.fu_contatos.insert_one(dict(doc))
    return doc


def rotulo(doc):
    return f"canal {doc['canal_nome']} · resultado {doc['resultado_nome']}"


async def termometro_mudou(lid, de, para):
    """Chamado ao alterar o termômetro: marca a mudança no contato mais recente (até 7 dias)."""
    lim = (datetime.fromisoformat(iso()) - timedelta(days=7)).isoformat()
    c = await db.fu_contatos.find_one({"lead_id": lid, "em": {"$gte": lim}, "termometro_depois": None}, P, sort=[("em", -1)])
    if c and c["termometro_antes"] == de:
        await db.fu_contatos.update_one({"id": c["id"]}, {"$set": {"termometro_depois": para, "termometro_em": iso()}})


# ---------- configuração ----------
@router.get("/config/fu-canais")
async def get_cfg(user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    return await cfg()


class CfgIn(BaseModel):
    canais: list[dict]
    resultados: list[dict]
    dias_conversao: int = 30


def _slug(s):
    import re
    import unicodedata
    return re.sub(r"[^a-z0-9]+", "_", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip("_")[:40]


@router.put("/config/fu-canais")
async def put_cfg(b: CfgIn, user=Depends(require("followup.canais_config"))):
    def limpa(lst, fixos, extra):
        out, vistos = [], set()
        for x in lst:
            nome = str(x.get("nome") or "").strip()[:60]
            if not nome:
                continue
            i = x.get("id") or _slug(nome)
            if i in vistos:
                continue
            vistos.add(i)
            out.append({"id": i, "nome": nome, **({"efetivo": bool(x.get("efetivo"))} if extra else {})})
        falta = fixos - vistos
        if falta:
            raise HTTPException(400, "Ligação, WhatsApp, \"Conversou/respondeu\" e \"Não atendeu / sem resposta\" não podem ser removidos")
        return out
    d = {"canais": limpa(b.canais, FIXOS_C, False), "resultados": limpa(b.resultados, FIXOS_R, True), "dias_conversao": max(1, min(365, b.dias_conversao))}
    for r in d["resultados"]:
        if r["id"] == "nao_atendeu":
            r["efetivo"] = False
    await db.settings.update_one({"id": "fu_canal_cfg"}, {"$set": {**d, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.fu_canais", "settings", "fu_canal_cfg", d)
    return d


# ---------- histórico do lead + atualizar resultado (WhatsApp) ----------
@router.get("/crm/leads/{lid}/fu-contatos")
async def contatos_lead(lid: str, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    from routes_leads import get_lead
    from origem_lead import mascarar_itens
    from andamento import marcar
    ld = await get_lead(lid, user)
    return mascarar_itens(marcar(await db.fu_contatos.find({"lead_id": lid}, P).sort("em", -1).to_list(500), user), ld, user)


class AtualizarIn(BaseModel):
    resultado: str
    texto: str = ""


@router.put("/fu-contatos/{cid}/resultado")
async def atualizar(cid: str, b: AtualizarIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    from routes_leads import get_lead
    c = await db.fu_contatos.find_one({"id": cid}, P)
    if not c:
        raise HTTPException(404, "Contato não encontrado")
    await get_lead(c["lead_id"], user)
    if c["canal"] != "whatsapp":
        raise HTTPException(400, "Só o resultado de contatos por WhatsApp pode ser atualizado depois")
    _, rs = await validar(c["canal"], b.resultado)
    if rs["id"] == c["resultado"]:
        raise HTTPException(400, "O resultado já é esse")
    up = {"em": iso(), "por": user["name"], "de": c["resultado_nome"], "para": rs["nome"], "texto": b.texto.strip()[:500]}
    await db.fu_contatos.update_one({"id": cid}, {"$set": {"resultado": rs["id"], "resultado_nome": rs["nome"], "efetivo": bool(rs.get("efetivo")), "atualizado_em": up["em"]},
                                                  "$push": {"atualizacoes": up}})
    await db.leads.update_one({"id": c["lead_id"]}, {"$push": {"historico": hist(user, f"Resultado do contato por WhatsApp atualizado: {up['de']} → {up['para']}" + (f" — {up['texto']}" if up["texto"] else ""))}})
    return await db.fu_contatos.find_one({"id": cid}, P)


# ---------- relatório ----------
async def _dados(user, de, ate, corretor_id, canal, produto_id, equipe, origem, termometro, interesse_id=None):
    equipe_ver = "followup.equipe" in user["permissions"]
    if not equipe_ver:
        ids = [user["id"]]
    else:
        ids = await visible_owner_ids(user)
        if equipe:
            sub = set(await subordinate_ids(equipe)) | {equipe}
            ids = [i for i in sub if ids is None or i in ids]
        if corretor_id:
            if ids is not None and corretor_id not in ids:
                raise HTTPException(403, "Corretor fora da sua equipe")
            ids = [corretor_id]
    c = await cfg()
    de = de or (date.today() - timedelta(days=30)).isoformat()
    ate = ate or date.today().isoformat()
    f = {"em": {"$gte": de, "$lt": (date.fromisoformat(ate) + timedelta(days=1)).isoformat()}, **({"corretor_id": {"$in": ids}} if ids is not None else {})}
    f0 = dict(f)
    for k, v in (("canal", canal), ("produto_id", produto_id), ("origem_lead", origem), ("termometro_antes", termometro), ("interesse_id", interesse_id)):
        if v:
            f[k] = v
    cts = await db.fu_contatos.find(f, P).sort("em", 1).to_list(50000)
    base = await db.fu_contatos.find(f0, {"_id": 0, "interesse_id": 1, "interesse_nome": 1, "produto_id": 1, "produto_nome": 1, "origem_lead": 1, "corretor_id": 1, "corretor_nome": 1}).to_list(50000)
    opcoes = {"produtos": sorted({(x["produto_id"], x.get("produto_nome") or "—") for x in base if x.get("produto_id")}, key=lambda z: z[1]),
              "interesses": sorted({(x["interesse_id"], x.get("interesse_nome") or "—") for x in base if x.get("interesse_id")}, key=lambda z: z[1]),
              "origens": sorted({x["origem_lead"] for x in base if x.get("origem_lead")}),
              "corretores": sorted({(x["corretor_id"], x.get("corretor_nome") or "—") for x in base if x.get("corretor_id")}, key=lambda z: z[1]),
              "equipes": [(u["id"], u["name"]) async for u in db.users.find({"active": True, "role": {"$in": ["SUPERVISOR", "GERENTE", "DIRETOR"]}}, {"_id": 0, "id": 1, "name": 1}).sort("name", 1)] if equipe_ver else []}
    lids = list({x["lead_id"] for x in cts})
    vis, orc, ven = {}, {}, {}
    async for a in db.agenda.find({"tipo": "visita", "lead_id": {"$in": lids}}, {"_id": 0, "lead_id": 1, "created_at": 1}):
        vis.setdefault(a["lead_id"], []).append(a.get("created_at") or "")
    async for o in db.orcamentos.find({"lead_id": {"$in": lids}}, {"_id": 0, "lead_id": 1, "created_at": 1}):
        orc.setdefault(o["lead_id"], []).append(o.get("created_at") or "")
    async for ld in db.leads.find({"id": {"$in": lids}, "vendido_em": {"$ne": None}}, {"_id": 0, "id": 1, "vendido_em": 1}):
        ven[ld["id"]] = [ld["vendido_em"]]
    dias = c["dias_conversao"]

    def gerou(mp, x):
        fim = (datetime.fromisoformat(x["em"]) + timedelta(days=dias)).isoformat()
        return any(x["em"] < t <= fim for t in mp.get(x["lead_id"], []))
    nomes = {x["id"]: x["nome"] for x in c["canais"]}

    def vazio():
        return {"total": 0, "efetivos": 0, "visitas": 0, "orcamentos": 0, "vendas": 0, "no_prazo": 0, "atrasados": 0, "termo_mudou": 0, "termo_subiu": 0, "termo_desceu": 0}
    tot, por_c = {}, {}
    for x in cts:
        nomes.setdefault(x["canal"], x["canal_nome"])
        for alvo in (tot.setdefault(x["canal"], vazio()), por_c.setdefault(x["corretor_id"], {"corretor_id": x["corretor_id"], "corretor_nome": x.get("corretor_nome"), "canais": {}})["canais"].setdefault(x["canal"], vazio())):
            alvo["total"] += 1
            alvo["efetivos"] += x["efetivo"]
            alvo["visitas"] += gerou(vis, x)
            alvo["orcamentos"] += gerou(orc, x)
            alvo["vendas"] += gerou(ven, x)
            alvo["atrasados" if x["atrasado"] else "no_prazo"] += 1
            d_ = x.get("termometro_depois")
            if d_ and d_ != x["termometro_antes"]:
                alvo["termo_mudou"] += 1
                a, b = ORDEM_T.get(x["termometro_antes"], 0), ORDEM_T.get(d_, 0)
                alvo["termo_subiu" if b > a else "termo_desceu"] += 1

    def taxas(m, total_geral):
        for v in m.values():
            v["pct_uso"] = round(100 * v["total"] / total_geral, 1) if total_geral else 0
            v["taxa_efetivo"] = round(100 * v["efetivos"] / v["total"], 1) if v["total"] else 0
            v["taxa_conversao"] = round(100 * (v["visitas"] + v["orcamentos"] + v["vendas"]) / v["total"], 1) if v["total"] else 0
    taxas(tot, len(cts))
    nomes_u = {u["id"]: u["name"] async for u in db.users.find({"id": {"$in": list(por_c)}}, {"_id": 0, "id": 1, "name": 1})}
    for r in por_c.values():
        r["corretor_nome"] = nomes_u.get(r["corretor_id"]) or r["corretor_nome"] or "—"
        taxas(r["canais"], sum(v["total"] for v in r["canais"].values()))
    linhas = sorted(por_c.values(), key=lambda r: r["corretor_nome"])
    ranking = {k: {"efetivo": sorted([{"corretor_nome": r["corretor_nome"], "valor": r["canais"][k]["taxa_efetivo"], "total": r["canais"][k]["total"]} for r in linhas if k in r["canais"]], key=lambda z: -z["valor"]),
                   "conversao": sorted([{"corretor_nome": r["corretor_nome"], "valor": r["canais"][k]["taxa_conversao"], "total": r["canais"][k]["total"]} for r in linhas if k in r["canais"]], key=lambda z: -z["valor"])}
               for k in tot}
    return {"de": de, "ate": ate, "dias_conversao": dias, "canais": nomes, "total": len(cts), "por_canal": tot, "por_corretor": linhas, "ranking": ranking,
            "escopo": "equipe" if equipe_ver else "proprio", "opcoes": opcoes}


@router.get("/followups/efetividade")
async def efetividade(de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, canal: Optional[str] = None, produto_id: Optional[str] = None,
                      equipe: Optional[str] = None, origem: Optional[str] = None, termometro: Optional[str] = None, interesse_id: Optional[str] = None, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    return await _dados(user, de, ate, corretor_id, canal, produto_id, equipe, origem, termometro, interesse_id)


@router.get("/followups/efetividade/exportar")
async def exportar(formato: str = "xlsx", de: Optional[str] = None, ate: Optional[str] = None, corretor_id: Optional[str] = None, canal: Optional[str] = None,
                   produto_id: Optional[str] = None, equipe: Optional[str] = None, origem: Optional[str] = None, termometro: Optional[str] = None, interesse_id: Optional[str] = None,
                   user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    d = await _dados(user, de, ate, corretor_id, canal, produto_id, equipe, origem, termometro, interesse_id)
    cab = ["Corretor", "Canal", "Contatos", "% uso", "Efetivos", "Taxa efetivo %", "Visitas", "Simulações", "Vendas", "Conversão %", "No prazo", "Atrasados", "Termômetro subiu", "Termômetro desceu"]
    row = lambda nome, k, v: [nome, d["canais"].get(k, k), v["total"], v["pct_uso"], v["efetivos"], v["taxa_efetivo"], v["visitas"], v["orcamentos"], v["vendas"], v["taxa_conversao"],
                              v["no_prazo"], v["atrasados"], v["termo_subiu"], v["termo_desceu"]]
    linhas = [row("EQUIPE", k, v) for k, v in d["por_canal"].items()] + [row(r["corretor_nome"], k, v) for r in d["por_corretor"] for k, v in r["canais"].items()]
    buf = io.BytesIO()
    titulo = f"Efetividade do follow-up – {await nome_marca()} – {d['de']} a {d['ate']} (conversão em {d['dias_conversao']} dias)"
    if formato == "pdf":
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        st = getSampleStyleSheet()
        t = Table([cab] + linhas, repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 7), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
        SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=20, rightMargin=20).build([Paragraph(titulo, st["Heading3"]), t])
        return Response(buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="efetividade_followup.pdf"'})
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Efetividade"
    ws.append([titulo])
    ws.append(cab)
    for ln in linhas:
        ws.append(ln)
    wb.save(buf)
    return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": 'attachment; filename="efetividade_followup.xlsx"'})
