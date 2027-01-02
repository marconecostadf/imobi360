import io
import os
import base64
import asyncio
import zipfile
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from core import (proximo_numero, db, iso, new_id, get_current_user, require, audit, notify, store_file, read_file, visible_owner_ids,
                  manager_of, send_email, email_template)
from calc import calcular, brl
from routes_loteamentos import get_lot
import logging
from docs import gerar_documentos, campos, merge_docx, word_pdf, TEMPLATES_DIR, BOTANICO_PADRAO, rv_pdf, unique_pdf

router = APIRouter()

CAMPOS_PADRAO = {
    "botanico": ["nome", "doc_numero", "data_nascimento", "profissao", "whatsapp", "estado_civil", "email", "endereco.cep", "endereco.logradouro", "endereco.cidade", "endereco.uf"],
    "reserva_vale": ["nome", "doc_numero", "rg", "orgao_expedidor", "data_nascimento", "nacionalidade", "naturalidade_cidade", "estado_civil", "profissao", "renda", "email", "whatsapp",
                     "motivo_compra", "endereco.cep", "endereco.logradouro", "endereco.bairro", "endereco.cidade", "endereco.uf"],
    "casas_vale": ["nome", "doc_numero", "rg", "orgao_expedidor", "data_nascimento", "nacionalidade", "naturalidade_cidade", "estado_civil", "profissao", "renda", "email", "whatsapp",
                   "motivo_compra", "endereco.cep", "endereco.logradouro", "endereco.bairro", "endereco.cidade", "endereco.uf"],
    "unique": ["nome", "doc_numero", "rg", "data_nascimento", "estado_civil", "profissao", "email", "whatsapp", "endereco.cep", "endereco.logradouro", "endereco.cidade", "endereco.uf"],
}
LABEL = {"doc_numero": "CPF/CNPJ", "data_nascimento": "data de nascimento", "orgao_expedidor": "órgão expedidor", "naturalidade_cidade": "naturalidade",
         "profissao": "profissão", "whatsapp": "WhatsApp", "rg": "RG", "email": "e-mail",
         "motivo_compra": "motivo da compra", "estado_civil": "estado civil", "endereco.cep": "CEP", "endereco.logradouro": "logradouro",
         "endereco.bairro": "bairro", "endereco.cidade": "cidade", "endereco.uf": "UF"}


class PropostaIn(BaseModel):
    orcamento_id: Optional[str] = None
    cenario: int = 0
    cliente_id: Optional[str] = None
    loteamento_id: Optional[str] = None
    lote_id: Optional[str] = None
    params: dict = {}
    plano_id: Optional[str] = None
    observacoes: str = ""
    captador_id: Optional[str] = None
    corretor_id: Optional[str] = None  # gestor lançando: corretor responsável pela venda (obrigatório; pode ser ele mesmo)
    enviar_email_cliente: bool = True  # o usuário confirma na tela se o e-mail vai ao cliente na emissão


async def _scope(user, field="corretor_id"):
    ids = await visible_owner_ids(user)
    return {} if ids is None else {field: {"$in": ids}}


async def _montar(body: PropostaIn, user, reenvio=False, propria=None, obrigatorio=False):
    """obrigatorio=True (emissão): o gestor precisa indicar o corretor; na validação/alteração vale o da simulação/proposta."""
    erros = []
    orc = None
    if body.orcamento_id:
        orc = await db.orcamentos.find_one({"id": body.orcamento_id, **(await _scope(user))}, {"_id": 0})
        if not orc:
            raise HTTPException(404, "Simulação não encontrado")
        if orc.get("excluido"):
            raise HTTPException(400, "Esta simulação foi excluída automaticamente (vencida há mais de 5 dias ou já virou venda). Faça uma nova simulação.")
        if orc.get("simulacao") or not orc.get("lote_id"):
            raise HTTPException(400, "Esta é uma SIMULAÇÃO POR VALOR, sem lote definido. Escolha o lote no espelho para recalcular com o valor da tabela antes de gerar a proposta ou a reserva.")
        if not orc.get("cliente_id") and orc.get("lead_id"):
            raise HTTPException(400, {"code": "lead_sem_cliente", "lead_id": orc["lead_id"], "message": "Esta simulação é de um lead. Transforme o lead em cliente (os dados já cadastrados vêm preenchidos) para emitir a proposta."})
        cen = orc["cenarios"][min(body.cenario, len(orc["cenarios"]) - 1)]
        cliente_id, lid, lote_id, params, plano_id = orc["cliente_id"], orc["loteamento_id"], orc["lote_id"], cen["params"], cen.get("plano_id")
        params = {**params, **{k: body.params[k] for k in ("parcelas_imob", "parcelas_lot", "dia_vencimento", "primeiro_vencimento", "data_financiamento") if (body.params or {}).get(k)}}
        if "data_financiamento" in (body.params or {}) and not body.params["data_financiamento"]:
            params.pop("data_financiamento", None)  # "voltar à data calculada": ignora a data editada na simulação
        if orc["status"] == "aguardando_desconto":
            erros.append("Esta simulação ainda aguarda a autorização do gerente.")
        if orc["status"] == "desconto_recusado":
            erros.append("O pedido desta simulação foi recusado pelo gerente.")
        if orc["validade"] < iso():
            erros.append("Simulação vencida. Recalcule a simulação com a tabela vigente (Editar → Salvar) para gerar a proposta.")
    else:
        cliente_id, lid, lote_id, params, plano_id = body.cliente_id, body.loteamento_id, body.lote_id, body.params, body.plano_id
    from corretor_resp import resolver
    dono = await resolver(user, body.corretor_id, (propria or {}).get("corretor_id") or (None if obrigatorio else (orc or {}).get("corretor_id")), obrigatorio)
    l = await get_lot(lid)
    lot = await db.lots.find_one({"id": lote_id, "loteamento_id": lid}, {"_id": 0})
    cli = await db.people.find_one({"id": cliente_id, **(await _scope(user, "owner_id"))}, {"_id": 0, "historico": 0})
    if not lot or not cli:
        raise HTTPException(400, "Lote ou cliente inválido")
    if not await db.price_tables.find_one({"loteamento_id": lid, "status": "publicada"}):
        erros.append("Loteamento sem tabela vigente.")
    reserva = None
    if propria and lot["id"] == (propria.get("lote") or {}).get("id"):
        pass  # alteração da própria proposta: o lote já está reservado/vendido para ela
    elif lot["status"] == "reservado":
        reserva = await db.reservas.find_one({"id": lot.get("reserva_id")}, {"_id": 0})
        if not reserva or reserva["corretor_id"] not in (user["id"], dono["id"]) or reserva["status"] != "ativa":
            erros.append("Lote reservado por outro corretor ou aguardando autorização.")
        elif reserva["tipo"] == "contrato":
            erros.append("Já existe contrato emitido para este lote.")
        elif reserva["tipo"] == "aprovacao" and not reenvio:
            erros.append("Já existe proposta em aprovação para este lote.")
    elif lot["status"] != "disponivel":
        erros.append("Lote não está disponível.")
    regras = (orc or {}).get("regras") or l["regras"]
    res = calcular(l["motor"], {**lot, "_loteadora": l.get("proprietaria") if l["motor"] in ("reserva_vale", "casas_vale") else None}, regras, {**params, "cliente_nascimento": cli.get("data_nascimento")})
    from datas_proposta import ajustar_datas
    from datetime import date
    ajustar_datas(res, params, regras, date.today())
    if res.get("composicoes"):
        from calc import composicao
        res["composicoes"] = {pl["id"]: composicao(res, regras, pl["id"], l.get("proprietaria") if l["motor"] in ("reserva_vale", "casas_vale") else None) for pl in res["planos"]}
    # críticas já autorizadas (simulação aprovada ou a própria proposta) seguem; qualquer valor diferente volta a barrar
    aut = {c["chave"] for r in ((cen["resultado"] if orc and orc["status"] == "valido" else None), (propria or {}).get("resultado")) for c in (r or {}).get("criticas") or []}
    livres = {c["msg"] for c in res.get("criticas") or [] if c["chave"] in aut} - {c["msg"] for c in res.get("criticas") or [] if c["chave"] not in aut}
    for k in ("erros", "erros_parcelas"):
        if k in res:
            res[k] = [e for e in res[k] if e not in livres]
    erros += res["erros"]
    if any(c["chave"] not in aut for c in res.get("criticas") or []):
        erros.append("Fora das regras do produto: salve uma simulação com essas condições (com a autorização do gerente) e gere a proposta por ela.")
    # a aprovação da simulação não cobre uma diferença maior que a aprovada (ex.: a tabela subiu depois e o valor informado ficou)
    cresceu = bool(orc) and -(res.get("diferenca_valor") or 0) > max(-(cen["resultado"].get("diferenca_valor") or 0), 0) + 0.005
    if res["desconto_acima_limite"] and "orcamento.autorizar" not in user["permissions"] and (cresceu or not (orc and orc["status"] == "valido")):
        erros.append("Desconto acima do limite do corretor: salve uma simulação e aguarde a aprovação do gerente.")
    faltantes = []
    for k in l["regras"].get("campos_proposta") or CAMPOS_PADRAO.get(l["motor"], ["nome", "doc_numero"]):
        v = (cli.get("endereco") or {}).get(k.split(".")[1]) if k.startswith("endereco.") else cli.get(k)
        if v in (None, "", []):
            faltantes.append(LABEL.get(k, k.replace("_", " ")))
    cj = cli.get("conjuge") or {}
    if cli.get("estado_civil") in ("Casado(a)", "União estável") and not (cj.get("nome") and cj.get("cpf")):
        faltantes.append("dados do cônjuge")
    from routes_people import montar_checklist
    ck = montar_checklist(cli.get("estado_civil"), cli.get("documentos"), [l]) if cli.get("id") else []
    docs_pend = [i for i in ck if i["status"] == "Pendente"]
    low = lambda s: s[:1].lower() + s[1:] if len(s) > 1 and s[1].islower() else s  # noqa: E731
    avisos_docs = [f"Lembrete: solicitar {low(i['descricao'])}" for i in docs_pend]
    return {"dono": dono, "orc": orc, "l": l, "lot": lot, "cli": cli, "reserva": reserva, "res": res, "params": params,
            "plano_id": plano_id or (res["planos"][0]["id"] if res["planos"] else None), "erros": erros, "faltantes": faltantes,
            "checklist": ck, "avisos_docs": avisos_docs, "docs_pendentes": [i["descricao"] for i in docs_pend]}


@router.post("/propostas/validar")
async def validar(body: PropostaIn, user=Depends(require("propostas.emitir"))):
    m = await _montar(body, user)
    return {"erros": m["erros"], "faltantes": m["faltantes"], "checklist": m["checklist"], "avisos_docs": m["avisos_docs"], "resultado": m["res"], "plano_id": m["plano_id"],
            "corretor_id": m["dono"]["id"], "corretor_nome": m["dono"]["name"], "cliente": m["cli"]["nome"], "lote": f'{m["lot"]["quadra"]}/{m["lot"]["lote"]}', "loteamento": m["l"]["nome"]}


def _pub(u):
    return {k: (u or {}).get(k) for k in ("id", "name", "creci", "phone", "email", "cpf")} if u else None


async def _sig_images(p):
    out = {}
    for a in p.get("assinaturas", []):
        if a.get("file_id"):
            try:
                _, data, _ = await read_file(a["file_id"])
                out[a["papel"]] = data
            except Exception:
                pass
    return out


async def _docs(p):
    sig = await _sig_images(p)
    from routes_comercial import _company
    p = {**p, "_logo": (await _company()).get("_logo")}
    try:
        files = await asyncio.to_thread(gerar_documentos, p, sig)
    except Exception:
        logging.getLogger(__name__).exception("Documentos padrão da proposta #%s falharam", p.get("numero"))
        files = []
    l = await db.loteamentos.find_one({"id": p["loteamento"]["id"]}, {"_id": 0, "arquivos": 1})
    tpls = [a for a in (l or {}).get("arquivos", []) if a["pasta"] == "Modelos de proposta" and a["filename"].lower().endswith(".docx")]
    try:
        if tpls:
            modelos = [(a["filename"].rsplit(".", 1)[0] + ".pdf", (await read_file(a["id"]))[1]) for a in tpls]
        elif p["loteamento"]["motor"] == "botanico":
            # Botânico: pré-contrato (frente/verso) + contrato de corretagem (001/002) com os modelos editáveis
            from routes_precontrato import documento
            pre, _ = await documento(p, "precontrato")
            cor, _ = await documento(p, "intermediacao")
            from docs import _with_sigs
            ok = sig and (any(sig.values()) if isinstance(sig, dict) else True)
            fx = (lambda b: asyncio.to_thread(_with_sigs, b, p, sig)) if ok else (lambda b: asyncio.sleep(0, b))
            return [("pre_contrato.pdf", await fx(pre)), ("contrato_intermediacao.pdf", await fx(cor))]
        else:
            modelos = []
        rv = [("proposta_de_compra.pdf", await asyncio.to_thread(rv_pdf, p, sig))] if (p["loteamento"]["motor"] in ("reserva_vale", "casas_vale") and not tpls) else []
        if p["loteamento"]["motor"] == "unique" and not tpls:
            rv = [("ficha_fluxo_pagamento_urba.pdf", await asyncio.to_thread(unique_pdf, p, sig))]
        word = [(n, await asyncio.to_thread(word_pdf, data, p, sig)) for n, data in modelos]
        base = [] if (tpls or rv or p["loteamento"]["motor"] == "botanico") else files
        out = base + rv + word
    except Exception as e:
        logging.getLogger(__name__).warning("Modelo Word falhou, usando layout padrão: %s", e)
        out = files
    # Contrato de intermediação (modelo editável, o mesmo do Botânico) em todos os produtos — independente dos demais documentos
    try:
        from routes_precontrato import contrato_intermediacao
        cor = await contrato_intermediacao(p, sig)
        if cor:
            out = out + [("contrato_intermediacao.pdf", cor)]
    except Exception:
        logging.getLogger(__name__).exception("Contrato de intermediação da proposta #%s falhou", p.get("numero"))
    return out


@router.post("/propostas")
async def emitir(body: PropostaIn, user=Depends(require("propostas.emitir"))):
    m = await _montar(body, user, obrigatorio=True)
    if m["erros"] or m["faltantes"]:
        raise HTTPException(400, " ".join(m["erros"]) + (f" Campos obrigatórios faltando no cadastro: {', '.join(m['faltantes'])}." if m["faltantes"] else ""))
    l, lot, cli, dono = m["l"], m["lot"], m["cli"], m["dono"]
    from corretor_resp import lancado_por
    ger = await manager_of(dono["id"]) if dono.get("role") != "GERENTE" else dono
    para = f" para {dono['name']}" if dono["id"] != user["id"] else ""
    empresa = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    cj = cli.get("conjuge") or {}
    sigs = [{"papel": "adquirente", "rotulo": "Adquirente", "nome": cli["nome"], "token": new_id()}]
    if cj.get("nome"):
        sigs.append({"papel": "conjuge", "rotulo": "Cônjuge / 2º proponente", "nome": cj["nome"], "token": new_id()})
    sigs.append({"papel": "corretor", "rotulo": "Corretor", "nome": dono["name"], "token": new_id()})
    p = {"id": new_id(), "numero": await proximo_numero("propostas"), "status": "aguardando_aprovacao", "orcamento_id": m["orc"]["id"] if m["orc"] else None,
         "cliente_id": cli["id"], "cliente": cli, "loteamento": {k: l.get(k) for k in ("id", "nome", "motor", "organizacao", "proprietaria", "loteadora", "endereco")},
         "lote": {k: lot.get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")}, "params": m["params"], "plano_id": m["plano_id"], "resultado": m["res"],
         "observacoes": body.observacoes, "corretor_id": dono["id"], "corretor": _pub(dono), "gerente": _pub(ger), "empresa": empresa, **lancado_por(user, dono),
         "assinaturas": sigs, "envios": [], "created_at": iso(), "captador_id": body.captador_id, "venda": False, "docs_pendentes": m["docs_pendentes"],
         "historico": [{"data": iso(), "acao": "enviada para aprovação" + para, "usuario": user["name"]}]}
    decide = "propostas.decidir" in user["permissions"]
    tipo_res = "contrato" if decide else "aprovacao"
    p["documentos"] = []

    r = m["reserva"]
    if r:
        await db.reservas.update_one({"id": r["id"]}, {"$set": {"tipo": tipo_res, "expires_at": None, "proposta_id": p["id"], "cliente_id": cli["id"], "cliente_nome": cli["nome"], "com_cliente": True,
                                                                "corretor_id": dono["id"], "corretor_name": dono["name"]},
                                                     "$push": {"historico": {"data": iso(), "acao": "proposta em aprovação" if not decide else "contrato emitido", "usuario": user["name"], "obs": f"Proposta #{p['numero']}"}}})
        res_id = r["id"]
    else:
        res_id = new_id()
        ok = await db.lots.update_one({"id": lot["id"], "status": "disponivel", "saiu_tabela": {"$ne": True}}, {"$set": {"status": "reservado", "reserva_id": res_id, "reserva_tipo": tipo_res, "reserva_corretor_id": dono["id"]}})
        if not ok.modified_count:
            raise HTTPException(409, "Lote acabou de ser reservado ou saiu da tabela de preços")
        await db.reservas.insert_one({"id": res_id, "lote_id": lot["id"], "loteamento_id": l["id"], "loteamento_nome": l["nome"], "quadra": lot["quadra"], "lote": lot["lote"],
                                      "organizacao": l["organizacao"], "valor": m["res"].get("valor_calculo") or lot.get("valor_final"), "corretor_id": dono["id"], "corretor_name": dono["name"], **lancado_por(user, dono),
                                      "cliente_id": cli["id"], "cliente_nome": cli["nome"], "tipo": tipo_res, "status": "ativa", "expires_at": None, "proposta_id": p["id"],
                                      "created_at": iso(), "historico": [{"data": iso(), "acao": "reserva por contrato" if decide else "reservado – proposta em aprovação", "usuario": user["name"], "obs": f"Proposta #{p['numero']}"}]})
    await db.lots.update_one({"id": lot["id"]}, {"$set": {"reserva_tipo": tipo_res, "reserva_corretor_id": dono["id"]}})
    p["reserva_id"] = res_id
    await db.propostas.insert_one(dict(p))
    if decide:
        await _efetivar(p, user, enviar_cliente=body.enviar_email_cliente)
        return {"id": p["id"], "numero": p["numero"], "envio": "em_andamento", "status": "emitida"}
    await audit(user, "proposta.enviada_aprovacao", "proposta", p["id"], {"lote": f"{lot['quadra']}/{lot['lote']}", "loteamento": l["nome"]})
    await notify("proposta.aprovacao", "Proposta aguardando aprovação", f"{user['name']} enviou a proposta #{p['numero']} — {l['nome']} {lot['quadra']}/{lot['lote']} ({cli['nome']}){para} para aprovação",
                 user["id"], extra_users=[dono["id"]] if para else None, link=f"/propostas/{p['id']}")
    return {"id": p["id"], "numero": p["numero"], "status": "aguardando_aprovacao"}


async def _efetivar(p, user, enviar_cliente=True):
    """Aprovação = emissão = VENDA: gera documentos, envia ao cliente, grava parcelas e comissões previstas."""
    from routes_financeiro import gerar_venda
    from calc import normaliza_numeros
    for k in ("resultado", "lote", "params"):  # propostas antigas: valores como texto ("R$ ...")
        if isinstance(p.get(k), dict):
            p[k] = normaliza_numeros(p[k])
    p["cliente"] = p.get("cliente") or {}
    p["corretor"] = p.get("corretor") or {}
    p.setdefault("envios", [])
    p.setdefault("assinaturas", [])
    files = await _docs(p)
    p["documentos"] = []
    for name, data in files:
        rec = await store_file(data, name, "application/pdf" if name.endswith(".pdf") else "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                               f"propostas/{p['id']}", user["id"])
        p["documentos"].append({"nome": name, "file_id": rec["id"]})
    agora = iso()
    p.update(status="emitida", venda=True, venda_em=agora)
    await db.propostas.update_one({"id": p["id"]}, {"$set": {"documentos": p["documentos"], "status": "emitida", "venda": True, "venda_em": agora, "emitida_por": user["name"]},
                                                    "$push": {"historico": {"data": agora, "acao": "aprovada e emitida (venda)", "usuario": user["name"]}}})
    await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"tipo": "contrato", "expires_at": None},
                                                         "$push": {"historico": {"data": agora, "acao": "contrato emitido", "usuario": user["name"], "obs": f"Proposta #{p['numero']}"}}})
    await db.lots.update_one({"id": p["lote"]["id"]}, {"$set": {"reserva_tipo": "contrato"}})
    lt = p["loteamento"]["nome"]
    await db.people.update_one({"id": p["cliente_id"]}, {"$push": {"historico": {"data": agora, "tipo": "proposta", "descricao": f"Proposta #{p['numero']} emitida — {lt} {p['lote']['quadra']}/{p['lote']['lote']}", "usuario": user["name"]}},
                                                       "$set": {"funil": "Proposta"}})
    await audit(user, "proposta.emitida", "proposta", p["id"], {"lote": f"{p['lote']['quadra']}/{p['lote']['lote']}", "loteamento": lt})
    await notify("contrato.emitido", "Proposta aprovada – venda", f"{user['name']} aprovou e emitiu a proposta #{p['numero']} — {lt} {p['lote']['quadra']}/{p['lote']['lote']} ({p['cliente']['nome']})",
                 p["corretor_id"], extra_users=[p["corretor_id"]], link=f"/propostas/{p['id']}")
    await gerar_venda(p, user)
    try:  # virou venda: a simulação que originou a proposta é excluída automaticamente (fica só no banco, marcado)
        import orc_limpeza
        await orc_limpeza.por_venda(p.get("orcamento_id"))
    except Exception as e:
        import logging
        logging.getLogger("central").error(f"orc_limpeza.por_venda: {e}")
    asyncio.create_task(_enviar(p, cliente=enviar_cliente))


class DecisaoIn(BaseModel):
    acao: str
    motivo: str = ""
    enviar_email_cliente: bool = True


@router.post("/propostas/{pid}/decisao")
async def decisao(pid: str, body: DecisaoIn, user=Depends(require("propostas.decidir"))):
    p = await _get(pid, user)
    if p["status"] != "aguardando_aprovacao":
        raise HTTPException(400, "A proposta não está aguardando aprovação")
    if body.acao not in ("aprovar", "devolver", "recusar") or (body.acao != "aprovar" and not body.motivo.strip()):
        raise HTTPException(400, "Informe a decisão e o motivo (para devolver ou recusar)")
    h = {"data": iso(), "usuario": user["name"], "obs": body.motivo}
    if body.acao == "aprovar":
        await _efetivar(p, user, enviar_cliente=body.enviar_email_cliente)
        return {"ok": True, "status": "emitida"}
    if body.acao == "devolver":
        await db.propostas.update_one({"id": pid}, {"$set": {"status": "em_ajuste", "motivo_ajuste": body.motivo}, "$push": {"historico": {**h, "acao": "devolvida para ajuste"}}})
        await notify("proposta.ajuste", "Proposta devolvida para ajuste", f"Proposta #{p['numero']}: {body.motivo}", admins=False, extra_users=[p["corretor_id"]], link=f"/propostas/{pid}")
    else:
        await _cancelar(p, body.motivo, user, "recusada")
        await notify("proposta.recusada", "Proposta recusada", f"Proposta #{p['numero']} recusada: {body.motivo}", admins=False, extra_users=[p["corretor_id"]], link=f"/propostas/{pid}")
    await audit(user, f"proposta.{body.acao}", "proposta", pid, {"motivo": body.motivo})
    return {"ok": True}


@router.post("/propostas/{pid}/retirar")
async def retirar(pid: str, user=Depends(require("propostas.emitir"))):
    p = await _get(pid, user)
    if p["status"] != "aguardando_aprovacao" or user["id"] not in (p["corretor_id"], p.get("lancado_por_id")):
        raise HTTPException(400, "Só o corretor pode cancelar o envio enquanto aguarda aprovação")
    await db.propostas.update_one({"id": pid}, {"$set": {"status": "em_ajuste", "motivo_ajuste": "Envio cancelado pelo corretor para correção"},
                                                "$push": {"historico": {"data": iso(), "acao": "envio cancelado pelo corretor", "usuario": user["name"]}}})
    return {"ok": True}


@router.put("/propostas/{pid}")
async def reenviar_aprovacao(pid: str, body: PropostaIn, user=Depends(require("propostas.emitir"))):
    p = await _get(pid, user)
    if p["status"] != "em_ajuste" or user["id"] not in (p["corretor_id"], p.get("lancado_por_id")):
        raise HTTPException(400, "Só propostas em ajuste podem ser alteradas pelo corretor")
    body.loteamento_id, body.lote_id = p["loteamento"]["id"], p["lote"]["id"]
    if not body.orcamento_id:
        body.cliente_id = body.cliente_id or p["cliente_id"]
    m = await _montar(body, user, reenvio=True, propria={"corretor_id": p["corretor_id"], "resultado": p.get("resultado")})
    if m["erros"] or m["faltantes"]:
        raise HTTPException(400, " ".join(m["erros"]) + (f" Campos obrigatórios faltando no cadastro: {', '.join(m['faltantes'])}." if m["faltantes"] else ""))
    await db.propostas.update_one({"id": pid}, {"$set": {"status": "aguardando_aprovacao", "params": m["params"], "plano_id": m["plano_id"], "resultado": m["res"], "observacoes": body.observacoes,
                                                         "cliente": m["cli"], "cliente_id": m["cli"]["id"], "captador_id": body.captador_id, "docs_pendentes": m["docs_pendentes"]},
                                                "$push": {"historico": {"data": iso(), "acao": "reenviada para aprovação", "usuario": user["name"]}}})
    await notify("proposta.aprovacao", "Proposta reenviada para aprovação", f"{user['name']} reenviou a proposta #{p['numero']}", user["id"], link=f"/propostas/{pid}")
    return {"ok": True}


async def _cancelar(p, motivo, user, acao="cancelada", cancelar_boletos=True, revisar_comissoes=False):
    from routes_financeiro import cancelar_venda
    await db.propostas.update_one({"id": p["id"]}, {"$set": {"status": "cancelada", "motivo_cancelamento": motivo, "cancelada_por": user["name"]},
                                                    "$push": {"historico": {"data": iso(), "acao": acao, "usuario": user["name"], "obs": motivo}}})
    await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"status": "cancelada", "motivo_cancelamento": motivo},
                                                         "$push": {"historico": {"data": iso(), "acao": f"{acao} (proposta)", "usuario": user["name"], "obs": motivo}}})
    await db.lots.update_one({"id": p["lote"]["id"], "reserva_id": p["reserva_id"]}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    from lote_preco import preco_do_mes
    await preco_do_mes(p["lote"]["id"])
    await cancelar_venda(p["id"], motivo, user, cancelar_boletos, revisar_comissoes)


def _link(token):
    from routes_rodada2 import link_com_previa
    return link_com_previa(f"/assinar/{token}", "Documentos para assinatura")


async def _enviar(p, cliente=True):
    """E-mail ao cliente, cônjuge (quando houver contato) e cópias ao corretor e gerente.
    cliente=False: o usuário escolheu não mandar ao cliente agora (vai só para corretor e gerente; o cliente recebe depois em "Reenviar e-mails")."""
    cli, cj = p["cliente"], p["cliente"].get("conjuge") or {}
    tok = {a["papel"]: a["token"] for a in p["assinaturas"]}
    alvo = []
    if cliente and cli.get("email"):
        alvo.append((cli["email"], cli["nome"], tok["adquirente"]))
    if cliente and cj.get("email") and "conjuge" in tok:
        alvo.append((cj["email"], cj["nome"], tok["conjuge"]))
    if p["corretor"].get("email"):
        alvo.append((p["corretor"]["email"], p["corretor"]["name"], tok["corretor"]))
    if (p.get("gerente") or {}).get("email"):
        alvo.append((p["gerente"]["email"], p["gerente"]["name"], None))
    if not cliente:
        await db.propostas.update_one({"id": p["id"]}, {"$push": {"historico": {"data": iso(), "acao": "e-mail ao cliente não enviado na emissão (escolha do usuário)", "usuario": "sistema"}}})
    out = []
    base = os.environ["APP_PUBLIC_URL"].rstrip("/")
    for email, nome, t in alvo:
        texto = "No link abaixo você visualiza os documentos em PDF e assina na tela." if t else "Cópia para acompanhamento: acesse a proposta na Imobi360."
        html = email_template(f"Proposta nº {p['numero']} — {p['loteamento']['nome']}", [
            f"Olá, {nome.split()[0]}!",
            f"Segue a proposta do {p['loteamento']['organizacao']} {p['lote']['quadra']}, Lote {p['lote']['lote']} do {p['loteamento']['nome']}, para {p['cliente']['nome']}.",
            texto], "Ver documentos e assinar" if t else "Abrir proposta", _link(t) if t else f"{base}/propostas/{p['id']}")
        ok = False
        for tentativa in range(3):
            ok, _ = await send_email(to=email, subject=f"Proposta nº {p['numero']} - {p['loteamento']['nome']}", html=html, cliente=True)
            if ok:
                break
            await asyncio.sleep(1.5 * (tentativa + 1))
        out.append({"email": email, "ok": ok, "data": iso()})
        await asyncio.sleep(0.7)
    await db.propostas.update_one({"id": p["id"]}, {"$push": {"envios": {"$each": [{"canal": "email", **o} for o in out]}}})
    return out


@router.get("/propostas")
async def listar(user=Depends(require("propostas.emitir"))):
    items = await db.propostas.find({**(await _scope(user)), "excluida": {"$ne": True}}, {"_id": 0, "resultado.memoria": 0, "empresa": 0}).sort("created_at", -1).to_list(1000)
    pagos = set(await db.fin_parcelas.distinct("venda_id", {"venda_id": {"$in": [p["id"] for p in items]}, "status": "pago", "versao_substituida": {"$ne": True}}))
    for p in items:
        p["tem_pago"] = p["id"] in pagos
    for p in items:
        for a in p["assinaturas"]:
            a.pop("token", None)
        p["cliente"] = {"nome": p["cliente"]["nome"]}
    return items


async def _get(pid, user):
    p = await db.propostas.find_one({"id": pid, **(await _scope(user))}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Proposta não encontrada")
    return compat(p)


def compat(p):
    """Propostas antigas: listas ausentes e valores gravados como texto não podem quebrar telas nem a aprovação."""
    from calc import normaliza_numeros
    for k in ("assinaturas", "envios", "documentos", "historico", "docs_pendentes"):
        if not isinstance(p.get(k), list):
            p[k] = []
    for k in ("cliente", "corretor", "lote", "loteamento", "params", "empresa"):
        if not isinstance(p.get(k), dict):
            p[k] = {}
    r = p["resultado"] = normaliza_numeros(p["resultado"]) if isinstance(p.get("resultado"), dict) else {}
    r.setdefault("planos", []); r.setdefault("alertas", []); r.setdefault("erros", [])
    ent = r["entrada"] = r.get("entrada") if isinstance(r.get("entrada"), dict) else {"total": 0}
    ent["partes"] = [x for x in (ent.get("partes") or []) if isinstance(x, dict)]
    for x in ent["partes"]:
        x["parcelas"] = x.get("parcelas") or []
        x.setdefault("nome", "")
    for pl in r["planos"]:
        pl["series"] = pl.get("series") or []
    p["lote"] = normaliza_numeros(p["lote"])
    return p


@router.get("/propostas/{pid}")
async def detalhe(pid: str, user=Depends(require("propostas.emitir"))):
    p = await _get(pid, user)
    for a in p["assinaturas"]:
        t = a.pop("token", None)
        a["link"] = _link(t) if t else None
    return p


async def _doc_response(p, idx):
    files = await _docs(p)
    if idx >= len(files):
        raise HTTPException(404, "Documento não encontrado")
    name, data = files[idx]
    return Response(data, media_type="application/pdf" if name.endswith(".pdf") else "application/octet-stream", headers={"Content-Disposition": f'inline; filename="{name}"'})


@router.get("/propostas/{pid}/doc/{idx}")
async def doc(pid: str, idx: int, user=Depends(require("propostas.emitir"))):
    return await _doc_response(await _get(pid, user), idx)


@router.post("/propostas/{pid}/reenviar")
async def reenviar(pid: str, user=Depends(require("propostas.emitir"))):
    return {"envio": await _enviar(await _get(pid, user))}


class CanalIn(BaseModel):
    canal: str = "whatsapp"


@router.post("/propostas/{pid}/registro-envio")
async def registro(pid: str, body: CanalIn, user=Depends(require("propostas.emitir"))):
    await _get(pid, user)
    await db.propostas.update_one({"id": pid}, {"$push": {"envios": {"canal": body.canal, "ok": True, "data": iso(), "por": user["name"]}}})
    return {"ok": True}


class MotivoIn(BaseModel):
    motivo: str = ""


@router.post("/propostas/{pid}/aprovar")
async def aprovar(pid: str, user=Depends(require("propostas.aprovar"))):
    p = await _get(pid, user)
    if p["status"] not in ("emitida", "assinada"):
        raise HTTPException(400, "Proposta já finalizada")
    await db.propostas.update_one({"id": pid}, {"$set": {"status": "aprovada", "aprovada_por": user["name"], "aprovada_em": iso()}})
    await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"status": "vendida", "sold_at": iso(), "sold_by": user["name"]},
                                                         "$push": {"historico": {"data": iso(), "acao": "vendido (aprovada pela loteadora)", "usuario": user["name"], "obs": ""}}})
    await db.lots.update_one({"id": p["lote"]["id"]}, {"$set": {"status": "vendido"}})
    await db.people.update_one({"id": p["cliente_id"]}, {"$set": {"funil": "Fechado"}})
    await audit(user, "proposta.aprovada", "proposta", pid)
    await notify("lote.vendido", "Proposta aprovada pela loteadora", f"Proposta #{p['numero']} — lote {p['lote']['quadra']}/{p['lote']['lote']} vendido", extra_users=[p["corretor_id"]], link=f"/propostas/{pid}")
    return {"ok": True}


class CancelarIn(BaseModel):
    motivo: str = ""
    confirmar_boletos: bool = False


@router.post("/propostas/{pid}/cancelar")
async def cancelar(pid: str, body: CancelarIn, user=Depends(get_current_user)):
    from proposta_alteracao import pode_cancelar, boletos_abertos
    if not pode_cancelar(user):
        raise HTTPException(403, "Cancelar proposta: somente Gerente, Gerente Administrativo/Diretor e Administrador")
    p = await _get(pid, user)
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo do cancelamento")
    if p["status"] == "cancelada" or p.get("excluida"):
        raise HTTPException(400, "Proposta já cancelada")
    abertos = await boletos_abertos(pid)
    if abertos and not body.confirmar_boletos:
        raise HTTPException(409, {"code": "boletos", "message": "Há boletos não pagos: confirme o cancelamento deles", "boletos": abertos})
    await _cancelar(p, body.motivo, user)
    await audit(user, "proposta.cancelada", "proposta", pid, {"motivo": body.motivo})
    await notify("contrato.cancelado", "Proposta cancelada", f"Proposta #{p['numero']} cancelada: {body.motivo}", extra_users=[p["corretor_id"]], link=f"/propostas/{pid}")
    return {"ok": True}


# ---------- assinatura eletrônica (pública, por token) ----------
async def _by_token(token):
    p = await db.propostas.find_one({"assinaturas.token": token}, {"_id": 0})
    if not p:
        raise HTTPException(404, "Link de assinatura inválido")
    return p, next(a for a in p["assinaturas"] if a["token"] == token)


@router.get("/public/assinatura/{token}")
async def ver_assinatura(token: str):
    p, a = await _by_token(token)
    files = await _docs(p)
    return {"numero": p["numero"], "status": p["status"], "loteamento": p["loteamento"]["nome"], "lote": p["lote"], "organizacao": p["loteamento"]["organizacao"],
            "cliente": p["cliente"]["nome"], "valor": p["resultado"]["valor_final"], "entrada": p["resultado"]["entrada"]["total"],
            "eu": {"papel": a["papel"], "rotulo": a["rotulo"], "nome": a["nome"], "signed_at": a.get("signed_at")},
            "assinaturas": [{"rotulo": x["rotulo"], "nome": x["nome"], "signed_at": x.get("signed_at")} for x in p["assinaturas"]],
            "documentos": [n for n, _ in files]}


@router.get("/public/assinatura/{token}/doc/{idx}")
async def doc_publico(token: str, idx: int):
    p, _ = await _by_token(token)
    return await _doc_response(p, idx)


class AssinarIn(BaseModel):
    imagem: str
    aceite: bool


@router.post("/public/assinatura/{token}")
async def assinar(token: str, body: AssinarIn, request: Request):
    p, a = await _by_token(token)
    if p["status"] in ("cancelada", "aprovada"):
        raise HTTPException(400, "Proposta já finalizada")
    if a.get("signed_at"):
        raise HTTPException(400, "Documento já assinado por você")
    if not body.aceite or not body.imagem.startswith("data:image/png;base64,"):
        raise HTTPException(400, "Desenhe sua assinatura e confirme o aceite")
    data = base64.b64decode(body.imagem.split(",", 1)[1])
    if len(data) < 500 or len(data) > 2 * 1024 * 1024:
        raise HTTPException(400, "Assinatura inválida")
    rec = await store_file(data, f"assinatura_{a['papel']}.png", "image/png", f"propostas/{p['id']}", None)
    ip = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    await db.propostas.update_one({"id": p["id"], "assinaturas.token": token},
                                  {"$set": {"assinaturas.$.signed_at": iso(), "assinaturas.$.file_id": rec["id"], "assinaturas.$.ip": ip}})
    p = await db.propostas.find_one({"id": p["id"]}, {"_id": 0})
    if all(x.get("signed_at") for x in p["assinaturas"]) and p["status"] == "emitida":
        await db.propostas.update_one({"id": p["id"]}, {"$set": {"status": "assinada"}})
    await audit({"id": None, "name": a["nome"]}, "proposta.assinada", "proposta", p["id"], {"papel": a["papel"], "ip": ip})
    await notify("contrato.assinado", "Proposta assinada", f"{a['nome']} ({a['rotulo']}) assinou a proposta #{p['numero']}", p["corretor_id"], extra_users=[p["corretor_id"]], link=f"/propostas/{p['id']}")
    return {"ok": True}


def _imob_q():
    import tenant
    t = tenant.atual()
    return f"?imob={t}" if t and t != tenant.LUH else ""
