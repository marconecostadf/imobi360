"""Lead que entra novamente (já cadastrado): não duplica, registra a nova entrada e aplica as regras de produto/corretor."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, get_current_user, notify, manager_of


def hist(user, d):
    from routes_leads import hist as h
    return h(user, d)

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
FMT = lambda x: datetime.fromisoformat(x).astimezone(TZ).strftime("%d/%m/%Y %H:%M") if x else ""  # noqa: E731


async def achar(tel, email):
    conds = ([{"telefone": tel}, {"telefone": tel[2:] if tel.startswith("55") else "55" + tel}] if tel else []) + ([{"email": email}] if email else [])
    return await db.leads.find_one({"$or": conds}, {"_id": 0}, sort=[("created_at", -1)]) if conds else None


async def _gestores(*uids):
    out = set()
    for u in uids:
        g = await manager_of(u) if u else None
        if g:
            out.add(g["id"])
    return list(out)


async def _vende(uid, pid):
    from routes_sdr import _atende
    u = await db.users.find_one({"id": uid}, {"_id": 0, "produto": 1})
    return bool(u) and _atende(u, pid)


async def _agenda_aberta(lid):
    return await db.agenda.find_one({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gte": iso()}}, {"_id": 0}, sort=[("inicio", 1)])


async def distribuir(ld, user, motivo_selo, conta_vez=False):
    """Envia o lead à distribuição do produto (Roleta do Plantão > roleta do produto > Aguardando distribuição)."""
    from routes_sdr import roleta_do_produto, enviar_para_roleta
    r = await roleta_do_produto(ld["produto"]["id"])
    lead = {**ld, "corretor_id": None, "nao_conta_vez": not conta_vez}
    m = await enviar_para_roleta(lead, r, user) if r else None
    if not r:
        from roleta_plantao import avisar_aguardando
        await avisar_aguardando(ld)
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"selo": motivo_selo}})
    return m


async def transferir(ld, user, prod_novo, motivo):
    ant = {"corretor_id": ld.get("corretor_id"), "corretor_nome": ld.get("corretor_nome")}
    await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "novo", "oferta": None, "transferencia_pendente": None, "reentrada": None},
                                                 "$push": {"historico": hist(user, f"Transferência: corretor anterior {ant['corretor_nome'] or '-'} · produto anterior {(ld.get('produto_anterior') or {}).get('nome') or '-'} → novo produto {prod_novo['nome']} · motivo: {motivo}")}})
    novo = await db.leads.find_one({"id": ld["id"]}, {"_id": 0})
    m = await distribuir(novo, user, f"Lead transferido – novo interesse em {prod_novo['nome']}")
    g = await _gestores(ant["corretor_id"], (m or {}).get("user_id"))
    await notify("lead.transferido", "Lead transferido por novo interesse", f"O lead {ld['nome']} foi transferido de {ant['corretor_nome'] or '-'} para {(m or {}).get('nome') or 'a distribuição'} (novo interesse em {prod_novo['nome']}).",
                 None, extra_users=g, admins=False, link=f"/leads?lead={ld['id']}")
    return m


async def reentrada(ex, prod_novo, origem, user):
    lid, agora = ex["id"], iso()
    prev = ex.get("produto") or {}
    mudou = prev.get("id") != prod_novo["id"]
    entrada = {"em": agora, "origem": origem or "-", "produto": prod_novo["nome"]}
    sets = {"ultima_entrada": entrada}
    push = {"historico": hist(user, f"Nova entrada em {FMT(agora)} – origem {origem or '-'} – produto {prod_novo['nome']}"), "entradas": entrada}
    if mudou:
        sets.update(produto=prod_novo, produto_anterior=prev)
        push["interesses_anteriores"] = {**prev, "ate": agora}
    encerrado = ex.get("status") == "perdido" or isinstance(ex.get("encerrado"), dict) or ex.get("descarte_pendente")
    if encerrado:
        sets.update(encerrado=None, descarte_pendente=False, status="novo", crm_etapa="novo", corretor_id=None, corretor_nome=None, oferta=None, motivo_perda=None, reativado_em=agora)
        await db.leads.update_one({"id": lid}, {"$set": sets, "$push": push})
        await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, "Lead reativado por nova entrada")}})
        m = await distribuir(await db.leads.find_one({"id": lid}, {"_id": 0}), user, "Lead reativado", conta_vez=True)
        return {"regra": "reativado", "ofertado_a": (m or {}).get("nome")}
    cid = ex.get("corretor_id")
    if not cid:
        await db.leads.update_one({"id": lid}, {"$set": sets, "$push": push})
        return {"regra": "aguardando"}
    if not mudou or await _vende(cid, prod_novo["id"]):
        sets["reentrada"] = entrada
        await db.leads.update_one({"id": lid}, {"$set": sets, "$push": push})
        await notify("lead.reentrada", "Lead entrou novamente", f"O lead {ex['nome']} entrou novamente interessado em {prod_novo['nome']}. Entre em contato.",
                     None, extra_users=[cid] + await _gestores(cid), admins=False, link=f"/meu-crm?lead={lid}")
        return {"regra": "mesmo_produto" if not mudou else "vende_os_dois"}
    ag = await _agenda_aberta(lid)
    await db.leads.update_one({"id": lid}, {"$set": sets, "$push": push})
    if not ag:
        # o corretor anterior não é avisado de que o lead saiu dele; a gerência recebe o aviso em transferir()
        m = await transferir({**ex, **sets}, user, prod_novo, "Novo interesse em produto não atendido pelo corretor")
        return {"regra": "transferido", "ofertado_a": (m or {}).get("nome")}
    cfg = await db.settings.find_one({"id": "general"}, {"_id": 0, "transf_pendente_reaviso_h": 1}) or {}
    tp = {"produto": prod_novo, "agenda": {"id": ag["id"], "inicio": ag["inicio"], "tipo": ag.get("tipo")}, "desde": agora, "corretor_id": cid, "corretor_nome": ex.get("corretor_nome"),
          "proximo_aviso": iso(now() + timedelta(hours=int(cfg.get("transf_pendente_reaviso_h") or 4))), "aviso_2h": False}
    await db.leads.update_one({"id": lid}, {"$set": {"transferencia_pendente": tp, "reentrada": entrada}})
    await _avisar_pendente({**ex, "transferencia_pendente": tp})
    return {"regra": "transferencia_pendente"}


async def _avisar_pendente(ld):
    tp = ld["transferencia_pendente"]
    msg = (f"O lead {ld['nome']} demonstrou interesse em {tp['produto']['nome']}, que o corretor {tp['corretor_nome']} não atende, mas possui agendamento em "
           f"{FMT(tp['agenda']['inicio'])} – {tp['agenda'].get('tipo') or 'visita'}. Resolvam a situação.")
    await notify("lead.transferencia_pendente", "Transferência pendente – agendamento em aberto", msg, None,
                 extra_users=[tp["corretor_id"]] + await _gestores(tp["corretor_id"]), admins=False, link=f"/leads?lead={ld['id']}")


async def pendentes_tick():
    cfg = await db.settings.find_one({"id": "general"}, {"_id": 0, "transf_pendente_reaviso_h": 1}) or {}
    h = int(cfg.get("transf_pendente_reaviso_h") or 4)
    async for ld in db.leads.find({"transferencia_pendente": {"$type": "object"}}, {"_id": 0, "id": 1, "nome": 1, "transferencia_pendente": 1}):
        tp = ld["transferencia_pendente"]
        dois = not tp.get("aviso_2h") and tp["agenda"]["inicio"] <= iso(now() + timedelta(hours=2))
        if dois or tp.get("proximo_aviso", "") <= iso():
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"transferencia_pendente.proximo_aviso": iso(now() + timedelta(hours=h)), **({"transferencia_pendente.aviso_2h": True} if dois else {})}})
            g = await _gestores(tp["corretor_id"])
            await notify("lead.transferencia_pendente", "Transferência pendente – decida", f"Lembrete: o lead {ld['nome']} aguarda sua decisão (interesse em {tp['produto']['nome']}, agendamento em {FMT(tp['agenda']['inicio'])}).",
                         None, extra_users=g, admins=not g, link=f"/leads?lead={ld['id']}")


async def limpar_reentrada(lid):
    await db.leads.update_one({"id": lid, "reentrada": {"$type": "object"}, "transferencia_pendente": {"$not": {"$type": "object"}}}, {"$set": {"reentrada": None}})


def ordem_kanban(leads):
    """Mais novos primeiro; o lead cujo cliente chamou de novo sobe para o topo da coluna em que já está."""
    return sorted(leads, key=lambda x: max(x.get("kanban_topo_em") or "", x.get("created_at") or ""), reverse=True)


class NovoContatoIn(BaseModel):
    recado: str = ""


@router.post("/leads/{lid}/novo-contato")
async def novo_contato(lid: str, body: NovoContatoIn, user=Depends(get_current_user)):
    """Botão "Avisar corretor" da tela de Leads: o cliente procurou a imobiliária de novo. Não troca corretor, coluna nem cronômetro."""
    if not {"leads.gerenciar", "leads.distribuir"} & set(user.get("permissions") or []):
        raise HTTPException(403, "Sem permissão")
    from routes_leads import get_lead
    from routes_meucrm import crm_cfg
    from routes_crm import wa_num
    ld = await get_lead(lid, user)
    cid = ld.get("corretor_id")
    if not cid:
        raise HTTPException(400, "Este lead ainda não tem corretor. Distribua o lead primeiro.")
    if cid == user["id"]:
        raise HTTPException(400, "Este lead já está com você.")
    if ld.get("status") == "perdido" or isinstance(ld.get("encerrado"), dict) or ld.get("descarte_pendente"):
        raise HTTPException(400, "Este lead está encerrado e não aparece no kanban do corretor. Cadastre a nova entrada em Novo lead para reativá-lo.")
    colunas = (await crm_cfg())["colunas"]
    coluna = next((c["nome"] for c in colunas if c["id"] == (ld.get("crm_etapa") or "novo")), colunas[0]["nome"])
    agora, recado = iso(), body.recado.strip()[:5000]
    await db.leads.update_one({"id": lid}, {"$set": {"kanban_topo_em": agora, "reentrada": {"em": agora, "origem": "-", "produto": (ld.get("produto") or {}).get("nome") or "-", "contato": True}},
                                            "$push": {"historico": hist(user, "Cliente entrou em contato novamente (corretor avisado)" + (f": {recado}" if recado else ""))}})
    # o horário na chave permite avisar de novo no mesmo dia (notify ignora aviso repetido em 6 horas)
    curto = recado if len(recado) <= 300 else recado[:300] + "… (completo no histórico do lead)"  # push tem limite de tamanho
    await notify("lead.voltou", "Cliente entrou em contato novamente",
                 f"{ld['nome']} entrou em contato novamente. O lead está no topo da coluna \"{coluna}\" do seu kanban." + (f" Recado: {curto}" if recado else ""),
                 None, extra_users=[cid], admins=False, link=f"/meu-crm?lead={lid}", telefone=wa_num(ld["telefone"]) if ld.get("telefone") else None,
                 chave=f"lead.voltou|{lid}|{agora}", extra={"lead_id": lid})
    return {"ok": True, "corretor_nome": ld.get("corretor_nome"), "coluna": coluna}


class DecisaoIn(BaseModel):
    opcao: str


@router.post("/leads/{lid}/transferencia-pendente")
async def decidir(lid: str, body: DecisaoIn, user=Depends(get_current_user)):
    if user["role"] not in ("GERENTE", "ADMIN", "DIRETOR") and "leads.transferencia_decidir" not in (user.get("permissions") or []):
        raise HTTPException(403, "A decisão é do Gerente")
    ld = await db.leads.find_one({"id": lid, "transferencia_pendente": {"$type": "object"}}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Não há transferência pendente para este lead")
    tp = ld["transferencia_pendente"]
    rot = {"manter": "Manter com o corretor atual", "transferir_manter": "Transferir e manter o agendamento", "transferir_cancelar": "Transferir e cancelar o agendamento"}
    if body.opcao not in rot:
        raise HTTPException(400, "Opção inválida")
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, f"Decisão da transferência pendente: {rot[body.opcao]} – por {user['name']} em {FMT(iso())}")}})
    if body.opcao == "manter":
        await db.leads.update_one({"id": lid}, {"$set": {"transferencia_pendente": None, "excecao_produto": {"por_id": user["id"], "por_nome": user["name"], "em": iso(), "motivo": "Mantido com o corretor (agendamento em aberto)"}}})
        return {"ok": True}
    if body.opcao == "transferir_cancelar":
        await db.agenda.update_many({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}, {"$set": {"status": "cancelado"}})
    m = await transferir(ld, user, tp["produto"], f"Decisão do gerente: {rot[body.opcao]}")
    if body.opcao == "transferir_manter" and m:
        await db.agenda.update_many({"lead_id": lid, "status": {"$in": ["agendado", "confirmado"]}}, {"$set": {"corretor_id": m["user_id"], "corretor_nome": m["nome"]}})
    if m:
        txt = (f"O agendamento de {FMT(tp['agenda']['inicio'])} passa para você." if body.opcao == "transferir_manter" else "Entre em contato com o cliente.")
        await notify("lead.atribuido", "Novo lead para você", f"{ld['nome']} – interesse em {tp['produto']['nome']}. {txt}", None, extra_users=[m["user_id"]], admins=False, link="/leads")
    return {"ok": True, "ofertado_a": (m or {}).get("nome")}


class ObsIn(BaseModel):
    texto: str


@router.post("/leads/{lid}/transferencia-pendente/observacao")
async def observar(lid: str, body: ObsIn, user=Depends(get_current_user)):
    ld = await db.leads.find_one({"id": lid, "transferencia_pendente": {"$type": "object"}}, {"_id": 0, "id": 1, "nome": 1, "corretor_id": 1, "transferencia_pendente": 1})
    if not ld:
        raise HTTPException(404, "Não há transferência pendente para este lead")
    if user["id"] != ld.get("corretor_id") and user["role"] not in ("GERENTE", "ADMIN", "DIRETOR", "SUPERVISOR"):
        raise HTTPException(403, "Sem permissão")
    if not body.texto.strip():
        raise HTTPException(400, "Escreva a observação")
    o = {"em": iso(), "por": user["name"], "texto": body.texto.strip()[:1000]}
    await db.leads.update_one({"id": lid}, {"$push": {"transferencia_pendente.observacoes": o, "historico": hist(user, f"Observação sobre a transferência pendente: {o['texto']}")}})
    g = await _gestores(ld["corretor_id"])
    await notify("lead.transferencia_pendente", "Observação do corretor", f"{user['name']} sobre o lead {ld['nome']}: {o['texto']}", None, extra_users=g, admins=not g, link=f"/leads?lead={lid}")
    return {"ok": True}
