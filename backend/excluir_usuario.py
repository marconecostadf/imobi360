"""Excluir usuário (pedido do Marcone, 29/12/2026): o gerente exclui quem é da equipe dele, abaixo dele.

O registro não é apagado do banco: some das listas e perde o acesso, mas vendas, propostas, comissões e histórico continuam com o nome.
Leads em atendimento, clientes e agendamentos futuros passam para quem o gerente escolher; plantões futuros ficam vagos; a equipe dele sobe para o superior.
O e-mail, CPF, telefone e CRECI ficam livres para um novo cadastro."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, new_id, require, audit, notify, revoke_sessions, subordinate_ids, visible_owner_ids, ROLE_LABEL
from escala_ciclo import hoje

router = APIRouter()
P = {"_id": 0}
ABAIXO_DO_GERENTE = ("SUPERVISOR", "CORRETOR", "SDR", "CONTROLADOR_CHAVES")
DESTINOS = ("CORRETOR", "SUPERVISOR", "GERENTE")
NAO_EXCLUIDO = {"excluido": {"$ne": True}}


def _leads(uid):
    return {"corretor_id": uid, "encerrado": None, "status": {"$ne": "perdido"}}


def _agenda(uid):
    return {"corretor_id": uid, "status": {"$in": ["agendado", "confirmado"]}, "inicio": {"$gt": iso()}}


async def _alvo(uid, user):
    if uid == user["id"]:
        raise HTTPException(400, "Você não pode excluir o próprio usuário")
    u = await db.users.find_one({"id": uid, **NAO_EXCLUIDO}, P)
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    if u["role"] == "ADMIN" or (u["role"] == "GERENTE_ADM" and user.get("perfil") == "GERENTE_ADM"):
        raise HTTPException(403, f"O perfil {ROLE_LABEL.get(u['role'], u['role'])} não pode ser excluído por aqui")
    if user["role"] != "ADMIN" and (u["role"] not in ABAIXO_DO_GERENTE or uid not in await subordinate_ids(user["id"])):
        raise HTTPException(403, "Você só pode excluir usuários da sua equipe")
    return u


async def _contagem(uid):
    from chaves import ABERTAS
    return {"leads": await db.leads.count_documents(_leads(uid)), "clientes": await db.people.count_documents({"owner_id": uid}),
            "agendamentos": await db.agenda.count_documents(_agenda(uid)),
            "plantoes": await db.plantoes.count_documents({"corretor_id": uid, "data": {"$gte": hoje()}}),
            "equipe": await db.users.count_documents({"superior_id": uid, **NAO_EXCLUIDO}),
            "chaves": await db.chaves_retiradas.count_documents({"corretor_id": uid, "situacao": {"$in": ABERTAS}}),
            "materiais": sum([m["qtd"] async for m in db.mat_posse.find({"corretor_id": uid, "qtd": {"$gt": 0}}, {"_id": 0, "qtd": 1})])}


async def _destinos(uid, user):
    ids = await visible_owner_ids(user)
    f = {"active": True, "pending": {"$ne": True}, "role": {"$in": list(DESTINOS)}, "id": {"$ne": uid, **({"$in": ids} if ids is not None else {})}}
    return await db.users.find(f, {"_id": 0, "id": 1, "name": 1, "role": 1}).sort("name", 1).to_list(2000)


def _precisa_destino(c):
    return bool(c["leads"] or c["clientes"] or c["agendamentos"])


@router.get("/users/{uid}/exclusao")
async def previa(uid: str, user=Depends(require("usuarios.excluir"))):
    u = await _alvo(uid, user)
    c = await _contagem(uid)
    return {"id": uid, "nome": u["name"], "contagem": c, "precisa_destino": _precisa_destino(c), "destinos": await _destinos(uid, user)}


async def _passar_leads(u, d, user):
    """Mantém etapa e status do lead. Como em toda reatribuição, o cronômetro recomeça com quem recebe."""
    from routes_crm import transferir_saida, iniciar_timer
    leads = await db.leads.find(_leads(u["id"]), P).to_list(None)
    for ld in leads:
        tm = ld.get("timer") or {}
        esperando = ld.get("status") in ("atribuido", "vencido") and not tm.get("atendido_em")
        await transferir_saida(ld, user, d["name"], "usuário excluído")
        reg = {"id": new_id(), "por_id": user["id"], "por": user["name"], "de_id": u["id"], "de": u["name"], "para_id": d["id"], "para": d["name"], "em": iso(),
               "motivo": "Usuário excluído", "mesma_equipe": False, "levar_agenda": True}
        await db.leads.update_one({"id": ld["id"]}, {"$set": {"corretor_id": d["id"], "corretor_nome": d["name"], "atribuido_em": iso(), "visto": False, "oferta": None,
                                                             **({"status": "atribuido"} if esperando else {}), **({"proprio": False} if ld.get("proprio") else {})},
                                                    "$push": {"historico_superior": reg}})
        if ld.get("status") != "convertido":
            await iniciar_timer(ld["id"])
    return len(leads)


async def _liberar_plantoes(u, user):
    from routes_escala import _set_corretor
    pls = await db.plantoes.find({"corretor_id": u["id"], "data": {"$gte": hoje()}}, P).to_list(None)
    n = 0
    for p in pls:
        p = await db.plantoes.find_one({"id": p["id"], "corretor_id": u["id"]}, P)
        if p:  # pode já ter sido liberado junto com a escala publicada
            await _set_corretor(p, None, user, f"Usuário excluído: {u['name']}", notificar=False)
        n += 1
    return n


async def _tirar_das_roletas(u):
    await db.roletas.update_many({f"temporarios.{u['id']}": {"$exists": True}}, {"$unset": {f"temporarios.{u['id']}": ""}})
    async for r in db.roletas.find({"membros.user_id": u["id"]}, P):
        i = next(k for k, m in enumerate(r["membros"]) if m["user_id"] == u["id"])
        membros = [m for m in r["membros"] if m["user_id"] != u["id"]]
        pos = r.get("pos") or 0
        await db.roletas.update_one({"id": r["id"]}, {"$set": {"membros": membros, "pos": min(pos - 1 if i < pos else pos, max(len(membros) - 1, 0)),
                                                               **({"atual": None} if (r.get("atual") or {}).get("user_id") == u["id"] else {})}})


class ExcluirIn(BaseModel):
    destino_id: Optional[str] = None


@router.post("/users/{uid}/excluir")
async def excluir(uid: str, body: ExcluirIn, user=Depends(require("usuarios.excluir"))):
    u = await _alvo(uid, user)
    c = await _contagem(uid)
    d = None
    if _precisa_destino(c):
        if not body.destino_id:
            raise HTTPException(400, "Escolha quem vai assumir os leads e clientes")
        d = next((x for x in await _destinos(uid, user) if x["id"] == body.destino_id), None)
        if not d:
            raise HTTPException(400, "Quem assume os leads e clientes precisa estar ativo e na sua equipe")
    # primeiro corta o acesso: se algo falhar no meio, é só excluir de novo
    await db.users.update_one({"id": uid}, {"$set": {"active": False}})
    await revoke_sessions(uid, "usuario_excluido")
    await db.webauthn_credentials.delete_many({"user_id": uid})
    await db.simulador_chaves.update_many({"user_id": uid, "revoked": {"$ne": True}}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "usuario_excluido"}})
    await db.password_tokens.update_many({"user_id": uid, "used": False}, {"$set": {"used": True}})
    await _tirar_das_roletas(u)
    if d:
        n = await _passar_leads(u, d, user)
        await db.people.update_many({"owner_id": uid}, {"$set": {"owner_id": d["id"]}})
        await db.agenda.update_many(_agenda(uid), {"$set": {"corretor_id": d["id"], "corretor_nome": d["name"]}})
        if n and d["id"] != user["id"]:  # um aviso só, sem dizer de quem vieram
            await notify("lead.atribuido", "Novos leads recebidos" if n > 1 else "Novo lead recebido", f"Você recebeu {n} leads." if n > 1 else "Você recebeu 1 lead.",
                         None, extra_users=[d["id"]], link="/leads", admins=False)
    await _liberar_plantoes(u, user)
    await db.users.update_many({"superior_id": uid}, {"$set": {"superior_id": u.get("superior_id")}})
    # o e-mail é único no banco: troca para liberar o endereço a um novo cadastro
    await db.users.update_one({"id": uid}, {"$set": {"excluido": True, "excluido_em": iso(), "excluido_por": user["id"], "excluido_por_nome": user["name"], "email_excluido": u.get("email"),
                                                     "email": f"excluido-{uid}@sem-email.local", "password_hash": ""}, "$unset": {"pending": "", "temp_password_hash": "", "temp_expires": ""}})
    import escala_ofertas
    await escala_ofertas.limpar(user)
    await audit(user, "usuario.excluido", "user", uid, {"nome": u["name"], "email": u.get("email"), "role": u["role"], "para": (d or {}).get("name"), "contagem": c})
    return {"ok": True, "contagem": c, "para": (d or {}).get("name")}
