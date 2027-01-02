"""ALTERAR ANDAMENTO DO LEAD (pedido do Marcone, 02/01/2027).

Andamento = cada registro feito no lead: observação/anotação, contato do kanban (canal, resultado e texto), objeção e registro da
cadência (ligou, WhatsApp, respondeu, sem resposta, tirou da cadência).
Quem altera: o autor do registro, até 24 horas depois de registrar; a gerência (GESTORES), a qualquer momento, nos leads do seu alcance.

Cadência: cada ação vira um registro em `cadencia_regs` com a situação do lead antes e depois. Alterar o ÚLTIMO registro volta a situação de
antes e aplica a nova. Se a cadência já seguiu (registro mais novo, dia avançado, lead com outro corretor...), só o texto do registro muda.
Toda alteração entra no histórico do lead (de → para) e aparece em Atividades → Leads."""
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, new_id
from routes_leads import get_lead, hist, require_any, _fmt

router = APIRouter()
P = {"_id": 0}
HORAS = 24
GESTORES = ("ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE")
CAD_ACOES = ("ligou", "wpp", "semresp", "respondeu", "parar")
CAMPOS = ("cadencia", "resp_nivel", "status", "motivo_perda", "alerta_contato", "ultimo_contato")
MAX_TEXTO = 5000


def pode(user, autor_id, em):
    if user["role"] in GESTORES:
        return True
    if not autor_id or autor_id != user["id"]:
        return False
    try:
        return now() - datetime.fromisoformat(em) <= timedelta(hours=HORAS)
    except (TypeError, ValueError):
        return False


def marcar(rows, user, autor="por_id", em="em"):
    """Acrescenta pode_alterar em cada registro. Chamar ANTES de mascarar (a máscara apaga o id do autor)."""
    for r in rows or []:
        if isinstance(r, dict):
            r["pode_alterar"] = pode(user, r.get(autor), r.get(em))
    return rows


def _exigir(user, autor_id, em):
    if pode(user, autor_id, em):
        return
    if autor_id == user["id"]:
        raise HTTPException(403, f"O prazo de {HORAS} horas para alterar este andamento acabou. Peça ao gerente.")
    raise HTTPException(403, "Só quem registrou (até 24 horas) ou o gerente pode alterar este andamento")


async def _hist(lid, user, txt):
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, txt)}})


# ---------------- registros da cadência ----------------
def _foto(ld):
    return {**{k: ld[k] for k in CAMPOS if k in ld}, "corretor_id": ld.get("corretor_id")}


async def _ler(lid):
    return await db.leads.find_one({"id": lid}, P)


async def descricao(c, acao, resultado="", resposta=""):
    if acao == "ligou":
        return "Ligou, não atendeu" if resultado == "nao_atendeu" else "Ligou e o lead atendeu"
    if acao == "respondeu":
        return f"Cliente respondeu: \"{(c['respostas'].get(resposta) or {}).get('cliente') or resposta}\""
    return {"wpp": "WhatsApp enviado", "semresp": "Sem resposta: passou para a próxima etapa", "parar": "Tirou o lead da cadência"}[acao]


def _novos_contatos(antes, depois):
    velhos = {x.get("id") for x in antes.get("contatos") or []}
    return [x["id"] for x in depois.get("contatos") or [] if x.get("id") not in velhos]


async def registrar_cadencia(antes, user, c, body, out):
    """Chamado depois de cada ação da cadência. `antes` = lead como estava."""
    from cadencia import ATIVOS, _rotulo
    if body.acao not in CAD_ACOES:
        return
    ld, cad = await _ler(antes["id"]), antes.get("cadencia") or {}
    await db.cadencia_regs.insert_one({
        "id": new_id(), "lead_id": ld["id"], "em": iso(), "por": user["name"], "por_id": user["id"], "acao": body.acao,
        "resultado": ("nao_atendeu" if body.resultado == "nao_atendeu" else "atendeu") if body.acao == "ligou" else "", "resposta": body.resposta,
        "rotulo": _rotulo(cad) if cad.get("ativo") and cad.get("status") in ATIVOS else "", "descricao": await descricao(c, body.acao, body.resultado, body.resposta),
        "antes": _foto(antes), "depois": _foto(ld), "agenda_id": out.get("agendamento"), "contato_ids": _novos_contatos(antes, ld)})


def _no_lugar(ld, reg):
    """O lead continua onde este registro o deixou? (a espera das 2h do WhatsApp não conta como avanço)"""
    d = reg["depois"]
    a, b = ld.get("cadencia") or {}, d.get("cadencia") or {}
    return (not ld.get("encerrado") and ld.get("status") != "convertido" and ld.get("corretor_id") == d.get("corretor_id")
            and all(a.get(k) == b.get(k) for k in ("status", "dia", "reativacao", "ativo", "iniciado_em")))


async def _ultimo(lid):
    return await db.cadencia_regs.find_one({"lead_id": lid, "desfeito_em": None}, P, sort=[("em", -1)])


async def _gravar(lid, valores, ausentes):
    await db.leads.update_one({"id": lid}, {**({"$set": valores} if valores else {}), **({"$unset": {k: "" for k in ausentes}} if ausentes else {})})


async def _voltar(ld, reg):
    """Devolve os campos que este registro mudou (e que ninguém mexeu depois) ao que eram antes."""
    a, d = reg["antes"], reg["depois"]
    val, fora = {}, []
    for k in CAMPOS:
        if a.get(k) == d.get(k) or (k != "cadencia" and ld.get(k) != d.get(k)):
            continue
        if k == "status":
            if d.get(k) not in ("perdido", "agendado"):
                continue  # "em atendimento" vem do primeiro atendimento, que continua valendo
            val[k] = "em_atendimento" if a.get(k) in ("novo", "atribuido", "vencido", None) else a[k]
        elif k in a:
            val[k] = a[k]
        else:
            fora.append(k)
    await _gravar(ld["id"], val, fora)


async def _alterar_cadencia(ld, user, rid, b):
    import cadencia as C
    lid = ld["id"]
    reg = await db.cadencia_regs.find_one({"id": rid, "lead_id": lid, "desfeito_em": None}, P)
    if not reg:
        raise HTTPException(404, "Registro não encontrado")
    _exigir(user, reg["por_id"], reg["em"])
    c = await C.cfg()
    ult = await _ultimo(lid)
    vale = ult["id"] == rid and _no_lugar(ld, reg)
    quando_reg = f"cadência de {_fmt(reg['em'])}"
    if not b.desfazer:
        if reg["acao"] == "ligou":
            if b.resultado not in ("atendeu", "nao_atendeu"):
                raise HTTPException(400, "Informe se o cliente atendeu ou não")
            igual = b.resultado == reg["resultado"]
        elif reg["acao"] == "respondeu":
            if b.resposta not in c["respostas"]:
                raise HTTPException(400, "Escolha a resposta do cliente")
            igual = b.resposta == reg["resposta"] and not b.quando
        else:
            raise HTTPException(400, "Este registro só pode ser desfeito")
        if igual:
            raise HTTPException(400, "O registro já está assim")
        nova = await descricao(c, reg["acao"], b.resultado, b.resposta)
    elif not vale:
        raise HTTPException(400, "A cadência já seguiu depois deste registro. Desfaça primeiro o registro mais recente." if ult["id"] != rid else "A cadência já seguiu depois deste registro e não dá mais para desfazer.")
    s = {"alterado_em": iso(), "alterado_por": user["name"]}
    if not vale:
        await db.cadencia_regs.update_one({"id": rid}, {"$set": {**s, "resultado": b.resultado, "resposta": b.resposta, "descricao": nova}})
        await _hist(lid, user, f"Andamento alterado ({quando_reg}): {reg['descricao']} → {nova} · a cadência segue onde está")
        return {"ok": True, "so_texto": True}
    await _voltar(ld, reg)
    out = {}
    if not b.desfazer:
        meio = await _ler(lid)
        try:
            out = await C.executar(meio, user, c, C.AcaoIn(acao=reg["acao"], resultado=b.resultado, resposta=b.resposta, quando=b.quando, texto=b.texto))
        except HTTPException:  # dado inválido (ex.: data passada): fica tudo como estava
            await _gravar(lid, {k: ld[k] for k in CAMPOS if k in ld}, [k for k in CAMPOS if k not in ld])
            raise
        if reg["depois"].get("ultimo_contato") and reg["acao"] == "ligou":  # o contato foi na hora do registro, não agora
            await db.leads.update_one({"id": lid}, {"$set": {"ultimo_contato": reg["depois"]["ultimo_contato"]}})
        fim = await _ler(lid)
        novos = _novos_contatos(meio, fim)
        for x in novos:
            await db.leads.update_one({"id": lid, "contatos.id": x}, {"$set": {"contatos.$.em": reg["em"], "contatos.$.por": reg["por"]}})
        s.update({"resultado": b.resultado, "resposta": b.resposta, "descricao": nova, "depois": _foto(fim), "agenda_id": out.get("agendamento"), "contato_ids": novos})
    else:
        s["desfeito_em"] = s["alterado_em"]
    if reg.get("contato_ids"):
        await db.leads.update_one({"id": lid}, {"$pull": {"contatos": {"id": {"$in": reg["contato_ids"]}}}})
    if reg.get("agenda_id"):
        ag = await db.agenda.find_one({"id": reg["agenda_id"], "status": {"$in": ["agendado", "confirmado"]}}, P)
        if ag:
            await db.agenda.update_one({"id": ag["id"]}, {"$set": {"status": "cancelado", "status_por": user["name"], "status_em": iso()}, "$push": {"historico": hist(user, "Cancelado: andamento do lead alterado")}})
            if ag["tipo"] == "visita":
                from routes_meucrm import aviso_visita
                await aviso_visita(ag, "cancelada", user)
    await db.cadencia_regs.update_one({"id": rid}, {"$set": s})
    await _hist(lid, user, f"Andamento desfeito ({quando_reg}): {reg['descricao']}" if b.desfazer else f"Andamento alterado ({quando_reg}): {reg['descricao']} → {nova}")
    return {"ok": True, "so_texto": False}


# ---------------- observação, contato e objeção ----------------
def _item(ld, campo, rid):
    x = next((i for i in ld.get(campo) or [] if isinstance(i, dict) and i.get("id") == rid), None)
    if not x:
        raise HTTPException(404, "Registro não encontrado")
    return x


async def _alterar_observacao(ld, user, rid, b):
    o = _item(ld, "observacoes", rid)
    _exigir(user, o.get("autor_id"), o.get("data"))
    txt = b.texto.strip()[:MAX_TEXTO]
    if not txt:
        raise HTTPException(400, "Escreva a observação")
    if txt == o.get("texto"):
        raise HTTPException(400, "O registro já está assim")
    await db.leads.update_one({"id": ld["id"], "observacoes.id": rid}, {"$set": {"observacoes.$.texto": txt, "observacoes.$.alterado_em": iso()}})
    await _hist(ld["id"], user, f"Andamento alterado (observação de {_fmt(o['data'])}): \"{o.get('texto') or ''}\" → \"{txt}\"")
    return {"ok": True}


async def _alterar_contato(ld, user, rid, b):
    from fu_efetividade import validar
    x = await db.fu_contatos.find_one({"id": rid, "lead_id": ld["id"]}, P)
    if not x:
        raise HTTPException(404, "Registro não encontrado")
    _exigir(user, x.get("por_id"), x.get("em"))
    cn, rs = await validar(b.canal, b.resultado)
    txt = b.texto.strip()[:2000]
    mud = [f"{n}: {de or '—'} → {para or '—'}" for n, de, para in
           (("canal", x["canal_nome"], cn["nome"]), ("resultado", x["resultado_nome"], rs["nome"]), ("texto", x.get("texto"), txt)) if (de or "") != (para or "")]
    if not mud:
        raise HTTPException(400, "O registro já está assim")
    await db.fu_contatos.update_one({"id": rid}, {"$set": {"canal": cn["id"], "canal_nome": cn["nome"], "resultado": rs["id"], "resultado_nome": rs["nome"],
                                                           "efetivo": bool(rs.get("efetivo")), "texto": txt, "alterado_em": iso()}})
    await db.leads.update_one({"id": ld["id"], "contatos.id": rid}, {"$set": {"contatos.$.canal": cn["id"], "contatos.$.resultado": rs["id"], "contatos.$.texto": txt}})
    await _hist(ld["id"], user, f"Andamento alterado (contato de {_fmt(x['em'])}): " + "; ".join(mud))
    return {"ok": True}


async def _alterar_objecao(ld, user, rid, b):
    from cadencia import scripts_cfg
    o = _item(ld, "objecoes", rid)
    _exigir(user, o.get("por_id"), o.get("em"))
    de = f"\"{o['objecao']}\" · motivo: {o['leitura']}"
    if b.desfazer:
        await db.leads.update_one({"id": ld["id"]}, {"$pull": {"objecoes": {"id": rid}}})
        await _hist(ld["id"], user, f"Andamento desfeito (objeção de {_fmt(o['em'])}): {de}")
        return {"ok": True}
    if b.objecao is None or b.leitura is None or b.objecao < 0 or b.leitura < 0:
        raise HTTPException(400, "Escolha a objeção e o motivo")
    try:
        n = (await scripts_cfg())["objecoes"][b.objecao]
        le = n["leituras"][b.leitura]
    except IndexError:
        raise HTTPException(400, "Objeção inválida")
    if (n["nome"], le["motivo"]) == (o["objecao"], o["leitura"]):
        raise HTTPException(400, "O registro já está assim")
    await db.leads.update_one({"id": ld["id"], "objecoes.id": rid}, {"$set": {"objecoes.$.objecao": n["nome"], "objecoes.$.leitura": le["motivo"], "objecoes.$.alterado_em": iso()}})
    await _hist(ld["id"], user, f"Andamento alterado (objeção de {_fmt(o['em'])}): {de} → \"{n['nome']}\" · motivo: {le['motivo']}")
    return {"ok": True}


# ---------------- rotas ----------------
@router.get("/crm/leads/{lid}/andamentos")
async def listar(lid: str, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    """Registros da cadência e objeções, do mais novo ao mais antigo."""
    from origem_lead import mascarar_itens
    ld = await get_lead(lid, user)
    regs = await db.cadencia_regs.find({"lead_id": lid}, P).sort("em", -1).to_list(200)
    ult = next((r["id"] for r in regs if not r.get("desfeito_em")), None)
    out = []
    for r in regs:
        out.append({**{k: r.get(k) for k in ("id", "em", "por", "por_id", "acao", "resultado", "resposta", "rotulo", "descricao", "alterado_em", "desfeito_em")}, "tipo": "cadencia",
                    "so_texto": not (r["id"] == ult and _no_lugar(ld, r)), "pode_alterar": not r.get("desfeito_em") and pode(user, r["por_id"], r["em"])})
        if out[-1]["so_texto"] and r["acao"] not in ("ligou", "respondeu"):
            out[-1]["pode_alterar"] = False  # só dava para desfazer, e a cadência já seguiu
    for o in ld.get("objecoes") or []:
        out.append({**o, "tipo": "objecao", "descricao": f"Objeção \"{o['objecao']}\" · motivo: {o['leitura']}", "pode_alterar": pode(user, o.get("por_id"), o.get("em"))})
    out.sort(key=lambda x: x["em"], reverse=True)
    return mascarar_itens(out, ld, user)


class AlterarIn(BaseModel):
    texto: str = ""
    canal: str = ""
    resultado: str = ""
    resposta: str = ""
    quando: Optional[str] = None
    objecao: Optional[int] = None
    leitura: Optional[int] = None
    desfazer: bool = False


TIPOS = {"observacao": _alterar_observacao, "contato": _alterar_contato, "objecao": _alterar_objecao, "cadencia": _alterar_cadencia}


@router.put("/crm/leads/{lid}/andamentos/{tipo}/{rid}")
async def alterar(lid: str, tipo: str, rid: str, body: AlterarIn, user=Depends(require_any("leads.ver", "leads.gerenciar"))):
    if tipo not in TIPOS:
        raise HTTPException(400, "Tipo de andamento inválido")
    return await TIPOS[tipo](await get_lead(lid, user), user, rid, body)
