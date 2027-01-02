import secrets
from datetime import datetime, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import (marca_txt, db, iso, now, new_id, get_current_user, require, audit, notify, visible_owner_ids, manager_of,
                  subordinate_ids, only_digits)
from routes_leads import require_any, hist, produtos, CadastroIn, _cadastro, to_utc

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
from roleta_plantao import eh_plantao, sync as sync_plantao, plantao_tick, avisar_sem_plantao, atribuir_unico  # noqa: E402
from roleta_escala import ligada, sync_escala, dist_info  # noqa: E402

MSG_PADRAO = {
    "acesso_whatsapp": "Olá, {NOME}! Seu acesso à Imobi360 da LUH Imóveis foi criado.\nAcesse: {LINK_DO_SISTEMA}\nLogin: {EMAIL}\nSenha provisória: {SENHA_PROVISORIA}\nNo primeiro acesso você deverá trocar a senha. Dica: instale o app na tela inicial do celular para receber as notificações.",
    "orcamento_whatsapp": "Olá, {NOME_CLIENTE}! Sou {PRIMEIRO_NOME_USUARIO}, {CARGO_USUARIO} da LUH Imóveis. Segue a simulação do lote {QUADRA}/{LOTE} no {LOTEAMENTO}: {LINK_DO_ORCAMENTO}. Qualquer dúvida, fale com {NOME_CORRETOR} pelo {TELEFONE_CORRETOR}.",
}
EST_PADRAO = {"usa_gerente": True, "usa_supervisor": True, "usa_sdr": True, "usa_diretor": False, "comissoes_nivel": {}, "nivel_off_volta_imobiliaria": True, "senha_provisoria_h": 48}


async def estrutura():
    d = await db.settings.find_one({"id": "estrutura"}, {"_id": 0}) or {}
    return {**EST_PADRAO, **{k: v for k, v in d.items() if k != "id"}}


def roles_ativos(e):
    return [r for r, k in (("ADMIN", None), ("GERENTE_ADM", None), ("DIRETOR", "usa_diretor"), ("GERENTE", "usa_gerente"), ("SUPERVISOR", "usa_supervisor"), ("CORRETOR", None), ("SDR", "usa_sdr"), ("CONTROLADOR_CHAVES", "usa_controlador_chaves")) if not k or e.get(k)]


# ---------- configurações ----------
@router.get("/config/estrutura")
async def get_estrutura(user=Depends(get_current_user)):
    e = await estrutura()
    return {**e, "roles_ativos": roles_ativos(e), "hierarquia": [r for r in ("ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR") if r in roles_ativos(e)]}


class EstruturaIn(BaseModel):
    usa_gerente: bool
    usa_supervisor: bool
    usa_sdr: bool
    usa_diretor: bool = False
    usa_controlador_chaves: Optional[bool] = None
    comissoes_nivel: dict = {}
    nivel_off_volta_imobiliaria: bool = True
    senha_provisoria_h: int = 48


@router.put("/config/estrutura")
async def put_estrutura(body: EstruturaIn, user=Depends(require("config.gerenciar"))):
    d = body.model_dump()
    if d.get("usa_controlador_chaves") is None:
        d["usa_controlador_chaves"] = bool((await estrutura()).get("usa_controlador_chaves"))
    ativos = roles_ativos(d)
    afetados = []
    async for u in db.users.find({"active": True, "pending": {"$ne": True}, "role": {"$ne": "ADMIN"}}, {"_id": 0, "id": 1, "name": 1, "role": 1, "superior_id": 1}):
        if u["role"] not in ativos:
            afetados.append({**u, "motivo": "perfil desativado"})
        elif u.get("superior_id"):
            s = await db.users.find_one({"id": u["superior_id"]}, {"_id": 0, "role": 1})
            if s and s["role"] not in ativos:
                afetados.append({**u, "motivo": "superior com perfil desativado"})
    if afetados:
        raise HTTPException(409, {"code": "reatribuir", "message": "Reatribua os vínculos afetados antes de salvar", "usuarios": afetados})
    d["senha_provisoria_h"] = max(int(d["senha_provisoria_h"]), 1)
    await db.settings.update_one({"id": "estrutura"}, {"$set": d}, upsert=True)
    await audit(user, "config.estrutura", "settings", "estrutura", d)
    return {"ok": True}


ORC_ANTIGO = "Olá, {NOME_CLIENTE}! Conforme solicitado por {NOME_CORRETOR}, segue a simulação do lote {QUADRA}/{LOTE} no {LOTEAMENTO}: {LINK_DO_ORCAMENTO}. Qualquer dúvida, fale com {NOME_CORRETOR} pelo {TELEFONE_CORRETOR}."


@router.get("/config/mensagens")
async def get_mensagens(user=Depends(get_current_user)):
    d = await db.settings.find_one({"id": "mensagens"}, {"_id": 0}) or {}
    return {k: await marca_txt(v) if (not d.get(k) or d.get(k) == ORC_ANTIGO) else d[k] for k, v in MSG_PADRAO.items()}


class MsgIn(BaseModel):
    acesso_whatsapp: str
    orcamento_whatsapp: str


@router.put("/config/mensagens")
async def put_mensagens(body: MsgIn, user=Depends(require("config.gerenciar"))):
    await db.settings.update_one({"id": "mensagens"}, {"$set": body.model_dump()}, upsert=True)
    return {"ok": True}


# ---------- usuários da equipe ----------
class EquipeUserIn(CadastroIn):
    email: str
    role: str
    superior_id: Optional[str] = None


@router.post("/equipe/usuarios")
async def criar_usuario_equipe(body: EquipeUserIn, user=Depends(require("equipe.editar"))):
    from routes_users import _issue_access
    e = await estrutura()
    if body.role not in [r for r in roles_ativos(e) if r not in ("ADMIN", "GERENTE")] and not (user["role"] == "ADMIN" and body.role == "GERENTE" and e["usa_gerente"]):
        raise HTTPException(400, "Perfil inválido para cadastro pela equipe")
    sup = body.superior_id or (user["id"] if user["role"] != "ADMIN" else None)
    if user["role"] != "ADMIN" and sup != user["id"] and sup not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "O superior deve ser você ou alguém da sua equipe")
    email = body.email.strip().lower()
    if await db.users.find_one({"email": email}):
        raise HTTPException(400, "E-mail já cadastrado")
    d = await _cadastro(None, body, exigir_creci=body.role != "SDR")
    if not d.get("phone"):
        raise HTTPException(400, "Informe o WhatsApp")
    d.update(id=new_id(), email=email, role=body.role, superior_id=sup, active=True, region="", created_at=iso(), must_change_password=True,
             password_hash="", cadastro_completo=True, created_by=user["id"], historico=[{"data": iso(), "usuario": user["name"], "descricao": "Cadastro criado"}])
    await db.users.insert_one(dict(d))
    temp, sent = await _issue_access(d["id"], email, d["name"])
    await audit(user, "usuario.criado", "user", d["id"], {"email": email, "role": body.role})
    return {"id": d["id"], "temp_password": temp, "email_sent": sent, "name": d["name"], "email": email, "phone": d["phone"]}


@router.post("/users/{uid}/acesso-whatsapp")
async def registrar_whats(uid: str, user=Depends(require_any("usuarios.gerenciar", "usuarios.resetar_senha", "equipe.editar"))):
    if user["role"] != "ADMIN" and uid not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "Fora da sua equipe")
    await db.users.update_one({"id": uid}, {"$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Acesso enviado por WhatsApp"}}})
    await audit(user, "usuario.acesso_whatsapp", "user", uid)
    return {"ok": True}


# ---------- roleta ----------
class MembroIn(BaseModel):
    user_id: str
    qtd: Optional[int] = None
    ausente: bool = False
    temporario: Optional[bool] = None  # autorizado até o fim do plantão (roleta_pedidos): salvar a roleta não o torna fixo


class RoletaIn(BaseModel):
    nome: str
    produto_id: str
    membros: list[MembroIn] = []
    qtd_padrao: int = 1
    prazo_aceite_min: int = 15
    dias: list[int] = [1, 2, 3, 4, 5, 6]
    hora_ini: str = "08:00"
    hora_fim: str = "20:00"
    h24: bool = False  # 24 horas: recebe leads o dia todo nos dias marcados; o período fica guardado, sem efeito
    status: str = "ativa"
    fora_horario: str = "fila"
    perde_vez: bool = True
    repassar_expirado: bool = True  # prazo de aceite acabou: True = próximo da roleta; False = avisa o gerente e o lead aguarda distribuição
    confirmar_excecao: bool = False
    tipo: str = "normal"
    locais: list[str] = []
    confirmacao_reenvio_min: int = 30
    forma: str = "sequencial"
    manter_ordem: bool = False
    escala: dict = {}
    confirmar_escala: bool = False


def _atende(u, pid):
    p = u.get("produto") or {"modo": "todos"}
    return p.get("modo") != "focado" or pid == "todos" or pid in p.get("itens", [])


async def equipe_ids(user):
    """Ids da equipe visível: SDR = equipe do seu gerente; None = tudo."""
    if user["role"] == "SDR":
        g = await manager_of(user["id"])
        return None if not g else list(await subordinate_ids(g["id"]) | {g["id"]})
    return await visible_owner_ids(user)


async def _corretores_scope(user):
    f = {"active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR"]}}
    ids = await equipe_ids(user)
    if ids is not None:
        f["id"] = {"$in": ids}
    return f


async def roleta_scope(user):
    ids = await equipe_ids(user)
    return {} if ids is None else {"created_by": {"$in": ids + [user["id"]]}}


@router.get("/roletas-corretores")
async def roleta_corretores(produto_id: str, user=Depends(require("roleta.gerenciar"))):
    us = await db.users.find(await _corretores_scope(user), {"_id": 0, "id": 1, "name": 1, "photo_id": 1, "produto": 1, "role": 1}).sort("name", 1).to_list(2000)
    return [{**u, "atende": _atende(u, produto_id)} for u in us]


async def _get_roleta(rid, user=None):
    r = await db.roletas.find_one({"id": rid, **(await roleta_scope(user) if user else {})}, {"_id": 0})
    if not r:
        raise HTTPException(404, "Roleta não encontrada")
    return r


@router.get("/roletas")
async def list_roletas(user=Depends(require_any("roleta.gerenciar", "leads.distribuir", "roleta.plantao"))):
    return await db.roletas.find(await roleta_scope(user), {"_id": 0, "historico": 0}).sort("nome", 1).to_list(500)


@router.get("/roletas/{rid}")
async def get_roleta(rid: str, user=Depends(require("roleta.gerenciar"))):
    return await _get_roleta(rid, user)


def _temporarios_no_editor(body, antigos):
    """Tira do corpo os participantes temporários e devolve como ficam. Quem edita a roleta mexe só nos fixos: o temporário continua até o
    fim do plantão mesmo que a tela tenha sido aberta antes da autorização, e quem já saiu não volta como fixo."""
    fixos, temps, vistos = [], [], set()
    for m in body.membros:
        a = antigos.get(m.user_id)
        marca = (a or {}).get("temporario")
        vistos.add(m.user_id)
        if marca:
            fixo = {"membro": True, "era_ausente": m.ausente} if m.temporario is False and not marca.get("membro") else {}
            temps.append({**a, "qtd": m.qtd, "ausente": m.ausente if m.temporario else bool(a.get("ausente")), "temporario": {**marca, **fixo}})
        elif not m.temporario:
            fixos.append(m)
        elif a:
            m.ausente = bool(a.get("ausente"))
            fixos.append(m)
    temps += [{**a, "temporario": {**a["temporario"], "membro": False}} for u, a in antigos.items() if a.get("temporario") and u not in vistos]
    body.membros = fixos
    return temps


async def _montar(body: RoletaIn, user, atual=None):
    if not body.nome.strip():
        raise HTTPException(400, "Informe o nome da roleta")
    prods = {p["id"]: p["nome"] for p in await produtos()} | {"todos": "Todos os produtos"}
    if body.produto_id not in prods:
        raise HTTPException(400, "Escolha o produto da roleta")
    if body.status not in ("ativa", "pausada") or body.fora_horario not in ("fila", "sdr"):
        raise HTTPException(400, "Parâmetros inválidos")
    if body.forma != "sequencial" and "roleta.forma" not in (user.get("permissions") or []) and user.get("role") != "ADMIN":
        raise HTTPException(403, "Sem permissão para configurar a forma de distribuição")
    if body.forma not in ("sequencial", "aleatoria"):
        raise HTTPException(400, "Escolha a forma de distribuição: sequencial ou aleatória")
    if body.tipo not in ("normal", "plantao") or not 5 <= body.confirmacao_reenvio_min <= 240:
        raise HTTPException(400, "Tipo de roleta ou tempo de reenvio inválido (5 a 240 min)")
    if body.tipo == "plantao":
        body.membros = []
        if body.produto_id in ("todos", "imoveis"):
            raise HTTPException(400, "A Roleta do Plantão é por empreendimento: escolha o empreendimento")
        outra = await db.roletas.find_one({"tipo": "plantao", "produto_id": body.produto_id, "id": {"$ne": (atual or {}).get("id")}}, {"_id": 0, "nome": 1})
        if outra:
            raise HTTPException(400, f"Este empreendimento já tem Roleta do Plantão ({outra['nome']})")
    if body.qtd_padrao < 1 or any(m.qtd is not None and m.qtd < 1 for m in body.membros):
        raise HTTPException(400, "Quantidade por vez deve ser ao menos 1")
    ids = [m.user_id for m in body.membros]
    if len(ids) != len(set(ids)):
        raise HTTPException(400, "Corretor repetido na roleta")
    antigos = {m["user_id"]: m for m in (atual or {}).get("membros", [])}
    ordem = ids
    temps = _temporarios_no_editor(body, antigos)
    ids = [m.user_id for m in body.membros]
    us = {u["id"]: u for u in await db.users.find({**(await _corretores_scope(user)), "id": {"$in": ids}}, {"_id": 0}).to_list(500)}
    # críticas só para quem está PARTICIPANDO (checkbox marcado); desmarcado é desconsiderado
    ativos = [m.user_id for m in body.membros if not m.ausente]
    if any(i not in us for i in ativos):
        raise HTTPException(400, "Corretor inválido ou inativo")
    for i in set(ids) - set(us):
        u = await db.users.find_one({"id": i}, {"_id": 0})
        if not u:
            raise HTTPException(400, "Corretor inválido")
        us[i] = u
    fora = [us[i]["name"] for i in ativos if not _atende(us[i], body.produto_id) and not (antigos.get(i) or {}).get("excecao")]
    if fora and not body.confirmar_excecao:
        raise HTTPException(409, {"code": "produto_nao_atendido", "message": f"Não atende este produto: {', '.join(fora)}", "nomes": fora})
    membros = []
    for m in body.membros:
        u = us[m.user_id]
        exc = (antigos.get(m.user_id) or {}).get("excecao") or ({"por_id": user["id"], "por_nome": user["name"], "em": iso()} if not _atende(u, body.produto_id) and not m.ausente else None)
        membros.append({"user_id": u["id"], "nome": u["name"], "photo_id": u.get("photo_id"), "qtd": m.qtd, "ausente": m.ausente, "excecao": exc})
    if temps:
        idx = {u: i for i, u in enumerate(ordem)}
        membros = sorted(membros + temps, key=lambda m: idx.get(m["user_id"], len(idx)))
    d = {k: v for k, v in body.model_dump().items() if k not in ("membros", "confirmar_excecao", "confirmar_escala", "escala")}
    d.update(nome=body.nome.strip(), produto_nome=prods[body.produto_id], membros=membros)
    from roleta_escala import validar_montagem
    esc = await validar_montagem(body, user, atual)
    if esc or (atual or {}).get("escala"):
        d["escala"] = esc
    return d


@router.post("/roletas")
async def criar_roleta(body: RoletaIn, user=Depends(require("roleta.gerenciar"))):
    d = await _montar(body, user)
    d.update(id=new_id(), pos=0, na_vez=0, volta={}, rodada=1, atual=None, ultimo=None, pendente=None, created_by=user["id"], created_by_nome=user["name"], created_at=iso(),
             historico=[hist(user, "Roleta criada")])
    await db.roletas.insert_one(dict(d))
    await audit(user, "roleta.criada", "roleta", d["id"], {"nome": d["nome"]})
    return {"id": d["id"], "escala": d.get("escala")}


@router.put("/roletas/{rid}")
async def editar_roleta(rid: str, body: RoletaIn, user=Depends(require("roleta.gerenciar"))):
    r = await _get_roleta(rid, user)
    if (r.get("tipo") or "normal") != body.tipo:
        raise HTTPException(400, "Não é possível mudar o tipo de uma roleta existente")
    d = await _montar(body, user, r)
    if body.tipo == "plantao":
        d["membros"] = r.get("membros", [])
    elif r.get("ordem_base") and {m["user_id"] for m in d["membros"]} == {m["user_id"] for m in r["membros"]}:
        # ordem mudada no painel nesta rodada: o editor (dados de antes) não desfaz a fila
        idx = {m["user_id"]: i for i, m in enumerate(r["membros"])}
        d["membros"].sort(key=lambda m: idx[m["user_id"]])
    regra_nova = {"qtd_padrao": d["qtd_padrao"], "qtds": {m["user_id"]: m["qtd"] for m in d["membros"]}}
    regra_atual = {"qtd_padrao": r["qtd_padrao"], "qtds": {m["user_id"]: m["qtd"] for m in r["membros"] if m["user_id"] in regra_nova["qtds"]}}
    eventos = []
    if regra_nova != regra_atual:
        iniciada = r.get("pos") or r.get("na_vez")
        if iniciada:
            d["pendente"] = regra_nova
            d["qtd_padrao"] = r["qtd_padrao"]
            for m in d["membros"]:
                m["qtd"] = regra_atual["qtds"].get(m["user_id"])
            eventos.append(f"Regra de distribuição alterada (padrão x{regra_nova['qtd_padrao']}; vale a partir da próxima volta)")
        else:
            eventos.append(f"Regra de distribuição alterada (padrão x{regra_nova['qtd_padrao']})")
    if body.tipo != "plantao" and [m["user_id"] for m in d["membros"]] != [m["user_id"] for m in r["membros"]]:
        eventos.append("Corretores/ordem da roleta alterados: " + ", ".join(m["nome"] for m in d["membros"]))
        d["pos"] = min(r.get("pos", 0), max(len(d["membros"]) - 1, 0))
        if r.get("atual") and r["atual"]["user_id"] not in {m["user_id"] for m in d["membros"]}:
            d["atual"] = None
    if d["status"] != r["status"]:
        eventos.append(f"Roleta {d['status']}")
    if d["h24"] != bool(r.get("h24")):
        eventos.append("Horário da roleta: 24 horas ligado" if d["h24"] else f"Horário da roleta: 24 horas desligado (das {d['hora_ini']} às {d['hora_fim']})")
    if d["repassar_expirado"] != r.get("repassar_expirado", True):
        eventos.append(f"Prazo para aceitar vencido: repasse ao próximo corretor {'ligado' if d['repassar_expirado'] else 'desligado'}")
    if d["forma"] != (r.get("forma") or "sequencial"):
        eventos.append(f"Forma de distribuição alterada para {'Aleatória' if d['forma'] == 'aleatoria' else 'Sequencial'} (rodada atual mantida)")
    upd = {"$set": d}
    if eventos:
        upd["$push"] = {"historico": {"$each": [hist(user, e) for e in eventos]}}
    await db.roletas.update_one({"id": rid}, upd)
    if d["status"] == "ativa":
        await processar_fila(rid)
    return {"ok": True, "pendente": bool(d.get("pendente")), "escala": d.get("escala")}


@router.delete("/roletas/{rid}")
async def excluir_roleta(rid: str, user=Depends(require("roleta.gerenciar"))):
    await _get_roleta(rid, user)
    await db.roletas.delete_one({"id": rid})
    await db.leads.update_many({"roleta.id": rid, "corretor_id": None}, {"$set": {"oferta": None, "roleta_fila": False}})
    return {"ok": True}


def dentro_horario(r, t=None):
    t = (t or now()).astimezone(TZ)
    return (t.isoweekday() % 7) in r.get("dias", []) and (bool(r.get("h24")) or r.get("hora_ini", "00:00") <= t.strftime("%H:%M") <= r.get("hora_fim", "23:59"))


def _qtd(r, m):
    return m.get("qtd") or r.get("qtd_padrao") or 1


def _participantes(r):
    return [m for m in r["membros"] if not m.get("ausente") and not m.get("sem_notificacao") and not m.get("fora_plantao")]


def _nova_rodada(r):
    r["rodada"] = int(r.get("rodada") or 1) + 1
    r["volta"], r["atual"], r["pos"], r["na_vez"] = {}, None, 0, 0
    base = r.pop("ordem_base", None)
    r["ordem_base"] = None
    if base and (r.get("tipo") == "plantao" or not r.get("manter_ordem")):  # ordem alterada vale até o fim da rodada
        idx = {u: i for i, u in enumerate(base)}
        r["membros"] = sorted(r["membros"], key=lambda m: (idx.get(m["user_id"], 10 ** 6), r["membros"].index(m)))
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": "Nova rodada: ordem de atendimento voltou à ordem padrão"})
    if r.get("pendente"):
        r["qtd_padrao"] = r["pendente"]["qtd_padrao"]
        for m in r["membros"]:
            m["qtd"] = r["pendente"]["qtds"].get(m["user_id"], m.get("qtd"))
        r["pendente"] = None
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao": "Nova regra de distribuição em vigor (nova rodada)"})


def status_rodada(r):
    """Quem já recebeu na rodada atual, quem falta e o próximo (sequencial) ou o sorteio (aleatória)."""
    ps, v = _participantes(r), r.get("volta") or {}
    falta = [m for m in ps if v.get(m["user_id"], 0) < _qtd(r, m)]
    at = r.get("atual") or {}
    prox = next((m for m in falta if m["user_id"] == at.get("user_id")), None) or (falta[0] if falta else (ps[0] if ps else None))
    sorteio = [m["nome"] for m in falta] or [m["nome"] for m in ps if m["user_id"] != r.get("ultimo") or len(ps) == 1]
    return {"forma": r.get("forma") or "sequencial", "rodada": int(r.get("rodada") or 1),
            "receberam": [m["nome"] for m in ps if v.get(m["user_id"], 0) >= _qtd(r, m)], "faltam": [m["nome"] for m in falta],
            "proximo": prox["nome"] if prox and (r.get("forma") or "sequencial") == "sequencial" else None,
            "sorteio_entre": sorteio if (r.get("forma") or "sequencial") == "aleatoria" else None}


async def marcar_notif(r):
    from notif_horario import bloqueados
    b = await bloqueados(m["user_id"] for m in r["membros"])
    for m in r["membros"]:
        m["sem_notificacao"] = m["user_id"] in b


async def _avancar(r, lead=None):
    """Escolhe o corretor da vez (sequencial ou aleatória). Regra da rodada: ninguém recebe de novo antes de todos receberem."""
    import random
    await marcar_notif(r)
    ps = _participantes(r)
    apto = {m["user_id"]: True for m in ps}
    if lead:
        from routes_meucrm import perfil_ok
        us = {u["id"]: u async for u in db.users.find({"id": {"$in": [m["user_id"] for m in ps]}}, {"_id": 0, "id": 1, "produto": 1, "perfil_atendimento": 1})}
        apto = {m["user_id"]: bool(us.get(m["user_id"])) and _atende(us[m["user_id"]], lead["produto"]["id"]) and perfil_ok(us[m["user_id"]], lead.get("tipo_imovel")) for m in ps}
    aptos = [m for m in ps if apto[m["user_id"]]]
    if not aptos:
        return None
    r.setdefault("rodada", 1)
    r["volta"] = r.get("volta") or {}
    if not [m for m in ps if r["volta"].get(m["user_id"], 0) < _qtd(r, m)]:
        _nova_rodada(r)
        ps = _participantes(r)  # a nova rodada pode ter restaurado a ordem padrão
        aptos = [m for m in ps if apto[m["user_id"]]]
    # quem acabou de recusar ou deixar o prazo vencer não recebe o MESMO lead em seguida (ex.: 2 por vez), se houver outro corretor
    aptos = [m for m in aptos if m["user_id"] != (lead or {}).get("_nao_para")] or aptos
    falta = [m for m in aptos if r["volta"].get(m["user_id"], 0) < _qtd(r, m)]
    extra = not falta
    if extra:
        # todos os que faltam nesta rodada não atendem este lead: vai para um compatível, sem contar vez
        falta = aptos
    at = r.get("atual") or {}
    m = next((x for x in falta if x["user_id"] == at.get("user_id")), None) if not extra else None
    if not m:
        if (r.get("forma") or "sequencial") == "aleatoria":
            inicio = not any(r["volta"].values())
            pool = [x for x in falta if not (inicio and x["user_id"] == r.get("ultimo") and len(falta) > 1)]
            m = random.choice(pool)
        else:
            m = falta[0]
    if (lead or {}).get("nao_conta_vez"):
        extra = True
    if not extra:
        r["volta"][m["user_id"]] = r["volta"].get(m["user_id"], 0) + 1
        cheio = r["volta"][m["user_id"]] >= _qtd(r, m)
        r["atual"] = None if cheio else {"user_id": m["user_id"]}
        r["ultimo"] = m["user_id"]
        r["pos"] = next((i for i, x in enumerate(r["membros"]) if x["user_id"] == m["user_id"]), 0) + (1 if cheio else 0)
        r["na_vez"] = 0 if cheio else r["volta"][m["user_id"]]
    r["_dist"] = {"roleta_id": r["id"], "roleta": r["nome"], "forma": r.get("forma") or "sequencial", "rodada": r["rodada"],
                  "posicao": sum(r["volta"].values()) if not extra else None, "extra": extra, "em": iso()}
    return m


async def _salvar_ponteiros(r):
    await db.roletas.update_one({"id": r["id"]}, {"$set": {k: r.get(k) for k in ("pos", "na_vez", "volta", "pendente", "qtd_padrao", "membros", "historico", "rodada", "atual", "ultimo", "ordem_base")}})


async def _avisar_gestores(r, titulo, msg, corretor_id=None, link="/roleta"):
    alvo = {r.get("created_by")}
    g = await manager_of(corretor_id) if corretor_id else None
    if g:
        alvo.add(g["id"])
    await notify("roleta.alerta", titulo, msg, None, extra_users=[x for x in alvo if x], link=link, admins=False)


async def aberta(r):
    """Roleta em funcionamento agora (Plantão: há corretores escalados no horário)."""
    if eh_plantao(r):
        await sync_plantao(r)
        return r["status"] == "ativa" and bool((r.get("turno") or {}).get("key"))
    if ligada(r):  # "Ligar à escala": só funciona com alguém de plantão agora
        await sync_escala(r)
        return r["status"] == "ativa" and dentro_horario(r) and bool(_participantes(r))
    from roleta_pedidos import garantir
    await garantir(r)
    return r["status"] == "ativa" and dentro_horario(r)


LOCKS = {}


def trava(rid):
    """Uma distribuição/mudança de ordem por vez em cada roleta (evita conflito entre o arrastar e a distribuição)."""
    import asyncio
    return LOCKS.setdefault(rid, asyncio.Lock())


async def ofertar(lead, r):
    async with trava(r["id"]):
        fresh = await db.roletas.find_one({"id": r["id"]}, {"_id": 0})
        if fresh:
            r.clear()
            r.update(fresh)
        return await _ofertar(lead, r)


async def _ofertar(lead, r):
    if eh_plantao(r):
        await sync_plantao(r)
        if len(r["membros"]) == 1:
            return await atribuir_unico(lead, r, r["membros"][0])
    fora = False
    if ligada(r):
        await sync_escala(r)
        fora = r.get("_modo") in ("roleta", "liberacao")
    elif not eh_plantao(r):
        from roleta_pedidos import aplicar
        aplicar(r)  # gravado junto com a distribuição
    PT = ("pos", "na_vez", "rodada", "volta")
    if fora:  # fora do horário / liberação: contador PRÓPRIO, separado do contador do plantão
        princ = {k: r.get(k) for k in PT}
        r.update({"pos": 0, "na_vez": 0, "rodada": 1, "volta": {}, **(r.get("fora_ptr") or {})})
    m = await _avancar(r, lead)
    if fora:
        r["fora_ptr"] = {k: r.get(k) for k in PT}
        r.update(princ)
        await db.roletas.update_one({"id": r["id"]}, {"$set": {"fora_ptr": r["fora_ptr"]}})
    await _salvar_ponteiros(r)
    if not m and eh_plantao(r) and (r.get("turno") or {}).get("key") and not lead.get("_liberado"):
        from represados import represar
        return await represar(lead, r)
    if not m and lead.get("_de_represado"):
        return None
    if not m:
        await db.leads.update_one({"id": lead["id"]}, {"$set": {"roleta_fila": True, "oferta": None}})
        await _avisar_gestores(r, "Roleta sem corretores disponíveis", f"Roleta {r['nome']}: o lead {lead['nome']} ficou na fila.")
        return None
    exp = now() + timedelta(minutes=int(r.get("prazo_aceite_min") or 15))
    of = {"corretor_id": m["user_id"], "nome": m["nome"], "roleta_id": r["id"], "em": iso(), "expira_em": iso(exp)}
    di = dist_info(r, m["user_id"]) if ligada(r) and r.get("_dist") and not fora else None
    if di:
        r["_dist"]["escala"] = di
    modo = r.get("_modo") if ligada(r) else ("escala" if eh_plantao(r) else None)
    dist = r.pop("_dist", None)
    if dist is not None and modo:
        dist["modo"] = modo
    rep = (lead.get("represado") or {}).get("desde")
    extra = {"represado_min": int((now() - datetime.fromisoformat(rep)).total_seconds() // 60)} if rep else {}
    await db.leads.update_one({"id": lead["id"]}, {"$set": {"oferta": of, "roleta_fila": False, "distribuicao": dist, **extra}, **({"$unset": {"represado": ""}} if rep else {}),
                                                   "$push": {"passagens": {"corretor_id": m["user_id"], "nome": m["nome"], "roleta_id": r["id"], "ofertado_em": iso(), "resultado": "pendente"},
                                                             "historico": {"data": iso(), "usuario": "Roleta", "descricao": f"Roleta {r['nome']}: ofertado a {m['nome']}" + (f" (plantão {di['local']} · turno {di['turno']})" if di else " (liberação de represados: ordem da roleta, sem os faltosos)" if modo == "liberacao" else " (fora do horário da escala: ordem da roleta)" if modo == "roleta" else "")}}})
    await notify("roleta.oferta", "Lead da roleta para você", (f"[{lead['origem']}] " if lead.get("captacao") else "") + f"{lead['nome']} ({lead['produto']['nome']}). Aceite em até {r.get('prazo_aceite_min', 15)} min.",
                 None, extra_users=[m["user_id"]], link="/leads", admins=False,
                 extra={"qualquer_hora": True} if r.get("h24") or m.get("temporario") else None)  # roleta 24 horas ou corretor que pediu para entrar: push mesmo fora do horário de notificações do corretor
    return m


async def enviar_para_roleta(lead, r, user=None):
    await db.leads.update_one({"id": lead["id"]}, {"$set": {"roleta": {"id": r["id"], "nome": r["nome"], "sdr_id": r.get("created_by")}},
                                                   "$push": {"historico": hist(user, f"Enviado para a roleta {r['nome']}")}})
    ab = await aberta(r)
    from represados import registrar_periodo
    em_turno = (r.get("_modo") in ("escala", "represar", "liberacao", "vago")) if ligada(r) else bool((r.get("turno") or {}).get("key")) if eh_plantao(r) else None
    await registrar_periodo(lead, r, "escala" if em_turno else "fora" if em_turno is not None else "sem_escala")
    if ab:
        return await ofertar(lead, r)
    if eh_plantao(r):
        await db.leads.update_one({"id": lead["id"]}, {"$set": {"roleta_fila": True}})
        if r["status"] == "ativa":
            await avisar_sem_plantao(r, lead)
        return None
    if ligada(r) and r["status"] == "ativa" and dentro_horario(r):
        from roleta_escala import fora_do_plantao
        return await fora_do_plantao(lead, r)
    if r.get("fora_horario") == "sdr" and r["status"] == "ativa":
        await notify("roleta.fora_horario", "Lead fora do horário da roleta", f"{lead['nome']} chegou fora do horário da roleta {r['nome']}. Distribua manualmente.",
                     None, extra_users=[r.get("created_by")], link="/leads", admins=False)
    else:
        await db.leads.update_one({"id": lead["id"]}, {"$set": {"roleta_fila": True}})
    return None


async def roleta_do_produto(pid):
    """Empreendimento com Roleta do Plantão: sempre ela (sem plantão no horário → Aguardando distribuição). Senão: roleta do produto > roleta de todos."""
    p = await db.roletas.find_one({"status": "ativa", "tipo": "plantao", "produto_id": pid}, {"_id": 0})
    if p:
        return p
    ns = await db.roletas.find({"status": "ativa", "tipo": {"$ne": "plantao"}, "produto_id": pid}, {"_id": 0}).sort("created_at", 1).to_list(50)
    if len(ns) > 1:
        return await _melhor_roleta(ns)
    return (ns[0] if ns else None) or await db.roletas.find_one({"status": "ativa", "tipo": {"$ne": "plantao"}, "produto_id": "todos"}, {"_id": 0})


async def _melhor_roleta(ns):
    """Produto com mais de uma roleta (ex.: UNIQUE STAND e TENDA UNIQUE, cada uma ligada à sua escala): o lead vai para a que tem
    plantão AGORA. Antes ia sempre para a primeira encontrada; em 10/12/2026 a vaga do Stand estava vazia e o lead caiu na ordem
    normal do Stand (Naiara, que não estava de plantão) enquanto a Tenda estava em funcionamento.
    Prioridade: ligada em turno com presença > liberação > represando > roleta comum em horário > vaga vazia > fora do horário."""
    import copy

    async def nota(r):
        if not ligada(r):
            return 3 if dentro_horario(r) else 6
        x = copy.deepcopy(r)
        await sync_escala(x, gravar=False)
        return {"escala": 0 if _participantes(x) else 2, "liberacao": 1, "represar": 2, "vago": 4}.get(x.get("_modo"), 5)
    notas = [await nota(r) for r in ns]
    return ns[min(range(len(ns)), key=lambda i: (notas[i], i))]


class ParaRoletaIn(BaseModel):
    roleta_id: str


@router.post("/leads/{lid}/roleta")
async def lead_para_roleta(lid: str, body: ParaRoletaIn, user=Depends(require("leads.distribuir"))):
    ld = await db.leads.find_one({"id": lid}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Lead não encontrado")
    if ld.get("corretor_id") or ld.get("oferta"):
        raise HTTPException(400, "Lead já atribuído ou aguardando aceite")
    m = await enviar_para_roleta(ld, await _get_roleta(body.roleta_id, user), user)
    return {"ofertado_a": m["nome"] if m else None}


async def _resolver_oferta(ld, resultado, user=None):
    of = ld["oferta"]
    await db.leads.update_one({"id": ld["id"], "passagens.resultado": "pendente"},
                              {"$set": {"passagens.$.resultado": resultado, "passagens.$.resolvido_em": iso(), "oferta": None}})
    r = await db.roletas.find_one({"id": of["roleta_id"]}, {"_id": 0})
    return of, r


@router.get("/leads-ofertas")
async def minhas_ofertas(user=Depends(require("leads.ver"))):
    from rodada_crm import mascarar
    itens = [mascarar(x, user) for x in await db.leads.find({"oferta.corretor_id": user["id"]}, {"_id": 0, "historico": 0, "observacoes": 0}).to_list(100)]
    for x in itens:  # contagem regressiva pelo relógio do servidor (o do aparelho pode estar errado)
        of = x["oferta"]
        fim = datetime.fromisoformat(of["expira_em"])
        of["restante_s"] = max((fim - now()).total_seconds(), 0)
        of["total_s"] = (fim - datetime.fromisoformat(of["em"])).total_seconds()
    return itens


@router.post("/leads/{lid}/aceitar")
async def aceitar(lid: str, user=Depends(require("leads.ver"))):
    ld = await db.leads.find_one({"id": lid, "oferta.corretor_id": user["id"]}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Oferta não encontrada ou expirada")
    if ld["oferta"]["expira_em"] < iso():
        raise HTTPException(400, "O prazo para aceitar este lead expirou")
    await _resolver_oferta(ld, "aceito")
    await db.leads.update_one({"id": lid}, {"$set": {"corretor_id": user["id"], "corretor_nome": user["name"], "status": "atribuido", "atribuido_em": iso(), "visto": False},
                                            "$push": {"historico": hist(user, "Aceitou o lead da roleta")}})
    from routes_crm import iniciar_timer
    await iniciar_timer(lid)
    return {"ok": True}


async def _passar_adiante(ld, r, resultado):
    if r:
        uid = ld["oferta"]["corretor_id"]
        if r.get("perde_vez", True):
            r["atual"] = None if (r.get("atual") or {}).get("user_id") == uid else r.get("atual")
        elif (r.get("volta") or {}).get(uid):
            r["volta"][uid] -= 1
    if r:
        repassa = resultado == "recusado" or r.get("repassar_expirado", True)
        await _avisar_gestores(r, "Lead não aceito" if resultado == "recusado" else "Lead expirado sem aceite",
                               f"{ld['nome']} {'recusado' if resultado == 'recusado' else 'não foi aceito no prazo'} por {ld['oferta']['nome']} (roleta {r['nome']})." + ("" if repassa else " O lead está em Aguardando distribuição."),
                               ld["oferta"]["corretor_id"], "/roleta" if repassa else "/leads?tab=aguardando")
        if not repassa:
            await _salvar_ponteiros(r)
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"roleta_fila": False}, "$push": {"historico": {"data": iso(), "usuario": "Roleta", "descricao": "Repasse automático desligado nesta roleta: aguardando distribuição"}}})
            return
        ld2 = {**await db.leads.find_one({"id": ld["id"]}, {"_id": 0}), "_nao_para": ld["oferta"]["corretor_id"]}
        if await aberta(r):
            await ofertar(ld2, r)
        else:
            await _salvar_ponteiros(r)
            await db.leads.update_one({"id": ld["id"]}, {"$set": {"roleta_fila": True}})


@router.post("/leads/{lid}/recusar")
async def recusar(lid: str, user=Depends(require("leads.ver"))):
    ld = await db.leads.find_one({"id": lid, "oferta.corretor_id": user["id"]}, {"_id": 0})
    if not ld:
        raise HTTPException(404, "Oferta não encontrada")
    _, r = await _resolver_oferta(ld, "recusado")
    await db.leads.update_one({"id": lid}, {"$push": {"historico": hist(user, "Recusou o lead da roleta")}})
    await _passar_adiante(ld, r, "recusado")
    return {"ok": True}


class AusenteIn(BaseModel):
    ausente: bool


async def checar_reinclusao(r, m):
    """Membro desmarcado volta a participar: passa pelas mesmas críticas da tela de edição da roleta."""
    u = await db.users.find_one({"id": m["user_id"], "active": True, "pending": {"$ne": True}, "role": {"$in": ["CORRETOR", "SUPERVISOR"]}}, {"_id": 0})
    if not u:
        raise HTTPException(400, f"{m['nome']} está inativo ou com cadastro pendente: não pode voltar a participar")
    if r.get("tipo") != "plantao" and not _atende(u, r["produto_id"]) and not m.get("excecao"):
        raise HTTPException(400, f"{m['nome']} não atende este produto: edite a roleta e marque a participação para registrar a exceção")


@router.post("/roletas/{rid}/membros/{uid}/ausente")
async def marcar_ausente(rid: str, uid: str, body: AusenteIn, user=Depends(require("roleta.gerenciar"))):
    r = await _get_roleta(rid, user)
    m = next((m for m in r["membros"] if m["user_id"] == uid), None)
    if not m:
        raise HTTPException(404, "Corretor não está na roleta")
    if not body.ausente:
        await checar_reinclusao(r, m)
    await db.roletas.update_one({"id": rid, "membros.user_id": uid}, {"$set": {"membros.$.ausente": body.ausente},
                                                                       "$push": {"historico": hist(user, f"{m['nome']} {'ausente' if body.ausente else 'disponível'}")}})
    return {"ok": True}


@router.get("/roletas/{rid}/painel")
async def painel_roleta(rid: str, de: Optional[str] = None, ate: Optional[str] = None, user=Depends(require_any("roleta.gerenciar", "roleta.plantao"))):
    r = await _get_roleta(rid, user)
    aberta_agora = await aberta(r)
    hoje = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0).astimezone(ZoneInfo("UTC")).isoformat()
    de = to_utc(de + "T00:00:00-03:00") if de else None
    ate = to_utc(ate + "T23:59:59-03:00") if ate else None
    rows = {m["user_id"]: {"user_id": m["user_id"], "nome": m["nome"], "ausente": bool(m.get("ausente")), "qtd": _qtd(r, m), "na_volta": r.get("volta", {}).get(m["user_id"], 0), "hoje": 0, "periodo": 0,
                           "aceitos": 0, "recusados": 0, "expirados": 0, "_t": []} for m in r["membros"]}
    async for ld in db.leads.find({"passagens.roleta_id": rid}, {"_id": 0, "passagens": 1}):
        for p in ld.get("passagens", []):
            if p.get("roleta_id") != rid or p["corretor_id"] not in rows:
                continue
            x = rows[p["corretor_id"]]
            if p["ofertado_em"] >= hoje:
                x["hoje"] += 1
            if (not de or p["ofertado_em"] >= de) and (not ate or p["ofertado_em"] <= ate):
                x["periodo"] += 1
                if p["resultado"] in ("aceito", "recusado", "expirado"):
                    x[p["resultado"] + "s"] += 1
                if p["resultado"] == "aceito" and p.get("resolvido_em"):
                    x["_t"].append((datetime.fromisoformat(p["resolvido_em"]) - datetime.fromisoformat(p["ofertado_em"])).total_seconds() / 60)
    for x in rows.values():
        t = x.pop("_t")
        x["tempo_medio_aceite_min"] = round(sum(t) / len(t), 1) if t else None
    vez = r["membros"][r["pos"]] if r["membros"] and r["pos"] < len(r["membros"]) else None
    fila = await db.leads.count_documents({"roleta.id": rid, "roleta_fila": True, "corretor_id": None})
    await marcar_notif(r)
    if ligada(r) and r.get("_modo") == "roleta":
        # fora do horário a roleta ligada usa o contador PRÓPRIO (fora_ptr): o "Próximo" do painel deve ser o desse contador
        # (10/12/2026: o painel mostrava Jacinta e o lead foi para a Naiara)
        r = {**r, "pos": 0, "na_vez": 0, "rodada": 1, "volta": {}, **(r.get("fora_ptr") or {})}
        for m in r["membros"]:
            rows[m["user_id"]]["na_volta"] = r["volta"].get(m["user_id"], 0)
    rod = status_rodada(r)
    vez = next((m for m in r["membros"] if m["nome"] == rod["proximo"]), None) if rod["proximo"] else None
    for m in r["membros"]:
        rows[m["user_id"]]["recebeu_rodada"] = rows[m["user_id"]]["na_volta"] >= _qtd(r, m)
        rows[m["user_id"]]["fora_notificacoes"] = bool(m.get("sem_notificacao"))
        rows[m["user_id"]]["fora_plantao"] = bool(m.get("fora_plantao"))
    return {"pos": r["pos"], "da_vez": vez and vez["user_id"], "na_vez": r.get("na_vez", 0), "em_funcionamento": aberta_agora, "tipo": r.get("tipo") or "normal", **rod,
            "fila": fila, "linhas": list(rows.values()), "historico": r.get("historico", [])[-50:], "pendente": r.get("pendente")}


async def processar_fila(rid=None):
    q = {"status": "ativa", **({"id": rid} if rid else {})}
    async for r in db.roletas.find(q, {"_id": 0}):
        if not await aberta(r):
            continue
        async for ld in db.leads.find({"roleta.id": r["id"], "roleta_fila": True, "corretor_id": None, "oferta": None, "represado": {"$exists": False}}, {"_id": 0}).sort("created_at", 1):
            r = await db.roletas.find_one({"id": r["id"]}, {"_id": 0})
            if not await ofertar(ld, r):
                break


async def roleta_tick():
    from roleta_pedidos import tick as pedidos_tick
    await pedidos_tick()
    await plantao_tick()
    from represados import tick as represados_tick
    await represados_tick()
    from captacao import triagem_tick
    await triagem_tick()
    from roleta_escala import escala_tick
    await escala_tick()
    async for ld in db.leads.find({"oferta.expira_em": {"$lt": iso()}}, {"_id": 0}):
        _, r = await _resolver_oferta(ld, "expirado")
        await db.leads.update_one({"id": ld["id"]}, {"$push": {"historico": {"data": iso(), "usuario": "Roleta", "descricao": f"Não atendido por {ld['oferta']['nome']} (prazo expirado)"}}})
        await _passar_adiante(ld, r, "expirado")
    await processar_fila()
    async for s in db.solicitacoes.find({"status": {"$in": ["nova", "em_elaboracao"]}, "prazo_retorno": {"$lt": iso()}, "alerta_atraso": {"$ne": True}}, {"_id": 0}):
        await db.solicitacoes.update_one({"id": s["id"]}, {"$set": {"alerta_atraso": True}})
        g = await manager_of(s["corretor_id"])
        alvo = ([s["sdr_id"]] if s.get("sdr_id") else s.get("sdrs_fila", [])) + ([g["id"]] if g else [])
        await notify("solicitacao.atrasada", "Solicitação de simulação fora do prazo", f"#{s['numero']} de {s['corretor_nome']} para {s['cliente_nome']} passou do prazo de retorno.",
                     None, extra_users=alvo, link="/solicitacoes", admins=False)


# ---------- solicitações de simulação ----------
class SolIn(BaseModel):
    lead_id: Optional[str] = None
    cliente_id: Optional[str] = None
    loteamento_id: str
    lote_ids: list[str]
    entrada: str = ""
    prazo: str = ""
    observacoes: str = ""
    prazo_retorno: Optional[str] = None
    sdr_id: Optional[str] = None


async def _sdrs_da_equipe(corretor_id):
    e = await estrutura()
    if e["usa_sdr"]:
        g = await manager_of(corretor_id)
        q = {"role": "SDR", "active": True, "pending": {"$ne": True}}
        sdrs = await db.users.find({**q, "superior_id": {"$in": [g["id"]] + list(await subordinate_ids(g["id"]))}} if g else q, {"_id": 0, "id": 1, "name": 1}).to_list(100)
        if not sdrs:
            sdrs = await db.users.find(q, {"_id": 0, "id": 1, "name": 1}).to_list(100)
        if sdrs:
            return sdrs
    g = await manager_of(corretor_id)
    return [g] if g else await db.users.find({"role": "ADMIN", "active": True}, {"_id": 0, "id": 1, "name": 1}).to_list(10)


@router.get("/solicitacoes-sdrs")
async def sdrs_opcoes(user=Depends(require("orcamento.solicitar"))):
    return [{"id": s["id"], "name": s["name"]} for s in await _sdrs_da_equipe(user["id"])]


async def sol_scope(user, atender=False):
    if user["role"] == "ADMIN":
        return {}
    if "solicitacoes.atender" in user["permissions"]:
        if user["role"] == "SDR":
            return {"$or": [{"sdr_id": user["id"]}, {"sdr_id": None, "sdrs_fila": user["id"]}]}
        ids = await visible_owner_ids(user)
        return {"$or": [{"corretor_id": {"$in": ids}}, {"sdr_id": user["id"]}, {"sdrs_fila": user["id"]}]}
    if atender:
        raise HTTPException(403, "Sem permissão para atender solicitações")
    return {"corretor_id": user["id"]}


async def get_sol(sid, user, atender=False):
    s = await db.solicitacoes.find_one({"id": sid, **(await sol_scope(user, atender))}, {"_id": 0})
    if not s:
        raise HTTPException(404, "Solicitação não encontrada")
    return s


@router.post("/solicitacoes")
async def criar_sol(body: SolIn, user=Depends(require("orcamento.solicitar"))):
    if not body.lote_ids:
        raise HTTPException(400, "Selecione ao menos um lote")
    if body.lead_id:
        ld = await db.leads.find_one({"id": body.lead_id, "corretor_id": user["id"]}, {"_id": 0})
        if not ld:
            raise HTTPException(400, "Lead não encontrado")
        nome, tel, cid = ld["nome"], ld["telefone"], ld.get("cliente_id")
    elif body.cliente_id:
        ids = await visible_owner_ids(user)
        p = await db.people.find_one({"id": body.cliente_id, **({} if ids is None else {"owner_id": {"$in": ids}})}, {"_id": 0})
        if not p:
            raise HTTPException(400, "Cliente não encontrado")
        nome, tel, cid = p["nome"], p.get("whatsapp") or "", p["id"]
    else:
        raise HTTPException(400, "Informe o cliente ou lead")
    l = await db.loteamentos.find_one({"id": body.loteamento_id}, {"_id": 0, "id": 1, "nome": 1, "organizacao": 1})
    if not l:
        raise HTTPException(400, "Loteamento inválido")
    lots = await db.lots.find({"id": {"$in": body.lote_ids}, "loteamento_id": l["id"]}, {"_id": 0}).to_list(50)
    if len(lots) != len(set(body.lote_ids)) or any(not (x["status"] == "disponivel" or (x["status"] == "reservado" and x.get("reserva_corretor_id") == user["id"])) for x in lots):
        raise HTTPException(400, "Selecione apenas lotes disponíveis ou reservados por você")
    sdrs = await _sdrs_da_equipe(user["id"])
    if body.sdr_id and body.sdr_id not in [s["id"] for s in sdrs]:
        raise HTTPException(400, "SDR inválido")
    sdr = next((s for s in sdrs if s["id"] == body.sdr_id), None)
    seq = (await db.counters.find_one_and_update({"id": "solicitacoes"}, {"$inc": {"seq": 1}}, upsert=True, return_document=True))["seq"]
    d = {"id": new_id(), "numero": seq, "corretor_id": user["id"], "corretor_nome": user["name"], "corretor_phone": user.get("phone"),
         "lead_id": body.lead_id, "cliente_id": cid, "cliente_nome": nome, "cliente_telefone": only_digits(tel),
         "loteamento_id": l["id"], "loteamento_nome": l["nome"], "organizacao": l.get("organizacao"), "lote_ids": body.lote_ids,
         "lotes": [{"id": x["id"], "quadra": x["quadra"], "lote": x["lote"], "valor": x.get("valor_final")} for x in lots],
         "condicao": {"entrada": body.entrada, "prazo": body.prazo, "observacoes": body.observacoes}, "prazo_retorno": to_utc(body.prazo_retorno) if body.prazo_retorno else None,
         "sdr_id": sdr["id"] if sdr else None, "sdr_nome": sdr["name"] if sdr else None, "sdrs_fila": [s["id"] for s in sdrs],
         "status": "nova", "orcamento_ids": [], "envios": [], "created_at": iso(), "historico": [hist(user, "Solicitação criada" + (f" para {sdr['name']}" if sdr else " (fila de SDRs)"))]}
    await db.solicitacoes.insert_one(dict(d))
    await notify("solicitacao.nova", "Nova solicitação de simulação", f"{user['name']} pediu simulação para {nome} ({l['nome']}, {len(lots)} lote(s)).",
                 None, extra_users=[sdr["id"]] if sdr else d["sdrs_fila"], link="/solicitacoes", admins=False)
    if body.lead_id:
        await db.leads.update_one({"id": body.lead_id}, {"$push": {"historico": hist(user, f"Solicitou simulação #{seq} ao SDR")}})
    return {"id": d["id"], "numero": seq}


@router.get("/solicitacoes")
async def list_sol(status: Optional[str] = None, corretor_id: Optional[str] = None, loteamento_id: Optional[str] = None, de: Optional[str] = None,
                   ate: Optional[str] = None, user=Depends(require_any("orcamento.solicitar", "solicitacoes.atender"))):
    f = await sol_scope(user)
    for k, v in (("status", status), ("corretor_id", corretor_id), ("loteamento_id", loteamento_id)):
        if v:
            f[k] = v
    if de or ate:
        f["created_at"] = {**({"$gte": de} if de else {}), **({"$lte": ate + "T23:59:59.999999+00:00"} if ate else {})}
    return await db.solicitacoes.find(f, {"_id": 0}).sort("created_at", -1).to_list(2000)


@router.get("/solicitacoes/{sid}")
async def detalhe_sol(sid: str, user=Depends(require_any("orcamento.solicitar", "solicitacoes.atender"))):
    s = await get_sol(sid, user)
    s["orcamentos"] = await db.orcamentos.find({"id": {"$in": s["orcamento_ids"]}, "excluido": {"$ne": True}}, {"_id": 0, "id": 1, "numero": 1, "quadra": 1, "lote": 1, "status": 1, "public_token": 1}).to_list(50)
    return s


class SolStatusIn(BaseModel):
    status: str
    motivo: str = ""


@router.post("/solicitacoes/{sid}/status")
async def status_sol(sid: str, body: SolStatusIn, user=Depends(require_any("orcamento.solicitar", "solicitacoes.atender"))):
    s = await get_sol(sid, user)
    if body.status not in ("em_elaboracao", "cancelada") or s["status"] in ("enviada", "cancelada"):
        raise HTTPException(400, "Mudança de status inválida")
    if body.status == "em_elaboracao" and "solicitacoes.atender" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    st = {"status": body.status, **({"sdr_id": user["id"], "sdr_nome": user["name"], "inicio_atendimento": iso()} if body.status == "em_elaboracao" else {})}
    await db.solicitacoes.update_one({"id": sid}, {"$set": st, "$push": {"historico": hist(user, ("Assumiu a solicitação" if body.status == "em_elaboracao" else f"Cancelada {body.motivo}").strip())}})
    if body.status == "cancelada" and user["id"] != s["corretor_id"]:
        await notify("solicitacao.cancelada", "Solicitação de simulação cancelada", f"#{s['numero']} ({s['cliente_nome']}) cancelada por {user['name']}.", None, extra_users=[s["corretor_id"]], admins=False)
    return {"ok": True}


class EnvioIn(BaseModel):
    orcamento_id: str
    para: str
    numero: str


@router.post("/solicitacoes/{sid}/envio")
async def envio_sol(sid: str, body: EnvioIn, user=Depends(require("solicitacoes.atender"))):
    s = await get_sol(sid, user, atender=True)
    if body.orcamento_id not in s["orcamento_ids"] or body.para not in ("cliente", "corretor"):
        raise HTTPException(400, "Simulação inválida para esta solicitação")
    num = only_digits(body.numero)
    if len(num) < 10:
        raise HTTPException(400, "Número de WhatsApp inválido")
    o = await db.orcamentos.find_one({"id": body.orcamento_id, "excluido": {"$ne": True}}, {"_id": 0})
    if not o:
        raise HTTPException(400, "Esta simulação foi excluída automaticamente (vencida há mais de 5 dias ou já virou venda)")
    if o.get("status") != "valido":
        raise HTTPException(400, "Simulação aguardando aprovação de desconto — envie após a aprovação")
    from routes_crm import criar_link, _url
    tok = await criar_link(o, user, "whatsapp", body.para, num, sol_id=sid)
    ev = {"data": iso(), "usuario": user["name"], "para": body.para, "numero": num, "orcamento": o["numero"]}
    await db.solicitacoes.update_one({"id": sid}, {"$set": {"status": "enviada", "enviada_em": s.get("enviada_em") or iso(), "sdr_id": s.get("sdr_id") or user["id"], "sdr_nome": s.get("sdr_nome") or user["name"]},
                                                   "$push": {"envios": ev, "historico": hist(user, f"Simulação #{o['numero']} enviada por WhatsApp ao {body.para} ({num})")}})
    if s.get("lead_id"):
        await db.leads.update_one({"id": s["lead_id"]}, {"$push": {"historico": hist(user, f"Simulação #{o['numero']} enviada ao {body.para} por WhatsApp ({num})")}})
    if body.para == "cliente":
        await notify("solicitacao.enviada", "Simulação enviada ao cliente", f"{user['name']} enviou a simulação #{o['numero']} ({__import__('routes_crm').lote_txt(o)}) para {s['cliente_nome']}.",
                     None, extra_users=[s["corretor_id"]], link=f"/orcamentos/{body.orcamento_id}", admins=False)
    return {"public_token": tok, "url": _url(tok)}


@router.get("/solicitacoes-painel")
async def painel_sol(user=Depends(require("solicitacoes.atender"))):
    por_sdr, por_cor, tempos, atrasadas = {}, {}, [], 0
    agora = iso()
    async for s in db.solicitacoes.find(await sol_scope(user), {"_id": 0}):
        k = s.get("sdr_nome") or "Fila (sem SDR)"
        por_sdr[k] = por_sdr.get(k, 0) + 1
        por_cor[s["corretor_nome"]] = por_cor.get(s["corretor_nome"], 0) + 1
        if s.get("enviada_em"):
            tempos.append((datetime.fromisoformat(s["enviada_em"]) - datetime.fromisoformat(s["created_at"])).total_seconds() / 60)
        if s["status"] in ("nova", "em_elaboracao") and s.get("prazo_retorno") and s["prazo_retorno"] < agora:
            atrasadas += 1
    return {"por_sdr": por_sdr, "por_corretor": por_cor, "tempo_medio_min": round(sum(tempos) / len(tempos), 1) if tempos else None, "atrasadas": atrasadas}
