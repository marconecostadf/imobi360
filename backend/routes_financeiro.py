"""ETAPA 2: parcelas da venda, boletos Asaas (aprovação), webhook, comissões, contas a pagar, lotes, integrações, Minhas Vendas."""
import asyncio
import csv
import hmac
import io
import os
import secrets
from datetime import date, datetime, timedelta
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel

from calc import is_imob, r2, brl
from calc import num
from core import (db, iso, new_id, get_current_user, require, audit, notify, send_push, store_file, manager_of,
                  subordinate_ids, visible_owner_ids, only_digits, logger)

router = APIRouter()


def hoje_br():
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()
URLS = {"sandbox": "https://api-sandbox.asaas.com/v3", "producao": "https://api.asaas.com/v3"}
FIN_CFG = {"dia_pagamento": 4, "carencia_dias": 7, "valor_minimo": 0.0, "exigir_aprovacao_lote": True, "forma_padrao": "manual",
           "pct_nota": 0.0, "retencao_pct": 0.0, "semanas_acumulo_alerta": 4, "boletos_quando": "imediato", "boletos_dias_antes": 10,
           "multa_pct": 2.0, "juros_pct_mes": 1.0}
FUNCOES = ["corretor", "captador", "supervisor", "gerente", "diretor"]
FUNCAO_LABEL = {"corretor": "Corretor", "captador": "Captador", "supervisor": "Supervisor", "gerente": "Gerente", "diretor": "Diretor"}
PIX_TIPO = {"cpf": "CPF", "cnpj": "CNPJ", "email": "EMAIL", "telefone": "PHONE", "aleatoria": "EVP"}
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


# ---------- configuração ----------
async def fin_cfg():
    d = await db.settings.find_one({"id": "fin_cfg"}, {"_id": 0}) or {}
    return {**FIN_CFG, **{k: v for k, v in d.items() if k != "id"}}


async def integ():
    d = await db.settings.find_one({"id": "integracoes"}, {"_id": 0})
    if not d:
        d = {"id": "integracoes", "ambiente": "sandbox", "webhook_token": secrets.token_urlsafe(32), "push_ativo": True, "status": "não testado"}
        await db.settings.insert_one(dict(d))
    d.pop("_id", None)
    return d


class FinCfgIn(BaseModel):
    dia_pagamento: int = 4
    carencia_dias: int = 7
    valor_minimo: float = 0
    exigir_aprovacao_lote: bool = True
    forma_padrao: str = "manual"
    pct_nota: float = 0
    retencao_pct: float = 0
    semanas_acumulo_alerta: int = 4
    boletos_quando: str = "imediato"
    boletos_dias_antes: int = 10
    multa_pct: float = 2
    juros_pct_mes: float = 1


@router.get("/config/financeiro")
async def get_fin_cfg(user=Depends(get_current_user)):
    return await fin_cfg()


@router.put("/config/financeiro")
async def put_fin_cfg(body: FinCfgIn, user=Depends(require("comissoes.gerenciar"))):
    if not 0 <= body.dia_pagamento <= 6 or body.carencia_dias < 0 or body.forma_padrao not in ("manual", "asaas") or body.boletos_quando not in ("imediato", "dias_antes"):
        raise HTTPException(400, "Parâmetros inválidos")
    if not 0 <= body.pct_nota < 100 or not 0 <= body.retencao_pct < 100:
        raise HTTPException(400, "Percentuais inválidos")
    antes = await fin_cfg()
    await db.settings.update_one({"id": "fin_cfg"}, {"$set": body.model_dump()}, upsert=True)
    await audit(user, "config.financeiro", "settings", "fin_cfg", {"antes": antes, "depois": body.model_dump()})
    return {"ok": True}


# ---------- Asaas ----------
async def asaas(method, path, **kw):
    key = os.environ.get("ASAAS_API_KEY")
    if not key:
        raise HTTPException(400, "Chave do Asaas não configurada")
    cfg = await integ()
    headers = {"access_token": key, "User-Agent": "luh-central-vendas/1.0", "Content-Type": "application/json"}
    ok, out, status = False, None, 0
    try:
        async with httpx.AsyncClient(base_url=URLS[cfg.get("ambiente", "sandbox")], timeout=25) as c:
            r = await c.request(method, path, headers=headers, **kw)
        status = r.status_code
        out = r.json() if r.content and "json" in r.headers.get("content-type", "") else None
        ok = status < 400
    except Exception as e:
        out = {"errors": [{"description": str(e) or type(e).__name__}]}
    await db.integracao_log.insert_one({"id": new_id(), "em": iso(), "tipo": "chamada", "evento": f"{method} {path.split('?')[0]}", "cobranca": (out or {}).get("id") if ok else None,
                                        "resultado": "ok" if ok else f"erro {status}: {((out or {}).get('errors') or [{}])[0].get('description', '')}"[:300]})
    if not ok:
        raise HTTPException(400, "Asaas: " + (((out or {}).get("errors") or [{}])[0].get("description") or f"erro {status}"))
    return out


async def asaas_cliente(cli):
    if cli.get("asaas_id"):
        return cli["asaas_id"]
    doc = only_digits(cli.get("doc_numero") or cli.get("cpf"))
    if not doc:
        raise HTTPException(400, f"Cliente {cli.get('nome')} sem CPF/CNPJ")
    found = await asaas("GET", f"/customers?cpfCnpj={doc}")
    if found.get("data"):
        cid = found["data"][0]["id"]
    else:
        e = cli.get("endereco") or {}
        body = {"name": cli["nome"], "cpfCnpj": doc, "email": cli.get("email") or None, "mobilePhone": only_digits(cli.get("whatsapp") or cli.get("telefone")) or None,
                "postalCode": only_digits(e.get("cep")) or None, "address": e.get("logradouro") or None, "addressNumber": e.get("numero") or None,
                "province": e.get("bairro") or None, "externalReference": cli["id"]}
        cid = (await asaas("POST", "/customers", json={k: v for k, v in body.items() if v}))["id"]
    await db.people.update_one({"id": cli["id"]}, {"$set": {"asaas_id": cid}})
    return cid


# ---------- datas ----------
def _d(s):
    return date.fromisoformat(s[:10])


async def data_prevista(liberada_em):
    c = await fin_cfg()
    d = _d(liberada_em) + timedelta(days=int(c["carencia_dias"]))
    while d.weekday() != int(c["dia_pagamento"]):
        d += timedelta(days=1)
    return d.isoformat()


async def proximo_dia_pagamento(ref=None):
    c = await fin_cfg()
    d = ref or hoje_br()
    while d.weekday() != int(c["dia_pagamento"]):
        d += timedelta(days=1)
    return d


def _iso_br(s):
    if s and "/" in s:
        dd, mm, yy = s.split("/")
        return f"{yy}-{mm}-{dd}"
    return s


def _hist(acao, user=None, obs=""):
    return {"data": iso(), "acao": acao, "usuario": (user or {}).get("name", "Sistema"), "obs": obs}


# ---------- venda: parcelas e comissões ----------
async def _participantes(corretor_id, captador_id=None):
    from routes_sdr import estrutura
    c = await estrutura()
    out = {"corretor": corretor_id}
    if captador_id:
        out["captador"] = captador_id
    cur = await db.users.find_one({"id": corretor_id}, {"_id": 0})
    seen = set()
    while cur and cur.get("superior_id") and cur["id"] not in seen:
        seen.add(cur["id"])
        cur = await db.users.find_one({"id": cur["superior_id"]}, {"_id": 0})
        if not cur:
            break
        if cur["role"] == "SUPERVISOR" and c["usa_supervisor"] and "supervisor" not in out:
            out["supervisor"] = cur["id"]
        if cur["role"] == "GERENTE" and "gerente" not in out:
            out["gerente"] = cur["id"]
        if cur["role"] == "DIRETOR" and c["usa_diretor"] and "diretor" not in out:
            out["diretor"] = cur["id"]
    return out


def _base(regra, res, soma_imob):
    b = regra.get("base") or "venda"
    return {"venda": res.get("valor_base") or res.get("valor_final"), "desconto": res.get("valor_final"), "imobiliaria": soma_imob, "recebido": soma_imob}.get(b) or 0


async def gerar_venda(p, user):
    """Na aprovação da proposta: grava as parcelas e as comissões 'Previstas' (sem boletos)."""
    if await db.fin_parcelas.find_one({"venda_id": p["id"], "versao_substituida": {"$ne": True}}):
        return
    l = await db.loteamentos.find_one({"id": p["loteamento"]["id"]}, {"_id": 0}) or {}
    regras = l.get("regras") or {}
    res = p["resultado"]
    base = {"venda_id": p["id"], "venda_numero": p["numero"], "cliente_id": p["cliente_id"], "cliente_nome": p["cliente"]["nome"], "corretor_id": p["corretor_id"],
            "corretor_nome": (p.get("corretor") or {}).get("name"), "loteamento_id": l.get("id"), "loteamento_nome": l.get("nome"), "quadra": p["lote"]["quadra"], "lote": p["lote"]["lote"]}
    docs = []
    for parte in (res.get("entrada") or {}).get("partes") or []:
        imob = is_imob(parte.get("nome"), regras)
        for x in parte.get("parcelas") or []:
            docs.append({"id": new_id(), **base, "grupo": "imobiliaria" if imob else "loteadora", "parte": parte["nome"], "n": x["n"], "qtd": len(parte["parcelas"]),
                         "valor": x["valor"], "vencimento": _iso_br(x["vencimento"]), "tipo": x.get("tipo"), "status": "aguardando_boleto" if imob else "consulta",
                         "historico": [_hist("parcela gerada na aprovação da proposta", user)], "created_at": iso()})
    plano = next((pl for pl in res.get("planos") or [] if pl["id"] == p.get("plano_id")), None)
    for s in (plano or {}).get("series") or []:
        docs.append({"id": new_id(), **base, "grupo": "plano", "parte": s["descricao"], "n": 1, "qtd": s["qtd"], "valor": s["valor"], "vencimento": _iso_br(s.get("inicio")),
                     "periodicidade": s.get("periodicidade"), "status": "consulta", "historico": [], "created_at": iso()})
    falta = r2(p.get("valor_pago_anterior") or 0)
    for d in docs:  # alteração de proposta: o valor já pago na versão anterior é abatido das parcelas da imobiliária
        if falta <= 0 or d["grupo"] != "imobiliaria":
            continue
        ab = min(falta, d["valor"])
        d["valor_original"], d["valor"], d["abatido"] = d["valor"], r2(d["valor"] - ab), ab
        d["historico"].append(_hist(f"abatido {brl(ab)} pago na versão anterior", user))
        if d["valor"] <= 0:
            d["status"] = "pago"
        falta = r2(falta - ab)
    if docs:
        await db.fin_parcelas.insert_many([dict(d) for d in docs])
    imob = [d for d in docs if d["grupo"] == "imobiliaria"]
    soma = r2(sum(d["valor"] for d in imob))
    rc = l.get("regras_comissao") or {}
    parts = await _participantes(p["corretor_id"], p.get("captador_id"))
    users = {u["id"]: u for u in await db.users.find({"id": {"$in": list(parts.values())}}, {"_id": 0, "id": 1, "name": 1}).to_list(20)}
    totais, coms = {}, []
    for f, uid in parts.items():
        rg = rc.get(f) or {}
        v = num(rg.get("valor"))
        if v <= 0 or not imob:
            continue
        total = r2(v if rg.get("tipo") == "fixo" else _base(rg, res, soma) * v / 100)
        if f == "corretor" and (l.get("motor") == "botanico" or p.get("divisao_exc")):
            from docs_precontrato import divisao as _div
            dv = _div(soma, rc, l.get("regras") or {}, p.get("divisao_exc"))["corretor"]  # mesmo valor do contrato de intermediação
            total = dv if dv is not None else total
        totais[f] = {"pessoa_id": uid, "valor": total}
        acc = 0
        for i, pc in enumerate(imob):
            fat = r2(total - acc) if i == len(imob) - 1 else r2(total * pc["valor"] / soma)
            acc = r2(acc + fat)
            coms.append({"id": new_id(), "venda_id": p["id"], "venda_numero": p["numero"], "parcela_id": pc["id"], "parcela_n": pc["n"], "parcela_qtd": len(imob),
                         "pessoa_id": uid, "pessoa_nome": users.get(uid, {}).get("name", ""), "funcao": f, "valor": fat, "status": "prevista", "tipo": "comissao",
                         "produto": l.get("nome"), "loteamento_id": l.get("id"), "cliente_nome": p["cliente"]["nome"], "quadra": p["lote"]["quadra"], "lote": p["lote"]["lote"],
                         "created_at": iso(), "historico": [_hist("prevista (proposta aprovada)", user)]})
    if coms:
        await db.comissoes.insert_many([dict(c) for c in coms])
    await db.propostas.update_one({"id": p["id"]}, {"$set": {"regras_comissao": rc, "comissao_totais": totais}})


async def cancelar_venda(pid, motivo, user, cancelar_boletos=True, revisar_comissoes=False):
    for pc in await db.fin_parcelas.find({"venda_id": pid, "grupo": "imobiliaria"}, {"_id": 0}).to_list(500):
        if pc.get("asaas_id") and pc["status"] in ("boleto_gerado", "vencido") and not cancelar_boletos:
            continue
        if pc.get("asaas_id") and pc["status"] in ("boleto_gerado", "vencido"):
            try:
                await asaas("DELETE", f"/payments/{pc['asaas_id']}")
            except HTTPException as e:
                logger.warning(f"cancelar boleto {pc['asaas_id']}: {e.detail}")
        if pc["status"] != "pago":
            await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "cancelado"}, "$push": {"historico": _hist("cancelada (venda cancelada/distrato)", user, motivo)}})
    if revisar_comissoes:  # cancelamento pelo espelho: nada é apagado/cancelado; o financeiro revisa
        await db.comissoes.update_many({"venda_id": pid}, {"$set": {"revisar": "venda cancelada – revisar", "revisar_motivo": motivo, "revisar_em": iso()}, "$push": {"historico": _hist("venda cancelada – revisar", user, motivo)}})
        return
    await db.comissoes.update_many({"venda_id": pid, "status": "prevista"}, {"$set": {"status": "cancelada", "motivo": motivo}, "$push": {"historico": _hist("cancelada", user, motivo)}})


async def _recalc_fatias(venda_id):
    v = await db.propostas.find_one({"id": venda_id}, {"_id": 0, "comissao_totais": 1})
    imob = await db.fin_parcelas.find({"venda_id": venda_id, "grupo": "imobiliaria", "status": {"$ne": "cancelado"}}, {"_id": 0}).sort("n", 1).to_list(200)
    soma = sum(x["valor"] for x in imob) or 1
    for f, t in ((v or {}).get("comissao_totais") or {}).items():
        acc = 0
        for i, pc in enumerate(imob):
            fat = r2(t["valor"] - acc) if i == len(imob) - 1 else r2(t["valor"] * pc["valor"] / soma)
            acc = r2(acc + fat)
            await db.comissoes.update_one({"venda_id": venda_id, "parcela_id": pc["id"], "funcao": f, "status": "prevista"}, {"$set": {"valor": fat}})


# ---------- regras de comissão por produto ----------
class RegraIn(BaseModel):
    regras: dict


@router.get("/loteamentos/{lid}/regras-comissao")
async def get_regras(lid: str, user=Depends(require("loteamentos.ver"))):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0, "regras_comissao": 1, "regras": 1})
    if not l:
        raise HTTPException(404, "Produto não encontrado")
    return {"regras": l.get("regras_comissao") or {}, "intermediacao_pct": (l.get("regras") or {}).get("intermediacao_pct"), "funcoes": FUNCAO_LABEL}


@router.put("/loteamentos/{lid}/regras-comissao")
async def put_regras(lid: str, body: RegraIn, user=Depends(require("comissao.regras"))):
    l = await db.loteamentos.find_one({"id": lid}, {"_id": 0})
    if not l:
        raise HTTPException(404, "Produto não encontrado")
    rg = {}
    for f in FUNCOES:
        x = body.regras.get(f) or {}
        v = float(x.get("valor") or 0)
        if v < 0 or x.get("tipo", "pct") not in ("pct", "fixo") or x.get("base", "venda") not in ("venda", "desconto", "imobiliaria", "recebido"):
            raise HTTPException(400, f"Regra inválida: {FUNCAO_LABEL[f]}")
        rg[f] = {"tipo": x.get("tipo", "pct"), "valor": v, "base": x.get("base", "venda")}
    pct_venda = sum(x["valor"] for x in rg.values() if x["tipo"] == "pct" and x["base"] in ("venda", "desconto"))
    pct_imob = sum(x["valor"] for x in rg.values() if x["tipo"] == "pct" and x["base"] in ("imobiliaria", "recebido"))
    lim = float((l.get("regras") or {}).get("intermediacao_pct") or 0)
    if (lim and pct_venda > lim + 1e-9) or pct_imob > 100 + 1e-9:
        raise HTTPException(400, f"A soma das comissões ultrapassa a parte da imobiliária ({lim}% da venda)" if lim and pct_venda > lim else "A soma das comissões ultrapassa 100% da parte da imobiliária")
    await db.loteamentos.update_one({"id": lid}, {"$set": {"regras_comissao": rg}})
    await audit(user, "comissao.regras", "loteamento", lid, {"antes": l.get("regras_comissao"), "depois": rg})
    return {"ok": True, "imobiliaria_resta_pct": round(lim - pct_venda, 4) if lim else None}


# ---------- boletos a gerar ----------
@router.get("/boletos-a-gerar")
async def boletos_a_gerar(produto: str = "", corretor_id: str = "", venda_de: str = "", venda_ate: str = "", venc_de: str = "", venc_ate: str = "", status: str = "",
                          user=Depends(get_current_user)):
    if not ({"boletos.solicitar", "boletos.aprovar"} & set(user["permissions"])):
        raise HTTPException(403, "Sem permissão")
    q = {"grupo": "imobiliaria", "status": status or {"$in": ["aguardando_boleto", "solicitado", "aprovado", "erro", "boleto_gerado", "vencido"]}}
    ids = await visible_owner_ids(user)
    if ids is not None:
        q["corretor_id"] = {"$in": ids}
    for k, v in (("loteamento_id", produto), ("corretor_id", corretor_id)):
        if v:
            q[k] = v
    if venc_de or venc_ate:
        q["vencimento"] = {**({"$gte": venc_de} if venc_de else {}), **({"$lte": venc_ate} if venc_ate else {})}
    items = await db.fin_parcelas.find(q, {"_id": 0}).sort([("venda_numero", -1), ("n", 1)]).to_list(3000)
    vendas = {v["id"]: v.get("venda_em", "") for v in await db.propostas.find({"id": {"$in": list({i["venda_id"] for i in items})}}, {"_id": 0, "id": 1, "venda_em": 1}).to_list(3000)}
    out = [dict(i, venda_em=vendas.get(i["venda_id"], "")) for i in items if (not venda_de or vendas.get(i["venda_id"], "")[:10] >= venda_de) and (not venda_ate or vendas.get(i["venda_id"], "")[:10] <= venda_ate)]
    return out


class IdsIn(BaseModel):
    parcela_ids: list
    acao: str = ""
    motivo: str = ""


@router.post("/boletos/solicitar")
async def solicitar(body: IdsIn, user=Depends(require("boletos.solicitar"))):
    n = 0
    for pc in await db.fin_parcelas.find({"id": {"$in": body.parcela_ids}, "grupo": "imobiliaria", "status": {"$in": ["aguardando_boleto", "erro"]}}, {"_id": 0}).to_list(500):
        await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "solicitado", "solicitado_por": user["name"], "solicitado_em": iso()},
                                                             "$push": {"historico": _hist("boleto solicitado", user)}})
        n += 1
        last = pc
    if not n:
        raise HTTPException(400, "Nenhuma parcela aguardando boleto foi selecionada")
    await notify("boleto.solicitado", "Boletos solicitados", f"{user['name']} solicitou {n} boleto(s) da venda #{last['venda_numero']} ({last['cliente_nome']}) — aguardando aprovação",
                 last["corretor_id"], link="/boletos")
    return {"solicitados": n}


async def gerar_boleto(pc, user=None):
    c = await fin_cfg()
    cli = await db.people.find_one({"id": pc["cliente_id"]}, {"_id": 0})
    try:
        cid = await asaas_cliente(cli)
        venc = max(pc["vencimento"], hoje_br().isoformat())
        ja = (await asaas("GET", f"/payments?externalReference={pc['id']}")).get("data") or []
        ja = [x for x in ja if not x.get("deleted")]
        out = ja[0] if ja else await asaas("POST", "/payments", json={"customer": cid, "billingType": "BOLETO", "value": pc["valor"], "dueDate": venc, "externalReference": pc["id"],
                                                      "description": f"{pc['parte']} {pc['n']}/{pc['qtd']} — {pc['loteamento_nome']} Q{pc['quadra']} L{pc['lote']} — venda #{pc['venda_numero']}",
                                                      "fine": {"value": c["multa_pct"]}, "interest": {"value": c["juros_pct_mes"]}})
    except HTTPException as e:
        await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "erro", "erro": e.detail}, "$push": {"historico": _hist("erro ao gerar boleto", user, e.detail)}})
        return False
    await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "boleto_gerado", "asaas_id": out["id"], "bank_slip_url": out.get("bankSlipUrl"), "invoice_url": out.get("invoiceUrl"),
                                                                 "nosso_numero": out.get("nossoNumero"), "boleto_gerado_em": iso(), "erro": None},
                                                         "$push": {"historico": _hist("boleto gerado no Asaas", user, out["id"])}})
    await notify("boleto.gerado", "Boleto gerado", f"Boleto da parcela {pc['n']}/{pc['qtd']} de {pc['cliente_nome']} gerado: {out.get('invoiceUrl') or ''}", admins=False,
                 extra_users=[pc["corretor_id"]], link="/minhas-vendas")
    return True


def _na_janela(pc, c):
    return c["boletos_quando"] == "imediato" or (_d(pc["vencimento"]) - timedelta(days=int(c["boletos_dias_antes"]))) <= hoje_br()


@router.post("/boletos/decidir")
async def decidir_boletos(body: IdsIn, user=Depends(require("boletos.aprovar"))):
    if body.acao not in ("aprovar", "recusar") or (body.acao == "recusar" and not body.motivo.strip()):
        raise HTTPException(400, "Informe a decisão (e o motivo, se recusar)")
    ids = await visible_owner_ids(user)
    q = {"id": {"$in": body.parcela_ids}, "status": "solicitado", **({"corretor_id": {"$in": ids}} if ids is not None else {})}
    pcs = await db.fin_parcelas.find(q, {"_id": 0}).to_list(500)
    if not pcs:
        raise HTTPException(400, "Nenhuma parcela solicitada foi selecionada")
    c = await fin_cfg()
    gerados = 0
    for pc in pcs:
        if body.acao == "recusar":
            await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "aguardando_boleto", "recusa_motivo": body.motivo}, "$push": {"historico": _hist("boleto recusado", user, body.motivo)}})
            continue
        await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "aprovado", "aprovado_por": user["name"], "aprovado_em": iso()}, "$push": {"historico": _hist("boleto aprovado", user)}})
        if _na_janela(pc, c):
            gerados += await gerar_boleto(pc, user)
    await notify("boleto.decisao", f"Boletos {'aprovados' if body.acao == 'aprovar' else 'recusados'}", f"{user['name']} {'aprovou' if body.acao == 'aprovar' else 'recusou'} {len(pcs)} boleto(s) da venda #{pcs[0]['venda_numero']}"
                 + (f": {body.motivo}" if body.motivo else ""), extra_users=[pcs[0]["corretor_id"]], link="/boletos")
    return {"processados": len(pcs), "gerados": gerados}


class ParcelaEdit(BaseModel):
    valor: float
    vencimento: str


@router.put("/parcelas/{pid}")
async def editar_parcela(pid: str, body: ParcelaEdit, user=Depends(require("boletos.aprovar"))):
    pc = await db.fin_parcelas.find_one({"id": pid, "grupo": "imobiliaria"}, {"_id": 0})
    if not pc or pc["status"] in ("boleto_gerado", "pago", "vencido", "cancelado"):
        raise HTTPException(400, "Parcela não pode ser editada (boleto já gerado, paga ou cancelada)")
    if body.valor <= 0:
        raise HTTPException(400, "Valor deve ser maior que zero")
    try:
        date.fromisoformat(body.vencimento)
    except ValueError:
        raise HTTPException(400, "Data de vencimento inválida")
    novo = "solicitado" if pc["status"] == "aprovado" else pc["status"]
    await db.fin_parcelas.update_one({"id": pid}, {"$set": {"valor": r2(body.valor), "vencimento": body.vencimento, "status": novo},
                                                   "$push": {"historico": _hist("parcela editada" + (" — volta para aprovação" if novo != pc["status"] else ""), user, f"{brl(pc['valor'])} → {brl(body.valor)}")}})
    await _recalc_fatias(pc["venda_id"])
    return {"ok": True, "status": novo}


# ---------- retorno do Asaas ----------
async def _baixa(pc, pago_em, valor, origem):
    if pc["status"] == "pago":
        return
    await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "pago", "pago_em": pago_em, "valor_pago": valor}, "$push": {"historico": _hist(f"pago ({origem})")}})
    agora = iso()
    prev = await data_prevista(hoje_br().isoformat())
    await db.comissoes.update_many({"parcela_id": pc["id"], "status": "prevista"}, {"$set": {"status": "liberada", "liberada_em": agora, "data_prevista": prev},
                                                                                  "$push": {"historico": _hist("liberada (cliente pagou)")}})
    uids = await db.comissoes.distinct("pessoa_id", {"parcela_id": pc["id"]})
    await notify("comissao.liberada", "Cliente pagou", f"{pc['cliente_nome']} pagou a parcela {pc['n']} – comissão liberada", admins=False,
                 extra_users=list(set(uids) | {pc["corretor_id"]}), link="/meu-extrato")


async def _reverter(pc, evento):
    await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "cancelado" if evento == "PAYMENT_DELETED" else "estornado"}, "$push": {"historico": _hist(f"revertida ({evento})")}})
    for c in await db.comissoes.find({"parcela_id": pc["id"], "tipo": "comissao"}, {"_id": 0}).to_list(50):
        if c["status"] in ("liberada", "agendada", "prevista"):
            await db.comissoes.update_one({"id": c["id"]}, {"$set": {"status": "cancelada" if evento == "PAYMENT_DELETED" else "prevista", "lote_id": None},
                                                            "$push": {"historico": _hist(f"revertida ({evento})")}})
        elif c["status"] == "paga":
            await db.comissoes.insert_one({**{k: c[k] for k in ("venda_id", "venda_numero", "parcela_id", "parcela_n", "pessoa_id", "pessoa_nome", "funcao", "produto", "cliente_nome", "quadra", "lote")},
                                           "id": new_id(), "tipo": "debito", "valor": -c["valor"], "status": "liberada", "liberada_em": iso(), "data_prevista": hoje_br().isoformat(),
                                           "origem_id": c["id"], "created_at": iso(), "historico": [_hist(f"débito de estorno ({evento})")]})
    await notify("comissao.estorno", "Pagamento revertido", f"Parcela {pc['n']} de {pc['cliente_nome']} (venda #{pc['venda_numero']}) revertida ({evento}); comissões ajustadas.", pc["corretor_id"], link="/contas-a-pagar")


async def processar_evento(ev):
    tipo = ev.get("event", "")
    pay = ev.get("payment") or {}
    if pay.get("id"):
        pc = await db.fin_parcelas.find_one({"$or": [{"asaas_id": pay["id"]}, {"id": pay.get("externalReference") or "-"}]}, {"_id": 0})
        if not pc:
            return "cobrança não encontrada"
        if tipo in ("PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"):
            await _baixa(pc, pay.get("paymentDate") or pay.get("clientPaymentDate") or hoje_br().isoformat(), pay.get("value"), "webhook")
        elif tipo == "PAYMENT_OVERDUE" and pc["status"] == "boleto_gerado":
            await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "vencido"}, "$push": {"historico": _hist("vencida")}})
            await notify("boleto.vencido", "Parcela vencida", f"A parcela {pc['n']} de {pc['cliente_nome']} (venda #{pc['venda_numero']}) venceu sem pagamento.", pc["corretor_id"],
                         extra_users=[pc["corretor_id"]], link="/minhas-vendas")
        elif tipo in ("PAYMENT_REFUNDED", "PAYMENT_CHARGEBACK_REQUESTED", "PAYMENT_DELETED", "PAYMENT_RECEIVED_IN_CASH_UNDONE", "PAYMENT_REFUND_IN_PROGRESS"):
            await _reverter(pc, tipo)
        return "ok"
    tr = ev.get("transfer") or {}
    if tr.get("id") and tipo.startswith("TRANSFER_"):
        await _retorno_transfer(tr["id"], "pago" if tipo == "TRANSFER_DONE" else ("erro" if tipo in ("TRANSFER_FAILED", "TRANSFER_CANCELLED") else None), tr.get("failReason") or tipo)
        return "ok"
    return "ignorado"


@router.post("/webhooks/asaas")
async def webhook(request: Request):
    cfg = await integ()
    tok = request.headers.get("asaas-access-token") or ""
    if not hmac.compare_digest(tok, cfg["webhook_token"]):
        await db.integracao_log.insert_one({"id": new_id(), "em": iso(), "tipo": "webhook", "evento": "token inválido", "resultado": "recusado"})
        raise HTTPException(401, "Token inválido")
    ev = await request.json()
    eid = ev.get("id") or f"{ev.get('event')}:{(ev.get('payment') or ev.get('transfer') or {}).get('id')}"
    r = await db.asaas_eventos.update_one({"id": eid}, {"$setOnInsert": {"id": eid, "em": iso(), "evento": ev.get("event")}}, upsert=True)
    resultado = "duplicado (ignorado)"
    if r.upserted_id:
        try:
            resultado = await processar_evento(ev)
        except Exception as e:
            logger.exception("webhook asaas")
            resultado = f"erro: {e}"
            await db.asaas_eventos.delete_one({"id": eid})
    await db.integracao_log.insert_one({"id": new_id(), "em": iso(), "tipo": "webhook", "evento": ev.get("event"), "cobranca": (ev.get("payment") or ev.get("transfer") or {}).get("id"), "resultado": resultado})
    await db.settings.update_one({"id": "integracoes"}, {"$set": {"ultimo_retorno": iso()}})
    return {"received": True}


async def sincronizar(filtro=None):
    n = 0
    q = filtro or {"asaas_id": {"$ne": None}, "status": {"$in": ["boleto_gerado", "vencido"]}}
    for pc in await db.fin_parcelas.find(q, {"_id": 0}).to_list(2000):
        try:
            pay = await asaas("GET", f"/payments/{pc['asaas_id']}")
        except HTTPException:
            continue
        if pay.get("status") in ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"):
            await _baixa(pc, pay.get("paymentDate") or pay.get("clientPaymentDate") or hoje_br().isoformat(), pay.get("value"), "sincronização")
            n += 1
        elif pay.get("status") == "OVERDUE" and pc["status"] == "boleto_gerado":
            await db.fin_parcelas.update_one({"id": pc["id"]}, {"$set": {"status": "vencido"}, "$push": {"historico": _hist("vencida (sincronização)")}})
    return n


# ---------- integrações ----------
@router.get("/integracoes")
async def get_integ(user=Depends(require("integracoes.gerenciar"))):
    c = await integ()
    k = os.environ.get("ASAAS_API_KEY") or ""
    return {**c, "chave_mascarada": (k[:4] + "•" * 8 + k[-4:]) if k else "", "chave_configurada": bool(k), "webhook_url": f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/api/webhooks/asaas",
            "push": {"web_push": bool(os.environ.get("VAPID_PUBLIC_KEY")), "inscritos": await db.push_subs.count_documents({}), "app_tokens": await db.expo_push_tokens.count_documents({}) + await db.push_relay_devices.count_documents({})}}


class IntegIn(BaseModel):
    ambiente: str = "sandbox"
    push_ativo: bool = True
    novo_token: bool = False


@router.put("/integracoes")
async def put_integ(body: IntegIn, user=Depends(require("integracoes.gerenciar"))):
    if body.ambiente not in URLS:
        raise HTTPException(400, "Ambiente inválido")
    s = {"ambiente": body.ambiente, "push_ativo": body.push_ativo}
    if body.novo_token:
        s["webhook_token"] = secrets.token_urlsafe(32)
    await integ()
    await db.settings.update_one({"id": "integracoes"}, {"$set": s})
    await audit(user, "integracoes.editar", "settings", "integracoes", {"ambiente": body.ambiente, "novo_token": body.novo_token})
    return {"ok": True}


@router.post("/integracoes/asaas/testar")
async def testar(user=Depends(require("integracoes.gerenciar"))):
    try:
        acc = await asaas("GET", "/myAccount")
        st = {"status": "conectado", "conta": acc.get("name") or acc.get("email"), "testado_em": iso()}
    except HTTPException as e:
        st = {"status": f"erro: {e.detail}", "testado_em": iso()}
    await db.settings.update_one({"id": "integracoes"}, {"$set": st})
    return st


@router.post("/integracoes/asaas/sincronizar")
async def sync_route(user=Depends(require("integracoes.gerenciar"))):
    return {"baixas": await sincronizar()}


@router.post("/integracoes/push/teste")
async def push_teste(user=Depends(require("integracoes.gerenciar"))):
    from routes_notif import testar, TesteIn
    return await testar(TesteIn(), user)


@router.get("/integracoes/log")
async def log(user=Depends(require("integracoes.gerenciar"))):
    return await db.integracao_log.find({}, {"_id": 0}).sort("em", -1).to_list(300)


@router.post("/parcelas/{pid}/simular-pagamento")
async def simular(pid: str, user=Depends(require("integracoes.gerenciar"))):
    """Sandbox: marca a cobrança como paga no Asaas sem processar aqui (a sincronização/verificação libera)."""
    if (await integ()).get("ambiente") != "sandbox":
        raise HTTPException(400, "Somente no ambiente Sandbox")
    pc = await db.fin_parcelas.find_one({"id": pid}, {"_id": 0})
    if not pc or not pc.get("asaas_id"):
        raise HTTPException(400, "Parcela sem boleto")
    await asaas("POST", f"/payments/{pc['asaas_id']}/receiveInCash", json={"paymentDate": hoje_br().isoformat(), "value": pc["valor"], "notifyCustomer": False})
    return {"ok": True}


# ---------- comissões / contas a pagar ----------
async def _escopo_com(user):
    if "comissoes.gerenciar" in user["permissions"]:
        return {}
    if "comissoes.equipe" in user["permissions"]:
        return {"pessoa_id": {"$in": list(await subordinate_ids(user["id"]) | {user["id"]})}}
    return {"pessoa_id": user["id"]}


def _tot(items, key):
    out = {}
    for c in items:
        k = c.get(key) or ""
        out[k] = r2(out.get(k, 0) + c["valor"])
    return out


@router.get("/comissoes")
async def comissoes(funcao: str = "", pessoa_id: str = "", venda: str = "", produto: str = "", status: str = "", de: str = "", ate: str = "", user=Depends(get_current_user)):
    q = await _escopo_com(user)
    for k, v in (("funcao", funcao), ("loteamento_id", produto), ("status", status)):
        if v:
            q[k] = v
    if pessoa_id:
        q["pessoa_id"] = pessoa_id if not q.get("pessoa_id") or pessoa_id in (q["pessoa_id"].get("$in", []) if isinstance(q["pessoa_id"], dict) else [q["pessoa_id"]]) else "__none__"
    if venda:
        q["venda_numero"] = int(venda) if venda.isdigit() else -1
    if de or ate:
        q["created_at"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T99"} if ate else {})}
    items = await db.comissoes.find(q, {"_id": 0, "historico": 0}).sort("created_at", -1).to_list(5000)
    return {"items": items, "por_status": _tot(items, "status"), "por_funcao": _tot(items, "funcao"), "por_pessoa": _tot(items, "pessoa_nome")}


def arquivo(titulo, labels, rows, formato):
    if formato == "xlsx":
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append(labels)
        for r in rows:
            ws.append(r)
        b = io.BytesIO()
        wb.save(b)
        return b.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if formato == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";")
        w.writerow(labels)
        w.writerows(rows)
        return ("\ufeff" + buf.getvalue()).encode(), "text/csv"
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    b = io.BytesIO()
    st = getSampleStyleSheet()
    cell = st["BodyText"].clone("c", fontSize=7, leading=9)
    t = Table([[Paragraph(str(x), cell) for x in labels]] + [[Paragraph(str(x), cell) for x in r] for r in rows], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#14532d")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey)]))
    SimpleDocTemplate(b, pagesize=landscape(A4), leftMargin=20, rightMargin=20, topMargin=20, bottomMargin=20).build([Paragraph(titulo, st["Heading3"]), t])
    return b.getvalue(), "application/pdf"


STATUS_COM = {"prevista": "Prevista", "liberada": "Liberada", "agendada": "Agendada", "paga": "Paga", "cancelada": "Cancelada/Estornada"}


@router.get("/comissoes/exportar")
async def exportar_com(formato: str = "xlsx", funcao: str = "", pessoa_id: str = "", venda: str = "", produto: str = "", status: str = "", de: str = "", ate: str = "",
                       user=Depends(get_current_user)):
    d = await comissoes(funcao, pessoa_id, venda, produto, status, de, ate, user)
    rows = [[c["pessoa_nome"], FUNCAO_LABEL.get(c["funcao"], c["funcao"]), c["venda_numero"], c["produto"], c["cliente_nome"], f"{c.get('parcela_n')}/{c.get('parcela_qtd', '')}",
             STATUS_COM.get(c["status"], c["status"]), brl(c["valor"]), c.get("data_prevista") or ""] for c in d["items"]]
    content, mt = arquivo("Contas a Pagar – Comissões", ["Pessoa", "Função", "Venda", "Produto", "Cliente", "Parcela", "Status", "Valor", "Pagamento previsto"], rows, formato)
    return Response(content, media_type=mt, headers={"Content-Disposition": f'attachment; filename="comissoes.{formato}"'})


@router.get("/comissoes/atrasadas")
async def atrasadas(pessoa_id: str = "", funcao: str = "", dias: int = 0, user=Depends(require("comissoes.gerenciar"))):
    hoje = hoje_br().isoformat()
    q = {"status": "liberada", "data_prevista": {"$lt": hoje}}
    if pessoa_id:
        q["pessoa_id"] = pessoa_id
    if funcao:
        q["funcao"] = funcao
    items = await db.comissoes.find(q, {"_id": 0, "historico": 0}).to_list(5000)
    for c in items:
        c["dias_atraso"] = (hoje_br() - _d(c["data_prevista"])).days
    return [c for c in items if c["dias_atraso"] >= dias]


@router.get("/meu-extrato")
async def extrato(user=Depends(get_current_user)):
    items = await db.comissoes.find({"pessoa_id": user["id"]}, {"_id": 0, "historico": 0}).sort("created_at", -1).to_list(5000)
    pcs = {p["id"]: p for p in await db.fin_parcelas.find({"id": {"$in": [c["parcela_id"] for c in items if c.get("parcela_id")]}}, {"_id": 0, "id": 1, "status": 1, "vencimento": 1, "invoice_url": 1}).to_list(5000)}
    for c in items:
        c["boleto"] = pcs.get(c.get("parcela_id"))
    return {"items": items, "por_status": _tot(items, "status"), "proximo_pagamento": (await proximo_dia_pagamento()).isoformat()}


# ---------- lotes de pagamento ----------
async def verificacao(data_lote):
    """Pendências de semanas anteriores; sincroniza boletos pagos sem webhook antes de montar."""
    c = await fin_cfg()
    prev_ids = await db.comissoes.distinct("parcela_id", {"status": "prevista"})
    fj = await db.settings.find_one({"id": "fin_job"}, {"_id": 0}) or {}
    if prev_ids and (fj.get("ultimo_sync") or "") < iso(datetime.now().astimezone() - timedelta(minutes=10)):
        await db.settings.update_one({"id": "fin_job"}, {"$set": {"ultimo_sync": iso()}}, upsert=True)
        try:
            await sincronizar({"id": {"$in": prev_ids}, "asaas_id": {"$ne": None}, "status": {"$in": ["boleto_gerado", "vencido"]}})
        except Exception as e:
            logger.warning(f"sync verificação: {e}")
    lim = (data_lote - timedelta(days=7)).isoformat()
    libs = await db.comissoes.find({"status": "liberada", "data_prevista": {"$lte": data_lote.isoformat()}}, {"_id": 0, "historico": 0}).to_list(5000)
    users = {u["id"]: u for u in await db.users.find({"id": {"$in": list({x["pessoa_id"] for x in libs})}}, {"_id": 0, "id": 1, "name": 1, "pix": 1, "role": 1}).to_list(500)}
    antigo = (data_lote - timedelta(weeks=int(c["semanas_acumulo_alerta"]))).isoformat()
    for x in libs:
        x["atrasada"] = x["data_prevista"] <= lim or bool(x.get("ultimo_erro"))
    return libs, users, antigo


def _agrupar(libs, users, c, antigo):
    pessoas = {}
    for x in libs:
        p = pessoas.setdefault(x["pessoa_id"], {"pessoa_id": x["pessoa_id"], "pessoa_nome": x["pessoa_nome"], "funcoes": set(), "itens": [], "bruto": 0.0})
        p["funcoes"].add(x["funcao"])
        p["itens"].append(x)
        p["bruto"] = r2(p["bruto"] + x["valor"])
    out = []
    for p in pessoas.values():
        u = users.get(p["pessoa_id"]) or {}
        credito = r2(sum(i["valor"] for i in p["itens"] if i["valor"] > 0))
        debitos = r2(sum(i["valor"] for i in p["itens"] if i["valor"] < 0))
        nota = r2(credito * float(c["pct_nota"]) / 100)
        ret = r2(credito * float(c["retencao_pct"]) / 100)
        liq = r2(credito - nota - ret + debitos)
        velho = any(i["data_prevista"] <= antigo for i in p["itens"])
        out.append({**p, "funcoes": sorted(p["funcoes"]), "credito": credito, "debitos": debitos, "desconto_nota": nota, "retencao": ret, "liquido": liq,
                    "pix": (u.get("pix") or {}).get("chave"), "pix_tipo": (u.get("pix") or {}).get("tipo"), "sem_pix": not (u.get("pix") or {}).get("chave"),
                    "abaixo_minimo": liq < float(c["valor_minimo"]) and not velho, "acumulado_antigo": velho and liq < float(c["valor_minimo"]),
                    "atrasadas": sum(1 for i in p["itens"] if i["atrasada"])})
    return sorted(out, key=lambda x: x["pessoa_nome"])


@router.get("/lotes/preview")
async def lote_preview(data: str = "", user=Depends(require("comissoes.gerenciar"))):
    c = await fin_cfg()
    d = _d(data) if data else await proximo_dia_pagamento()
    libs, users, antigo = await verificacao(d)
    pessoas = _agrupar(libs, users, c, antigo)
    pend = [x for x in libs if x["atrasada"]]
    quadro = {"qtd": len(pend), "total": r2(sum(x["valor"] for x in pend)), "pessoas": sorted({x["pessoa_nome"] for x in pend}),
              "sem_pix": [p["pessoa_nome"] for p in pessoas if p["sem_pix"]], "erros": sum(1 for x in libs if x.get("ultimo_erro")),
              "acumuladas": [p["pessoa_nome"] for p in pessoas if p["acumulado_antigo"]]}
    return {"data": d.isoformat(), "dia": DIAS[d.weekday()], "pessoas": pessoas, "pendencias": quadro, "cfg": c}


class LoteIn(BaseModel):
    data: str
    comissao_ids: list
    revisado: bool = False


async def _resumo_admin(quadro):
    if quadro["qtd"]:
        await notify("comissoes.atraso", "Comissões em atraso", f"{quadro['qtd']} comissões em atraso, total {brl(quadro['total'])}, de {len(quadro['pessoas'])} pessoas", link="/contas-a-pagar?aba=lote")


@router.post("/lotes")
async def criar_lote(body: LoteIn, user=Depends(require("comissoes.gerenciar"))):
    pv = await lote_preview(body.data, user)
    if pv["pendencias"]["qtd"] and not body.revisado:
        raise HTTPException(400, "Confirme que revisou as pendências de semanas anteriores antes de fechar o lote")
    sel = set(body.comissao_ids)
    c = pv["cfg"]
    pessoas = []
    for p in pv["pessoas"]:
        its = [i for i in p["itens"] if i["id"] in sel]
        if not its:
            continue
        g = _agrupar(its, {p["pessoa_id"]: {"pix": {"chave": p["pix"], "tipo": p["pix_tipo"]}}}, c, (hoje_br() - timedelta(weeks=int(c["semanas_acumulo_alerta"]))).isoformat())[0]
        if g["abaixo_minimo"] or g["liquido"] <= 0:
            continue
        pessoas.append({k: g[k] for k in ("pessoa_id", "pessoa_nome", "funcoes", "credito", "debitos", "desconto_nota", "retencao", "liquido", "pix", "pix_tipo", "sem_pix")}
                       | {"comissao_ids": [i["id"] for i in its], "atrasadas": g["atrasadas"], "status": "pendente"})
    if not pessoas:
        raise HTTPException(400, "Nenhum valor selecionado acima do mínimo para pagamento")
    num = (await db.counters.find_one_and_update({"id": "lotes"}, {"$inc": {"seq": 1}}, upsert=True, return_document=True))["seq"]
    lote = {"id": new_id(), "numero": num, "data": pv["data"], "status": "aprovado" if not c["exigir_aprovacao_lote"] else "montado", "pessoas": pessoas,
            "total": r2(sum(p["liquido"] for p in pessoas)), "montado_por": user["name"], "montado_em": iso(), "pendencias": pv["pendencias"],
            **({"aprovado_por": "(aprovação não exigida)", "aprovado_em": iso()} if not c["exigir_aprovacao_lote"] else {}), "historico": [_hist("lote montado", user)]}
    await db.lotes.insert_one(dict(lote))
    ids = [i for p in pessoas for i in p["comissao_ids"]]
    await db.comissoes.update_many({"id": {"$in": ids}}, {"$set": {"status": "agendada", "lote_id": lote["id"], "lote_numero": num}, "$push": {"historico": _hist(f"agendada no lote #{num}", user)}})
    await _resumo_admin(pv["pendencias"])
    if c["exigir_aprovacao_lote"]:
        await notify("lote.montado", "Lote de comissões para aprovar", f"Lote #{num} ({brl(lote['total'])}, {len(pessoas)} pessoas) montado por {user['name']}", link="/contas-a-pagar?aba=lotes")
    return {"id": lote["id"], "numero": num}


@router.get("/lotes")
async def lotes(user=Depends(require("comissoes.gerenciar"))):
    return await db.lotes.find({}, {"_id": 0}).sort("numero", -1).to_list(500)


async def _lote(lid):
    l = await db.lotes.find_one({"id": lid}, {"_id": 0})
    if not l:
        raise HTTPException(404, "Lote não encontrado")
    return l


@router.post("/lotes/{lid}/aprovar")
async def aprovar_lote(lid: str, user=Depends(require("lotes.aprovar"))):
    l = await _lote(lid)
    if l["status"] != "montado":
        raise HTTPException(400, "Lote não está aguardando aprovação")
    await db.lotes.update_one({"id": lid}, {"$set": {"status": "aprovado", "aprovado_por": user["name"], "aprovado_em": iso()}, "$push": {"historico": _hist("lote aprovado", user)}})
    return {"ok": True}


@router.delete("/lotes/{lid}")
async def desfazer_lote(lid: str, user=Depends(require("comissoes.gerenciar"))):
    l = await _lote(lid)
    if any(p["status"] != "pendente" for p in l["pessoas"]):
        raise HTTPException(400, "Lote com pagamentos já feitos não pode ser desfeito")
    await db.comissoes.update_many({"lote_id": lid}, {"$set": {"status": "liberada", "lote_id": None, "lote_numero": None}, "$push": {"historico": _hist(f"lote #{l['numero']} desfeito", user)}})
    await db.lotes.delete_one({"id": lid})
    return {"ok": True}


async def _marcar_pago(l, p, forma, comprovante_id, user):
    await db.comissoes.update_many({"id": {"$in": p["comissao_ids"]}}, {"$set": {"status": "paga", "pago_em": iso(), "forma_pagamento": forma, "comprovante_id": comprovante_id, "ultimo_erro": None},
                                                                       "$push": {"historico": _hist(f"paga ({forma}) no lote #{l['numero']}", user)}})
    p["erro"] = None
    await db.notifications.insert_one({"id": new_id(), "user_id": p["pessoa_id"], "event": "comissao.paga", "title": "Comissão paga",
                                       "message": f"Você recebeu {brl(p['liquido'])} (lote #{l['numero']}, {forma}).", "link": "/meu-extrato", "read": False, "created_at": iso(),
                                       "comprovante_id": comprovante_id})
    asyncio.create_task(send_push([p["pessoa_id"]], "Comissão paga", f"Você recebeu {brl(p['liquido'])} (lote #{l['numero']}).", "/meu-extrato"))


async def _fechar_status(lid):
    l = await _lote(lid)
    st = {p["status"] for p in l["pessoas"]}
    novo = "pago" if st == {"pago"} else ("parcial" if "pago" in st else l["status"])
    await db.lotes.update_one({"id": lid}, {"$set": {"status": novo, "total_pago": r2(sum(p["liquido"] for p in l["pessoas"] if p["status"] == "pago"))}})


@router.post("/lotes/{lid}/pagar-manual")
async def pagar_manual(lid: str, pessoa_id: str = Form(""), comprovante: UploadFile = File(...), user=Depends(require("lotes.aprovar"))):
    l = await _lote(lid)
    if l["status"] not in ("aprovado", "parcial"):
        raise HTTPException(400, "Lote precisa estar aprovado")
    data = await comprovante.read()
    rec = await store_file(data, comprovante.filename, comprovante.content_type, f"comprovantes/{lid}", user["id"])
    for p in l["pessoas"]:
        if p["status"] == "pendente" and (not pessoa_id or p["pessoa_id"] == pessoa_id):
            await _marcar_pago(l, p, "manual", rec["id"], user)
            p.update(status="pago", comprovante_id=rec["id"], pago_em=iso(), pago_por=user["name"])
    await db.lotes.update_one({"id": lid}, {"$set": {"pessoas": l["pessoas"]}, "$push": {"historico": _hist("pagamento manual" + (f" ({pessoa_id})" if pessoa_id else " (lote)"), user)}})
    await _fechar_status(lid)
    return {"ok": True}


@router.post("/lotes/{lid}/pagar-asaas")
async def pagar_asaas(lid: str, user=Depends(require("lotes.aprovar"))):
    l = await _lote(lid)
    if l["status"] not in ("aprovado", "parcial"):
        raise HTTPException(400, "Lote precisa estar aprovado pelo Gerente Master")
    env = 0
    for p in l["pessoas"]:
        if p["status"] not in ("pendente", "erro"):
            continue
        if p["sem_pix"]:
            p["status"], p["erro"] = "pendente", "Sem chave Pix cadastrada — complete o cadastro"
            continue
        try:
            tr = await asaas("POST", "/transfers", json={"value": p["liquido"], "pixAddressKey": p["pix"], "pixAddressKeyType": PIX_TIPO.get(p["pix_tipo"], "EVP"),
                                                         "description": f"Comissões lote #{l['numero']}", "externalReference": f"{lid}:{p['pessoa_id']}"})
            p.update(status="enviado", transfer_id=tr["id"], enviado_em=iso(), erro=None)
            env += 1
        except HTTPException as e:
            p.update(status="erro", erro=e.detail)
    erros = await _remover_erros(l)
    await db.lotes.update_one({"id": lid}, {"$set": {"pessoas": l["pessoas"]}, "$push": {"historico": _hist(f"Pix via Asaas enviado ({env}); {len(erros)} com erro voltaram para Liberada", user)}})
    await _fechar_status(lid)
    return {"enviados": env, "erros": [f"{p['pessoa_nome']}: {p['erro']}" for p in erros], "sem_pix": [p["pessoa_nome"] for p in l["pessoas"] if p["sem_pix"] and p["status"] == "pendente"]}


async def _remover_erros(l):
    """Pagamento com erro: a pessoa sai do lote e as comissões voltam para Liberada (evita pagar duas vezes)."""
    erros = [p for p in l["pessoas"] if p["status"] == "erro"]
    for p in erros:
        await db.comissoes.update_many({"id": {"$in": p["comissao_ids"]}}, {"$set": {"status": "liberada", "lote_id": None, "lote_numero": None, "ultimo_erro": p["erro"]},
                                                                           "$push": {"historico": _hist(f"erro no pagamento do lote #{l['numero']}: {p['erro']}")}})
    l["pessoas"] = [p for p in l["pessoas"] if p["status"] != "erro"]
    l.setdefault("removidos", []).extend({**p, "removido_em": iso()} for p in erros)
    await db.lotes.update_one({"id": l["id"]}, {"$set": {"removidos": l["removidos"], "total": r2(sum(p["liquido"] for p in l["pessoas"]))}})
    return erros


async def _retorno_transfer(tid, st, motivo):
    l = await db.lotes.find_one({"pessoas.transfer_id": tid}, {"_id": 0})
    if not l or not st:
        return
    for p in l["pessoas"]:
        if p.get("transfer_id") == tid and p["status"] == "enviado":
            if st == "pago":
                await _marcar_pago(l, p, "Pix Asaas", None, None)
                p.update(status="pago", pago_em=iso())
            else:
                p.update(status="erro", erro=motivo)
    await _remover_erros(l)
    await db.lotes.update_one({"id": l["id"]}, {"$set": {"pessoas": l["pessoas"]}})
    await _fechar_status(l["id"])


@router.get("/lotes/{lid}/exportar")
async def exportar_lote(lid: str, formato: str = "xlsx", user=Depends(require("comissoes.gerenciar"))):
    l = await _lote(lid)
    rows = [[p["pessoa_nome"], ", ".join(FUNCAO_LABEL.get(f, f) for f in p["funcoes"]), p.get("pix") or "SEM CHAVE PIX", brl(p["credito"]), brl(p["desconto_nota"]), brl(p["retencao"] + -p["debitos"]),
             brl(p["liquido"])] for p in l["pessoas"]]
    content, mt = arquivo(f"Lote de comissões #{l['numero']} — {l['data']}", ["Nome", "Função", "Chave Pix", "Bruto", "Desconto nota", "Retenções/débitos", "Líquido"], rows, formato)
    return Response(content, media_type=mt, headers={"Content-Disposition": f'attachment; filename="lote_{l["numero"]}.{formato}"'})


# ---------- Minhas Vendas ----------
def _situacao(pcs):
    imob = [p for p in pcs if p["grupo"] == "imobiliaria"]
    if any(p["status"] == "vencido" for p in imob):
        return "vencida"
    if imob and all(p["status"] == "pago" for p in imob):
        return "paga"
    return "em dia"


@router.get("/minhas-vendas")
async def minhas_vendas(de: str = "", ate: str = "", status: str = "", user=Depends(require("vendas.minhas"))):
    ids = [user["id"]] if "comissoes.equipe" not in user["permissions"] else await visible_owner_ids(user)
    q = {"venda": True, **({"corretor_id": {"$in": ids}} if ids is not None else {})}
    if status:
        q["status"] = status
    if de or ate:
        q["venda_em"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T99"} if ate else {})}
    vs = await db.propostas.find(q, {"_id": 0, "id": 1, "numero": 1, "cliente_id": 1, "cliente.nome": 1, "cliente.whatsapp": 1, "cliente.telefone": 1, "loteamento.nome": 1, "lote": 1, "resultado.valor_calculo": 1,
                                     "venda_em": 1, "status": 1, "corretor": 1}).sort("venda_em", -1).to_list(3000)
    pcs = await db.fin_parcelas.find({"venda_id": {"$in": [v["id"] for v in vs]}}, {"_id": 0, "venda_id": 1, "grupo": 1, "status": 1}).to_list(20000)
    grupos = {}
    for v in vs:
        v["situacao"] = _situacao([p for p in pcs if p["venda_id"] == v["id"]])
        g = grupos.setdefault(v["loteamento"]["nome"], {"produto": v["loteamento"]["nome"], "qtd": 0, "valor": 0.0, "vendas": []})
        g["qtd"] += 1
        g["valor"] = r2(g["valor"] + ((v.pop("resultado", None) or {}).get("valor_calculo") or v["lote"].get("valor_final") or 0))
        g["vendas"].append(v)
    return sorted(grupos.values(), key=lambda g: g["produto"])


async def _venda(vid, user):
    ids = [user["id"]] if "comissoes.equipe" not in user["permissions"] else await visible_owner_ids(user)
    v = await db.propostas.find_one({"id": vid, "venda": True, **({"corretor_id": {"$in": ids}} if ids is not None else {})}, {"_id": 0, "empresa": 0, "resultado.memoria": 0})
    if not v:
        raise HTTPException(404, "Venda não encontrada")
    return v


@router.get("/vendas/{vid}")
async def venda(vid: str, user=Depends(require("vendas.minhas"))):
    v = await _venda(vid, user)
    for a in v.get("assinaturas", []):
        a.pop("token", None)
    v["parcelas"] = await db.fin_parcelas.find({"venda_id": vid}, {"_id": 0}).sort([("grupo", 1), ("n", 1)]).to_list(500)
    return v


async def _parcela_corretor(pid, user):
    pc = await db.fin_parcelas.find_one({"id": pid, "grupo": "imobiliaria"}, {"_id": 0})
    if not pc:
        raise HTTPException(404, "Parcela não encontrada")
    await _venda(pc["venda_id"], user)
    if not pc.get("asaas_id") or pc["status"] not in ("boleto_gerado", "vencido"):
        raise HTTPException(400, "Parcela sem boleto ativo")
    return pc


@router.get("/parcelas/{pid}/pix")
async def pix(pid: str, user=Depends(require("vendas.minhas"))):
    pc = await _parcela_corretor(pid, user)
    q = await asaas("GET", f"/payments/{pc['asaas_id']}/pixQrCode")
    return {"imagem": q.get("encodedImage"), "copia_cola": q.get("payload"), "expira": q.get("expirationDate")}


@router.get("/parcelas/{pid}/linha-digitavel")
async def linha(pid: str, user=Depends(require("vendas.minhas"))):
    pc = await _parcela_corretor(pid, user)
    q = await asaas("GET", f"/payments/{pc['asaas_id']}/identificationField")
    return {"linha": q.get("identificationField"), "barcode": q.get("barCode")}


class EnvioIn(BaseModel):
    canal: str


@router.post("/parcelas/{pid}/envio")
async def envio(pid: str, body: EnvioIn, user=Depends(require("vendas.minhas"))):
    pc = await _parcela_corretor(pid, user)
    if body.canal == "email":
        from core import send_email, email_template
        cli = await db.people.find_one({"id": pc["cliente_id"]}, {"_id": 0, "email": 1, "nome": 1})
        if not (cli or {}).get("email"):
            raise HTTPException(400, "Cliente sem e-mail cadastrado")
        ok, _ = await send_email(to=cli["email"], subject=f"Boleto parcela {pc['n']}/{pc['qtd']} — {pc['loteamento_nome']}",
                                 html=email_template("Seu boleto", [f"Olá, {cli['nome'].split()[0]}!", f"Segue o boleto da parcela {pc['n']}/{pc['qtd']} ({brl(pc['valor'])}, vencimento {'/'.join(reversed(pc['vencimento'].split('-')))})."],
                                                     "Abrir boleto / Pix", pc.get("invoice_url") or pc.get("bank_slip_url")), cliente=True)
        if not ok:
            raise HTTPException(400, "Falha ao enviar o e-mail")
    await db.fin_parcelas.update_one({"id": pid}, {"$push": {"historico": _hist(f"enviado ao cliente ({body.canal})", user)}})
    return {"ok": True}


# ---------- rotina diária ----------
async def fin_job():
    while True:
        try:
            c = await fin_cfg()
            if c["boletos_quando"] == "dias_antes":
                for pc in await db.fin_parcelas.find({"status": "aprovado"}, {"_id": 0}).to_list(2000):
                    if _na_janela(pc, c):
                        await gerar_boleto(pc)
            hoje = hoje_br()
            flag = await db.settings.find_one({"id": "fin_job"}, {"_id": 0}) or {}
            if hoje.weekday() == int(c["dia_pagamento"]) and flag.get("verificado") != hoje.isoformat():
                libs, users, antigo = await verificacao(hoje)
                pend = [x for x in libs if x["atrasada"]]
                await _resumo_admin({"qtd": len(pend), "total": r2(sum(x["valor"] for x in pend)), "pessoas": list({x["pessoa_nome"] for x in pend})})
                await db.settings.update_one({"id": "fin_job"}, {"$set": {"verificado": hoje.isoformat()}}, upsert=True)
        except Exception as e:
            logger.exception(f"fin_job: {e}")
        await asyncio.sleep(1800)
