import json
import io
import re
import asyncio
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from core import proximo_numero, db, now, iso, new_id, get_current_user, require, require_any, audit, notify, visible_owner_ids, logger, nome_guerra, _tit
from calc import calcular, msg_desconto_acima, desconto_no_limite, composicao, brl, pct, fmt_d, parse_date  # noqa: F401
from routes_loteamentos import get_lot
from texto_cliente import sem_correcao
from lote_preco import preco_do_mes

router = APIRouter()


async def _pessoa_scope(user):
    ids = await visible_owner_ids(user)
    return {} if ids is None else {"owner_id": {"$in": ids}}


async def _lead_busca_scope(user):
    """Leads na busca da simulação: corretor vê os dele; gerente os da equipe (mesma hierarquia dos clientes)."""
    ids = await visible_owner_ids(user)
    return {} if ids is None else {"corretor_id": {"$in": ids}}


@router.get("/orcamento-leads")
async def orcamento_leads(user=Depends(require("orcamento.criar"))):
    f = {**(await _lead_busca_scope(user)), "cliente_id": None, "status": {"$nin": ["convertido", "perdido"]}, "descarte_pendente": {"$ne": True}}
    out = await db.leads.find(f, {"_id": 0, "id": 1, "nome": 1, "telefone": 1, "email": 1, "corretor_nome": 1}).sort("created_at", -1).to_list(1000)
    from routes_people import rotulo_cliente
    for x in out:
        x["rotulo"] = rotulo_cliente({"nome": x["nome"], "whatsapp": x.get("telefone")})
    return out


class CalcIn(BaseModel):
    loteamento_id: str
    lote_id: Optional[str] = None
    valor_simulacao: Optional[float] = None
    params: dict = {}


SIMULACAO_TXT = "SIMULAÇÃO POR VALOR – sem lote definido"


async def _lot_and_rules(lid, lote_id, valor=None):
    l = await get_lot(lid)
    if valor is not None:
        if lote_id:
            raise HTTPException(400, "Informe o valor para cálculo OU escolha um lote (não os dois)")
        if not l.get("motor"):
            raise HTTPException(400, "Este empreendimento não tem regras de cálculo configuradas")
        if not valor or valor <= 0:
            raise HTTPException(400, "Informe um valor para cálculo maior que zero")
        v = round(float(valor), 2)
        return l, {"id": None, "quadra": "", "lote": "", "area": None, "valor_tabela": v, "valor_final": v, "desconto_tabela": 0, "simulacao": True, "status": "disponivel"}
    if not lote_id:
        raise HTTPException(400, "Escolha o lote ou informe o valor para cálculo")
    lot = await db.lots.find_one({"id": lote_id, "loteamento_id": lid}, {"_id": 0})
    if not lot:
        raise HTTPException(404, "Lote não encontrado")
    return l, lot


def autoriza(user):
    """Quem salva fora das regras sem pedir: função "orcamento.autorizar", ligada por perfil ou só para a pessoa."""
    return "orcamento.autorizar" in user["permissions"]


def decide_pedido(o, user):
    """Quem aprova: críticas, só quem tem "orcamento.autorizar"; pedido só de desconto, também quem tem "desconto.aprovar"."""
    return autoriza(user) or ("desconto.aprovar" in user["permissions"] and _so_desconto(o.get("desconto_pedido")))


async def aprovadores(o):
    """Acima do corretor na hierarquia, quem tem a função de aprovar este pedido (o administrador já recebe todos)."""
    from clonar_acesso import perms_efetivas
    out, vistos = [], set()
    u = await db.users.find_one({"id": o["corretor_id"]}, {"_id": 0, "superior_id": 1})
    while u and u.get("superior_id") and u["superior_id"] not in vistos:
        vistos.add(u["superior_id"])
        u = await db.users.find_one({"id": u["superior_id"]}, {"_id": 0})
        if u and u.get("active") and u["role"] in ("SUPERVISOR", "GERENTE", "DIRETOR") and decide_pedido(o, {"permissions": await perms_efetivas(u)}):
            out.append(u["id"])
    return out


def exigir_aprovacao(res, user):
    """O que só o gerente libera: desconto do corretor acima do máximo e críticas das regras do produto (entrada mínima, prazo, Ato Urba...).
    Sem a função "orcamento.autorizar" a simulação só pode ser salva como pedido ao gerente; quem tem salva direto e isso fica no histórico.
    A crítica com "funcao" (desconto especial do Unique) também é dispensada para quem tem só essa função.
    As críticas saem de "erros": o que sobra lá é erro de preenchimento, que ninguém autoriza."""
    crit = res.setdefault("criticas", [])
    msgs = {c["msg"] for c in crit}
    for k in ("erros", "erros_parcelas"):
        if k in res:
            res[k] = [e for e in res[k] if e not in msgs]
    decide = autoriza(user)
    desc = bool(res.get("desconto_acima_limite")) and not decide
    avisos = ([msg_desconto_acima(res)] if desc else []) + ([] if decide else [c["msg"] for c in crit if c.get("funcao") not in user["permissions"]])
    res["desconto_especial_livre"] = decide or "desconto.especial" in user["permissions"]  # a tela mostra só o alerta
    # nomes "desconto_*" mantidos: o app já instalado usa esses campos para mostrar o aviso e o botão de pedir
    res["desconto_requer_aprovacao"] = bool(avisos)
    res["desconto_aviso"] = " ".join(avisos) or None
    res["avisos_aprovacao"] = avisos
    return res


MSG_PENDENTE = "Esta simulação aguarda a autorização do gerente. Copiar, baixar, imprimir e enviar ficam liberados depois da aprovação."
MSG_RECUSADO = "O pedido desta simulação foi recusado pelo gerente. Edite a simulação para continuar."


def exigir_liberada(o, user=None):
    """Barra PDF, impressão e envio enquanto o pedido não for aprovado (quem aprova pode abrir o PDF para decidir)."""
    st = o.get("status") or "valido"
    if st != "valido" and not (user and decide_pedido(o, user)):
        raise HTTPException(403, MSG_RECUSADO if st == "desconto_recusado" else MSG_PENDENTE)


def criticas_txt(cen):
    """Críticas de todos os cenários, sem repetir; com mais de um cenário, diz de qual é."""
    out = [(f"{c['nome'] or f'Cenário {i + 1}'}: " if len(cen) > 1 else "") + x["msg"] for i, c in enumerate(cen) for x in c["resultado"].get("criticas") or []]
    return list(dict.fromkeys(out))


def pedido_desconto(cen, user):
    """O que o gerente recebe para decidir: as críticas e o maior desconto do corretor entre os cenários acima do limite."""
    ped = {"criticas": criticas_txt(cen), "por": user["name"], "em": iso()}
    acima = [c["resultado"] for c in cen if c["resultado"].get("desconto_acima_limite")]
    if acima:
        r = max(acima, key=desconto_no_limite)
        ped.update(valor=desconto_no_limite(r), pct=round(float(r.get("desconto_limite_pct") or r.get("desconto_negociado_pct") or 0), 2), limite=r["desconto_max_txt"],
                   construtora=r.get("desconto_construtora") or 0, valor_final=r.get("valor_final"),
                   **({"valor_lote": r["valor_lote"], "valor_calculo": r["valor_calculo"]} if r.get("valor_calculo") else {}))
    return ped


def _so_desconto(ped):
    return not (ped or {}).get("criticas")


def hist_autorizado(cen, pend, user):
    """Quem tem a função de autorizar salvou fora das regras do produto: fica no histórico."""
    if pend:
        return []
    acima = [c["resultado"] for c in cen if c["resultado"].get("desconto_acima_limite")]
    crit = criticas_txt(cen) + [f"Desconto de {brl(desconto_no_limite(r))} acima do limite do corretor ({r['desconto_max_txt']})." for r in acima[:1]]
    return [{"data": iso(), "usuario": user["name"], "descricao": f"Autorizado por {user['name']} ao salvar: {' '.join(crit)}"}] if crit else []


def valor_informado_txt(cen):
    """Para o histórico: " · valor informado R$ X (lote R$ Y)", quando a conta não usou o valor do lote."""
    r = next((c["resultado"] for c in cen if c["resultado"].get("valor_calculo")), None)
    return f" · valor informado {brl(r['valor_calculo'])} (lote {brl(r['valor_lote'])})" if r else ""


async def avisar_pedido(o, ped, user):
    onde = f"{o['loteamento_nome']}" + ("" if o.get("simulacao") else f" {o['quadra']}/{o['lote']}")
    desc = f"desconto de {brl(ped['valor'])} ({pct(ped['pct'])}; limite do corretor: {ped['limite']})" if ped.get("valor") else ""
    pede = " e ".join(x for x in (desc, "autorização" if ped.get("criticas") else "") if x)
    await notify("aprovacao.desconto", "Aprovação de desconto" if _so_desconto(ped) else "Autorização de simulação",
                 f"{user['name']} pede {pede} na simulação #{o['numero']} ({onde}). " + "".join(f"{c} " for c in ped.get("criticas") or []) + "Toque para aprovar ou recusar.",
                 user["id"], extra_users=await aprovadores({**o, "desconto_pedido": ped}), gerente=False, link=f"/orcamentos/{o['id']}", chave=f"aprovacao.desconto|{o['id']}|{ped['em']}")


@router.post("/calc")
async def calc(body: CalcIn, user=Depends(require("orcamento.criar"))):
    l, lot = await _lot_and_rules(body.loteamento_id, body.lote_id, body.valor_simulacao)
    from datas_proposta import datas_simulacao
    loteadora = l.get("proprietaria") if l["motor"] in ("reserva_vale", "casas_vale") else None
    res = datas_simulacao(calcular(l["motor"], {**lot, "_loteadora": loteadora}, l["regras"], body.params), body.params, l["regras"], loteadora)
    return sem_divisao(exigir_aprovacao(res, user), user)


class Cenario(BaseModel):
    nome: str = ""
    params: dict = {}
    plano_id: Optional[str] = None


class OrcIn(BaseModel):
    cliente_id: Optional[str] = None
    lead_id: Optional[str] = None
    solicitacao_id: Optional[str] = None
    loteamento_id: str
    lote_id: Optional[str] = None
    valor_simulacao: Optional[float] = None
    cenarios: list[Cenario]
    validade: Optional[str] = None
    cliente_whatsapp: Optional[str] = None
    cliente_email: Optional[str] = None
    atualizar_cadastro: bool = False
    corretor_id: Optional[str] = None  # gestor lançando: corretor responsável (obrigatório; pode ser ele mesmo)


def _e164(v):
    s = (v or "").strip()
    d = re.sub(r"\D", "", s)
    if not d:
        return ""
    if s.startswith("+"):
        return "+" + d
    return "+55" + d if len(d) in (10, 11) else ("+" + d if len(d) > 11 else d)


async def contato_de(cliente_id=None, lead_id=None):
    """WhatsApp (E.164) e e-mail do cadastro do cliente (ou do lead)."""
    p = await db.people.find_one({"id": cliente_id}, {"_id": 0, "whatsapp": 1, "telefone": 1, "email": 1}) if cliente_id else None
    ld = await db.leads.find_one({"id": lead_id}, {"_id": 0, "telefone": 1, "email": 1}) if lead_id and not p else None
    x = p or ld or {}
    return {"whatsapp": _e164(x.get("whatsapp") or x.get("telefone")), "email": (x.get("email") or "").strip()}


@router.get("/orcamento-contato")
async def orcamento_contato(cliente_id: Optional[str] = None, lead_id: Optional[str] = None, user=Depends(require("orcamento.criar"))):
    return await contato_de(cliente_id, lead_id)


async def _contato(body, user, cli_desc=""):
    """Grava WhatsApp/e-mail na simulação; com 'atualizar_cadastro' também no cadastro do cliente (ou lead)."""
    wa, em = _e164(body.cliente_whatsapp), (body.cliente_email or "").strip()
    if wa and len(re.sub(r"\D", "", wa)) < 10:
        raise HTTPException(400, "WhatsApp do cliente inválido (informe DDD e número)")
    if em and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", em):
        raise HTTPException(400, "E-mail do cliente inválido")
    if body.atualizar_cadastro and (body.cliente_id or body.lead_id):
        cad = await contato_de(body.cliente_id, body.lead_id)
        mud = {k: v for k, v in (("whatsapp", wa), ("email", em)) if v and v != cad[k]}
        if mud and body.cliente_id:
            await db.people.update_one({"id": body.cliente_id}, {"$set": mud, "$push": {"historico": {"data": iso(), "tipo": "edicao", "usuario": user["name"],
                                       "descricao": "Contato atualizado pela simulação: " + ", ".join(f"{k} {v}" for k, v in mud.items())}}})
        elif mud:
            await db.leads.update_one({"id": body.lead_id}, {"$set": {("telefone" if k == "whatsapp" else k): v for k, v in mud.items()},
                                      "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Contato atualizado pela simulação"}}})
    return {"cliente_whatsapp": wa, "cliente_email": em}

def _validade(body, l):
    """Validade = ÚLTIMO DIA DO MÊS da emissão (horário de Brasília)."""
    from datetime import datetime, time, timezone
    from zoneinfo import ZoneInfo
    sp = ZoneInfo("America/Sao_Paulo")
    return datetime.combine(fim_do_mes(now().astimezone(sp).date()), time(23, 59, 59), tzinfo=sp).astimezone(timezone.utc)


def _lote_ok_for(lot, user, lancador=None):
    if lot["status"] == "disponivel":
        return True
    r = lot.get("reserva_corretor_id")
    return lot["status"] == "reservado" and r in {user["id"], (lancador or user)["id"]}


class LeadSimIn(BaseModel):
    nome: str
    telefone: str
    loteamento_id: str


@router.post("/orcamentos/lead-whatsapp")
async def lead_do_simulador(body: LeadSimIn, user=Depends(require("orcamento.criar"))):
    """Envio da simulação no WhatsApp com o celular do cliente: o cliente vira lead do próprio corretor
    (mesmas regras do cadastro de lead próprio: duplicidade com outro corretor barra; lead existente ganha nova entrada)."""
    from routes_leads import create_lead, LeadIn
    l = await db.loteamentos.find_one({"id": body.loteamento_id}, {"_id": 0, "id": 1, "parent_id": 1})
    for _ in range(5):  # subdivisão: o produto do lead é o principal
        if not l or not l.get("parent_id"):
            break
        l = await db.loteamentos.find_one({"id": l["parent_id"]}, {"_id": 0, "id": 1, "parent_id": 1})
    if not l:
        raise HTTPException(404, "Empreendimento não encontrado")
    u = {**user, "permissions": [p for p in user["permissions"] if p != "leads.gerenciar"] + ["leads.cadastrar"]}  # sempre lead próprio, nunca roleta
    try:
        r = await create_lead(LeadIn(nome=body.nome, telefone=body.telefone, produto_id=l["id"], observacao="Cadastrado pelo simulador ao enviar a simulação no WhatsApp."), u)
    except HTTPException as e:
        if e.status_code == 409:  # já é lead de outro corretor: o gerente já foi avisado; a simulação segue sem ligar ao lead
            return {"id": None, "reentrada": False}
        raise
    ld = await db.leads.find_one({"id": r["id"]}, {"_id": 0, "corretor_id": 1})
    if not ld or ld.get("corretor_id") != user["id"]:  # só liga a simulação a lead do próprio corretor
        return {"id": None, "reentrada": bool(r.get("reentrada"))}
    return {"id": r["id"], "reentrada": bool(r.get("reentrada"))}


@router.post("/orcamentos")
async def criar_orcamento(body: OrcIn, user=Depends(require("orcamento.criar"))):
    l, lot, sol, dono, cli, cen, pend = await _montar(body, user)
    from corretor_resp import lancado_por
    validade = _validade(body, l)
    doc = {"id": new_id(), "numero": await proximo_numero("orcamentos"), "cliente_id": body.cliente_id, "cliente_nome": cli["nome"],
           "corretor_id": dono["id"], "corretor_name": dono["name"], "loteamento_id": l["id"], **({} if sol else lancado_por(user, dono)),
           "solicitacao_id": body.solicitacao_id, "lead_id": body.lead_id, "montado_por_id": user["id"], "montado_por_nome": user["name"], "loteamento_nome": l["nome"],
           "lote_id": lot["id"], "quadra": lot["quadra"], "lote": lot["lote"], "area": lot.get("area"), "organizacao": l["organizacao"],
           "tabela_id": lot.get("tabela_id"), "cenarios": cen, "regras": l["regras"], "status": "aguardando_desconto" if pend else "valido",
           "simulacao": bool(lot.get("simulacao")), "valor_simulacao": lot["valor_final"] if lot.get("simulacao") else None,
           "historico": hist_autorizado(cen, pend, user), "validade": iso(validade), "created_at": iso(), **({"desconto_pedido": pedido_desconto(cen, user)} if pend else {}), **(await _contato(body, user))}
    await db.orcamentos.insert_one(dict(doc))
    hdesc = f"Simulação #{doc['numero']} — {l['nome']} " + (f"{SIMULACAO_TXT} ({brl(lot['valor_final'])})" if lot.get("simulacao") else f"{l['organizacao']} {lot['quadra']} Lote {lot['lote']}") + valor_informado_txt(cen) + (f" (montado por {user['name']} a pedido de {dono['name']})" if sol else f" (lançado por {user['name']} para {dono['name']})" if dono["id"] != user["id"] else "")
    if body.cliente_id:
        await db.people.update_one({"id": body.cliente_id}, {"$push": {"historico": {"data": iso(), "tipo": "orcamento", "descricao": hdesc, "usuario": user["name"]}}})
    if sol:
        await db.solicitacoes.update_one({"id": sol["id"]}, {"$addToSet": {"orcamento_ids": doc["id"]}, "$set": {"status": "em_elaboracao", "sdr_id": user["id"], "sdr_nome": user["name"]},
                                                             "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Simulação #{doc['numero']} montada (lote {lot['quadra']}/{lot['lote']})"}}})
        if sol.get("lead_id"):
            await db.leads.update_one({"id": sol["lead_id"]}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": hdesc}}})
    elif body.lead_id:
        await db.leads.update_one({"id": body.lead_id}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": hdesc}}})
    await audit(user, "orcamento.criado", "orcamento", doc["id"], {"pede_autorizacao": pend, "criticas": criticas_txt(cen)})
    if pend:
        await avisar_pedido(doc, doc["desconto_pedido"], user)
    return {"id": doc["id"], "numero": doc["numero"], "status": doc["status"]}


@router.put("/orcamentos/{oid}")
async def editar_orcamento(oid: str, body: OrcIn, user=Depends(require("orcamento.criar"))):
    o = await db.orcamentos.find_one({"id": oid, **(await _orc_scope(user))}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Simulação não encontrado")
    if o.get("solicitacao_id"):
        raise HTTPException(400, "Simulação de solicitação não pode ser editado")
    body.solicitacao_id = None
    l, lot, _, dono, cli, cen, pend = await _montar(body, user, o["lote_id"], o.get("corretor_id"))
    from corretor_resp import escolhe
    if not escolhe(user) or not o.get("corretor_id"):  # só o gestor troca o corretor da simulação
        dono = {"id": o.get("corretor_id") or dono["id"], "name": o.get("corretor_name") or dono["name"]}
    validade = _validade(body, l)
    antes = f"{o['loteamento_nome']} " + (f"simulação {brl(o.get('valor_simulacao'))}" if o.get("simulacao") else f"{o['quadra']}/{o['lote']}")
    antes += valor_informado_txt(o["cenarios"])
    depois = f"{l['nome']} " + (f"simulação {brl(lot['valor_final'])}" if lot.get("simulacao") else f"{lot['quadra']}/{lot['lote']}") + valor_informado_txt(cen)
    desc = f"Simulação #{o['numero']} editada por {user['name']}" + (f" ({antes} → {depois})" if antes != depois else "") + (f" · corretor {o.get('corretor_name')} → {dono['name']}" if dono["id"] != o.get("corretor_id") else "")
    hist = {"data": iso(), "usuario": user["name"], "descricao": desc, "anterior": {"loteamento_id": o["loteamento_id"], "lote_id": o["lote_id"], "cliente_id": o.get("cliente_id"),
                                                                                  "cenarios": [{"nome": c["nome"], "params": c["params"], "plano_id": c.get("plano_id")} for c in o["cenarios"]]}}
    upd = {"cliente_id": body.cliente_id, "lead_id": body.lead_id, "cliente_nome": cli["nome"], "loteamento_id": l["id"], "loteamento_nome": l["nome"], "organizacao": l["organizacao"],
           "lote_id": lot["id"], "quadra": lot["quadra"], "lote": lot["lote"], "area": lot.get("area"), "tabela_id": lot.get("tabela_id"), "cenarios": cen, "regras": l["regras"],
           "status": "aguardando_desconto" if pend else "valido", "validade": iso(validade), "updated_at": iso(), "editado_por_nome": user["name"],
           "simulacao": bool(lot.get("simulacao")), "valor_simulacao": lot["valor_final"] if lot.get("simulacao") else None, **(await _contato(body, user)),
           "corretor_id": dono["id"], "corretor_name": dono["name"],
           "desconto_pedido": pedido_desconto(cen, user) if pend else None, "desconto_decisao": None}  # condições novas: a decisão anterior não vale mais
    await db.orcamentos.update_one({"id": oid}, {"$set": upd, "$push": {"historico": {"$each": [hist, *hist_autorizado(cen, pend, user)]}}})
    if body.cliente_id:
        await db.people.update_one({"id": body.cliente_id}, {"$push": {"historico": {"data": iso(), "tipo": "orcamento", "descricao": desc, "usuario": user["name"]}}})
    await audit(user, "orcamento.editado", "orcamento", oid, {"numero": o["numero"], "antes": antes, "depois": depois, "pede_autorizacao": pend, "criticas": criticas_txt(cen)})
    if pend:
        await avisar_pedido({**o, **upd}, upd["desconto_pedido"], user)
    return {"id": oid, "numero": o["numero"], "status": upd["status"]}


async def _montar(body, user, lote_atual=None, corretor_atual=None, obrigatorio=True):
    l, lot = await _lot_and_rules(body.loteamento_id, body.lote_id, body.valor_simulacao)
    sol, dono = None, user
    if body.solicitacao_id and lot.get("simulacao"):
        raise HTTPException(400, "Simulação de solicitação precisa de um lote da solicitação")
    if body.solicitacao_id:
        from routes_sdr import get_sol
        sol = await get_sol(body.solicitacao_id, user, atender=True)
        if lot["id"] not in sol["lote_ids"]:
            raise HTTPException(400, "Lote não faz parte da solicitação")
        dono = {"id": sol["corretor_id"], "name": sol["corretor_nome"], "role": "CORRETOR"}
        body.cliente_id = sol.get("cliente_id")
    else:
        from corretor_resp import resolver
        dono = await resolver(user, body.corretor_id, corretor_atual, obrigatorio)
    if not lot.get("simulacao") and lot["id"] != lote_atual and not _lote_ok_for(lot, dono, None if sol else user):
        raise HTTPException(400, "Lote não está disponível nem reservado " + ("pelo corretor" if sol else "por você"))
    ld = None
    if body.cliente_id and not sol:
        body.lead_id = None
    if sol:
        body.lead_id = sol.get("lead_id")
    elif body.lead_id and not body.cliente_id:
        ld = await db.leads.find_one({"id": body.lead_id, **(await _lead_busca_scope(user))}, {"_id": 0, "nome": 1, "cliente_id": 1})
        if not ld:
            raise HTTPException(400, "Lead não encontrado")
        body.cliente_id = ld.get("cliente_id")
    if ld and not body.cliente_id:
        cli = {"nome": ld["nome"], "data_nascimento": None}
    elif sol and not body.cliente_id:
        cli = {"nome": sol["cliente_nome"], "data_nascimento": None}
    elif not body.cliente_id:  # simulação sem cliente nem lead: o nome é opcional
        cli = {"nome": None, "data_nascimento": None}
    else:
        cli = await db.people.find_one({"id": body.cliente_id, **({} if sol else await _pessoa_scope(user))}, {"_id": 0, "nome": 1, "data_nascimento": 1})
    if not cli:
        raise HTTPException(400, "Cliente não encontrado")
    if not body.cenarios or len(body.cenarios) > 4:
        raise HTTPException(400, "Informe de 1 a 4 cenários (limite de 4 cenários por simulação)")
    chaves = [json.dumps({"p": {k: v for k, v in sorted(c.params.items()) if k != "_nome_auto" and v not in ("", None)}, "pl": c.plano_id}, sort_keys=True, default=str) for c in body.cenarios]
    if len(set(chaves)) < len(chaves):
        raise HTTPException(400, "Este cenário já existe — dois cenários com as mesmas condições")
    cen = []
    pend = False
    for c in body.cenarios:
        params = dict(c.params)
        if l["motor"] == "unique" and c.plano_id:
            params["plano_id"] = c.plano_id
        params.setdefault("cliente_nascimento", cli.get("data_nascimento"))
        from datas_proposta import datas_simulacao
        loteadora = l.get("proprietaria") if l["motor"] in ("reserva_vale", "casas_vale") else None
        res = exigir_aprovacao(datas_simulacao(calcular(l["motor"], {**lot, "_loteadora": loteadora}, l["regras"], params), params, l["regras"], loteadora), user)
        if res["erros"]:
            raise HTTPException(400, f"{c.nome or 'Cenário'}: " + " ".join(res["erros"]))
        pend = pend or res["desconto_requer_aprovacao"]
        cen.append({"nome": nome_cen_limpo({"nome": c.nome, "params": params}), "params": params, "plano_id": c.plano_id, "resultado": res})
    return l, lot, sol, dono, cli, cen, pend




async def _orc_scope(user, com_excluidos=False):
    """Simulações que o usuário enxerga. Excluídos automaticamente (vencidos há 5 dias ou que viraram venda — orc_limpeza) ficam de fora."""
    base = {} if com_excluidos else {"excluido": {"$ne": True}}
    ids = await visible_owner_ids(user)
    if ids is None:
        return base
    return {**base, "$or": [{"corretor_id": {"$in": ids}}, {"montado_por_id": user["id"]}]}


def sem_divisao(res, user):
    if "comissao.ver" in user["permissions"] or not res:
        return res
    for c in (res.get("composicoes") or {}).values():
        for lado in ("loteadora", "imobiliaria"):
            for it in (c.get(lado) or {}).get("itens", []):
                it.pop("divisao", None)
    for pt in (res.get("entrada") or {}).get("partes", []):
        pt.pop("divisao", None)
    ((res.get("entrada") or {}).get("quadro") or {}).get("imobiliaria", {}).pop("divisao_interna", None)
    return res


@router.get("/orcamentos")
async def list_orc(user=Depends(require("orcamento.criar"))):
    items = await db.orcamentos.find(await _orc_scope(user), {"_id": 0, "cenarios.resultado.memoria": 0, "regras": 0}).sort("created_at", -1).to_list(1000)
    cur = {l["id"]: l.get("tabela_id") for l in await db.lots.find({"id": {"$in": [i["lote_id"] for i in items]}}, {"_id": 0, "id": 1, "tabela_id": 1}).to_list(5000)}
    for i in items:
        i["tabela_mudou"] = cur.get(i["lote_id"]) != i.get("tabela_id")
        i["vencido"] = i["validade"] < iso()
        for c in i.get("cenarios") or []:
            c["nome"] = nome_cen_limpo(c)
    from routes_crm import status_envio
    st = await status_envio([i["id"] for i in items])
    for i in items:
        i["envio"] = st.get(i["id"])
    return items


@router.get("/orcamentos/{oid}")
async def get_orc(oid: str, user=Depends(require("orcamento.criar"))):
    o = await db.orcamentos.find_one({"id": oid, **(await _orc_scope(user))}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Simulação não encontrado")
    lot = await db.lots.find_one({"id": o["lote_id"]}, {"_id": 0, "tabela_id": 1}) if o.get("lote_id") else None
    o["tabela_mudou"] = bool(o.get("lote_id")) and (lot or {}).get("tabela_id") != o.get("tabela_id")
    o["vencido"] = o["validade"] < iso()
    o["corretor_guerra"] = await nome_guerra(o.get("corretor_id"), o.get("corretor_name"))
    for c in o["cenarios"]:
        sem_divisao(c.get("resultado"), user)
        c["nome"] = nome_cen_limpo(c)
    o["pdf_nome"] = nome_pdf_comp(o)
    from routes_crm import status_envio
    o["envio_status"] = (await status_envio([oid])).get(oid)
    if (o.get("cliente_id") or o.get("lead_id")) and not (o.get("cliente_whatsapp") and o.get("cliente_email")):  # simulação antiga: completa pelo cadastro
        cad = await contato_de(o.get("cliente_id"), o.get("lead_id"))
        novo = {f"cliente_{k}": v for k, v in cad.items() if v and not o.get(f"cliente_{k}")}
        if novo:
            await db.orcamentos.update_one({"id": oid}, {"$set": novo})
            o.update(novo)
    ult = await db.orc_links.find_one({"orcamento_id": oid, "canal": "whatsapp", "destino": {"$nin": [None, ""]}}, {"_id": 0, "destino": 1}, sort=[("created_at", -1)])
    tel = (ult or {}).get("destino") or o.get("cliente_whatsapp")
    if not tel:
        ld = await db.leads.find_one({"id": o["lead_id"]}, {"_id": 0, "telefone": 1}) if o.get("lead_id") else None
        p = await db.people.find_one({"id": o["cliente_id"]}, {"_id": 0, "whatsapp": 1, "telefone": 1}) if o.get("cliente_id") else None
        tel = (p or {}).get("whatsapp") or (p or {}).get("telefone") or (ld or {}).get("telefone")
    o["reenvio_telefone"] = tel
    return o


class AssociarIn(BaseModel):
    cliente_id: Optional[str] = None
    lead_id: Optional[str] = None


@router.post("/orcamentos/{oid}/cliente")
async def associar_cliente(oid: str, body: AssociarIn, user=Depends(require("orcamento.criar"))):
    """Simulação salva sem cliente: o corretor associa depois a um cliente ou lead (sem refazer o cálculo)."""
    o = await db.orcamentos.find_one({"id": oid, **(await _orc_scope(user))}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Simulação não encontrada")
    if o.get("cliente_id") or o.get("lead_id") or o.get("solicitacao_id"):
        raise HTTPException(400, "Esta simulação já tem cliente. Para trocar, use Editar.")
    if not body.cliente_id and not body.lead_id:
        raise HTTPException(400, "Escolha o cliente ou o lead")
    cid, lid = body.cliente_id, None if body.cliente_id else body.lead_id
    if lid:
        ld = await db.leads.find_one({"id": lid, **(await _lead_busca_scope(user))}, {"_id": 0, "nome": 1, "cliente_id": 1})
        if not ld:
            raise HTTPException(400, "Lead não encontrado")
        cid = ld.get("cliente_id")
        nome = ld["nome"]
    if cid:
        p = await db.people.find_one({"id": cid, **(await _pessoa_scope(user))}, {"_id": 0, "nome": 1})
        if not p:
            raise HTTPException(400, "Cliente não encontrado")
        nome = p["nome"]
    cad = await contato_de(cid, lid)
    desc = f"Simulação #{o['numero']} associada a {nome} por {user['name']}"
    upd = {"cliente_id": cid, "lead_id": lid, "cliente_nome": nome, "updated_at": iso(),
           **{f"cliente_{k}": v for k, v in cad.items() if v and not o.get(f"cliente_{k}")}}
    await db.orcamentos.update_one({"id": oid}, {"$set": upd, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    if cid:
        await db.people.update_one({"id": cid}, {"$push": {"historico": {"data": iso(), "tipo": "orcamento", "descricao": desc, "usuario": user["name"]}}})
    if lid:
        await db.leads.update_one({"id": lid}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    return {"ok": True, "cliente_nome": nome}


class DecisaoIn(BaseModel):
    aprovar: bool
    motivo: str = ""
    prazo_min: Optional[float] = None


@router.post("/orcamentos/{oid}/desconto")
async def decidir_desconto(oid: str, body: DecisaoIn, user=Depends(require_any("orcamento.autorizar", "desconto.aprovar"))):
    o = await db.orcamentos.find_one({"id": oid, "status": "aguardando_desconto", **(await _orc_scope(user))}, {"_id": 0})
    if not o:
        raise HTTPException(404, "Solicitação não encontrada")
    if not decide_pedido(o, user):
        raise HTTPException(403, "Seu perfil não tem a função de autorizar simulação fora das regras")
    st = "valido" if body.aprovar else "desconto_recusado"
    ped = o.get("desconto_pedido") or {}
    txt = "aprovado" if body.aprovar else "recusado"
    val = f" de {brl(ped['valor'])} ({pct(ped['pct'])})" if ped.get("valor") else ""
    crit = " ".join(ped.get("criticas") or [])
    oque = f"desconto{val} {txt}" if _so_desconto(ped) else f"pedido de autorização {txt}" + (f" (com desconto{val})" if val else "")
    desc = f"{oque[:1].upper()}{oque[1:]} por {user['name']}" + (f": {crit}" if crit else "")
    r = await db.orcamentos.update_one({"id": oid, "status": "aguardando_desconto", "desconto_pedido.em": ped.get("em")}, {
        "$set": {"status": st, "desconto_decisao": {"aprovado": body.aprovar, "por": user["name"], "em": iso(), "motivo": body.motivo}},
        "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": desc}}})
    if not r.modified_count:  # o corretor mudou a simulação enquanto o gerente decidia
        raise HTTPException(409, "A simulação mudou enquanto você decidia. Abra de novo e confira o pedido.")
    await audit(user, "desconto." + ("aprovado" if body.aprovar else "recusado"), "orcamento", oid, {"motivo": body.motivo, "criticas": ped.get("criticas") or []})
    corrigir = "Edite com um desconto menor para continuar." if _so_desconto(ped) else "Edite a simulação para continuar."
    await notify("aprovacao.desconto", f"Desconto {txt}" if _so_desconto(ped) else f"Autorização {'aprovada' if body.aprovar else 'recusada'}",
                 f"Simulação #{o['numero']}: {oque} por {user['name']}. " + ("Já pode copiar, baixar ou enviar ao cliente." if body.aprovar else corrigir),
                 extra_users=list({x for x in (o["corretor_id"], o.get("montado_por_id")) if x}), link=f"/orcamentos/{oid}", chave=f"aprovacao.desconto|{oid}|{txt}|{iso()}")
    return {"ok": True}


_PDF_STOP = {"residencial", "horizontal", "condominio", "club", "residence", "one", "loteamento"}


def _slug(s, keep_small=False):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", s) if p]
    return "".join(p[:1].upper() + p[1:].lower() for p in parts if keep_small or p.lower() not in _PDF_STOP or len(parts) == 1)


def nome_pdf_orc(o):
    """Orcamento_{EMPREENDIMENTO}_Q{QUADRA}_L{LOTE}_{PRIMEIRO_NOME}_{DD-MM-AAAA}.pdf (Unique: C{conjunto}; imóvel de terceiros: código)."""
    from zoneinfo import ZoneInfo
    try:
        dt = datetime.fromisoformat(o["created_at"]).astimezone(ZoneInfo("America/Sao_Paulo"))
    except Exception:
        dt = datetime.now(ZoneInfo("America/Sao_Paulo"))
    cli = _slug(((o.get("cliente_nome") or "Cliente").split() or ["Cliente"])[0], True) or "Cliente"
    pad = lambda v: (str(v).zfill(2) if str(v).isdigit() else re.sub(r"[^A-Za-z0-9]", "", str(v)).upper())  # noqa: E731
    if o.get("imovel_codigo"):
        meio = _slug(o["imovel_codigo"], True)
    elif o.get("simulacao"):
        meio = f"{_slug(o.get('loteamento_nome')) or 'Empreendimento'}_SIMULACAO"
    else:
        org = (o.get("organizacao") or "Quadra").strip()[:1].upper() or "Q"
        meio = f"{_slug(o.get('loteamento_nome')) or _slug(o.get('loteamento_nome'), True) or 'Empreendimento'}_{org}{pad(o.get('quadra'))}_L{pad(o.get('lote'))}"
    return f"Orcamento_{meio}_{cli}_{dt.strftime('%d-%m-%Y')}.pdf"


_RE_IMOB_NOME = re.compile(r"\s*-\s*IMOB\s+[\d.,]+%")


def nome_cen_limpo(c):
    """Nome automático do cenário sem o % da imobiliária ("IMOB 5%"), também nas simulações salvas antes da regra."""
    nome = c.get("nome") or ""
    return _RE_IMOB_NOME.sub("", nome) if (c.get("params") or {}).get("_nome_auto") else nome


def _nome_cen(o, c):
    return (c.get("nome") or "").split(" - ")[0] if (c.get("params") or {}).get("_nome_auto") else (c.get("nome") or "")


def nome_pdf_comp(o):
    """Vários cenários: "Simulação - QD 05 LT 42 x QD 02 LT 45.pdf"; mesmo lote: "Simulação - QD 05 LT 42 - 3 cenários.pdf"."""
    if len(o["cenarios"]) < 2:
        return nome_pdf_orc(o)
    bases = list(dict.fromkeys(_nome_cen(o, c) or "Cenário" for c in o["cenarios"]))
    nome = f"Simulação - {bases[0]} - {len(o['cenarios'])} cenários" if len(bases) == 1 else "Simulação - " + " x ".join(bases)
    return re.sub(r'[\\/:*?"<>|]', "", nome)[:150] + ".pdf"


def pdf_headers(o):
    from urllib.parse import quote
    nm = nome_pdf_comp(o)
    import unicodedata
    ascii_nm = unicodedata.normalize("NFKD", nm).encode("ascii", "ignore").decode() or "Orcamento.pdf"
    return {"Content-Disposition": f"inline; filename=\"{ascii_nm}\"; filename*=UTF-8''{quote(nm)}", "Access-Control-Expose-Headers": "Content-Disposition"}


D_ = "—"


def _simples(o, c, comp=False):
    """Linhas da simulação impressa/PDF/enviada (layout simplificado): só valores ao cliente; parcelas com o total pago (loteadora + imobiliária)."""
    r = c["resultado"]
    dt = r.get("desconto_total") or 0
    q = r["entrada"].get("quadro") or {}
    ps = q.get("parcelas") or {}
    if ps.get("ato"):
        ato = (ps["ato"]["total"], ps["ato"]["vencimento"])
        lista = [(d["total"], d["vencimento"]) for d in ps.get("lista") or []]
    else:
        grupos = {}
        for pt in r["entrada"].get("partes") or []:
            for x in pt.get("parcelas") or []:
                grupos[x["vencimento"]] = grupos.get(x["vencimento"], 0) + x["valor"]
        ordem = sorted(grupos.items(), key=lambda kv: parse_date(kv[0]) or date.max)
        ato = (ordem[0][1], ordem[0][0]) if ordem else None
        lista = [(v, k) for k, v in ordem[1:]]
    pl = next((x for x in r.get("planos") or [] if x["id"] == c.get("plano_id")), (r.get("planos") or [None])[0]) or {}
    tipo = lambda d: "pf" if re.search(r"plano f", d, re.I) else "ent" if re.search(r"^entrada", d, re.I) else "anu" if re.search(r"anua|interm|semest|chaves|única", d, re.I) else "men"  # noqa: E731
    ser = {"pf": [], "ent": [], "anu": [], "men": []}
    for x in pl.get("series") or []:
        ser[tipo(x.get("descricao") or "")].append(x)
    for x in ser["ent"]:
        lista += [(x["valor"], x.get("inicio") or "")] * int(x["qtd"])
    fs = lambda xs, rot=False: "<br/>".join(f"{x['qtd']} × {brl(x['valor'])}" + (f" ({sem_correcao(x['descricao'])})" if rot else "") + (f" – 1º venc. {x['inicio']}" if x.get("inicio") else "") for x in xs) or D_  # noqa: E731
    if lista:
        vals = {round(v, 2) for v, _ in lista}
        pe = (f"{len(lista)} × {brl(lista[0][0])}" if len(vals) == 1 else f"{len(lista)} parcelas: " + ", ".join(brl(v) for v, _ in lista)) + "<br/>Vencimentos: " + ", ".join(d for _, d in lista if d)
    else:
        pe = D_
    ent_tot = ps.get("total_entrada") or ((ato[0] if ato else 0) + sum(v for v, _ in lista)) or r["entrada"].get("total")
    return [("VALOR DO LOTE", brl(r.get("valor_base") or r.get("valor_tabela") or (r["valor_final"] + dt)), None),
            ("VALOR DO DESCONTO", brl(dt) if dt else D_, None),
            ("VALOR DO LOTE COM DESCONTO", brl(r["valor_final"]), None),
            ("PLANO DE PARCELAMENTO (ENTRADA)", None, "sec"),
            ("Ato/sinal", f"{brl(ato[0])} – {ato[1]}" if ato else D_, None),
            ("Parcelas da entrada", pe, "opc"),
            ("Total da entrada", brl(ent_tot), "tot"),
            *_plano_ordem(ser, pl, fs, comp),
            ("Índice de correção", r.get("indice") or (pl.get("projecao") or {}).get("indice") or D_, None)]


def periodos_plano(ser, pl):
    """(N meses do Plano Fácil, total de meses do plano) – a partir do plano da simulação."""
    n = sum(int(x.get("qtd") or 0) for x in ser["pf"])
    tot = int(pl.get("prazo") or pl.get("meses") or 0) or (n + max([int(x.get("qtd") or 0) for x in ser["men"]] or [0]))
    return n, max(tot, n)


def _plano_ordem(ser, pl, fs, comp=False):
    """Exibição: PLANO FÁCIL antes do FINANCIAMENTO (valores/datas iguais). comp=True: linhas fixas para o comparativo."""
    n, tot = periodos_plano(ser, pl)
    if comp:
        return [("PLANO FÁCIL – Parcelas fixas", None, "sec"), ("Plano Fácil", ("<br/>".join(f"{x['qtd']} × {brl(x['valor'])}" for x in ser["pf"]) + f"<br/>(1 a {n} meses)") if n else D_, "opc"),
                ("FINANCIAMENTO", None, "sec"), ("Parcelas mensais", fs(ser["men"]) + (f"<br/>({n + 1} a {tot} meses)" if n else ""), None), ("Anuais / intermediárias", fs(ser["anu"], True), "opc")]
    pf = [(f"PLANO FÁCIL (1 a {n} meses) – Parcelas fixas", None, "sec"), ("Plano Fácil", "<br/>".join(f"{x['qtd']} × {brl(x['valor'])}" for x in ser["pf"]), "opc")] if n else []
    fin = [(f"FINANCIAMENTO ({n + 1} a {tot} meses)" if n else "PLANO DE FINANCIAMENTO", None, "sec"), ("Parcelas mensais", fs(ser["men"]), None), ("Anuais / intermediárias", fs(ser["anu"], True), "opc")]
    return pf + fin


def _data_br(s):
    """Data no horário de Brasília (validade gravada em UTC)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    try:
        return datetime.fromisoformat(s).astimezone(ZoneInfo("America/Sao_Paulo")).date()
    except (TypeError, ValueError):
        return parse_date(s)


def fim_do_mes(d):
    import calendar
    return d.replace(day=calendar.monthrange(d.year, d.month)[1])


def _cab_cor(o):
    return (o.get("corretor_guerra") or o.get("corretor_name") or "") + (f" · {o['corretor_contato']}" if o.get("corretor_contato") else "")


def _tam_lote(a):
    """Tamanho do lote ao lado do número na simulação impressa: " (360 m²)", " (412,5 m²)"; vazio sem área cadastrada."""
    try:
        v = float(str(a).replace(",", ".")) if a not in (None, "") else 0
    except (TypeError, ValueError):
        return f" ({a} m²)"
    if v <= 0:
        return ""
    t = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f" ({t[:-3] if t.endswith(',00') else t.rstrip('0')} m²)"


def _orc_pdf(o, company):
    if len(o.get("cenarios") or []) > 1:
        return _orc_pdf_comp(o, company)
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36, title=nome_pdf_orc(o)[:-4], author=_tit(company.get("nome_fantasia") or company.get("razao_social") or "LUH Imóveis"))
    ss = getSampleStyleSheet()
    green = colors.HexColor("#0D5C3A")
    h = ParagraphStyle("h", parent=ss["Title"], textColor=green, fontSize=16, alignment=0)
    small = ParagraphStyle("s", parent=ss["Normal"], fontSize=8, textColor=colors.HexColor("#475569"))
    n = ss["Normal"]
    cel = ParagraphStyle("c", parent=n, fontSize=9, leading=12)
    el = []
    if company.get("_logo"):
        from reportlab.platypus import Image
        try:
            el.append(Image(io.BytesIO(company["_logo"]), width=110, height=40, kind="proportional"))
        except Exception:
            pass
    el += [Paragraph(f"{company.get('nome_fantasia') or company.get('razao_social') or 'LUH IMÓVEIS'} — " + (f"Simulação nº {o['numero']}" if o.get("numero") else "Simulação (prévia, não salva)"), h),
          Paragraph(f"{o['loteamento_nome']} · <b>{SIMULACAO_TXT}</b> · Valor informado {brl(o.get('valor_simulacao'))}" if o.get("simulacao") else f"<font size=\"{n.fontSize + 2}\"><b>{o['loteamento_nome']} · {o['organizacao']} {o['quadra']} · Lote {o['lote']}{_tam_lote(o.get('area'))}{(' · ' + o['endereco_lote']) if o.get('endereco_lote') else ''}</b></font>", ParagraphStyle("lt", parent=n, leading=n.fontSize + 5)),
          Paragraph((f"Cliente: <b>{o['cliente_nome']}</b> · " if o.get('cliente_nome') else "") + f"Corretor: {_cab_cor(o)} · Emitido em {fmt_d(parse_date(o['created_at']))} · Válido até {fmt_d(_data_br(o['validade']))}", n),
          Spacer(1, 10)]
    from calc import _sem_taxa
    for c in o["cenarios"]:
        _sem_taxa(c["resultado"])
        if c.get("nome"):
            el.append(Paragraph(f"<b>{nome_cen_limpo(c)}</b>", n))
        rows, st = [], [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
        for rot, val, k in _simples(o, c):
            if k == "opc" and val == D_:
                continue
            if k == "sec":
                st += [("SPAN", (0, len(rows)), (1, len(rows))), ("BACKGROUND", (0, len(rows)), (1, len(rows)), green)]
                rows.append([Paragraph(f"<font color=\"white\"><b>{rot}</b></font>", cel), ""])
                continue
            b = rot.isupper() or k == "tot"
            rows.append([Paragraph(f"<b>{rot}</b>" if b else rot, cel), Paragraph(f"<b>{val}</b>" if b else val, cel)])
        t = Table(rows, colWidths=[190, 330]); t.setStyle(TableStyle(st)); el += [Spacer(1, 4), t, Spacer(1, 12)]
    if o.get("simulacao"):
        el.append(Paragraph("Simulação calculada sobre o valor informado, sem lote definido. Para proposta ou reserva é preciso escolher o lote no espelho (o cálculo é refeito com o valor da tabela).", small))
    el.append(Paragraph("Valores sujeitos à disponibilidade do lote e à tabela vigente.", small))
    doc.build(el)
    return buf.getvalue()


def _orc_pdf_comp(o, company):
    """Comparativo: paisagem, uma coluna por cenário (até 4), mesmas linhas da simulação simplificada; o que muda em negrito; "—" quando não se aplica."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image
    from calc import _sem_taxa
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=28, rightMargin=28, topMargin=28, bottomMargin=28, title=nome_pdf_comp(o)[:-4], author=_tit(company.get("nome_fantasia") or company.get("razao_social") or "LUH Imóveis"))
    ss = getSampleStyleSheet()
    green = colors.HexColor("#0D5C3A")
    h = ParagraphStyle("h", parent=ss["Title"], textColor=green, fontSize=15, alignment=0)
    small = ParagraphStyle("s", parent=ss["Normal"], fontSize=8, textColor=colors.HexColor("#475569"))
    cel = ParagraphStyle("c", parent=ss["Normal"], fontSize=7.5, leading=9.5)
    el = []
    if company.get("_logo"):
        try:
            el.append(Image(io.BytesIO(company["_logo"]), width=110, height=40, kind="proportional"))
        except Exception:
            pass
    el += [Paragraph(f"{company.get('nome_fantasia') or company.get('razao_social') or 'LUH IMÓVEIS'} — " + (f"Simulação nº {o['numero']}" if o.get("numero") else "Simulação (prévia, não salva)") + f" · {len(o['cenarios'])} cenários", h),
           Paragraph((f"Cliente: <b>{o['cliente_nome']}</b> · " if o.get('cliente_nome') else "") + f"Corretor: {_cab_cor(o)} · Emitido em {fmt_d(parse_date(o['created_at']))} · Válido até {fmt_d(_data_br(o['validade']))}", ss["Normal"]), Spacer(1, 8)]
    ident, cols = [], []
    for c in o["cenarios"]:
        _sem_taxa(c["resultado"])
        lo = c.get("_lote") or o
        ident.append([lo.get("loteamento_nome") or D_, "Simulação por valor" if o.get("simulacao") else f"{lo.get('organizacao') or 'Quadra'} {lo.get('quadra')} · Lote {lo.get('lote')}{_tam_lote(lo.get('area'))}" + (f" · {lo['endereco_lote']}" if lo.get("endereco_lote") else "")])
        cols.append(_simples(o, c, True))
    head = [""] + [Paragraph(f"<b>Cenário {i + 1}</b><br/>{nome_cen_limpo(c)}", ParagraphStyle("hh", parent=cel, textColor=colors.white)) for i, c in enumerate(o["cenarios"])]
    rows, st = [head], [("BACKGROUND", (0, 0), (-1, 0), green), ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    big = lambda v: Paragraph(f"<font size=\"{cel.fontSize + 2}\"><b>{v}</b></font>", ParagraphStyle("ltc", parent=cel, leading=cel.fontSize + 5))  # noqa: E731
    for k, rot in enumerate(("Produto", "Quadra/Conjunto e lote")):  # endereço do lote em destaque (negrito, 2 pontos maior)
        rows.append([big(rot)] + [big(x[k]) for x in ident])
    for i, (rot, _, tipo) in enumerate(cols[0]):
        vals = [col[i][1] for col in cols]
        if tipo == "sec":
            if i + 1 < len(cols[0]) and cols[0][i + 1][2] == "opc" and all(col[i + 1][1] == D_ for col in cols):
                continue
            st += [("SPAN", (0, len(rows)), (-1, len(rows))), ("BACKGROUND", (0, len(rows)), (-1, len(rows)), colors.HexColor("#E2E8F0"))]
            rows.append([Paragraph(f"<b>{rot}</b>", cel)] + [""] * len(cols))
            continue
        if tipo == "opc" and all(v == D_ for v in vals):
            continue
        muda = len(set(vals)) > 1
        rows.append([Paragraph(f"<b>{rot}</b>", cel)] + [Paragraph(f"<b>{v}</b>" if muda and v != D_ else v, cel) for v in vals])
    w = (landscape(A4)[0] - 56 - 150) / len(cols)
    t = Table(rows, colWidths=[150] + [w] * len(cols), repeatRows=1)
    t.setStyle(TableStyle(st))
    el += [t, Spacer(1, 8), Paragraph("Em negrito: o que muda entre os cenários. \"—\" = não se aplica.", small)]
    if o.get("simulacao"):
        el.append(Paragraph("Simulação calculada sobre o valor informado, sem lote definido. Para proposta ou reserva é preciso escolher o lote no espelho.", small))
    el.append(Paragraph("Valores sujeitos à disponibilidade do lote e à tabela vigente.", small))
    doc.build(el)
    return buf.getvalue()


async def cor_pdf(o):
    """Cabeçalho: nome de guerra do corretor com contato."""
    o["corretor_guerra"] = await nome_guerra(o.get("corretor_id"), o.get("corretor_name"))
    u = await db.users.find_one({"id": o.get("corretor_id")}, {"_id": 0, "phone": 1, "email": 1}) if o.get("corretor_id") else None
    d = re.sub(r"\D", "", (u or {}).get("phone") or "")
    d = d[2:] if d.startswith("55") and len(d) in (12, 13) else d
    o["corretor_contato"] = (f"({d[:2]}) {d[2:-4]}-{d[-4:]}" if len(d) in (10, 11) else (u or {}).get("email") or "")


async def _company():
    company = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    if company.get("logo_id"):
        from core import read_file
        try:
            _b = (await read_file(company["logo_id"]))[1]
            if not _b[:200].lstrip().startswith((b"<svg", b"<?xml")):
                company["_logo"] = _b
        except Exception:
            pass
    return company


@router.post("/orcamentos/preview/pdf")
async def orc_preview_pdf(body: OrcIn, user=Depends(require("orcamento.criar"))):
    l, lot, sol, dono, cli, cen, pend = await _montar(body, user, obrigatorio=False)
    if pend:
        raise HTTPException(403, "Simulação fora das regras do produto: peça a autorização do gerente para baixar ou imprimir.")
    for c in cen:
        sem_divisao(c["resultado"], {"permissions": []})
    o = {"numero": None, "loteamento_nome": l["nome"], "organizacao": l["organizacao"], "quadra": lot["quadra"], "lote": lot["lote"], "area": lot.get("area"),
         "simulacao": bool(lot.get("simulacao")), "valor_simulacao": lot["valor_final"] if lot.get("simulacao") else None,
         "cliente_nome": cli["nome"], "corretor_name": dono["name"], "corretor_id": dono["id"], "created_at": iso(), "validade": iso(_validade(body, l)), "cenarios": cen}
    await cor_pdf(o)
    pdf = await asyncio.to_thread(_orc_pdf, o, await _company())
    return Response(pdf, media_type="application/pdf", headers=pdf_headers(o))


@router.get("/orcamentos/{oid}/pdf")
async def orc_pdf(oid: str, cenarios: Optional[str] = None, user=Depends(require("orcamento.criar"))):
    o = await get_orc(oid, user)
    exigir_liberada(o, user)
    if cenarios:
        idx = {int(x) for x in cenarios.split(",") if x.strip().isdigit()}
        o["cenarios"] = [c for i, c in enumerate(o["cenarios"]) if i in idx] or o["cenarios"]
    for c in o["cenarios"]:
        sem_divisao(c.get("resultado"), {"permissions": []})
    company = await _company()
    await cor_pdf(o)
    pdf = await asyncio.to_thread(_orc_pdf, o, company)
    return Response(pdf, media_type="application/pdf", headers=pdf_headers(o))


@router.get("/public/orcamentos/{token}/pdf")
async def orc_pdf_publico(token: str):
    o = await db.orcamentos.find_one({"public_token": token, "excluido": {"$ne": True}}, {"_id": 0}) if token else None
    if not o:
        raise HTTPException(404, "Simulação não encontrado")
    exigir_liberada(o)
    company = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    await cor_pdf(o)
    pdf = await asyncio.to_thread(_orc_pdf, o, company)
    return Response(pdf, media_type="application/pdf", headers=pdf_headers(o))


# ---------------- RESERVAS ----------------
class ReservaIn(BaseModel):
    lote_id: str
    cliente_id: Optional[str] = None
    observacao: str = ""
    justificativa: str = ""
    corretor_id: Optional[str] = None  # gestor lançando: corretor responsável (obrigatório; pode ser ele mesmo)


def _aviso_min(l, com):
    return float(l["regras"].get(f"aviso_reserva_{'com' if com else 'sem'}_cliente_min") or (30 if com else 10))


def _prazo_horas_min(l, com):
    return float(l["regras"].get(f"prazo_reserva_{'com' if com else 'sem'}_cliente_min") or (120 if com else 30))


def _hoje_br():
    from zoneinfo import ZoneInfo
    return now().astimezone(ZoneInfo("America/Sao_Paulo")).date().isoformat()


def _dia_lancamento(l):
    return _hoje_br() in [str(d).strip()[:10] for d in (l["regras"].get("datas_lancamento") or [])]


def _modo_dias(l):
    """Prazo em dias vale fora dos dias de lançamento. Loteamento sem o atributo segue no prazo em horas."""
    return "prazo_reserva_dias" in l["regras"] and not _dia_lancamento(l)


def _prazo_min(l, com):
    """Prazo da reserva em minutos; None = ilimitado. Dia de lançamento: prazo em horas (com/sem cliente), com prioridade."""
    if not _modo_dias(l):
        return _prazo_horas_min(l, com)
    d = float(l["regras"].get("prazo_reserva_dias") or 0)
    return d * 1440 if d > 0 else None


def _vence(pm, base=None):
    return None if pm is None else iso((base or now()) + timedelta(minutes=pm))


def _fmt_min(m):
    if m is None:
        return "ilimitado"
    m = int(round(m))
    if m >= 1440 and m % 1440 == 0:
        return f"{m // 1440} dia" + ("s" if m // 1440 > 1 else "")
    return f"{m} min" if m < 60 else f"{m // 60}h" + (f"{m % 60:02d}" if m % 60 else "")


async def _lot_hist(lote_id, acao, user, extra=""):
    await db.lots.update_one({"id": lote_id}, {"$push": {"historico": _hist(acao, user, extra)}})


async def _limite(user, l):
    g = await db.settings.find_one({"id": "general"}, {"_id": 0}) or {}
    lim = int(l["regras"].get("limite_reservas") or 0) or int(g.get("limite_reservas_geral") or 3)
    q = {"corretor_id": user["id"], "status": {"$in": ["ativa", "pendente"]}, "tipo": {"$in": ["simples", "extra", "renovacao"]}}
    if l["regras"].get("limite_reservas"):
        q["loteamento_id"] = l["id"]
    return lim, await db.reservas.count_documents(q)


def _hist(acao, user, extra=""):
    return {"data": iso(), "acao": acao, "usuario": user["name"] if user else "Sistema", "obs": extra}


@router.post("/reservas")
async def reservar(body: ReservaIn, user=Depends(require("reserva.criar"))):
    lot = await db.lots.find_one({"id": body.lote_id}, {"_id": 0})
    if not lot:
        raise HTTPException(404, "Lote não encontrado")
    if lot["status"] != "disponivel" or lot.get("saiu_tabela"):
        raise HTTPException(400, "Lote não está disponível")
    l = await get_lot(lot["loteamento_id"])
    from corretor_resp import resolver, lancado_por
    dono = await resolver(user, body.corretor_id)
    para = f" para {dono['name']}" if dono["id"] != user["id"] else ""
    cli = None
    if body.cliente_id:
        cli = await db.people.find_one({"id": body.cliente_id, **(await _pessoa_scope(user))}, {"_id": 0, "nome": 1})
        if not cli:
            raise HTTPException(400, "Cliente não encontrado")
    com = bool(cli)
    anterior = await db.reservas.find_one({"lote_id": lot["id"], "corretor_id": dono["id"], "status": {"$in": ["expirada", "cancelada", "ativa"]}, "tipo": {"$ne": "contrato"}}, {"_id": 0, "id": 1})
    renov = bool(anterior)
    if renov and not body.justificativa.strip():
        raise HTTPException(409, ("RENOVACAO: " + dono["name"] + " já reservou este lote." if para else "RENOVACAO: Você já reservou este lote.") + " Para reservar de novo, envie uma justificativa ao gerente, que aprova ou recusa.")
    lim, ativas = await _limite(dono, l)
    extra = ativas >= lim
    pm = _prazo_min(l, com)
    rotulo = f"reserva {'com cliente (' + cli['nome'] + ')' if com else 'sem cliente'}{para}"
    r = {"id": new_id(), "lote_id": lot["id"], "loteamento_id": l["id"], "loteamento_nome": l["nome"], "quadra": lot["quadra"], "lote": lot["lote"],
         "organizacao": l["organizacao"], "valor": lot.get("valor_final"), "corretor_id": dono["id"], "corretor_name": dono["name"], **lancado_por(user, dono),
         "cliente_id": body.cliente_id if com else None, "cliente_nome": cli["nome"] if com else None, "com_cliente": com, "prazo_min": pm,
         "aviso_min": _aviso_min(l, com),
         "observacao": body.observacao, "created_at": iso(), "inicio": iso(), "aviso_enviado": False}
    if renov:
        r.update(tipo="renovacao", status="pendente", justificativa=body.justificativa.strip(), reserva_anterior_id=anterior["id"],
                 response_deadline=iso(now() + timedelta(hours=int(l["regras"].get("prazo_resposta_extra_h", 12)))),
                 historico=[_hist(f"renovação solicitada ao gerente ({rotulo})", user, f"justificativa: {body.justificativa.strip()}")])
    elif extra:
        r.update(tipo="extra", status="pendente", response_deadline=iso(now() + timedelta(hours=int(l["regras"].get("prazo_resposta_extra_h", 12)))),
                 historico=[_hist(f"solicitada (reserva extra, {rotulo})", user, f"limite {lim} atingido")])
    else:
        r.update(tipo="simples", status="ativa", expires_at=_vence(pm))
        r["historico"] = [_hist(f"reservado ({rotulo})", user, f"início {r['inicio']}; prazo {_fmt_min(pm)}; vence {r['expires_at'] or 'sem prazo'}")]
    res = await db.lots.update_one({"id": lot["id"], "status": "disponivel"}, {"$set": {"status": "reservado", "reserva_id": r["id"], "reserva_tipo": r["tipo"], "reserva_corretor_id": dono["id"]}})
    if not res.modified_count:
        raise HTTPException(409, "Lote acabou de ser reservado por outro corretor")
    await db.reservas.insert_one(dict(r))
    await _lot_hist(lot["id"], r["historico"][0]["acao"], user, r["historico"][0]["obs"])
    if com:
        await db.people.update_one({"id": body.cliente_id}, {"$push": {"historico": {"data": iso(), "tipo": "reserva", "descricao": f"Reserva {r['tipo']} — {l['nome']} {lot['quadra']}/{lot['lote']}{para}", "usuario": user["name"]}}})
    await audit(user, f"reserva.{r['tipo']}", "reserva", r["id"], {"lote": f"{lot['quadra']}/{lot['lote']}", "loteamento": l["nome"], "com_cliente": com, "cliente": r["cliente_nome"], "corretor": dono["name"]})
    avisar = [dono["id"]] if para else None
    if renov:
        await notify("aprovacao.reserva_extra", "Renovação de reserva aguardando aprovação", f"{user['name']} quer reservar de novo o lote {lot['quadra']}/{lot['lote']} ({l['nome']}){para}. Justificativa: {r['justificativa']}", user["id"], extra_users=avisar, link="/reservas")
    elif extra:
        await notify("aprovacao.reserva_extra", "Reserva extra aguardando aprovação", f"{user['name']} solicitou reserva extra do lote {lot['quadra']}/{lot['lote']} ({l['nome']}){para}", user["id"], extra_users=avisar, link="/reservas")
    else:
        await notify("lote.reservado", "Lote reservado", f"{user['name']} reservou {l['organizacao']} {lot['quadra']} Lote {lot['lote']} ({l['nome']}){para}", user["id"], extra_users=avisar, link="/reservas")
    return {"id": r["id"], "tipo": r["tipo"], "status": r["status"], "com_cliente": com, "expires_at": r.get("expires_at")}


async def _res_scope(user):
    ids = await visible_owner_ids(user)
    return {} if ids is None else {"corretor_id": {"$in": ids}}


@router.get("/reservas")
async def list_reservas(status: Optional[str] = None, user=Depends(get_current_user)):
    q = await _res_scope(user)
    if status:
        q["status"] = {"$in": status.split(",")}
    rs = await db.reservas.find(q, {"_id": 0}).sort("created_at", -1).to_list(2000)
    props = {}
    async for p in db.propostas.find({"reserva_id": {"$in": [r["id"] for r in rs]}, "excluida": {"$ne": True}, "status": {"$ne": "cancelada"}}, {"_id": 0, "id": 1, "numero": 1, "status": 1, "reserva_id": 1}):
        props[p["reserva_id"]] = {k: p[k] for k in ("id", "numero", "status")}
    for r in rs:
        r["proposta"] = props.get(r["id"])
    return rs


PROPOSTA_EMITIDA = ("emitida", "assinada", "aprovada")


async def _get_res(rid, user, statuses):
    r = await db.reservas.find_one({"id": rid, "status": {"$in": statuses}, **(await _res_scope(user))}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Reserva não encontrada ou em status inválido")
    return r


async def _liberar(r):
    res = await db.lots.update_one({"id": r["lote_id"], "reserva_id": r["id"]}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None}})
    if res.modified_count:
        await preco_do_mes(r["lote_id"])


@router.post("/reservas/{rid}/decidir")
async def decidir_extra(rid: str, body: DecisaoIn, user=Depends(require("reserva.aprovar"))):
    r = await _get_res(rid, user, ["pendente"])
    l = await get_lot(r["loteamento_id"])
    if body.aprovar:
        pm = r.get("prazo_min") if "prazo_min" in r else _prazo_min(l, bool(r.get("cliente_id")))
        if body.prazo_min is not None:
            if r["tipo"] != "renovacao":
                raise HTTPException(400, "Prazo menor só pode ser escolhido na aprovação de renovação")
            if not 0 < body.prazo_min <= (pm or float("inf")):
                raise HTTPException(400, f"O prazo deve ser maior que zero e no máximo {_fmt_min(pm)}")
            pm = body.prazo_min
        aviso = float(r.get("aviso_min") or _aviso_min(l, bool(r.get("cliente_id"))))
        if pm is not None:
            aviso = min(aviso, pm / 3)
        exp = _vence(pm)
        await db.reservas.update_one({"id": rid}, {"$set": {"status": "ativa", "expires_at": exp, "inicio": iso(), "prazo_min": pm, "aviso_enviado": False, **({"aviso_min": aviso} if body.prazo_min is not None else {}), "approved_by": user["name"], "approved_at": iso()},
                                                  "$push": {"historico": _hist("aprovada", user, f"{body.motivo} prazo {_fmt_min(pm)}; vence {exp or 'sem prazo'}".strip())}})
        await _lot_hist(r["lote_id"], f"{'renovação' if r['tipo'] == 'renovacao' else 'reserva extra'} aprovada", user, f"vence {exp or 'sem prazo'}")
    else:
        await db.reservas.update_one({"id": rid}, {"$set": {"status": "recusada"}, "$push": {"historico": _hist("recusada", user, body.motivo)}})
        await _liberar(r)
        await _lot_hist(r["lote_id"], f"{'renovação' if r['tipo'] == 'renovacao' else 'reserva extra'} recusada", user, body.motivo)
    await audit(user, "reserva_extra." + ("aprovada" if body.aprovar else "recusada"), "reserva", rid, {"motivo": body.motivo})
    await notify("aprovacao.reserva_extra", ("Renovação de reserva " if r["tipo"] == "renovacao" else "Reserva extra ") + ("aprovada" if body.aprovar else "recusada"), f"Lote {r['quadra']}/{r['lote']} ({r['loteamento_nome']})", extra_users=[r["corretor_id"]], link="/reservas")
    return {"ok": True}


class VincularIn(BaseModel):
    cliente_id: str


@router.post("/reservas/{rid}/vincular-cliente")
async def vincular_cliente(rid: str, body: VincularIn, user=Depends(require("reserva.criar"))):
    r = await _get_res(rid, user, ["ativa", "pendente"])
    if r["tipo"] == "contrato" or r.get("cliente_id"):
        raise HTTPException(400, "Esta reserva já tem cliente vinculado")
    if r["corretor_id"] != user["id"] and "lote.status" not in user["permissions"]:
        raise HTTPException(403, "Somente o corretor da reserva ou o gerente podem vincular o cliente")
    cli = await db.people.find_one({"id": body.cliente_id, **(await _pessoa_scope(user))}, {"_id": 0, "nome": 1})
    if not cli:
        raise HTTPException(400, "Cliente não encontrado")
    l = await get_lot(r["loteamento_id"])
    agora = now()
    st = {"cliente_id": body.cliente_id, "cliente_nome": cli["nome"], "com_cliente": True, "vinculado_em": iso(agora), "aviso_min": _aviso_min(l, True)}
    obs = f"cliente {cli['nome']}"
    if _modo_dias(l):
        pass  # prazo em dias é o mesmo com ou sem cliente: a reserva mantém o vencimento que já tinha
    else:
        pm = _prazo_min(l, True)
        st["prazo_min"] = pm
        if r["status"] == "ativa":
            st.update(expires_at=_vence(pm, agora), aviso_enviado=False)
            obs += f"; novo prazo {_fmt_min(pm)} a partir da vinculação; vence {st['expires_at']}"
    await db.reservas.update_one({"id": rid}, {"$set": st, "$push": {"historico": _hist("cliente vinculado", user, obs)}})
    await _lot_hist(r["lote_id"], "cliente vinculado à reserva", user, obs)
    await db.people.update_one({"id": body.cliente_id}, {"$push": {"historico": {"data": iso(), "tipo": "reserva", "descricao": f"Vinculado à reserva — {r['loteamento_nome']} {r['quadra']}/{r['lote']}", "usuario": user["name"]}}})
    await audit(user, "reserva.cliente_vinculado", "reserva", rid, {"cliente": cli["nome"], "expires_at": st.get("expires_at")})
    return {"ok": True, "expires_at": st.get("expires_at"), "cliente_nome": cli["nome"]}


class ProrrogaIn(BaseModel):
    horas: Optional[float] = None
    dias: Optional[float] = None
    ilimitado: bool = False


@router.post("/reservas/{rid}/prorrogar")
async def prorrogar(rid: str, body: ProrrogaIn, user=Depends(require("reserva.prorrogar"))):
    r = await _get_res(rid, user, ["ativa"])
    if r["tipo"] == "contrato":
        raise HTTPException(400, "Reserva por contrato não tem vencimento")
    if body.ilimitado:
        await db.reservas.update_one({"id": rid}, {"$set": {"expires_at": None, "prazo_min": None, "aviso_enviado": False}, "$push": {"historico": _hist("prazo ilimitado", user, "sem vencimento")}})
        await _lot_hist(r["lote_id"], "reserva com prazo ilimitado", user)
        await audit(user, "reserva.prorrogada", "reserva", rid, {"ilimitado": True})
        return {"expires_at": None}
    mins = (body.dias or 0) * 1440 + (body.horas or 0) * 60
    if mins < 60:
        raise HTTPException(400, "Informe pelo menos 1 hora, ou escolha prazo ilimitado")
    rot = _fmt_min(mins)
    base = max(parse_iso(r["expires_at"]), now()) if r.get("expires_at") else now()
    exp = iso(base + timedelta(minutes=mins))
    await db.reservas.update_one({"id": rid}, {"$set": {"expires_at": exp, "aviso_enviado": False}, "$push": {"historico": _hist(f"prorrogada +{rot}", user, f"vence {exp}")}})
    await _lot_hist(r["lote_id"], f"reserva prorrogada +{rot}", user, f"vence {exp}")
    await audit(user, "reserva.prorrogada", "reserva", rid, {"horas": body.horas, "dias": body.dias})
    return {"expires_at": exp}


def parse_iso(s):
    from datetime import datetime
    return datetime.fromisoformat(s)


class MotivoIn(BaseModel):
    motivo: str = ""


@router.post("/reservas/{rid}/cancelar")
async def cancelar(rid: str, body: MotivoIn, user=Depends(get_current_user)):
    r = await _get_res(rid, user, ["ativa", "pendente"])
    gestor = "lote.status" in user["permissions"]
    if r["tipo"] == "contrato" and not gestor:
        raise HTTPException(403, "Somente o gerente cancela reserva por contrato")
    if r["corretor_id"] != user["id"] and not gestor:
        raise HTTPException(403, "Somente o próprio corretor ou o gerente podem cancelar")
    if r["tipo"] == "contrato" and not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo do cancelamento")
    await db.reservas.update_one({"id": rid}, {"$set": {"status": "cancelada", "motivo_cancelamento": body.motivo}, "$push": {"historico": _hist("cancelada", user, body.motivo)}})
    await _liberar(r)
    await _lot_hist(r["lote_id"], "reserva cancelada – lote voltou a Disponível", user, body.motivo)
    await audit(user, "reserva.cancelada", "reserva", rid, {"motivo": body.motivo})
    return {"ok": True}


@router.post("/reservas/{rid}/contrato")
async def por_contrato(rid: str, user=Depends(get_current_user)):
    r = await _get_res(rid, user, ["ativa"])
    if r["corretor_id"] != user["id"] and "lote.status" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    if not r.get("cliente_id"):
        raise HTTPException(400, "Vincule um cliente à reserva antes de emitir o contrato")
    await db.reservas.update_one({"id": rid}, {"$set": {"tipo": "contrato", "expires_at": None}, "$push": {"historico": _hist("contrato emitido", user)}})
    await db.lots.update_one({"id": r["lote_id"]}, {"$set": {"reserva_tipo": "contrato"}})
    await audit(user, "reserva.contrato", "reserva", rid)
    await notify("contrato.emitido", "Contrato emitido", f"{user['name']} emitiu contrato do lote {r['quadra']}/{r['lote']} ({r['loteamento_nome']})", r["corretor_id"], link="/reservas")
    return {"ok": True}


@router.post("/reservas/{rid}/vender")
async def vender(rid: str, user=Depends(require("lote.status"))):
    r = await _get_res(rid, user, ["ativa"])
    if not await db.propostas.find_one({"reserva_id": rid, "excluida": {"$ne": True}, "status": {"$in": list(PROPOSTA_EMITIDA)}}, {"_id": 1}):
        raise HTTPException(400, "Só é possível marcar como vendido depois de emitir a proposta desta reserva")
    await db.reservas.update_one({"id": rid}, {"$set": {"status": "vendida", "sold_at": iso(), "sold_by": user["name"]}, "$push": {"historico": _hist("vendido", user)}})
    await db.lots.update_one({"id": r["lote_id"]}, {"$set": {"status": "vendido"}})
    await audit(user, "lote.vendido", "reserva", rid, {"lote": f"{r['quadra']}/{r['lote']}"})
    await notify("lote.vendido", "Lote vendido", f"{r['organizacao']} {r['quadra']} Lote {r['lote']} ({r['loteamento_nome']}) — {r['corretor_name']}", r["corretor_id"], extra_users=[r["corretor_id"]], link="/reservas")
    return {"ok": True}


async def reservas_job():
    while True:
        try:
            agora = iso()
            for r in await db.reservas.find({"status": "ativa", "tipo": {"$ne": "contrato"}, "expires_at": {"$lte": agora}}, {"_id": 0}).to_list(500):
                await db.reservas.update_one({"id": r["id"]}, {"$set": {"status": "expirada"}, "$push": {"historico": _hist("expirada", None)}})
                await _liberar(r)
                await _lot_hist(r["lote_id"], "reserva expirada – lote voltou a Disponível", None)
                await audit(None, "reserva.expirada", "reserva", r["id"])
                await notify("reserva.expirada", "Reserva expirada", f"Lote {r['quadra']}/{r['lote']} ({r['loteamento_nome']}) voltou a Disponível", extra_users=[r["corretor_id"]], link="/espelho")
            for r in await db.reservas.find({"status": "pendente", "response_deadline": {"$lte": agora}}, {"_id": 0}).to_list(500):
                await db.reservas.update_one({"id": r["id"]}, {"$set": {"status": "expirada"}, "$push": {"historico": _hist("solicitação sem resposta no prazo", None)}})
                await _liberar(r)
                await notify("reserva.expirada", "Solicitação de reserva extra expirou", f"Lote {r['quadra']}/{r['lote']} liberado", extra_users=[r["corretor_id"]])
            for r in await db.reservas.find({"status": "ativa", "tipo": {"$ne": "contrato"}, "aviso_enviado": False}, {"_id": 0}).to_list(2000):
                l = await db.loteamentos.find_one({"id": r["loteamento_id"]}, {"_id": 0, "regras": 1})
                com = bool(r.get("cliente_id"))
                m = float(r.get("aviso_min") or (l or {}).get("regras", {}).get(f"aviso_reserva_{'com' if com else 'sem'}_cliente_min") or (30 if com else 10))
                if r.get("expires_at") and r["expires_at"] <= iso(now() + timedelta(minutes=m)):
                    await db.reservas.update_one({"id": r["id"]}, {"$set": {"aviso_enviado": True}})
                    quem = f"Reservado – {r['cliente_nome']}" if com else "Reservado sem cliente"
                    await notify("reserva.vencendo", "Reserva vencendo", f"{quem}: lote {r['quadra']}/{r['lote']} ({r['loteamento_nome']}) de {r['corretor_name']} vence em até {_fmt_min(m)}",
                                 actor_id=r["corretor_id"], extra_users=[r["corretor_id"]], link="/reservas")
        except Exception as e:
            logger.error(f"reservas_job: {e}")
        await asyncio.sleep(60)


# ---------- cancelar lote reservado/vendido pelo espelho (item 5) ----------
class CancelarLoteIn(BaseModel):
    motivo: str = ""
    confirmar_boletos: bool = False


@router.post("/lots/{lot_id}/cancelar")
async def cancelar_lote(lot_id: str, body: CancelarLoteIn, user=Depends(get_current_user)):
    """Mesmas regras do "Cancelar proposta": Gerente, Gerente Adm/Diretor e Administrador, motivo obrigatório, boletos só com confirmação.
    Proposta "Aprovada pela loteadora": só o Administrador. Comissões não são apagadas (ficam "venda cancelada – revisar"). Lote volta a Disponível."""
    from proposta_alteracao import pode_cancelar, boletos_abertos
    from routes_propostas import _cancelar
    if not pode_cancelar(user):
        raise HTTPException(403, "Cancelar reserva/venda: somente Gerente, Gerente Administrativo/Diretor e Administrador")
    lot = await db.lots.find_one({"id": lot_id}, {"_id": 0})
    if not lot or lot["status"] not in ("reservado", "vendido"):
        raise HTTPException(400, "Só é possível cancelar lote reservado ou vendido")
    motivo = body.motivo.strip()
    if not motivo:
        raise HTTPException(400, "Informe o motivo do cancelamento")
    res = await db.reservas.find_one({"id": lot.get("reserva_id")}, {"_id": 0}) if lot.get("reserva_id") else None
    p = await db.propostas.find_one({"reserva_id": res["id"], "excluida": {"$ne": True}, "status": {"$ne": "cancelada"}}, {"_id": 0}, sort=[("created_at", -1)]) if res else None
    if p and p["status"] == "aprovada" and user["role"] != "ADMIN":
        raise HTTPException(403, "Proposta Aprovada pela loteadora: somente o Administrador pode cancelar")
    if p:
        abertos = await boletos_abertos(p["id"])
        if abertos and not body.confirmar_boletos:
            raise HTTPException(409, {"code": "boletos", "message": "Há boletos não pagos: confirme o cancelamento deles", "boletos": abertos})
        await _cancelar(p, motivo, user, acao="cancelada pelo espelho", cancelar_boletos=body.confirmar_boletos, revisar_comissoes=True)
    elif res:
        await db.reservas.update_one({"id": res["id"]}, {"$set": {"status": "cancelada", "motivo_cancelamento": motivo, "cancelada_por": user["name"]},
                                                       "$push": {"historico": _hist("cancelada pelo espelho", user, motivo)}})
    await db.lots.update_one({"id": lot_id}, {"$set": {"status": "disponivel", "reserva_id": None, "reserva_tipo": None, "reserva_corretor_id": None},
                                             "$push": {"historico": {"data": iso(), "acao": f"{'venda' if lot['status'] == 'vendido' else 'reserva'} cancelada pelo espelho", "usuario": user["name"], "obs": motivo}}})
    await preco_do_mes(lot_id)
    await audit(user, "lote.cancelado_espelho", "lot", lot_id, {"de": lot["status"], "motivo": motivo, "reserva": (res or {}).get("id"), "proposta": (p or {}).get("numero")})
    gest = [u["id"] async for u in db.users.find({"active": True, "role": {"$in": ["GERENTE", "GERENTE_ADM", "DIRETOR"]}}, {"_id": 0, "id": 1})]
    alvo = [x for x in {(res or {}).get("corretor_id"), *gest} if x and x != user["id"]]
    txt = f"Q{lot.get('quadra')} L{lot.get('lote')} – {'venda' if lot['status'] == 'vendido' else 'reserva'} cancelada por {user['name']}" + (f" (proposta #{p['numero']} cancelada)" if p else "") + f": {motivo}"
    await notify("lote.cancelado", "Reserva/venda cancelada", txt, user["id"], extra_users=alvo, link="/espelho")
    return {"ok": True, "proposta": (p or {}).get("numero"), "lote": "disponivel"}
