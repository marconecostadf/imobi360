"""Pré-contrato Botânico + Contrato de Corretagem: modelos editáveis (com versões) e geração dos PDFs."""
import asyncio
import re
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from core import db, iso, get_current_user, require, audit
import docs_precontrato as dp
from precontrato_textos import MODELOS, CAMPOS

router = APIRouter()
P = {"_id": 0}


async def modelo(mid, versao=None):
    if mid not in MODELOS:
        raise HTTPException(404, "Modelo não encontrado")
    m = await db.settings.find_one({"id": f"modelo_doc_{mid}"}, P)
    if not m:
        m = {"id": f"modelo_doc_{mid}", "modelo": mid, "versao": 1, "secoes": MODELOS[mid]["secoes"],
             "historico": [{"versao": 1, "secoes": MODELOS[mid]["secoes"], "por": "Texto inicial", "em": iso()}]}
        await db.settings.insert_one(dict(m))
        m.pop("_id", None)
    if versao and versao != m["versao"]:
        h = next((x for x in m["historico"] if x["versao"] == versao), None)
        if h:
            return {**m, "secoes": h["secoes"], "versao": versao}
    return m


def _limpar(html):
    """Só formatação permitida (negrito, itálico, sublinhado, parágrafos, listas, alinhamento); campos [[x]] preservados."""
    html = re.sub(r"<span[^>]*data-campo=\"([a-z_/]+)\"[^>]*>.*?</span>", r"[[\1]]", html or "", flags=re.S)
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", html, flags=re.S | re.I)
    html = re.sub(r"<(/?)div\b", r"<\1p", html)
    html = re.sub(r"<(?!/?(p|b|i|u|strong|em|ul|ol|li|br)\b)[^>]+>", "", html)

    def tag(m):
        al = re.search(r"text-align:\s*(left|center|right|justify)", m.group(2) or "")
        return f'<{m.group(1)} data-al="{al.group(1)}">' if al and m.group(1) in ("p", "li") else f"<{m.group(1)}>"
    html = re.sub(r"<(p|li|ul|ol|b|i|u|strong|em|br)(\s[^>]*)?/?>", tag, html)
    return html.replace("<br>", "<br/>")


@router.get("/modelos-doc")
async def listar(user=Depends(get_current_user)):
    out = []
    for mid, meta in MODELOS.items():
        m = await modelo(mid)
        out.append({"id": mid, "nome": meta["nome"], "rotulos": meta["rotulos"], "versao": m["versao"], "secoes": m["secoes"],
                    "historico": [{k: h.get(k) for k in ("versao", "por", "em", "restaurada_de")} for h in reversed(m["historico"])]})
    return {"modelos": out, "campos": CAMPOS}


class ModeloIn(BaseModel):
    secoes: dict


@router.put("/modelos-doc/{mid}")
async def salvar(mid: str, body: ModeloIn, user=Depends(require("modelos_doc.editar"))):
    m = await modelo(mid)
    sec = {k: _limpar(body.secoes.get(k, m["secoes"][k])) for k in MODELOS[mid]["secoes"]}
    if sec == m["secoes"]:
        return {"versao": m["versao"]}
    v = m["versao"] + 1
    await db.settings.update_one({"id": f"modelo_doc_{mid}"}, {"$set": {"versao": v, "secoes": sec}, "$push": {"historico": {"versao": v, "secoes": sec, "por": user["name"], "em": iso()}}})
    await audit(user, "modelo_doc.alterado", "modelo_doc", mid, {"versao": v})
    return {"versao": v}


@router.post("/modelos-doc/{mid}/restaurar/{versao}")
async def restaurar(mid: str, versao: int, user=Depends(require("modelos_doc.editar"))):
    m = await modelo(mid)
    h = next((x for x in m["historico"] if x["versao"] == versao), None)
    if not h:
        raise HTTPException(404, "Versão não encontrada")
    v = m["versao"] + 1
    await db.settings.update_one({"id": f"modelo_doc_{mid}"}, {"$set": {"versao": v, "secoes": h["secoes"]},
                                                              "$push": {"historico": {"versao": v, "secoes": h["secoes"], "por": user["name"], "em": iso(), "restaurada_de": versao}}})
    await audit(user, "modelo_doc.restaurado", "modelo_doc", mid, {"versao": v, "de": versao})
    return {"versao": v}


EXEMPLO = {k: f"[{v}]" for k, v in CAMPOS.items()}


@router.post("/modelos-doc/{mid}/preview")
async def preview(mid: str, body: ModeloIn, user=Depends(get_current_user)):
    m = await modelo(mid)
    sec = {k: _limpar(body.secoes.get(k, m["secoes"][k])) for k in MODELOS[mid]["secoes"]}
    d = {**EXEMPLO, "tem_conjuge": True, "cap_parcelas": [], "imob_parcelas": []}
    for k in ("adq_nasc", "adq_cel", "adq_civil", "adq_email", "adq_prof", "captacao", "end", "end_n", "bairro", "end_cidade", "end_uf", "cep", "cj_nasc", "cj_cel", "cj_email", "cj_prof", "regime",
              "dimensoes", "confrontacoes", "entrada", "entrada_extenso", "total_cap", "fin_qtd", "fin_valor", "fin_venc", "an_qtd", "an_valor", "an_venc", "correcao"):
        d.setdefault(k, "-")
    if mid == "precontrato_botanico_verso":
        pdf = await asyncio.to_thread(dp.verso, d, sec["verso"])
    else:
        pdf = await asyncio.to_thread(lambda: dp._merge([dp.corretagem_p1(d, sec), dp.corretagem_p2(d, sec)]))
    return Response(pdf, media_type="application/pdf")


async def _prop(pid, user):
    from routes_propostas import _get
    if "propostas.emitir" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    return await _get(pid, user)


async def montar(p):
    empresa = await db.settings.find_one({"id": "company"}, P) or {}
    lot = await db.loteamentos.find_one({"id": p["loteamento"]["id"]}, {"_id": 0, "arquivos": 0}) or {}
    lote = await db.lots.find_one({"id": p["lote"].get("id")}, P) or {}
    corr = await db.users.find_one({"id": p.get("corretor_id")}, {"_id": 0, "name": 1, "cpf": 1}) or {}
    cli = await db.people.find_one({"id": p.get("cliente_id")}, P) or {}
    q = {**p, "corretor": {**(p.get("corretor") or {}), **{k: v for k, v in corr.items() if v}}, "cliente": {**p["cliente"], **{k: v for k, v in cli.items() if v not in (None, "", [])}}}
    return dp.dados(q, empresa, lot, lote)


async def documento(p, tipo):
    """PDF com a versão dos textos gravada na proposta (gravada na 1ª geração)."""
    vs = p.get("modelos_versao") or {}
    if not all(k in vs for k in MODELOS):
        vs = {k: vs.get(k) or (await modelo(k))["versao"] for k in MODELOS}
        await db.propostas.update_one({"id": p["id"]}, {"$set": {"modelos_versao": vs}})
    ver = await modelo("precontrato_botanico_verso", vs["precontrato_botanico_verso"])
    cor = await modelo("contrato_corretagem", vs["contrato_corretagem"])
    d, falta = await montar(p)
    return await asyncio.to_thread(dp.gerar, d, ver["secoes"]["verso"], cor["secoes"], tipo), falta


async def contrato_intermediacao(p, sig):
    """Contrato de intermediação para os documentos da proposta; None quando o produto não tem parte da imobiliária (R$ 0,00)."""
    d, _ = await montar(p)
    if d["_inter_valor"] <= 0:
        return None
    pdf, _ = await documento(p, "intermediacao")
    if sig and (any(sig.values()) if isinstance(sig, dict) else True):
        from docs import _with_sigs
        pdf = await asyncio.to_thread(_with_sigs, pdf, p, sig)
    return pdf


@router.get("/propostas/{pid}/precontrato")
async def gerar_pdf(pid: str, tipo: str = "ambos", forcar: bool = False, user=Depends(get_current_user)):
    if tipo not in ("precontrato", "intermediacao", "ambos"):
        raise HTTPException(400, "Tipo inválido")
    p = await _prop(pid, user)
    if p["loteamento"].get("motor") != "botanico" and tipo != "intermediacao":
        raise HTTPException(400, "Pré-contrato disponível só para o Residencial Botânico")
    d0, falta = await montar(p)
    if d0["_inter_valor"] <= 0 and tipo == "intermediacao":
        raise HTTPException(400, "Este produto não tem parte da imobiliária na entrada (R$ 0,00): não há contrato de intermediação")
    if not forcar:
        if falta:
            raise HTTPException(409, {"code": "dados_faltando", "message": "Dados faltando no documento: " + ", ".join(falta), "faltando": falta})
    pdf, _ = await documento(p, tipo)
    from routes_propostas import _sig_images
    from docs import _with_sigs
    sig = await _sig_images(p)
    if sig and (any(sig.values()) if isinstance(sig, dict) else True):  # registro de assinaturas só quando já há assinatura
        pdf = await asyncio.to_thread(_with_sigs, pdf, p, sig)
    nome = {"precontrato": "pre_contrato", "intermediacao": "contrato_intermediacao", "ambos": "pre_contrato_e_intermediacao"}[tipo]
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{nome}_{p["numero"]}.pdf"'})


class DivIn(BaseModel):
    corretor: float
    motivo: str


@router.put("/propostas/{pid}/divisao")
async def divisao_exc(pid: str, body: DivIn, user=Depends(require("propostas.decidir"))):
    p = await _prop(pid, user)
    if await db.comissoes.count_documents({"venda_id": pid}):
        raise HTTPException(400, "Venda já efetivada: a divisão já está nas comissões do financeiro (ajuste por lá)")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo")
    d, _ = await montar(p)
    tot = float(str(d["total_intermediacao"]).replace("R$", "").replace(".", "").replace(",", ".").strip() or 0)
    if not 0 <= body.corretor <= tot:
        raise HTTPException(400, "O valor do corretor deve estar entre zero e o total da intermediação")
    div = dp.divisao(tot, None, {}, {"corretor": body.corretor})  # imobiliária = total − corretor
    await db.propostas.update_one({"id": pid}, {"$set": {"divisao_exc": {"corretor": div["corretor"], "motivo": body.motivo.strip(), "por": user["name"], "em": iso()}},
                                                "$push": {"historico": {"data": iso(), "acao": f"divisão da intermediação ajustada: corretor {dp.brl(div['corretor'])}, imobiliária {dp.brl(div['imobiliaria'])}", "usuario": user["name"], "obs": body.motivo.strip()}}})
    await audit(user, "proposta.divisao", "proposta", pid, div)
    return div


@router.get("/propostas/{pid}/divisao")
async def ver_divisao(pid: str, user=Depends(get_current_user)):
    p = await _prop(pid, user)
    d, falta = await montar(p)
    return {"total": d["total_intermediacao"], "imobiliaria": d["valor_imobiliaria"], "corretor": d["valor_corretor"], "excecao": p.get("divisao_exc"), "faltando": falta}
