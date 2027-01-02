"""ALTERAR PROPOSTA (versões, volta para "Aguardando aprovação"), EXCLUIR (lógica) e trava de edição. Cálculo: as mesmas regras (_montar)."""
from datetime import timedelta
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id, get_current_user, audit, notify, role_perms
from calc import brl

router = APIRouter()
SUPERIORES = ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
POS_ENVIO = ("emitida", "assinada", "aprovada")
BLOQUEADAS = ("aprovada", "cancelada")
MSG_BLOQ = "Proposta com contrato assinado – alteração somente pelo Administrador, com motivo"
MSG_EXCL = "Não é possível excluir – use Cancelar proposta (Gerente) ou Editar"
ABERTOS = ("boleto_gerado", "vencido")
TRAVA_MIN = 20


def pode_cancelar(user):
    return user["role"] in SUPERIORES or "propostas.cancelar" in user["permissions"]


async def _get(pid, user):
    from routes_propostas import _get as g
    p = await g(pid, user)
    if p.get("excluida"):
        raise HTTPException(404, "Proposta excluída")
    if user["role"] not in SUPERIORES and p["corretor_id"] != user["id"]:
        raise HTTPException(403, "Você só pode alterar/excluir as suas propostas")
    return p


async def boletos_abertos(pid):
    return [{"id": x["id"], "n": x["n"], "qtd": x.get("qtd"), "valor": x["valor"], "vencimento": x.get("vencimento"), "status": x["status"], "asaas_id": x.get("asaas_id")}
            for x in await db.fin_parcelas.find({"venda_id": pid, "versao_substituida": {"$ne": True}, "asaas_id": {"$ne": None}, "status": {"$in": list(ABERTOS)}}, {"_id": 0}).to_list(500)]


async def _cobrancas(pid):
    xs = await db.fin_parcelas.find({"venda_id": pid, "versao_substituida": {"$ne": True}, "grupo": "imobiliaria"}, {"_id": 0, "historico": 0}).to_list(500)
    pagas = [x for x in xs if x["status"] == "pago"]
    return {"abertos": await boletos_abertos(pid), "pagas": [{"id": x["id"], "n": x["n"], "valor": x["valor"], "pago_em": x.get("pago_em")} for x in pagas],
            "valor_pago": round(sum(x["valor"] for x in pagas), 2)}


async def _cancelar_boletos(ids, user, motivo):
    import routes_financeiro as rf
    feitos = []
    for x in await db.fin_parcelas.find({"id": {"$in": ids}, "asaas_id": {"$ne": None}, "status": {"$in": list(ABERTOS)}}, {"_id": 0}).to_list(500):
        try:
            await rf.asaas("DELETE", f"/payments/{x['asaas_id']}")
        except HTTPException as e:
            raise HTTPException(400, f"Não foi possível cancelar o boleto da parcela {x['n']} no Asaas: {e.detail}")
        await db.fin_parcelas.update_one({"id": x["id"]}, {"$set": {"status": "cancelado", "versao_substituida": True}, "$push": {"historico": rf._hist("boleto cancelado (confirmado pelo usuário)", user, motivo)}})
        feitos.append(x["id"])
    return feitos


async def _destinatarios(p, user):
    ids = {(p.get("gerente") or {}).get("id")}
    for u in await db.users.find({"active": True, "role": {"$nin": ["CORRETOR"]}}, {"_id": 0, "id": 1, "role": 1}).to_list(2000):
        if u["role"] in ("GERENTE_ADM", "DIRETOR"):
            ids.add(u["id"])
    roles = {}
    for u in await db.users.find({"active": True}, {"_id": 0, "id": 1, "role": 1}).to_list(5000):
        if u["role"] not in roles:
            roles[u["role"]] = "propostas.aprovar" in await role_perms(u["role"])
        if roles[u["role"]] and u["role"] != "ADMIN":
            ids.add(u["id"])
    ids.discard(None); ids.discard(user["id"])
    return list(ids)


# ---------- TRAVA ----------
@router.post("/propostas/{pid}/edicao/iniciar")
async def iniciar(pid: str, user=Depends(get_current_user)):
    p = await _get(pid, user)
    if p["status"] in BLOQUEADAS and user["role"] != "ADMIN":
        raise HTTPException(400, MSG_BLOQ)
    t = p.get("edicao") or {}
    if t.get("user_id") and t["user_id"] != user["id"] and t.get("ate", "") > iso():
        raise HTTPException(409, f"Proposta em alteração por {t['nome']} – tente novamente depois")
    r = await db.propostas.update_one({"id": pid, "$or": [{"edicao": None}, {"edicao.user_id": user["id"]}, {"edicao.ate": {"$lte": iso()}}, {"edicao": {"$exists": False}}]},
                                      {"$set": {"edicao": {"user_id": user["id"], "nome": user["name"], "ate": iso(now() + timedelta(minutes=TRAVA_MIN))}}})
    if not r.matched_count:
        raise HTTPException(409, "Proposta em alteração por outra pessoa")
    return {"ok": True, "cobrancas": await _cobrancas(pid), "versao": p.get("versao") or 1}


@router.post("/propostas/{pid}/edicao/liberar")
async def liberar(pid: str, user=Depends(get_current_user)):
    await db.propostas.update_one({"id": pid, "edicao.user_id": user["id"]}, {"$set": {"edicao": None}})
    return {"ok": True}


# ---------- ALTERAR ----------
class AlterarIn(BaseModel):
    motivo: str
    motivo_tipo: str = ""
    params: dict = {}
    plano_id: Optional[str] = None
    lote_id: Optional[str] = None
    observacoes: Optional[str] = None
    cancelar_boletos: List[str] = []
    previa: bool = False


def _v(res, *ks):
    x = res or {}
    for k in ks:
        x = (x or {}).get(k) if isinstance(x, dict) else None
    return x


def comparar(a, b):
    pa, pb = a.get("params") or {}, b.get("params") or {}
    ra, rb = a.get("resultado") or {}, b.get("resultado") or {}
    campos = [("Lote", f"{a['lote'].get('quadra')}/{a['lote'].get('lote')}", f"{b['lote'].get('quadra')}/{b['lote'].get('lote')}"),
              ("Valor final", ra.get("valor_final"), rb.get("valor_final")), ("Entrada (total)", _v(ra, "entrada", "total"), _v(rb, "entrada", "total")),
              ("Saldo / financiamento", ra.get("saldo"), rb.get("saldo")), ("Desconto", pa.get("desconto_valor"), pb.get("desconto_valor")),
              ("Entrada informada", f"{pa.get('entrada_valor') or ''} {pa.get('entrada_tipo') or ''}".strip(), f"{pb.get('entrada_valor') or ''} {pb.get('entrada_tipo') or ''}".strip()),
              ("Plano", a.get("plano_id"), b.get("plano_id")), ("Dia de vencimento", pa.get("dia_vencimento"), pb.get("dia_vencimento")),
              ("1º vencimento", pa.get("primeiro_vencimento"), pb.get("primeiro_vencimento")),
              ("Parcelas imobiliária", len(pa.get("parcelas_imob") or []) or pa.get("parc_luh_qtd"), len(pb.get("parcelas_imob") or []) or pb.get("parc_luh_qtd")),
              ("Parcelas loteadora", len(pa.get("parcelas_lot") or []) or pa.get("parc_loteadora_qtd"), len(pb.get("parcelas_lot") or []) or pb.get("parc_loteadora_qtd")),
              ("Observações", a.get("observacoes") or "", b.get("observacoes") or "")]
    fm = lambda v: brl(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else ("—" if v in (None, "") else str(v))  # noqa: E731
    return [{"campo": c, "antes": fm(x), "depois": fm(y)} for c, x, y in campos if fm(x) != fm(y)]


@router.post("/propostas/{pid}/alterar")
async def alterar(pid: str, body: AlterarIn, user=Depends(get_current_user)):
    from routes_propostas import _montar, PropostaIn
    p = await _get(pid, user)
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da alteração")
    if p["status"] in BLOQUEADAS and user["role"] != "ADMIN":
        raise HTTPException(400, MSG_BLOQ)
    if p["status"] == "cancelada":
        raise HTTPException(400, "Proposta cancelada não pode ser alterada")
    t = p.get("edicao") or {}
    if t.get("user_id") and t["user_id"] != user["id"] and t.get("ate", "") > iso():
        raise HTTPException(409, f"Proposta em alteração por {t['nome']}")
    lote_id = body.lote_id or p["lote"]["id"]
    params = {**(p.get("params") or {}), **(body.params or {})}
    if lote_id != p["lote"]["id"] and not (body.params or {}).get("valor_calculo"):
        params.pop("valor_calculo", None)  # valor informado era do lote antigo
    pin = PropostaIn(cliente_id=p["cliente_id"], loteamento_id=p["loteamento"]["id"], lote_id=lote_id, params=params, plano_id=body.plano_id or p.get("plano_id"),
                     observacoes=p.get("observacoes") if body.observacoes is None else body.observacoes, captador_id=p.get("captador_id"))
    m = await _montar(pin, user, reenvio=True, propria=p)
    if m["erros"]:
        raise HTTPException(400, " ".join(m["erros"]))
    novo = {"params": m["params"], "plano_id": m["plano_id"], "resultado": m["res"], "observacoes": pin.observacoes,
            "lote": {k: m["lot"].get(k) for k in ("id", "quadra", "lote", "area", "valor_tabela", "desconto_tabela", "valor_final")}}
    diff = comparar(p, novo)
    cob = await _cobrancas(pid)
    volta = p["status"] in POS_ENVIO
    if body.previa:
        return {"resultado": m["res"], "plano_id": m["plano_id"], "diff": diff, "cobrancas": cob, "volta_para_aprovacao": volta, "status_depois": "aguardando_aprovacao" if volta else p["status"]}
    if not diff:
        raise HTTPException(400, "Nenhum campo foi alterado")
    ver = (p.get("versao") or 1)
    snap = {"versao": ver, "status": p["status"], "params": p.get("params"), "plano_id": p.get("plano_id"), "lote": p["lote"], "observacoes": p.get("observacoes"),
            "resultado": {k: v for k, v in (p.get("resultado") or {}).items() if k != "memoria"}, "aprovada_por": p.get("aprovada_por"), "venda_em": p.get("venda_em"),
            "documentos": [{**d, "substituido": f"SUBSTITUÍDO – versão {ver}"} for d in p.get("documentos") or []]}
    alt = {"versao": ver + 1, "data": iso(), "usuario": user["name"], "usuario_id": user["id"], "motivo": body.motivo.strip(), "motivo_tipo": body.motivo_tipo, "diff": diff,
           "status_antes": p["status"], "status_depois": "aguardando_aprovacao" if volta else p["status"]}
    s = {**novo, "versao": ver + 1, "edicao": None, "docs_pendentes": m["docs_pendentes"]}
    # troca de lote: reserva acompanha
    if novo["lote"]["id"] != p["lote"]["id"]:
        ok = await db.lots.update_one({"id": novo["lote"]["id"], "status": "disponivel"}, {"$set": {"status": "reservado", "reserva_id": p["reserva_id"], "reserva_tipo": "aprovacao", "reserva_corretor_id": p["corretor_id"]}})
        if not ok.modified_count:
            raise HTTPException(409, "O novo lote não está disponível")
        await db.lots.update_one({"id": p["lote"]["id"], "reserva_id": p["reserva_id"]}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
        from lote_preco import preco_do_mes
        await preco_do_mes(p["lote"]["id"])
        await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"lote_id": novo["lote"]["id"], "quadra": novo["lote"]["quadra"], "lote": novo["lote"]["lote"]}})
    if volta:
        import routes_financeiro as rf
        cancelados = await _cancelar_boletos(body.cancelar_boletos, user, body.motivo) if body.cancelar_boletos else []
        for x in await db.fin_parcelas.find({"venda_id": pid, "versao_substituida": {"$ne": True}}, {"_id": 0, "id": 1, "status": 1, "asaas_id": 1}).to_list(1000):
            st = {"versao_substituida": True, "substituida_na_versao": ver + 1}
            if x["status"] in ABERTOS and x.get("asaas_id"):
                st["afetado_alteracao"] = True  # boleto ainda ativo: oferecer "Cancelar e gerar novamente" após a nova aprovação
            elif x["status"] != "pago":
                st["status"] = "substituido"
            await db.fin_parcelas.update_one({"id": x["id"]}, {"$set": st, "$push": {"historico": rf._hist(f"proposta alterada (v{ver + 1})", user, body.motivo)}})
        await db.comissoes.update_many({"venda_id": pid, "status": "prevista"}, {"$set": {"status": "cancelada", "motivo": f"proposta alterada (v{ver + 1})"}})
        s.update(status="aguardando_aprovacao", venda=False, documentos=[], valor_pago_anterior=round((p.get("valor_pago_anterior") or 0) + cob["valor_pago"], 2), aprovada_por=None, aprovada_em=None,
                 assinaturas=[{**a, "signed_at": None, "token": new_id()} for a in p.get("assinaturas") or []])
        alt["boletos_cancelados"] = cancelados
        await db.reservas.update_one({"id": p["reserva_id"]}, {"$set": {"status": "ativa", "tipo": "aprovacao", "expires_at": None},
                                                             "$push": {"historico": {"data": iso(), "acao": f"proposta alterada (v{ver + 1}) – volta para aprovação", "usuario": user["name"], "obs": body.motivo}}})
        await db.lots.update_one({"id": novo["lote"]["id"], "reserva_id": p["reserva_id"]}, {"$set": {"status": "reservado", "reserva_tipo": "aprovacao"}})
    await db.propostas.update_one({"id": pid}, {"$set": s, "$push": {"versoes": snap, "alteracoes": alt,
                                                                      "historico": {"data": iso(), "acao": f"ALTERADA → versão {ver + 1}" + (" (voltou para aprovação)" if volta else ""), "usuario": user["name"], "obs": body.motivo}}})
    await db.people.update_one({"id": p["cliente_id"]}, {"$push": {"historico": {"data": iso(), "tipo": "proposta", "descricao": f"Proposta #{p['numero']} alterada (v{ver + 1}) – motivo: {body.motivo}", "usuario": user["name"]}}})
    await audit(user, "proposta.alterada", "proposta", pid, {"versao": ver + 1, "motivo": body.motivo, "diff": diff})
    cli = (p.get("cliente") or {}).get("nome")
    if volta:
        await notify("proposta.alterada", "Proposta alterada – voltou para aprovação", f"Proposta {p['numero']} de {cli} foi ALTERADA por {user['name']} e voltou para aprovação. Motivo: {body.motivo}",
                     admins=False, extra_users=await _destinatarios(p, user), link=f"/propostas/{pid}")
    if p["corretor_id"] != user["id"]:
        await notify("proposta.alterada", "Sua proposta foi alterada", f"Proposta {p['numero']} de {cli} foi ALTERADA por {user['name']}" + (" e voltou para aprovação" if volta else "") + f". Motivo: {body.motivo}",
                     admins=False, extra_users=[p["corretor_id"]], link=f"/propostas/{pid}")
    return {"ok": True, "versao": ver + 1, "status": s.get("status", p["status"]), "diff": diff}


# ---------- EXCLUIR ----------
class ExcluirIn(BaseModel):
    motivo: str = ""
    confirmar_boletos: bool = False


async def pode_excluir(p):
    if p["status"] in ("aprovada", "cancelada"):
        return False
    return not await db.fin_parcelas.find_one({"venda_id": p["id"], "status": "pago", "versao_substituida": {"$ne": True}})


@router.post("/propostas/{pid}/excluir")
async def excluir(pid: str, body: ExcluirIn, user=Depends(get_current_user)):
    p = await _get(pid, user)
    if not await pode_excluir(p):
        raise HTTPException(400, MSG_EXCL)
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da exclusão")
    abertos = await boletos_abertos(pid)
    if abertos and not body.confirmar_boletos:
        raise HTTPException(409, {"code": "boletos", "message": "Há boletos não pagos: confirme o cancelamento deles", "boletos": abertos})
    if abertos:
        await _cancelar_boletos([x["id"] for x in abertos], user, body.motivo)
    import routes_financeiro as rf
    await rf.cancelar_venda(pid, body.motivo, user, cancelar_boletos=False)
    await db.reservas.update_one({"id": p.get("reserva_id")}, {"$set": {"status": "cancelada", "motivo_cancelamento": f"proposta excluída: {body.motivo}"},
                                                             "$push": {"historico": {"data": iso(), "acao": "proposta excluída", "usuario": user["name"], "obs": body.motivo}}})
    await db.lots.update_one({"id": p["lote"]["id"], "reserva_id": p.get("reserva_id")}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    from lote_preco import preco_do_mes
    await preco_do_mes(p["lote"]["id"])
    reg = {"excluida": True, "excluida_em": iso(), "excluida_por": user["name"], "excluida_motivo": body.motivo.strip(), "edicao": None}
    await db.propostas.update_one({"id": pid}, {"$set": reg, "$push": {"historico": {"data": iso(), "acao": "EXCLUÍDA", "usuario": user["name"], "obs": body.motivo}}})
    vf = (p.get("resultado") or {}).get("valor_final")
    desc = f"Proposta #{p['numero']} EXCLUÍDA – {p['loteamento'].get('nome')} {p['lote'].get('quadra')}/{p['lote'].get('lote')} · valor {brl(vf or 0)} · por {user['name']} · motivo: {body.motivo}"
    await db.people.update_one({"id": p["cliente_id"]}, {"$push": {"historico": {"data": iso(), "tipo": "proposta", "descricao": desc, "usuario": user["name"]}}})
    if p.get("lead_id") or (p.get("cliente") or {}).get("lead_id"):
        await db.leads.update_one({"id": p.get("lead_id") or p["cliente"]["lead_id"]}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    await audit(user, "proposta.excluida", "proposta", pid, {"motivo": body.motivo})
    return {"ok": True}


class BoletosIn(BaseModel):
    ids: List[str]
    confirmar: bool = False


@router.post("/propostas/{pid}/cobrancas/cancelar")
async def cancelar_cobrancas(pid: str, body: BoletosIn, user=Depends(get_current_user)):
    """'Cancelar e gerar novamente': só com confirmação explícita do usuário."""
    await _get(pid, user)
    if not body.confirmar:
        raise HTTPException(400, "Confirme o cancelamento dos boletos")
    validos = [x["id"] for x in await db.fin_parcelas.find({"venda_id": pid, "id": {"$in": body.ids}}, {"_id": 0, "id": 1}).to_list(500)]
    return {"cancelados": await _cancelar_boletos(validos, user, "cancelar e gerar novamente")}


@router.get("/propostas/{pid}/acoes")
async def acoes(pid: str, user=Depends(get_current_user)):
    from routes_propostas import _get as g
    p = await g(pid, user)
    dono = p["corretor_id"] == user["id"] or user["role"] in SUPERIORES
    return {"editar": dono and (p["status"] not in BLOQUEADAS or user["role"] == "ADMIN") and p["status"] != "cancelada",
            "excluir": dono and await pode_excluir(p), "cancelar": pode_cancelar(user) and p["status"] != "cancelada", "dica_excluir": MSG_EXCL,
            "cobrancas": await _cobrancas(pid), "afetados": await db.fin_parcelas.count_documents({"venda_id": pid, "afetado_alteracao": True, "status": {"$in": list(ABERTOS)}})}
