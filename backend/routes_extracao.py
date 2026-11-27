"""Extração (exportação) de Clientes e Leads: filtros, colunas, modelos, Excel/CSV/PDF, LGPD e histórico."""
import csv
import re
import io
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, notify, visible_owner_ids, only_digits

router = APIRouter()
CFG = {"limite_alerta": 500, "corretor_pode_extrair": True}
COLS = {
    "clientes": {"nome": "Nome", "doc_numero": "CPF/CNPJ", "papel": "Papel", "telefone": "Telefone", "email": "E-mail", "cidade": "Cidade", "bairro": "Bairro",
                 "estado_civil": "Estado civil", "data_nascimento": "Nascimento", "corretor": "Corretor responsável", "produtos_interesse": "Produtos de interesse",
                 "documentos": "Documentos", "comprou": "Comprou", "compra_produto": "Produto comprado", "compra_data": "Data da compra",
                 "aceita_promocional": "Aceita promocionais", "created_at": "Cadastro"},
    "leads": {"nome": "Nome", "telefone": "Telefone", "email": "E-mail", "status": "Status", "motivo": "Motivo de encerramento", "produto": "Produto",
              "tipo_imovel": "Tipo de imóvel", "origem": "Origem", "origem_original": "Origem original", "corretor": "Corretor", "sdr": "SDR", "roleta": "Roleta", "crm_etapa": "Situação no CRM", "termometro": "Termômetro",
              "timer_vencido": "Timer vencido", "created_at": "Entrada"},
}


async def cfg():
    d = await db.settings.find_one({"id": "extracao_cfg"}, {"_id": 0}) or {}
    return {**CFG, **{k: v for k, v in d.items() if k != "id"}}


class CfgIn(BaseModel):
    limite_alerta: int = 500
    corretor_pode_extrair: bool = True


@router.get("/config/extracao")
async def get_cfg(user=Depends(require("extracao.usar"))):
    return await cfg()


@router.put("/config/extracao")
async def put_cfg(body: CfgIn, user=Depends(require("config.gerenciar"))):
    if body.limite_alerta < 1:
        raise HTTPException(400, "Limite deve ser maior que zero")
    await db.settings.update_one({"id": "extracao_cfg"}, {"$set": body.model_dump()}, upsert=True)
    await audit(user, "config.extracao", "settings", "extracao_cfg", body.model_dump())
    return {"ok": True}


def mascara(doc):
    d = only_digits(doc)
    if len(d) == 11:
        return f"***.{d[3:6]}.{d[6:9]}-**"
    if len(d) == 14:
        return f"**.***.{d[5:8]}/{d[8:12]}-**"
    return "***" if d else ""


def _dt(s):
    return (s or "")[:10]


class ExtIn(BaseModel):
    filtros: dict = {}
    colunas: list = []
    mascarar: bool = True
    formato: str = "xlsx"
    q: str = ""
    ids: list = []
    ordem: str = ""
    page: int = 1
    limit: int = 50


async def _scope(base, user):
    c = await cfg()
    if user["role"] in ("SDR", "CORRETOR") and base == "clientes":
        raise HTTPException(403, "A Extração de Clientes é exclusiva de GERENTE MASTER/ADMINISTRADOR, GERENTE e SUPERVISOR")
    if user["role"] == "CORRETOR" and not c["corretor_pode_extrair"]:
        raise HTTPException(403, "Extração desabilitada para corretores nas Configurações")
    return await visible_owner_ids(user) if user["role"] != "SDR" else None


async def _linhas(base, f, user, mascarar):
    ids = await _scope(base, user)
    users = {u["id"]: u["name"] for u in await db.users.find({}, {"_id": 0, "id": 1, "name": 1}).to_list(5000)}
    lots = {x["id"]: x.get("nome", "") for x in await db.loteamentos.find({}, {"_id": 0, "id": 1, "nome": 1}).to_list(1000)}
    out = []
    if base == "clientes":
        q = {}
        if ids is not None:
            q["owner_id"] = {"$in": ids}
        papel = f.get("papel")
        if papel == "cliente":
            q["tipos"] = "cliente"
        elif papel == "proprietario":
            q["tipos"] = "proprietario"
        elif papel == "ambos":
            q["tipos"] = {"$all": ["cliente", "proprietario"]}
        for k in ("estado_civil",):
            if f.get(k):
                q[k] = f[k]
        if f.get("corretor_id"):
            q["owner_id"] = f["corretor_id"] if ids is None or f["corretor_id"] in ids else "__none__"
        if f.get("produto"):
            q["produtos_interesse"] = f["produto"]
        if f.get("cidade"):
            q["endereco.cidade"] = {"$regex": re.escape(f["cidade"]), "$options": "i"}
        if f.get("bairro"):
            q["endereco.bairro"] = {"$regex": re.escape(f["bairro"]), "$options": "i"}
        if f.get("aceita_promocional") in ("sim", "nao"):
            q["aceita_promocional"] = True if f["aceita_promocional"] == "sim" else {"$ne": True}
        compras = {}
        async for p in db.propostas.find({"status": {"$ne": "cancelada"}}, {"_id": 0, "cliente_id": 1, "loteamento_nome": 1, "loteamento_id": 1, "created_at": 1}):
            compras.setdefault(p.get("cliente_id"), p)
        async for p in db.people.find(q, {"_id": 0}).sort("nome", 1):
            cad = _dt(p.get("created_at"))
            if (f.get("de") and cad < f["de"]) or (f.get("ate") and cad > f["ate"]):
                continue
            if f.get("mes_aniversario") and (p.get("data_nascimento") or "")[5:7] != str(f["mes_aniversario"]).zfill(2):
                continue
            pend = [d for d in (p.get("documentos_exigidos") or []) if not d.get("ok")] if p.get("documentos_exigidos") else None
            doc_st = "pendente" if (pend or not p.get("documentos")) else "completo"
            if f.get("documentos") and f["documentos"] != doc_st:
                continue
            cp = compras.get(p["id"])
            if f.get("comprou") == "sim" and not cp or f.get("comprou") == "nao" and cp:
                continue
            if f.get("comprou_loteamento") and (not cp or cp.get("loteamento_id") != f["comprou_loteamento"]):
                continue
            tipos = p.get("tipos") or []
            out.append({"_id": p["id"], "nome": p.get("nome"), "doc_numero": mascara(p.get("doc_numero")) if mascarar else p.get("doc_numero"),
                        "papel": "Ambos" if {"cliente", "proprietario"} <= set(tipos) else ("Proprietário" if "proprietario" in tipos else "Cliente"),
                        "telefone": p.get("telefone") or p.get("whatsapp"), "email": p.get("email"), "cidade": (p.get("endereco") or {}).get("cidade"), "bairro": (p.get("endereco") or {}).get("bairro"),
                        "estado_civil": p.get("estado_civil"), "data_nascimento": p.get("data_nascimento"), "corretor": users.get(p.get("owner_id"), ""),
                        "produtos_interesse": ", ".join(lots.get(x, x) for x in p.get("produtos_interesse") or []) if isinstance(p.get("produtos_interesse"), list) else p.get("produtos_interesse"),
                        "documentos": doc_st, "comprou": "Sim" if cp else "Não", "compra_produto": (cp or {}).get("loteamento_nome", ""), "compra_data": _dt((cp or {}).get("created_at")),
                        "aceita_promocional": "Sim" if p.get("aceita_promocional") else "Não", "created_at": cad})
    else:
        q = {}
        if ids is not None:
            q["$or"] = [{"corretor_id": {"$in": ids}}, {"sdr_id": {"$in": ids}}, {"created_by": {"$in": ids}}, {"encerrado.corretor_id": {"$in": ids}}]
        if f.get("produto"):
            q["$and"] = [{"$or": [{"produto.id": f["produto"]}, {"produto.nome": f["produto"]}, {"produto": f["produto"]}]}]
        for k in ("status", "tipo_imovel", "origem", "roleta", "crm_etapa", "corretor_id", "sdr_id"):
            if f.get(k):
                q[k] = f[k]
        if f.get("termometro"):
            q.setdefault("$and", []).append({"termometro.valor": f["termometro"]} if f["termometro"] != "nao_avaliado" else
                                            {"$or": [{"termometro": None}, {"termometro": {"$exists": False}}, {"termometro.valor": "nao_avaliado"}]})
        agora = iso()
        async for l in db.leads.find(q, {"_id": 0}).sort("created_at", -1):
            ent = _dt(l.get("created_at"))
            if (f.get("de") and ent < f["de"]) or (f.get("ate") and ent > f["ate"]):
                continue
            enc = l.get("encerrado") if isinstance(l.get("encerrado"), dict) else {}
            dsc = l.get("descarte") if isinstance(l.get("descarte"), dict) else {}
            if l.get("descarte_pendente") and user["role"] not in ("GERENTE", "ADMIN"):
                continue
            motivo = (dsc.get("motivo") if l.get("descarte_pendente") else enc.get("motivo")) or l.get("motivo_encerramento") or (l.get("encerramento") or {}).get("motivo") or ""
            st_lead = "Aguardando análise de descarte" if l.get("descarte_pendente") else ("Encerrado" if enc else l.get("status"))
            if f.get("motivo") and motivo != f["motivo"]:
                continue
            venc = bool(l.get("timer_expira") and l["timer_expira"] < agora and l.get("status") not in ("convertido", "perdido")) or l.get("status") == "vencido"
            if f.get("timer_vencido") in ("sim", "nao") and venc != (f["timer_vencido"] == "sim"):
                continue
            out.append({"_id": l["id"], "nome": l.get("nome"), "telefone": l.get("telefone"), "email": l.get("email"), "status": st_lead, "motivo": motivo, "produto": (l.get("produto") or {}).get("nome", "") if isinstance(l.get("produto"), dict) else l.get("produto"),
                        "tipo_imovel": l.get("tipo_imovel"), "origem": l.get("origem"), "origem_original": l.get("origem_original") or l.get("origem"), "corretor": l.get("corretor_nome") or users.get(l.get("corretor_id"), ""),
                        "sdr": users.get(l.get("sdr_id"), ""), "roleta": l.get("roleta"), "crm_etapa": l.get("crm_etapa"), "termometro": {"frio": "Frio", "morno": "Morno", "quente": "Quente"}.get((l.get("termometro") or {}).get("valor"), "Não avaliado"), "timer_vencido": "Sim" if venc else "Não", "created_at": ent})
    return out


def _cols(base, colunas):
    cs = [c for c in colunas if c in COLS[base]] or list(COLS[base])
    return cs, [COLS[base][c] for c in cs]


def _masc_padrao(user, pedido):
    return True if user["role"] != "ADMIN" else pedido


@router.get("/extracao/{base}/colunas")
async def colunas(base: str, user=Depends(require("extracao.usar"))):
    if base not in COLS:
        raise HTTPException(404, "Base inválida")
    return {"colunas": [{"id": k, "label": v} for k, v in COLS[base].items()], "mascarar_obrigatorio": user["role"] != "ADMIN"}


@router.post("/extracao/{base}/preview")
async def preview(base: str, body: ExtIn, user=Depends(require("extracao.usar"))):
    if base not in COLS:
        raise HTTPException(404, "Base inválida")
    rows = _refinar(await _linhas(base, body.filtros, user, _masc_padrao(user, body.mascarar)), body)
    cs, labels = _cols(base, body.colunas)
    ini = (max(body.page, 1) - 1) * body.limit
    return {"total": len(rows), "colunas": [{"id": c, "label": l} for c, l in zip(cs, labels)], "page": body.page, "limit": body.limit,
            "linhas": [{"_id": r["_id"], **{c: r.get(c) for c in cs}} for r in rows[ini:ini + body.limit]]}


def _refinar(rows, body):
    """Busca rápida (nome/telefone/CPF), ordenação por coluna e seleção (ids)."""
    if body.q.strip():
        t = body.q.strip().lower()
        d = re.sub(r"\D", "", t)
        rows = [r for r in rows if t in (r.get("nome") or "").lower() or (d and (d in re.sub(r"\D", "", str(r.get("telefone") or "")) or d in re.sub(r"\D", "", str(r.get("doc_numero") or ""))))]
    if body.ids:
        s = set(body.ids)
        rows = [r for r in rows if r["_id"] in s]
    if body.ordem:
        k, desc = body.ordem.lstrip("-"), body.ordem.startswith("-")
        rows = sorted(rows, key=lambda r: str(r.get(k) or "").lower(), reverse=desc)
    return rows


@router.post("/extracao/{base}/exportar")
async def exportar(base: str, body: ExtIn, user=Depends(require("extracao.usar"))):
    if base not in COLS or body.formato not in ("xlsx", "csv", "pdf"):
        raise HTTPException(400, "Base ou formato inválido")
    masc = _masc_padrao(user, body.mascarar)
    rows = _refinar(await _linhas(base, body.filtros, user, masc), body)
    cs, labels = _cols(base, body.colunas)
    data = [[("" if r.get(c) is None else str(r.get(c))) for c in cs] for r in rows]
    from lgpd_backup import registrar_acesso
    await registrar_acesso(user, "exportou", f"extracao_{base}", "-", f"extração de {len(rows)} registro(s) em {body.formato}{' (mascarado)' if masc else ' (sem máscara)'}")
    nome = f"extracao_{base}_{datetime.now().strftime('%Y%m%d_%H%M')}"
    if body.formato == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(labels)
        w.writerows(data)
        content, mt = ("\ufeff" + buf.getvalue()).encode("utf-8"), "text/csv"
    elif body.formato == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = base.capitalize()
        ws.append(labels)
        for d in data:
            ws.append(d)
        b = io.BytesIO()
        wb.save(b)
        content, mt = b.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
        b = io.BytesIO()
        st = getSampleStyleSheet()
        cell = st["BodyText"].clone("c", fontSize=6.5, leading=8)
        t = Table([[Paragraph(x, cell) for x in labels]] + [[Paragraph(x, cell) for x in d] for d in data], repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                               ("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        SimpleDocTemplate(b, pagesize=landscape(A4), leftMargin=20, rightMargin=20, topMargin=20, bottomMargin=20).build(
            [Paragraph(f"LUH Imóveis — Extração de {base} ({len(rows)} registros)", st["Heading3"]), t])
        content, mt = b.getvalue(), "application/pdf"
    await db.extracoes.insert_one({"id": new_id(), "base": base, "usuario_id": user["id"], "usuario": user["name"], "em": iso(), "filtros": body.filtros,
                                   "colunas": cs, "qtd": len(rows), "formato": body.formato, "mascarado": masc})
    await audit(user, "extracao.exportada", "extracao", base, {"qtd": len(rows), "formato": body.formato, "filtros": body.filtros})
    c = await cfg()
    if len(rows) > int(c["limite_alerta"]):
        await notify("extracao.grande", "Extração acima do limite", f"{user['name']} extraiu {len(rows)} registros de {base} ({body.formato.upper()}).", link="/extracao")
    return Response(content=content, media_type=mt, headers={"Content-Disposition": f'attachment; filename="{nome}.{body.formato}"'})


class ModeloIn(BaseModel):
    nome: str
    filtros: dict = {}
    colunas: list = []


@router.get("/extracao/{base}/modelos")
async def modelos(base: str, user=Depends(require("extracao.usar"))):
    return await db.extracao_modelos.find({"base": base, "usuario_id": user["id"]}, {"_id": 0}).sort("nome", 1).to_list(200)


@router.post("/extracao/{base}/modelos")
async def salvar_modelo(base: str, body: ModeloIn, user=Depends(require("extracao.usar"))):
    if not body.nome.strip():
        raise HTTPException(400, "Dê um nome ao modelo")
    d = {"id": new_id(), "base": base, "usuario_id": user["id"], "nome": body.nome.strip(), "filtros": body.filtros, "colunas": body.colunas, "created_at": iso()}
    await db.extracao_modelos.insert_one(dict(d))
    d.pop("_id", None)
    return d


@router.delete("/extracao/modelos/{mid}")
async def excluir_modelo(mid: str, user=Depends(require("extracao.usar"))):
    await db.extracao_modelos.delete_one({"id": mid, "usuario_id": user["id"]})
    return {"ok": True}


@router.get("/extracao-historico")
async def historico(user=Depends(require("extracao.usar"))):
    q = {} if user["role"] == "ADMIN" else {"usuario_id": user["id"]}
    return await db.extracoes.find(q, {"_id": 0}).sort("em", -1).to_list(500)
