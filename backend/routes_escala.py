import io
import re
from datetime import datetime, timedelta, date
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel

from core import db, iso, new_id, audit, notify, require, require_any, subordinate_ids, logger
import escala_gen

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
CFG_PADRAO = {"lembrete_hora": "18:00", "trocas_aprovacao": False, "oferecer_vaga": True, "aviso_antecipado_h": 24, "regra_dupla": True, "regra_consecutivo": True, "lixeira_dias": 30, "aviso_vespera_ativo": True, "aviso_antes_ativo": True, "aviso_antes_h": 2}
SOL_TIPOS = {"mudar_dia": "Mudar dia/período", "mudar_local": "Mudar local", "folga": "Folga/indisponibilidade", "extra": "Plantão extra",
             "regra": "Alterar regra fixa/recorrente", "outro": "Outro"}
SOL_STATUS = ["pendente", "atendida", "parcial", "nao_atendida", "cancelada"]
P = {"_id": 0}


def nomes_curtos(nomes):
    """Apresentação da escala: só o primeiro nome (com a inicial do sobrenome quando dois coincidem)."""
    cheios = {n.strip() for n in nomes if n}
    cont = {}
    for n in cheios:
        cont[n.split()[0].lower()] = cont.get(n.split()[0].lower(), 0) + 1
    out = {n: (f"{n.split()[0]} {n.split()[-1][0]}." if cont[n.split()[0].lower()] > 1 and len(n.split()) > 1 else n.split()[0]) for n in cheios}
    return lambda n: out.get(n.strip(), n.split()[0]) if n else n


def br(d):
    return date.fromisoformat(d).strftime("%d/%m/%Y")

import escala_ofertas


def desc_pl(p):
    return f"{p['local_nome']} · {br(p['data'])} · {p['periodo_nome']} ({p['inicio']}–{p['fim']})"


def gestor(user):
    return "escala.gerenciar" in user["permissions"] or "escala.montar" in user["permissions"]


async def cfg():
    return {**CFG_PADRAO, **((await db.settings.find_one({"id": "escala"}, P)) or {})}


async def cadeia(uid):
    """Supervisor e gerente acima do corretor (estrutura ativa)."""
    out, seen = [], set()
    cur = await db.users.find_one({"id": uid}, P)
    while cur and cur.get("superior_id") and cur["superior_id"] not in seen:
        seen.add(cur["superior_id"])
        cur = await db.users.find_one({"id": cur["superior_id"], "active": True}, P)
        if cur and cur["role"] in ("SUPERVISOR", "GERENTE", "GERENTE_ADM", "ADMIN"):
            out.append(cur["id"])
    if not any(True for _ in out) or (cur and cur.get("role") == "GERENTE" and not cur.get("superior_id")):
        from core import admin_principal_id
        adm = await admin_principal_id()
        if adm and adm not in out and out:
            out.append(adm)  # hierarquia: acima do Gerente fica o Gerente Administrativo/Administrador
    return out


async def avisar(uids, titulo, msg, link="/escala", admins=False, evento="escala"):
    uids = [u for u in set(uids) if u]
    if uids or admins:
        await notify(evento, titulo, msg, extra_users=uids, link=link, admins=admins)


async def avisar_vaga(e, p):
    """Escala publicada com plantão vago: avisa o Gerente responsável (painel) com o link para preencher."""
    g = await db.users.find_one({"name": e.get("created_by"), "active": True}, {"_id": 0, "id": 1})
    await notify("escala", "Plantão vago", f"Plantão vago na escala {e.get('nome') or ''}: {desc_pl(p)}. Preencher vaga.",
                 extra_users=[g["id"]] if g else [], admins=not g,
                 link=f"/escala?aba=montar&editar={e['id']}&st={e['status']}&vdata={p['data']}&vlocal={p['local_id']}&vper={p['periodo_id']}")


async def log(escala_id, plantao_id, user, descricao):
    await db.escala_log.insert_one({"id": new_id(), "escala_id": escala_id, "plantao_id": plantao_id, "usuario_id": user["id"] if user else None,
                                    "usuario": user["name"] if user else "Sistema", "descricao": descricao, "em": iso()})
    if escala_id:
        await db.escalas.update_one({"id": escala_id}, {"$set": {"updated_at": iso(), "updated_by": user["name"] if user else "Sistema"}})


def _montar():
    from routes_leads import require_any
    return require_any("escala.gerenciar", "escala.montar")


async def _editavel(eid):
    """Escala publicada: as mudanças passam pela cópia de trabalho (alterações pendentes)."""
    e = await get_esc(eid)
    if e["status"] == "publicada":
        raise HTTPException(400, "Escala publicada: abra em Montar → Abrir/Editar para alterar (alterações pendentes)")
    return e


async def get_pl(pid):
    p = await db.plantoes.find_one({"id": pid}, P)
    if not p:
        raise HTTPException(404, "Plantão não encontrado")
    return p


async def get_esc(eid):
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    return e


# ---------- locais ----------
class Periodo(BaseModel):
    id: Optional[str] = None
    nome: str
    inicio: str
    fim: str
    vagas: int = 1
    turno: Optional[str] = None


class LocalIn(BaseModel):
    nome: str = ""
    tipo: str = "empreendimento"
    empreendimento_id: Optional[str] = None
    dias: list[int] = []
    periodos: list[Periodo] = []
    ativo: bool = True
    prioridade: Optional[int] = 99
    qtd: dict = {}
    um_plantao_por_dia: bool = False
    qtd_corretores_dia: Optional[int] = None
    lat: Optional[float] = None  # localização do plantão (presença com GPS)
    lng: Optional[float] = None
    raio_m: Optional[int] = 300
    ponto_proprio: bool = False  # plantão fora do produto (ação de rua etc.): ponto coletado no próprio local


def _perm_um(user, antes, depois):
    if bool(antes) != bool(depois) and "escala.local_um_plantao" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão para ligar/desligar \"mesmo corretor nos dois plantões\"")


async def _local_doc(body: LocalIn):
    _valida_coord(body.lat, body.lng)
    if body.tipo not in ("empreendimento", "avulso"):
        raise HTTPException(400, "Tipo de local inválido")
    nome = body.nome.strip()
    if body.tipo == "empreendimento":
        emp = await db.loteamentos.find_one({"id": body.empreendimento_id, "parent_id": None}, {"_id": 0, "nome": 1})
        if not emp:
            raise HTTPException(400, "Selecione o empreendimento")
        nome = nome or emp["nome"]
    if not nome:
        raise HTTPException(400, "Informe o nome do local")
    if not body.periodos or len(body.periodos) > 2:
        raise HTTPException(400, "Informe um ou dois períodos")
    if any(d < 0 or d > 6 for d in body.dias) or not body.dias:
        raise HTTPException(400, "Selecione os dias da semana com plantão")
    pers = []
    for p in body.periodos:
        if not p.nome.strip() or len(p.inicio) != 5 or len(p.fim) != 5 or p.inicio >= p.fim or p.vagas < 1:
            raise HTTPException(400, "Período inválido: nome, horário inicial < final e vagas ≥ 1")
        if p.turno not in (None, "", "manha", "tarde", "outro"):
            raise HTTPException(400, "Turno inválido")
        pers.append({**p.model_dump(), "id": p.id or new_id(), "nome": p.nome.strip(), "turno": p.turno or None})
    qtd = {}
    for dia, cols in (body.qtd or {}).items():
        if not str(dia).isdigit() or int(dia) not in body.dias or not isinstance(cols, dict):
            continue
        for pid, v in cols.items():
            v = str(v).strip().upper()
            if v in ("", "NONE"):
                continue
            if v != "TODOS" and not (v.isdigit() and int(v) >= 1):
                raise HTTPException(400, "Quantidade por dia inválida (número ≥ 1 ou TODOS)")
            qtd.setdefault(str(dia), {})[pid] = "TODOS" if v == "TODOS" else int(v)
    proprio = body.tipo == "avulso" or bool(body.ponto_proprio)  # ponto coletado no próprio local (não usa o do produto)
    qcd = None
    if len(pers) == 2:  # Etapa 11: quantidade de corretores no dia (1 = o mesmo faz manhã e tarde)
        if body.qtd_corretores_dia is None or int(body.qtd_corretores_dia) < 1:
            raise HTTPException(400, "Informe a quantidade de corretores no dia (1 = o mesmo corretor faz manhã e tarde)")
        qcd = int(body.qtd_corretores_dia)
        if qcd == 1:
            pers = [{**p, "vagas": 1} for p in pers]
            qtd = {d: {pid: 1 for pid in cols} for d, cols in qtd.items()}
    return {"nome": nome, "tipo": body.tipo, "empreendimento_id": body.empreendimento_id if body.tipo == "empreendimento" else None,
            "dias": sorted(set(body.dias)), "periodos": pers, "ativo": body.ativo, "prioridade": max(1, int(body.prioridade or 99)), "qtd": qtd,
            "um_plantao_por_dia": bool(body.um_plantao_por_dia) and qcd != 1, "qtd_corretores_dia": qcd,
            "ponto_proprio": body.tipo == "empreendimento" and bool(body.ponto_proprio),
            "lat": body.lat if proprio else None, "lng": body.lng if proprio else None, "raio_m": _raio(body.raio_m)}  # presença com GPS (Etapa 0)


def _raio(v):
    return min(5000, max(20, int(v or 300)))


def _valida_coord(lat, lng):
    if (lat is None) != (lng is None):
        raise HTTPException(400, "Informe latitude E longitude (ou deixe as duas em branco)")
    if lat is not None and not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(400, "Latitude/longitude inválidas")


@router.get("/plantao-locais")
async def list_locais(user=Depends(require_any("escala.ver", "escala.geral"))):
    out = await db.plantao_locais.find({}, P).collation({"locale": "pt", "strength": 1}).sort("nome", 1).to_list(200)
    ids = list({l["empreendimento_id"] for l in out if l.get("empreendimento_id")})
    prods = {e["id"]: e async for e in db.loteamentos.find({"id": {"$in": ids}}, {"_id": 0, "id": 1, "lat": 1, "lng": 1, "localizacao_em": 1, "localizacao_por": 1, "localizacao_precisao_m": 1})}
    for l in out:  # local de empreendimento: o ponto do plantão é a localização do produto (só leitura aqui)
        if l.get("empreendimento_id") and not l.get("ponto_proprio"):
            l["ponto_produto"] = prods.get(l["empreendimento_id"]) or {}
    return sorted(out, key=escala_gen.prio_de)


@router.post("/plantao-locais")
async def criar_local(body: LocalIn, user=Depends(require("escala.gerenciar"))):
    _perm_um(user, False, body.um_plantao_por_dia)
    d = {"id": new_id(), **await _local_doc(body), "created_at": iso()}
    await db.plantao_locais.insert_one(dict(d))
    await audit(user, "escala.local_criado", "plantao_local", d["id"], {"nome": d["nome"]})
    return d


@router.put("/plantao-locais/{lid}")
async def editar_local(lid: str, body: LocalIn, user=Depends(require("escala.gerenciar"))):
    antes = await db.plantao_locais.find_one({"id": lid}, P)
    if not antes:
        raise HTTPException(404, "Local não encontrado")
    _perm_um(user, antes.get("um_plantao_por_dia"), body.um_plantao_por_dia)
    d = await _local_doc(body)
    await db.plantao_locais.update_one({"id": lid}, {"$set": d})
    from escala_turnos import recalc
    await recalc(lid)
    await audit(user, "escala.local_editado", "plantao_local", lid, {"nome": d["nome"]})
    out = {"ok": True}
    if bool(antes.get("um_plantao_por_dia")) != d["um_plantao_por_dia"]:
        await audit(user, "escala.local_um_plantao", "plantao_local", lid, {"nome": d["nome"], "ligado": d["um_plantao_por_dia"]})
        if d["um_plantao_por_dia"]:
            from escala_lixeira import conflitos_dois
            out["conflitos_dois"] = await conflitos_dois(lid)
    return out


class LocalizacaoIn(BaseModel):
    lat: Optional[float] = None
    lng: Optional[float] = None
    raio_m: Optional[int] = None
    precisao: Optional[float] = None  # precisão do GPS na coleta (metros)


@router.put("/plantao-locais/{lid}/localizacao")
async def atualizar_localizacao(lid: str, body: LocalizacaoIn, user=Depends(require("escala.gerenciar"))):
    """Atualiza só a localização e/ou o raio do plantão (pode ser coletada de novo quantas vezes precisar)."""
    antes = await db.plantao_locais.find_one({"id": lid}, P)
    if not antes:
        raise HTTPException(404, "Local não encontrado")
    st, partes = {}, []
    if body.lat is not None or body.lng is not None:
        if antes.get("empreendimento_id") and not antes.get("ponto_proprio"):
            raise HTTPException(400, "A localização deste plantão é a do produto: cadastre ou marque o Ponto do plantão em Localizações, na tela do produto")
        _valida_coord(body.lat, body.lng)
        st.update({"lat": round(body.lat, 6), "lng": round(body.lng, 6), "localizacao_em": iso(), "localizacao_por": user["name"],
                   "localizacao_precisao_m": round(body.precisao) if body.precisao is not None else None})
        partes.append(f"localização {st['lat']}, {st['lng']}" + (f" (precisão ±{st['localizacao_precisao_m']} m)" if body.precisao is not None else ""))
    if body.raio_m is not None:
        st["raio_m"] = _raio(body.raio_m)
        partes.append(f"raio {antes.get('raio_m') or 300} → {st['raio_m']} m")
    if not st:
        raise HTTPException(400, "Nada para atualizar")
    await db.plantao_locais.update_one({"id": lid}, {"$set": st, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Atualizou " + " e ".join(partes)}}})
    await audit(user, "escala.local_localizacao", "plantao_local", lid, {"nome": antes.get("nome"), **st})
    return await db.plantao_locais.find_one({"id": lid}, P)


@router.delete("/plantao-locais/{lid}")
async def remover_local(lid: str, user=Depends(require("escala.gerenciar"))):
    if await db.plantoes.find_one({"local_id": lid}):
        await db.plantao_locais.update_one({"id": lid}, {"$set": {"ativo": False}})
        return {"ok": True, "desativado": True}
    await db.plantao_locais.delete_one({"id": lid})
    return {"ok": True}


# ---------- configuração e modelos ----------
@router.get("/escala/config")
async def get_cfg(user=Depends(require("escala.ver"))):
    return await cfg()


@router.put("/escala/config")
async def put_cfg(body: dict, user=Depends(require("escala.gerenciar"))):
    d = {k: body[k] for k in CFG_PADRAO if k in body}
    if "lixeira_dias" in d:
        atual = (await cfg()).get("lixeira_dias")
        try:
            d["lixeira_dias"] = int(d["lixeira_dias"])
        except (TypeError, ValueError):
            raise HTTPException(400, "Prazo da lixeira inválido (dias ≥ 1)")
        if d["lixeira_dias"] < 1:
            raise HTTPException(400, "Prazo da lixeira inválido (dias ≥ 1)")
        if d["lixeira_dias"] != atual and "escala.excluir_total" not in user["permissions"]:
            raise HTTPException(403, "Somente o Administrador altera o prazo da lixeira")
    h = str(d.get("lembrete_hora", "18:00"))
    if len(h) != 5 or not h[:2].isdigit() or not h[3:].isdigit() or int(h[:2]) > 23 or int(h[3:]) > 59:
        raise HTTPException(400, "Horário do lembrete inválido (HH:MM)")
    if "aviso_antes_h" in d:
        try:
            d["aviso_antes_h"] = float(d["aviso_antes_h"])
        except (TypeError, ValueError):
            d["aviso_antes_h"] = 0
        if not 0 < d["aviso_antes_h"] <= 12:
            raise HTTPException(400, "Antecedência do aviso inválida (0,5 a 12 horas)")
    await db.settings.update_one({"id": "escala"}, {"$set": d}, upsert=True)
    if "lixeira_dias" in d:
        async for t in db.escalas_lixeira.find({}, {"_id": 0, "id": 1, "em": 1}):
            await db.escalas_lixeira.update_one({"id": t["id"]}, {"$set": {"expira_em": (datetime.fromisoformat(t["em"]) + timedelta(days=d["lixeira_dias"])).isoformat()}})
    return await cfg()


@router.get("/escala/parametros")
async def parametros(local_ids: str = "", user=Depends(require("escala.ver"))):
    from escala_ciclo import parametros_atuais
    return await parametros_atuais([x for x in local_ids.split(",") if x])


@router.get("/escala/modelos")
async def list_modelos(user=Depends(require("escala.gerenciar"))):
    return await db.escala_modelos.find({}, P).sort("nome", 1).to_list(100)


@router.post("/escala/modelos")
async def salvar_modelo(body: dict, user=Depends(require("escala.gerenciar"))):
    nome = (body.get("nome") or "").strip()
    if not nome:
        raise HTTPException(400, "Informe o nome do modelo")
    cfgm = {k: body.get(k) for k in ("local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes")}
    d = {"id": new_id(), "nome": nome, "config": cfgm, "created_by": user["name"], "created_at": iso()}
    await db.escala_modelos.insert_one(dict(d))
    return d


@router.delete("/escala/modelos/{mid}")
async def remover_modelo(mid: str, user=Depends(require("escala.gerenciar"))):
    await db.escala_modelos.delete_one({"id": mid})
    return {"ok": True}


# ---------- montagem ----------
async def corretores_ativos():
    return await db.users.find({"role": "CORRETOR", "active": True, "pending": {"$ne": True}, "incompleto_aprovado": {"$ne": True}},
                               {"_id": 0, "id": 1, "name": 1, "produto": 1, "photo_id": 1, "superior_id": 1}).sort("name", 1).to_list(1000)


PERFIS = {"ADMIN": "Administrador", "GERENTE_ADM": "Gerente Adm", "GERENTE": "Gerente", "DIRETOR": "Diretor", "SUPERVISOR": "Supervisor", "SDR": "SDR"}


def motivo_fora(u):
    """Por que o usuário não está na força de trabalho (None = está)."""
    from core import cadastro_faltando
    if u.get("role") != "CORRETOR":
        return f"Perfil {PERFIS.get(u.get('role'), u.get('role') or 'não definido')} não é Corretor (Minha Equipe › Editar › Perfil)"
    if u.get("pending"):
        return "Aguardando aprovação"
    if u.get("active") is None:
        return "Status ativo não definido (Minha Equipe › Editar › Ativo)"
    if u.get("active") is not True and u.get("active"):
        return f"Status ativo gravado em formato inválido ({u.get('active')!r}, {type(u.get('active')).__name__}) – use Diagnosticar em Minha Equipe"
    if not u.get("active"):
        return "Recusado" if u.get("recusado") else "Usuário inativo"
    if u.get("incompleto_aprovado"):
        f = cadastro_faltando(u)
        return "Aprovado com cadastro incompleto – " + (f"falta: {', '.join(f)}" if f else "cadastro ainda não confirmado como concluído") + " (Minha Equipe › Completar cadastro)"
    return None


@router.get("/escala/corretores")
async def list_corretores(fora: bool = False, user=Depends(require_any("escala.ver", "escala.geral"))):
    from core import visible_owner_ids
    ativos = await corretores_ativos()
    if not fora:
        return ativos
    ids = {c["id"] for c in ativos}
    vis = await visible_owner_ids(user)
    q = {"id": {"$nin": list(ids), **({"$in": vis} if vis is not None and "usuarios.gerenciar" not in user["permissions"] else {})}}
    excl = await db.users.find(q, {"_id": 0, "password_hash": 0, "temp_password_hash": 0, "cadastro_rascunho": 0}).to_list(2000)
    out = [{**{k: u.get(k) for k in ("id", "name", "produto", "photo_id", "superior_id", "role")}, "motivo_fora": motivo_fora(u) or NAO_ID} for u in excl]
    out.sort(key=lambda c: (c["role"] != "CORRETOR", (c["name"] or "").lower()))
    return ativos + out


NAO_ID = "Fora da força de trabalho por motivo não identificado – use Diagnosticar em Minha Equipe"


def _v(x):
    return {"valor": x if isinstance(x, (str, int, float, bool)) or x is None else str(x), "tipo": type(x).__name__}


@router.get("/users/{uid}/diagnostico-escala")
async def diagnostico_escala(uid: str, user=Depends(require("usuarios.gerenciar"))):
    """Somente leitura: por que o usuário está (ou não) na força de trabalho da escala."""
    from core import cadastro_faltando, only_digits
    from tenant import atual
    u = await db.users.find_one({"id": uid}, {"_id": 0, "password_hash": 0, "temp_password_hash": 0, "cadastro_rascunho": 0})
    if not u:
        raise HTTPException(404, "Usuário não encontrado")
    na = bool(await db.users.find_one({"id": uid, "role": "CORRETOR", "active": True, "pending": {"$ne": True}, "incompleto_aprovado": {"$ne": True}}, {"_id": 0, "id": 1}))
    falta = cadastro_faltando(u)
    ch = [
        ("Perfil (role)", u.get("role"), u.get("role") == "CORRETOR", "precisa ser exatamente CORRETOR"),
        ("Ativo (active)", u.get("active"), u.get("active") is True, "precisa ser verdadeiro (booleano true)"),
        ("Aguardando aprovação (pending)", u.get("pending"), u.get("pending") is not True, "precisa não ser true"),
        ("Aprovado c/ cadastro incompleto (incompleto_aprovado)", u.get("incompleto_aprovado"), u.get("incompleto_aprovado") is not True, "precisa não ser true"),
        ("Recusado (recusado)", u.get("recusado"), not u.get("recusado"), "recusado não entra na lista de fora; informativo"),
        ("Cadastro completo (cadastro_completo)", u.get("cadastro_completo"), u.get("cadastro_completo") is not False, "informativo (badge em Minha Equipe)"),
        ("Campos obrigatórios faltando", ", ".join(falta) or "nenhum", not falta, "só bloqueia se incompleto_aprovado = true"),
        ("Imobiliária (imobiliaria_id)", u.get("imobiliaria_id"), (u.get("imobiliaria_id") or "luh") == (atual() or "luh"), f"imobiliária atual: {atual()}"),
        ("Produto que vende", u.get("produto"), bool(u.get("produto")), "não tira da lista; afeta a geração automática"),
        ("Nome", repr(u.get("name")), (u.get("name") or "") == (u.get("name") or "").strip() and (u.get("name") or " ")[0].isupper(), "espaço no início/fim ou inicial minúscula muda a posição na lista (ordem alfabética)"),
    ]
    dig = lambda x: only_digits(x or "")
    ors = [{"name": {"$regex": f"^{re.escape((u.get('name') or '').strip())}$", "$options": "i"}}] + \
          [{k: u[k]} for k in ("cpf", "email", "phone") if u.get(k)] + ([{"cpf": dig(u.get("cpf"))}] if dig(u.get("cpf")) else [])
    dup = await db.bruto.users.find({"$or": ors, "id": {"$ne": uid}}, {"_id": 0, "id": 1, "name": 1, "email": 1, "role": 1, "active": 1, "pending": 1, "imobiliaria_id": 1, "incompleto_aprovado": 1}).to_list(20)
    for d in dup:
        d["na_forca"] = d.get("role") == "CORRETOR" and d.get("active") is True and d.get("pending") is not True and d.get("incompleto_aprovado") is not True
    abertas = await db.escalas.find({"status": {"$in": ["rascunho", "publicada", "alteracao"]}, "participantes.0": {"$exists": True}}, {"_id": 0, "id": 1, "nome": 1, "participantes": 1}).to_list(100)
    return {"id": uid, "nome": u.get("name"), "na_forca": na, "motivo": None if na else (motivo_fora(u) or NAO_ID),
            "verificacoes": [{"campo": c, **_v(v), "ok": ok, "regra": r} for c, v, ok, r in ch],
            "outras_contas": dup,
            "fora_dos_participantes": [e["nome"] for e in abertas if uid not in e["participantes"]]}


class GerarIn(BaseModel):
    escala_id: Optional[str] = None
    nome: str = ""
    inicio: str
    fim: str
    local_ids: list[str]
    participantes: list[str] = []  # vazio = todos
    modo: str = "igualitario"
    pesos: dict = {}
    quantidades: dict = {}
    regras: list[dict] = []
    excecoes: list[str] = []
    dias: list[str] = []  # "Gerar novamente" só destes dias (vazio = período todo)


async def _entradas(body, locais, part, ini, fim, ignorar_escala=None):
    """Dados que o gerador usa além da configuração (outras escalas, restrições, preferências, exceções)."""
    from escala_regras import restricoes_de
    from escala_turnos import prefs_map, excecoes_qtd
    from escala_ciclo import hoje as _hoje
    c_ = await cfg()
    viz_ini, viz_fim = (ini - timedelta(days=1)).isoformat(), (fim + timedelta(days=1)).isoformat()
    ign = ignorar_escala or body.escala_id or ""
    externos = [(x["corretor_id"], x["data"], x["local_id"]) async for x in db.plantoes.find({"data": {"$gte": viz_ini, "$lte": viz_fim}, "corretor_id": {"$ne": None}, "escala_id": {"$ne": ign}}, {"_id": 0, "corretor_id": 1, "data": 1, "local_id": 1})]
    return {"externos": externos, "restricoes": await restricoes_de(part), "regras_on": {"dupla": c_.get("regra_dupla", True), "consecutivo": c_.get("regra_consecutivo", True)},
            "prefs": await prefs_map(part, body.inicio), "excecoes_qtd": await excecoes_qtd(body.local_ids), "vizinhos": await _vizinhos(locais, viz_ini, body, _hoje())}


async def qtd_menor_avisos(locais, inicio, fim):
    """Aviso: quantidade do dia definida pela grade/exceção menor que as vagas do período (a grade continua valendo)."""
    from escala_turnos import excecoes_qtd
    exc = await excecoes_qtd([lc["id"] for lc in locais])
    out = []
    for lc in locais:
        for p in lc.get("periodos") or []:
            vg = escala_gen.num(p.get("vagas"), 1) or 1
            menores = {}
            for d in escala_gen.dias(inicio, fim):
                if escala_gen.wd(d) not in lc.get("dias", []):
                    continue
                q, org = escala_gen.origem_qtd(lc, d.isoformat(), p, exc)
                if q != "TODOS" and 0 < int(q) < vg:
                    menores.setdefault((int(q), org), []).append(d.strftime("%d/%m"))
            for (q, org), ds in menores.items():
                out.append({"tipo": "qtd_menor", "local_id": lc["id"], "periodo_id": p["id"],
                            "mensagem": f"{lc['nome']} – {p['nome']}: quantidade do dia definida pela {'grade' if org.startswith('grade') else 'exceção'} ({q}) menor que as vagas do período ({vg}) em {len(ds)} dia(s)"
                                        f" ({', '.join(ds[:8])}{'…' if len(ds) > 8 else ''}). Origem: {org}. Para usar as vagas do período, limpe a grade em Locais e parâmetros."})
    return out


@router.post("/escala/diagnostico")
async def diagnostico_geracao(body: GerarIn, user=Depends(require("escala.gerenciar"))):
    """Diagnóstico da geração (somente leitura): roda o gerador em memória, sem gravar nada."""
    locais = await db.plantao_locais.find({"id": {"$in": body.local_ids}, "ativo": True}, P).to_list(100)
    if not locais:
        raise HTTPException(400, "Escolha ao menos um local ativo")
    ini, fim = date.fromisoformat(body.inicio), date.fromisoformat(body.fim)
    todos = {c["id"]: c for c in await corretores_ativos()}
    part = [p for p in body.participantes if p in todos] if body.participantes else list(todos)
    ent = await _entradas(body, locais, part, ini, fim)
    diag = []
    slots, avisos = escala_gen.gerar(body.inicio, body.fim, locais, {c: todos[c] for c in part}, body.regras, body.modo, body.pesos, body.quantidades, body.excecoes, diag=diag, **ent)
    reais = {}
    if body.escala_id:
        async for p in db.plantoes.find({"escala_id": body.escala_id}, {"_id": 0, "data": 1, "local_id": 1, "periodo_id": 1, "corretor_id": 1}):
            r = reais.setdefault((p["data"], p["local_id"], p["periodo_id"]), [0, 0])
            r[0] += 1
            r[1] += 1 if p.get("corretor_id") else 0
    vaga_mot = {(a["data"], a["local_id"], a["periodo_id"]): a["motivo"] for a in avisos if a["tipo"] == "vaga_aberta"}
    quebras = {}
    for a in avisos:
        if a["tipo"] == "regra_quebrada" and a.get("data"):
            quebras.setdefault((a["data"], a["local_id"], a["periodo_id"]), []).append(f"{a['regra']} – {a['quem']}")
    linhas = []
    for d in escala_gen.dias(body.inicio, body.fim):
        for lc in locais:
            if escala_gen.wd(d) not in lc.get("dias", []):
                continue
            for p in lc.get("periodos") or []:
                k = (d.isoformat(), lc["id"], p["id"])
                q, org = escala_gen.origem_qtd(lc, d.isoformat(), p, ent["excecoes_qtd"])
                pre = sum(1 for s in slots if (s["data"], s["local_id"], s["periodo_id"]) == k and s.get("corretor_id"))
                desc = {}
                for x in diag:
                    if (x["data"], x["local_id"], x["periodo_id"]) == k:
                        for y in x["descartados"]:
                            desc.setdefault(y["nome"], y["motivo"])
                linhas.append({"data": d.isoformat(), "local": lc["nome"], "periodo": p["nome"], "vagas_periodo": escala_gen.num(p.get("vagas"), 1) or 1,
                               "configuradas": q, "origem": org, "preenchidas": pre, "motivo": vaga_mot.get(k), "regras_quebradas": quebras.get(k, []),
                               "na_escala": {"vagas": reais[k][0], "preenchidas": reais[k][1]} if k in reais else None,
                               "descartados": [{"nome": n, "motivo": m} for n, m in sorted(desc.items())]})
    corretores, nao_part = [], []
    for c in sorted(todos.values(), key=lambda u: u["name"]):
        if c["id"] not in part:
            nao_part.append({"nome": c["name"], "motivo": "não participa deste plantão"})
            continue
        n = sum(1 for s in slots if s.get("corretor_id") == c["id"])
        nao = [lc["nome"] for lc in locais if not escala_gen.atende(c, lc) and f"{c['id']}|{lc['id']}" not in body.excecoes]
        cont = {}
        for x in diag:
            for y in x["descartados"]:
                if y["nome"] == c["name"] and y["motivo"] != "já escalado neste horário":
                    cont[y["motivo"]] = cont.get(y["motivo"], 0) + 1
        corretores.append({"nome": c["name"], "plantoes": n, "nao_vende": nao, "motivos": [{"motivo": m, "vezes": v} for m, v in sorted(cont.items(), key=lambda x: -x[1])]})
    fora = []
    async for u in db.users.find({"role": "CORRETOR"}, {"_id": 0, "password_hash": 0}):
        m = motivo_fora(u)
        if m:
            fora.append({"nome": u.get("name"), "motivo": m})
    return {"gravado": False, "linhas": linhas, "corretores": corretores, "fora_da_forca": fora, "nao_participantes": nao_part + [{**x, "motivo": f"não participa deste plantão ({x['motivo']})"} for x in fora],
            "avisos": [a for a in await qtd_menor_avisos(locais, body.inicio, body.fim)] + [a for a in avisos if a["tipo"] in ("vaga_aberta", "focado", "regra_quebrada")],
            "resumo": {"dias_turno": len(linhas), "vagas": sum(x["configuradas"] for x in linhas if x["configuradas"] != "TODOS"),
                       "preenchidas": sum(x["preenchidas"] for x in linhas if x["configuradas"] != "TODOS"),
                       "abertas": sum(max(0, x["configuradas"] - x["preenchidas"]) for x in linhas if x["configuradas"] != "TODOS")}}


@router.post("/escalas/gerar")
async def gerar(body: GerarIn, request: Request, user=Depends(_montar())):
    from escala_erros import falhar, problema, _br as br5, LINK_LOCAL
    locais = await db.plantao_locais.find({"id": {"$in": body.local_ids}, "ativo": True}, P).to_list(100)
    nomes = ", ".join(lc["nome"] for lc in locais)
    request.state.escala_local = nomes
    probs = []
    try:
        ini, fim = date.fromisoformat(body.inicio), date.fromisoformat(body.fim)
        if fim < ini:
            probs.append(problema(f"Período da escala inválido: a data final ({br5(body.fim)}) é anterior à data inicial ({br5(body.inicio)}).", "Período da escala", "Corrija as datas inicial e final."))
        elif (fim - ini).days > 62:
            probs.append(problema(f"Período da escala muito longo: {(fim - ini).days + 1} dias (máximo de 2 meses).", "Período da escala", "Divida em escalas de até 2 meses."))
    except ValueError:
        probs.append(problema("Datas da escala inválidas.", "Período da escala", "Informe a data inicial e a final."))
    if body.modo not in ("igualitario", "personalizado"):
        probs.append(problema("Modo de distribuição inválido.", "Parâmetros da escala", "Escolha Igualitário ou Personalizado."))
    if not locais:
        probs.append(problema("Nenhum local de plantão ativo foi escolhido.", "Locais da escala", "Selecione ao menos um local ativo.", LINK_LOCAL))
    for lc in locais:
        if not lc.get("periodos"):
            probs.append(problema(f"O local {lc['nome']} não tem turnos cadastrados.", lc["nome"], f"Cadastre os turnos em Locais de Plantão → {lc['nome']}.", LINK_LOCAL))
        for p_ in lc.get("periodos") or []:
            hi, hf = str(p_.get("inicio") or ""), str(p_.get("fim") or "")
            if not re.fullmatch(r"\d{2}:\d{2}", hi) or not re.fullmatch(r"\d{2}:\d{2}", hf):
                probs.append(problema(f"Não foi possível gerar a escala do {lc['nome']}: o turno '{p_.get('nome') or '?'}' está sem horário cadastrado.", f"{lc['nome']} – {p_.get('nome') or '?'}",
                                      f"Cadastre o horário do turno em Locais de Plantão → {lc['nome']} → Parâmetros.", LINK_LOCAL))
            elif hf <= hi:
                probs.append(problema(f"O turno '{p_.get('nome')}' do {lc['nome']} tem horário inválido ({hi} a {hf}).", f"{lc['nome']} – {p_.get('nome')}",
                                      f"Corrija o horário em Locais de Plantão → {lc['nome']}.", LINK_LOCAL))
    todos = {c["id"]: c for c in await corretores_ativos()}
    part = [p for p in body.participantes if p in todos] if body.participantes else list(todos)
    if not part:
        probs.append(problema("Nenhum corretor participa da escala.", "Participantes", "Marque ao menos um corretor em Participantes (e confira a força de trabalho)."))
    for r in body.regras:
        nm = (todos.get(r.get("corretor_id")) or {}).get("name") or "corretor"
        if r.get("tipo") not in ("fixo", "recorrente", "adicional", "periodo", "indisponivel", "limite") or r.get("corretor_id") not in part:
            probs.append(problema(f"Regra inválida para {nm} (tipo '{r.get('tipo')}' ou corretor que não participa).", f"Regras – {nm}", "Remova a regra ou marque o corretor como participante."))
            continue
        if r["tipo"] == "periodo" and r.get("percentual") not in (None, ""):
            try:
                pv = int(float(r["percentual"]))
            except (TypeError, ValueError, OverflowError):
                pv = None
            if pv is None or not 1 <= pv <= 100:
                probs.append(problema(f"A preferência de turno de {nm} tem percentual inválido ({r.get('percentual')}%).", f"Regras – {nm}", "Informe um percentual de 1 a 100%."))
            else:
                r["percentual"] = pv
        if r["tipo"] in ("fixo", "recorrente") and (r.get("dia_semana") in (None, "") or r.get("local_id") not in body.local_ids):
            probs.append(problema(f"O plantão fixo/recorrente de {nm} está sem dia da semana ou com um local fora da escala.", f"Regras – {nm}", "Escolha o dia da semana e um dos locais da escala."))
    if probs:
        await falhar(request, "gerar", f"Não foi possível gerar a escala{' do ' + nomes if nomes else ''}: {len(probs)} problema(s) para corrigir.", probs, local=nomes)
    from escala_ciclo import checar_sobreposicao, nome_auto
    if body.local_ids and not body.escala_id:  # crítica de período só ao CRIAR (ou duplicar); alteração/regeração nunca
        await checar_sobreposicao(body.local_ids, body.inicio, body.fim)
    alertas = []
    for lc in locais:
        if escala_gen.num(lc.get("prioridade"), None) is None and lc.get("prioridade") not in (None, ""):
            alertas.append({"tipo": "dado_local", "local_id": lc["id"], "mensagem": f"Prioridade do local {lc['nome']} inválida ('{lc.get('prioridade')}') – tratada como sem prioridade. Corrija em Locais de Plantão → {lc['nome']} → Parâmetros."})
        if lc.get("qtd") not in (None, {}) and (not isinstance(lc.get("qtd"), dict) or any(not isinstance(v, dict) for v in lc["qtd"].values())):
            alertas.append({"tipo": "dado_local", "local_id": lc["id"], "mensagem": f"Quantidade por dia do local {lc['nome']} com formato inválido – usada a quantidade padrão do turno. Confira em Locais de Plantão → {lc['nome']} → Quantidade por dia."})
        if part and not any(escala_gen.atende(todos[c], lc) or f"{c}|{lc['id']}" in body.excecoes for c in part):
            alertas.append({"tipo": "dado_local", "local_id": lc["id"], "mensagem": f"Não há corretores vinculados ao {lc['nome']} (verifique 'Produtos que vende' no cadastro dos corretores) – as vagas ficarão em aberto."})
    ent = await _entradas(body, locais, part, ini, fim)
    slots, avisos = escala_gen.gerar(body.inicio, body.fim, locais, {c: todos[c] for c in part}, body.regras, body.modo,
                                     body.pesos, body.quantidades, body.excecoes, **ent)
    conf = escala_gen.conformidade(slots, avisos, locais, ent["regras_on"], body.regras, body.modo)
    avisos = alertas + await qtd_menor_avisos(locais, body.inicio, body.fim) + avisos
    nexc = sum(1 for a in avisos if a["tipo"] == "regra_quebrada")
    nvg = sum(1 for a in avisos if a["tipo"] == "vaga_aberta")
    avisos.insert(0, {"tipo": "resumo", "mensagem": f"Escala gerada com {nexc} regra(s) quebrada(s)" + (f" e {nvg} plantão(ões) vago(s) para preencher manualmente" if nvg else "")
                      + (f" · {sum(1 for a in avisos if a['tipo'] == 'preferencia')} preferência(s) de turno não atendida(s) integralmente" if any(a["tipo"] == "preferencia" for a in avisos) else "")})
    from escala_ciclo import hoje as _hoje, parametros_atuais
    hj = _hoje()
    if body.escala_id:
        e = await get_esc(body.escala_id)
        if e["status"] not in ("rascunho", "alteracao"):
            raise HTTPException(400, "Escala publicada: abra pelo botão Editar (alterações pendentes)")
        # dias que já passaram ficam como estão; "só os dias selecionados" mantém os demais (inclusive ajustes manuais)
        alvo = {d for d in body.dias if d >= hj} if body.dias else None
        rm = {"escala_id": e["id"], "data": {"$in": sorted(alvo)}} if alvo is not None else {"escala_id": e["id"], "data": {"$gte": hj}}
        await db.plantoes.delete_many(rm)
        from escala_manual import em_sem_plantao
        slots = [s for s in slots if (s["data"] in alvo if alvo is not None else s["data"] >= hj) and not em_sem_plantao(e, s)]
        eid = e["id"]
    else:
        e = None
        eid = new_id()
    nome = body.nome.strip() or await nome_auto(body.local_ids, body.inicio, body.fim)
    doc = {"id": eid, "nome": nome, "inicio": body.inicio, "fim": body.fim, "local_ids": body.local_ids, "participantes": part, "modo": body.modo,
           "pesos": body.pesos, "quantidades": body.quantidades, "regras": body.regras, "excecoes": body.excecoes, "avisos": avisos, "conformidade": conf,
           "status": e["status"] if e else "rascunho", "parametros": await parametros_atuais(body.local_ids), "updated_at": iso(), "updated_by": user["name"]}
    await db.escalas.update_one({"id": eid}, {"$set": doc, "$setOnInsert": {"created_at": iso(), "created_by": user["name"]}}, upsert=True)
    await log((e or {}).get("origem_id") or eid, None, user, "Escala gerada" if not body.escala_id else ("Escala gerada novamente" + (f" (dias: {', '.join(sorted(body.dias))})" if body.dias else "")))
    for a in avisos:
        if a["tipo"] == "regra_quebrada":
            await log((e or {}).get("origem_id") or eid, None, user, f"Regra quebrada pelo gerador automático — {a['mensagem']}")
    for s in slots:
        s.update({"id": new_id(), "escala_id": eid, "status": "escalado" if s["corretor_id"] else "vago", "historico": [], "lembrete": False})
        s.setdefault("corretor_nome", None)
    if slots:
        await db.plantoes.insert_many([dict(s) for s in slots])
    return await escala_full(eid)


async def escala_full(eid):
    e = await get_esc(eid)
    if not e.get("parametros"):  # escalas antigas: sem foto dos parâmetros → mostra a configuração atual (sem gravar nada)
        from escala_ciclo import parametros_atuais
        e["parametros"] = {**await parametros_atuais(e.get("local_ids") or []), "atuais": True}
    e["plantoes"] = await db.plantoes.find({"escala_id": eid}, P).sort([("data", 1), ("local_nome", 1), ("inicio", 1), ("vaga", 1)]).to_list(5000)
    e["vagas_abertas"] = sum(1 for p in e["plantoes"] if not p["corretor_id"])
    from local_exclusoes import celulas
    e["exclusoes"] = await celulas(e["inicio"], e["fim"], e.get("local_ids") or [])
    return e


@router.get("/escalas")
async def list_escalas(user=Depends(require("escala.ver"))):
    q = {"status": {"$ne": "alteracao"}} if gestor(user) else {"status": "publicada"}
    return await db.escalas.find(q, {"_id": 0, "regras": 0, "avisos": 0}).sort("inicio", -1).to_list(200)


@router.get("/escalas/{eid}")
async def ver_escala(eid: str, user=Depends(require("escala.ver"))):
    e = await escala_full(eid)
    if e["status"] != "publicada" and not gestor(user):
        raise HTTPException(403, "Escala ainda não publicada")
    return e


@router.delete("/escalas/{eid}")
async def remover_escala(eid: str, confirmar: bool = False, motivo: str = "", modo: str = "inteira", user=Depends(_montar())):
    """Exclusão com lixeira (escala_lixeira.excluir): rascunho direto; publicada exige motivo e confirmação."""
    from escala_lixeira import excluir, ExcluirIn
    return await excluir(eid, ExcluirIn(modo=modo, motivo=motivo, palavra="EXCLUIR" if confirmar else ""), user)


@router.post("/escalas/{eid}/publicar")
async def publicar(eid: str, confirmar: bool = False, user=Depends(require("escala.gerenciar"))):
    from escala_ciclo import verificacao, _exigir, snapshot, checar_sobreposicao
    e = await get_esc(eid)
    if e["status"] != "rascunho":
        raise HTTPException(400, "Escala já publicada")
    await checar_sobreposicao(e["local_ids"], e["inicio"], e["fim"], exceto=[eid, e.get("origem_id")])
    _exigir(await verificacao(eid), confirmar)
    await db.escalas.update_one({"id": eid}, {"$set": {"status": "publicada", "published_at": iso(), "published_by": user["name"]}})
    pls = await db.plantoes.find({"escala_id": eid}, P).to_list(5000)
    per = f"{br(e['inicio'])} a {br(e['fim'])}"
    await avisar({p["corretor_id"] for p in pls}, "Escala publicada", f"A escala {e['nome']} foi publicada. Confira seus plantões.", link="/escala")
    await snapshot(eid, user, "Publicação")
    await log(eid, None, user, f"Escala {per} publicada")
    await audit(user, "escala.publicada", "escala", eid, {"periodo": per})
    from escala_regras import verificar_e_avisar
    await verificar_e_avisar(user)
    return {"ok": True}


# ---------- alterações (gerente) ----------
async def _ocupado(uid, data, inicio, fim, exceto=None, escala_id=None):
    """Conflito de horário: qualquer plantão do corretor no mesmo dia com intervalo sobreposto (cópias de trabalho só contam para si)."""
    ex = exceto if isinstance(exceto, list) else [exceto]
    fora = []
    async for c in db.escalas.find({"status": "alteracao"}, {"_id": 0, "id": 1, "origem_id": 1}):
        if c["id"] == escala_id:
            fora.append(c["origem_id"])
        else:
            fora.append(c["id"])
    return await db.plantoes.find_one({"corretor_id": uid, "data": data, "inicio": {"$lt": fim}, "fim": {"$gt": inicio}, "id": {"$nin": ex}, "escala_id": {"$nin": fora}})


async def elegivel(uid, p, ignorar=None, gerente=False):
    u = await db.users.find_one({"id": uid, "active": True}, P)
    if not u or u["role"] != "CORRETOR":
        return False, "Corretor inválido"
    lc = await db.plantao_locais.find_one({"id": p["local_id"]}, P) or {}
    e = await db.escalas.find_one({"id": p["escala_id"]}, P) or {}
    if not escala_gen.atende(u, lc) and f"{uid}|{p['local_id']}" not in (e.get("excecoes") or []):
        return False, f"{u['name']} é Focado e não atende {p['local_nome']}"
    for r in e.get("regras") or []:
        if r.get("corretor_id") != uid:
            continue
        if r["tipo"] == "indisponivel" and r.get("data_inicio", "") <= p["data"] <= (r.get("data_fim") or r.get("data_inicio", "")) \
                and (not r.get("periodo_id") or r["periodo_id"] == p["periodo_id"]):
            return False, f"{u['name']} está indisponível nesta data"
        if r["tipo"] == "periodo" and r.get("periodo") in escala_gen.PERIODO_IDX:
            pers = lc.get("periodos") or []
            idx = next((i for i, x in enumerate(pers) if x["id"] == p["periodo_id"]), 0)
            if len(pers) > 1 and escala_gen.PERIODO_IDX[r["periodo"]] != idx and escala_gen.pct_val(r.get("percentual")) >= 100:
                return False, f"Preferência de período: {u['name']} só faz plantão no período da {'manhã' if r['periodo'] == 'manha' else 'tarde'}"
    oc = await _ocupado(uid, p["data"], p["inicio"], p["fim"], exceto=ignorar, escala_id=p.get("escala_id"))
    if oc and not (gerente and oc["local_id"] != p["local_id"]):  # outro local no mesmo dia: o gerente decide pela prioridade (avaliar)
        return False, f"{u['name']} já está no plantão {oc.get('local_nome') or ''} em {date.fromisoformat(oc['data']).strftime('%d/%m/%Y')} das {oc['inicio']} às {oc['fim']}"
    from escala_regras import avaliar
    bloq, _, _ = await avaliar(uid, p, ignorar)
    if gerente:
        bloq = [b for b in bloq if b[0] == "prioridade"]  # restrição e preferência obrigatória: o gerente confirma como exceção
    if bloq:  # restrição de dia da semana e escala de maior prioridade no mesmo dia (troca do corretor fica bloqueada)
        return False, bloq[0][1]
    return True, u


async def par_dia_inteiro(p):
    """Etapa 11: no local com 1 corretor no dia, o plantão da manhã e o da tarde andam juntos."""
    lc = await db.plantao_locais.find_one({"id": p["local_id"]}, {"_id": 0, "periodos": 1, "qtd_corretores_dia": 1}) or {}
    if not escala_gen.dia_inteiro(lc):
        return None
    return await db.plantoes.find_one({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": {"$ne": p["periodo_id"]}}, P)


async def _set_corretor(p, uid, user, motivo, notificar=True, confirmar=None, motivo_quebra="", _par=True):
    par = await par_dia_inteiro(p) if _par else None
    if par and uid:
        ok, u = await elegivel(uid, par, ignorar=[p["id"], par["id"]], gerente=confirmar is not None)
        if not ok:
            raise HTTPException(400, f"{u} (o plantão é de dia inteiro: manhã e tarde)")
    r = await _set_corretor_um(p, uid, user, motivo, notificar=notificar and not par, confirmar=confirmar, motivo_quebra=motivo_quebra)
    if par:
        await _set_corretor_um(par, uid, user, motivo + " (dia inteiro: manhã e tarde)", notificar=False, confirmar=None)
        e = await get_esc(p["escala_id"])
        if notificar and e["status"] == "publicada":
            antigo = p.get("corretor_id")
            dia = f"{p.get('local_nome')} em {br(p['data'])}, dia inteiro ({min(p['inicio'], par['inicio'])}–{max(p['fim'], par['fim'])})"
            if antigo and antigo != uid:
                await avisar([antigo], "Alteração na sua escala", f"Você foi retirado do plantão {dia}. {motivo}")
            if uid and uid != antigo:
                await avisar([uid], "Alteração na sua escala", f"Você foi escalado no plantão {dia}. {motivo}")
    await escala_ofertas.limpar(user)
    return r


async def _set_corretor_um(p, uid, user, motivo, notificar=True, confirmar=None, motivo_quebra=""):
    """Atribui/remove o corretor do plantão; retorna ids afetados. confirmar=None: sem checagem das regras de evitar (movimentos internos)."""
    e = await get_esc(p["escala_id"])
    antigo = p.get("corretor_id")
    nome = None
    if uid:
        from local_exclusoes import excluido, msg_bloqueio
        mx = await excluido(p["data"], p["local_id"], p["periodo_id"])
        if mx:
            raise HTTPException(400, msg_bloqueio(mx))
        ok, u = await elegivel(uid, p, ignorar=p["id"], gerente=confirmar is not None)
        if not ok:
            raise HTTPException(400, u)
        nome = u["name"]
        if confirmar is not None:
            from escala_regras import avaliar
            bloq, avisos, remover = await avaliar(uid, p, p["id"])
            msgs = [b[1] + " — confirmar como exceção?" for b in bloq if b[0] in ("restricao", "preferencia", "dois_plantoes")] + avisos
            if any(b[0] in ("dois_plantoes", "restricao") for b in bloq) and user["role"] not in ("GERENTE", "GERENTE_ADM", "ADMIN"):
                raise HTTPException(403, next(b[1] for b in bloq if b[0] in ("dois_plantoes", "restricao")) + " — somente o Gerente/Administrador pode confirmar como exceção")
            if msgs and not confirmar:
                raise HTTPException(409, {"code": "confirmar_escala", "message": " · ".join(msgs) + ". Deseja confirmar mesmo assim?", "avisos": msgs, "pede_motivo": True})
            if msgs and not motivo_quebra.strip():
                raise HTTPException(400, "Informe o motivo da quebra de regra")
            if msgs:
                motivo += f" (exceção confirmada: {'; '.join(msgs)} — motivo: {motivo_quebra.strip()})"
                await db.plantoes.update_one({"id": p["id"]}, {"$push": {"quebras": {"regra": "; ".join(msgs), "motivo": motivo_quebra.strip(), "origem": "manual", "por": user["name"], "em": iso()}}})
                await db.plantoes.update_one({"id": p["id"]}, {"$set": {"excecao_confirmada": any(b[0] in ("restricao", "preferencia") for b in bloq) or bool(avisos),
                                                                        **({"excecao_dois": True} if any(b[0] == "dois_plantoes" for b in bloq) else {})}})
                for o in remover:
                    await db.plantoes.update_one({"id": o["id"]}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago"},
                                                                   "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Retirado: escalado em {p['local_nome']} no mesmo dia"}}})
                    await avisar([uid], "Alteração na sua escala", f"Você foi retirado do plantão {o['local_nome']} em {br(o['data'])} porque está escalado em {p['local_nome']}")
    h = {"data": iso(), "usuario": user["name"] if user else "Sistema", "descricao": motivo}
    await db.plantoes.update_one({"id": p["id"]}, {"$set": {"corretor_id": uid, "corretor_nome": nome, "status": "escalado" if uid else "vago",
                                                            "origem": "manual", "lembrete": False, **({"vago_confirmado": False} if uid else {})}, "$push": {"historico": h}})
    await log(p["escala_id"], p["id"], user, f"{motivo} — {desc_pl(p)}")
    if e["status"] == "publicada" and antigo and not uid:
        cp = await db.escalas.find_one({"origem_id": e["id"], "status": "alteracao"}, {"_id": 0, "id": 1})
        if cp:  # cópia de trabalho pendente: aplica a mesma remoção para o link achar a vaga e a publicação não devolver o corretor
            await db.plantoes.update_one({"escala_id": cp["id"], "corretor_id": antigo, "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"]},
                                         {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago"},
                                          "$push": {"historico": {"data": iso(), "usuario": user["name"] if user else "Sistema", "descricao": f"{motivo} (aplicado também às alterações pendentes)"}}})
        await avisar_vaga(e, p)
    if notificar and e["status"] == "publicada":
        if antigo and antigo != uid:
            await avisar([antigo], "Alteração na sua escala", f"Você foi retirado do plantão {desc_pl(p)}. {motivo}")
        if uid and uid != antigo:
            await avisar([uid], "Alteração na sua escala", f"Você foi escalado no plantão {desc_pl(p)}. {motivo}")
    return [x for x in (antigo, uid) if x]


async def _vizinhos(locais, dia_antes, body, hj):
    """Referência para a inversão manhã/tarde: dia anterior (outras escalas do local) e dias desta escala que não serão gerados de novo."""
    idx = {lc["id"]: {p["id"]: i for i, p in enumerate(lc.get("periodos") or [])} for lc in locais if len(lc.get("periodos") or []) == 2}
    validas = [x["id"] async for x in db.escalas.find({"status": {"$in": ["rascunho", "publicada"]}, "id": {"$ne": body.escala_id or ""}}, {"_id": 0, "id": 1})]
    q = [{"data": dia_antes, "escala_id": {"$in": validas}}]
    if body.escala_id:
        q.append({"escala_id": body.escala_id, **({"data": {"$nin": [d for d in body.dias if d >= hj]}} if body.dias else {"data": {"$lt": hj}})})
    out, vistos = [], set()
    async for p in db.plantoes.find({"$or": q, "local_id": {"$in": list(idx)}, "corretor_id": {"$ne": None}}, {"_id": 0, "data": 1, "local_id": 1, "periodo_id": 1, "corretor_id": 1}):
        i = idx[p["local_id"]].get(p["periodo_id"])
        if i is not None and (p["data"], p["local_id"], i, p["corretor_id"]) not in vistos:
            vistos.add((p["data"], p["local_id"], i, p["corretor_id"]))
            out.append({**p, "periodo_idx": i})
    return out


class PlantaoPut(BaseModel):
    corretor_id: Optional[str] = None
    confirmar: bool = False
    motivo: str = ""


@router.put("/plantoes/{pid}")
async def atribuir(pid: str, body: PlantaoPut, user=Depends(_montar())):
    p = await get_pl(pid)
    await _editavel(p["escala_id"])
    novo = body.corretor_id or None
    nome = (await db.users.find_one({"id": novo}, {"_id": 0, "name": 1}) or {}).get("name") if novo else None
    await _set_corretor(p, novo, user, f"Gerente {'designou ' + nome if novo else 'removeu o corretor'}", confirmar=body.confirmar, motivo_quebra=body.motivo)
    return await get_pl(pid)


@router.post("/plantoes/{pid}/trocar-com/{outro}")
async def trocar_posicao(pid: str, outro: str, user=Depends(_montar())):
    """Arrastar: troca os corretores de dois plantões (ou move para uma vaga vazia)."""
    a, b = await get_pl(pid), await get_pl(outro)
    await _editavel(a["escala_id"])
    ca, cb = a.get("corretor_id"), b.get("corretor_id")
    await db.plantoes.update_many({"id": {"$in": [a["id"], b["id"]]}}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago"}})
    try:
        if ca:
            await _set_corretor({**b, "corretor_id": None}, ca, user, "Gerente moveu o plantão", notificar=False)
        if cb:
            await _set_corretor({**a, "corretor_id": None}, cb, user, "Gerente moveu o plantão", notificar=False)
    except HTTPException:
        for x, c in ((a, ca), (b, cb)):
            await db.plantoes.update_one({"id": x["id"]}, {"$set": {"corretor_id": c, "corretor_nome": x.get("corretor_nome"), "status": "escalado" if c else "vago"}})
        raise
    if (await get_esc(a["escala_id"]))["status"] == "publicada":
        for c, de, para in ((ca, a, b), (cb, b, a)):
            if c:
                await avisar([c], "Alteração na sua escala", f"Seu plantão {desc_pl(de)} foi movido para {desc_pl(para)}.")
    return {"ok": True}


class PlantaoNovo(BaseModel):
    escala_id: str
    data: str
    local_id: str
    periodo_id: str
    corretor_id: Optional[str] = None
    confirmar: bool = False
    confirmar_extra: bool = False
    motivo: str = ""


async def _incluir(body: PlantaoNovo, user):
    e = await get_esc(body.escala_id)
    lc = await db.plantao_locais.find_one({"id": body.local_id}, P)
    per = next((x for x in (lc or {}).get("periodos", []) if x["id"] == body.periodo_id), None)
    if not lc or not per:
        raise HTTPException(400, "Local ou período inválido")
    if not (e["inicio"] <= body.data <= e["fim"]):
        raise HTTPException(400, "Data fora do período da escala")
    from local_exclusoes import excluido, msg_bloqueio
    mx = await excluido(body.data, body.local_id, body.periodo_id)
    if mx:
        raise HTTPException(400, msg_bloqueio(mx))
    if escala_gen.wd(date.fromisoformat(body.data)) not in (lc.get("dias") or []) and not body.confirmar_extra:
        raise HTTPException(409, {"code": "confirmar_extra", "message": "Dia fora dos dias da escala – confirmar plantão extra?"})
    n = await db.plantoes.count_documents({"escala_id": e["id"], "data": body.data, "local_id": lc["id"], "periodo_id": per["id"]})
    from escala_turnos import necessario
    nec, mot = await necessario(lc, body.data, per)
    if nec != "TODOS" and n + 1 > int(nec) and not body.confirmar:
        raise HTTPException(409, {"code": "confirmar_escala", "message": f"Acima da quantidade prevista para este dia ({n + 1}/{nec}). Deseja incluir mesmo assim?"})
    p = {"id": new_id(), "escala_id": e["id"], "data": body.data, "local_id": lc["id"], "local_nome": lc["nome"], "periodo_id": per["id"],
         "periodo_nome": per["nome"], "inicio": per["inicio"], "fim": per["fim"], "vaga": n, "corretor_id": None, "corretor_nome": None,
         "turno": escala_gen.turno_de(per), "necessario": nec, **({"excecao_motivo": mot} if mot else {}),
         "origem": "manual", "status": "vago", "historico": [], "lembrete": False}
    await db.plantoes.insert_one(dict(p))
    if body.corretor_id:
        try:
            await _set_corretor(p, body.corretor_id, user, "Plantão incluído" + (" (plantão extra)" if body.confirmar_extra else ""), confirmar=body.confirmar, motivo_quebra=body.motivo)
        except HTTPException:
            await db.plantoes.delete_one({"id": p["id"]})
            raise
    return await get_pl(p["id"])


@router.post("/plantoes")
async def incluir(body: PlantaoNovo, user=Depends(_montar())):
    await _editavel(body.escala_id)
    return await _incluir(body, user)


@router.delete("/plantoes/{pid}")
async def excluir_plantao(pid: str, confirmar: bool = False, user=Depends(_montar())):
    p = await get_pl(pid)
    await _editavel(p["escala_id"])
    nec = p.get("necessario")
    if nec not in (None, "TODOS") and not confirmar:
        n = await db.plantoes.count_documents({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"]})
        if n - 1 < int(nec):
            raise HTTPException(409, {"code": "confirmar_escala", "message": f"Abaixo da quantidade prevista para este dia ({n - 1}/{nec}). Deseja excluir mesmo assim?"})
    if p.get("corretor_id") and (await get_esc(p["escala_id"]))["status"] == "publicada":
        await avisar([p["corretor_id"]], "Alteração na sua escala", f"O plantão {desc_pl(p)} foi excluído da escala.")
    await db.plantoes.delete_one({"id": pid})
    await log(p["escala_id"], pid, user, f"Plantão excluído — {desc_pl(p)}")
    await escala_ofertas.limpar(user)
    return {"ok": True}


@router.get("/escalas/{eid}/log")
async def log_escala(eid: str, user=Depends(require("escala.gerenciar"))):
    return await db.escala_log.find({"escala_id": eid}, P).sort("em", -1).to_list(1000)


# ---------- visualização ----------
async def _publicados(q):
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    return await db.plantoes.find({**q, "escala_id": {"$in": pub}}, P).sort([("data", 1), ("inicio", 1), ("local_nome", 1), ("vaga", 1)]).to_list(5000)


@router.get("/escala/minha")
async def minha(inicio: Optional[str] = None, fim: Optional[str] = None, user=Depends(require("escala.ver"))):
    hoje = datetime.now(TZ).date().isoformat()
    q = {"$or": [{"corretor_id": user["id"]}, {"ausente_id": user["id"]}], "data": {"$gte": inicio or hoje}}
    if fim:
        q["data"]["$lte"] = fim
    pls = await _publicados(q)
    from local_exclusoes import celulas
    lids = list({p["local_id"] for p in pls})
    exc = await celulas(inicio or hoje, fim or max([p["data"] for p in pls] or [hoje]), lids) if lids else []
    return {"plantoes": pls, "exclusoes": exc, "proximo": next((p["id"] for p in pls if p["corretor_id"] == user["id"] and (p["data"] > hoje or (p["data"] == hoje and p["fim"] > datetime.now(TZ).strftime("%H:%M")))), None)}


@router.get("/escala/geral")
async def geral(inicio: str, fim: str, local_id: Optional[str] = None, corretor_id: Optional[str] = None, periodo_id: Optional[str] = None,
                user=Depends(require_any("escala.ver", "escala.geral"))):
    q = {"data": {"$gte": inicio, "$lte": fim}}
    for k, v in (("local_id", local_id), ("corretor_id", corretor_id), ("periodo_id", periodo_id)):
        if v:
            q[k] = v
    return await _publicados(q)


@router.get("/escala/geral.pdf")
async def geral_pdf(inicio: str, fim: str, local_id: Optional[str] = None, corretor_id: Optional[str] = None, periodo_id: Optional[str] = None,
                    escala_id: Optional[str] = None, user=Depends(require_any("escala.ver", "escala.geral"))):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    if escala_id and gestor(user):  # imprimir uma escala da lista "Escalas salvas" (inclusive rascunho)
        pls = await db.plantoes.find({"escala_id": escala_id}, P).sort([("data", 1), ("inicio", 1), ("local_nome", 1), ("vaga", 1)]).to_list(5000)
    else:
        pls = await geral(inicio, fim, local_id, corretor_id, periodo_id, user)
    linhas = {}
    curto = nomes_curtos([p.get("corretor_nome") for p in pls])
    for p in pls:
        k = (p["data"], p["local_nome"], f"{p['periodo_nome']} {p['inicio']}–{p['fim']}")
        linhas.setdefault(k, []).append(curto(p["corretor_nome"]) or "--X--")
    if not corretor_id:  # dias/turnos excluídos do local: -x-x-x-x-x-x-x-
        from local_exclusoes import celulas
        e_ = await db.escalas.find_one({"id": escala_id}, {"_id": 0, "inicio": 1, "fim": 1, "local_ids": 1}) if escala_id else None
        for c in await celulas((e_ or {}).get("inicio") or inicio, (e_ or {}).get("fim") or fim, (e_ or {}).get("local_ids") or ([local_id] if local_id else None)):
            if not periodo_id or c["periodo_id"] == periodo_id:
                linhas[(c["data"], c["local_nome"], f"{c['periodo_nome']} {c['inicio']}–{c['fim']}")] = [f"-x-x-x-x-x-x-x-  ({c['motivo']})"]
    st = getSampleStyleSheet()
    rows = [["Data", "Local", "Período", "Corretores"]] + [[date.fromisoformat(d).strftime("%a %d/%m"), lc, pe, ", ".join(ns)] for (d, lc, pe), ns in sorted(linhas.items())]
    t = Table(rows, repeatRows=1, colWidths=[70, 170, 120, 420])
    sty = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3d2b")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
           ("GRID", (0, 0), (-1, -1), 0.3, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8)]
    sty += [("TEXTCOLOR", (3, i), (3, i), colors.red) for i, r in enumerate(rows) if i and "--X--" in r[3]]
    t.setStyle(TableStyle(sty))
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=24, bottomMargin=24).build(
        [Paragraph(f"Escala de plantões — {br(inicio)} a {br(fim)}", st["Title"]), Spacer(1, 6), t])
    return Response(buf.getvalue(), media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="escala_{inicio}_{fim}.pdf"'})


# ---------- trocas e cessões ----------
class TrocaIn(BaseModel):
    tipo: str  # troca | cessao | oferta
    colega_id: Optional[str] = None
    plantao_colega_id: Optional[str] = None


@router.get("/plantoes/{pid}/substitutos")
async def substitutos(pid: str, user=Depends(_montar())):
    """Lista para SUBSTITUIR: participantes primeiro, separados em disponíveis, com alerta (preferências/conflito de menor prioridade) e impedidos (motivo)."""
    from escala_regras import avaliar
    from local_exclusoes import excluido, msg_bloqueio
    p = await get_pl(pid)
    e = await get_esc(p["escala_id"])
    part = set(e.get("participantes") or [])
    mx = await excluido(p["data"], p["local_id"], p["periodo_id"])
    out = {"disponiveis": [], "com_alerta": [], "impedidos": []}
    for c in await corretores_ativos():
        if c["id"] == p.get("corretor_id"):
            continue
        it = {"id": c["id"], "name": c["name"], "participa": not part or c["id"] in part}
        mesma = await db.plantoes.find_one({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"], "corretor_id": c["id"]}, {"_id": 0, "id": 1})
        ok, u = (False, msg_bloqueio(mx)) if mx else (False, f"{c['name']} já está neste turno") if mesma else await elegivel(c["id"], p, ignorar=p["id"], gerente=True)
        if not ok:
            out["impedidos"].append({**it, "motivo": u})
            continue
        bloq, avisos, _ = await avaliar(c["id"], p, p["id"])
        oc = await _ocupado(c["id"], p["data"], p["inicio"], p["fim"], exceto=p["id"], escala_id=p["escala_id"])
        al = [b[1] for b in bloq if b[0] in ("restricao", "preferencia", "dois_plantoes")] + avisos
        if oc:
            al.insert(0, f"{c['name']} já está no plantão {oc.get('local_nome') or ''} em {date.fromisoformat(oc['data']).strftime('%d/%m/%Y')} das {oc['inicio']} às {oc['fim']} – exige confirmação do Gerente/Administrador")
        (out["com_alerta"] if al else out["disponiveis"]).append({**it, **({"alertas": list(dict.fromkeys(al))} if al else {})})
    for k in out:
        out[k].sort(key=lambda x: (not x["participa"], x["name"]))
    return out


@router.get("/plantoes/{pid}/elegiveis")
async def elegiveis(pid: str, user=Depends(require("escala.ver"))):
    p = await get_pl(pid)
    out = []
    for c in await corretores_ativos():
        if c["id"] == p.get("corretor_id"):
            continue
        ok, _ = await elegivel(c["id"], p, ignorar=p["id"])
        if ok:
            hoje = datetime.now(TZ).date().isoformat()
            seus = await _publicados({"corretor_id": c["id"], "data": {"$gte": hoje}})
            out.append({"id": c["id"], "name": c["name"], "plantoes": [{"id": x["id"], "descricao": desc_pl(x)} for x in seus]})
    return out


async def _troca_doc(tid):
    t = await db.escala_trocas.find_one({"id": tid}, P)
    if not t:
        raise HTTPException(404, "Solicitação de troca não encontrada")
    return t


@router.post("/plantoes/{pid}/troca")
async def pedir_troca(pid: str, body: TrocaIn, user=Depends(require("escala.ver"))):
    p = await get_pl(pid)
    if p.get("corretor_id") != user["id"]:
        raise HTTPException(403, "Este plantão não é seu")
    if body.tipo not in ("troca", "cessao", "oferta"):
        raise HTTPException(400, "Tipo inválido")
    if await db.escala_trocas.find_one({"plantao_id": pid, "status": {"$in": ["pendente", "aguardando_gerente"]}}):
        raise HTTPException(400, "Já existe uma troca/cessão em andamento para este plantão")
    contra = None
    if body.tipo in ("troca", "cessao"):
        ok, u = await elegivel(body.colega_id or "", p, ignorar=p["id"])
        if not ok:
            raise HTTPException(400, u)
        if body.tipo == "troca":
            contra = await get_pl(body.plantao_colega_id or "")
            if contra.get("corretor_id") != body.colega_id:
                raise HTTPException(400, "Escolha um plantão do colega")
            ok2, m2 = await elegivel(user["id"], contra, ignorar=p["id"])
            if not ok2:
                raise HTTPException(400, f"Você não pode assumir o plantão do colega: {m2}")
    t = {"id": new_id(), "tipo": body.tipo, "plantao_id": pid, "plantao_desc": desc_pl(p), "de_id": user["id"], "de_nome": user["name"],
         "para_id": body.colega_id if body.tipo != "oferta" else None, "plantao_contra_id": contra["id"] if contra else None,
         "plantao_contra_desc": desc_pl(contra) if contra else None, "status": "pendente", "created_at": iso(), "historico": [], **escala_ofertas.info_pl(p)}
    await db.escala_trocas.insert_one(dict(t))
    await escala_ofertas.avisar_gerentes(t, p, user)
    if body.tipo == "oferta":
        alvos = [x["id"] for x in await elegiveis(pid, user)]
        await avisar(alvos, "Plantão disponível", f"{user['name']} está oferecendo o plantão {desc_pl(p)}. O primeiro que aceitar fica com ele.")
    else:
        verbo = f"propôs trocar o plantão {desc_pl(p)} pelo seu {desc_pl(contra)}" if contra else f"quer ceder a você o plantão {desc_pl(p)}"
        await avisar([body.colega_id], "Troca de plantão" if contra else "Cessão de plantão", f"{user['name']} {verbo}. Aceite ou recuse em Minha escala.")
    t.pop("_id", None)
    return t


async def _concluir(t, user):
    p = await get_pl(t["plantao_id"])
    para = t["para_id"]
    if p.get("corretor_id") != t["de_id"]:
        raise HTTPException(400, "O plantão mudou desde o pedido; a troca foi cancelada")
    if t["plantao_contra_id"]:
        c = await get_pl(t["plantao_contra_id"])
        if c.get("corretor_id") != para:
            raise HTTPException(400, "O plantão do colega mudou desde o pedido")
        for uid, alvo in ((para, p), (t["de_id"], c)):
            ok, m = await elegivel(uid, alvo, ignorar=[p["id"], c["id"]])
            if not ok:
                raise HTTPException(400, m)
        await db.plantoes.update_many({"id": {"$in": [p["id"], c["id"]]}}, {"$set": {"corretor_id": None}})
        await _set_corretor({**p, "corretor_id": None}, para, user, f"Troca: {t['de_nome']} ⇄ colega", notificar=False)
        await _set_corretor({**c, "corretor_id": None}, t["de_id"], user, "Troca com colega", notificar=False)
    else:
        ok, m = await elegivel(para, p, ignorar=p["id"])
        if not ok:
            raise HTTPException(400, m)
        await _set_corretor(p, para, user, f"{'Cessão' if t['tipo'] == 'cessao' else 'Oferta'} de {t['de_nome']}", notificar=False)
    await db.escala_trocas.update_one({"id": t["id"]}, {"$set": {"status": "concluida", "concluida_em": iso()}})
    nome_para = (await db.users.find_one({"id": para}, {"_id": 0, "name": 1}))["name"]
    acao = "trocou" if t["plantao_contra_id"] else "cedeu"
    msg = f"{t['de_nome']} {acao} o plantão {t['plantao_desc']} com {nome_para}" + (f" (recebeu {t['plantao_contra_desc']})" if t["plantao_contra_id"] else "")
    await avisar(set(await cadeia(t["de_id"])) | set(await cadeia(para)), "Troca/cessão de plantão concluída", msg, link="/escala?aba=trocas")
    await avisar([t["de_id"], para], "Troca/cessão concluída", msg)


@router.get("/escala/trocas")
async def list_trocas(historico: bool = False, user=Depends(require("escala.ver"))):
    if historico and gestor(user):
        return await db.escala_trocas.find({"status": "excluida"}, P).sort("excluida_em", -1).to_list(300)
    if gestor(user):
        q = {"status": {"$ne": "excluida"}}
    else:
        abertas = []
        for t in await db.escala_trocas.find({"tipo": {"$in": ["oferta", "vaga"]}, "status": "pendente"}, P).to_list(200):
            p = await db.plantoes.find_one({"id": t["plantao_id"]}, P)
            if p and t["de_id"] != user["id"] and (await elegivel(user["id"], p, ignorar=p["id"]))[0]:
                abertas.append(t["id"])
        q = {"status": {"$ne": "excluida"}, "$or": [{"de_id": user["id"]}, {"para_id": user["id"]}, {"id": {"$in": abertas}}]}
    return await _sem_vencidas(await db.escala_trocas.find(q, P).sort("created_at", -1).to_list(300))


async def _sem_vencidas(trocas):
    """Tira da tela as trocas/cessões/ofertas cujo plantão já terminou (data e hora de fim no fuso de São Paulo)."""
    agora = datetime.now(TZ)
    hoje, hora = agora.date().isoformat(), agora.strftime("%H:%M")
    ids = list({t["plantao_id"] for t in trocas if t.get("plantao_id")})
    pls = {p["id"]: p for p in await db.plantoes.find({"id": {"$in": ids}}, {"_id": 0, "id": 1, "data": 1, "inicio": 1, "fim": 1}).to_list(len(ids) or 1)} if ids else {}

    def passou(t):
        p = pls.get(t.get("plantao_id"))
        data, ini, fim = (p or {}).get("data") or t.get("pl_data"), str((p or {}).get("inicio") or ""), str((p or {}).get("fim") or "")
        if not data:
            return False
        vira_dia = bool(fim) and bool(ini) and fim <= ini  # plantão que termina depois da meia-noite
        return data < hoje or (data == hoje and bool(fim) and not vira_dia and fim <= hora)
    return [t for t in trocas if not passou(t)]


@router.post("/escala/trocas/{tid}/responder")
async def responder_troca(tid: str, body: dict, user=Depends(require("escala.ver"))):
    t = await _troca_doc(tid)
    if t["status"] != "pendente":
        raise HTTPException(400, "Esta solicitação já foi respondida")
    aceitar = bool(body.get("aceitar"))
    if t["tipo"] in ("oferta", "vaga"):
        if not aceitar:
            return {"ok": True}
        if t["de_id"] == user["id"]:
            raise HTTPException(400, "Você não pode aceitar o próprio plantão")
        p = await get_pl(t["plantao_id"])
        ok, m = await elegivel(user["id"], p, ignorar=p["id"])
        if not ok:
            raise HTTPException(400, m)
        r = await db.escala_trocas.update_one({"id": tid, "status": "pendente", "para_id": None}, {"$set": {"para_id": user["id"]}})
        if not r.modified_count:
            raise HTTPException(400, "Outro corretor já aceitou")
        t["para_id"] = user["id"]
    elif t["para_id"] != user["id"]:
        raise HTTPException(403, "Esta solicitação não é para você")
    if not aceitar:
        await db.escala_trocas.update_one({"id": tid}, {"$set": {"status": "recusada", "respondida_em": iso()}})
        await avisar([t["de_id"]], "Troca/cessão recusada", f"{user['name']} recusou o pedido para o plantão {t['plantao_desc']}.")
        return {"ok": True}
    if t["tipo"] == "vaga":
        p = await get_pl(t["plantao_id"])
        await _set_corretor(p, user["id"], user, "Assumiu plantão vago")
        await db.escala_trocas.update_one({"id": tid}, {"$set": {"status": "concluida", "concluida_em": iso()}})
        await avisar(await cadeia(user["id"]), "Plantão vago preenchido", f"{user['name']} assumiu o plantão vago {t['plantao_desc']}.", link="/escala")
        return {"ok": True}
    if (await cfg())["trocas_aprovacao"]:
        await db.escala_trocas.update_one({"id": tid}, {"$set": {"status": "aguardando_gerente", "para_id": t["para_id"]}})
        await avisar(set(await cadeia(t["de_id"])), "Troca de plantão aguardando aprovação", f"{t['de_nome']} → {user['name']}: {t['plantao_desc']}", link="/escala?aba=trocas")
        return {"ok": True, "aguardando_gerente": True}
    await _concluir(t, user)
    return {"ok": True}


@router.post("/escala/trocas/{tid}/aprovar")
async def aprovar_troca(tid: str, body: dict, user=Depends(require("escala.gerenciar"))):
    t = await _troca_doc(tid)
    if t["status"] != "aguardando_gerente":
        raise HTTPException(400, "Não está aguardando aprovação")
    if body.get("aprovar"):
        await _concluir(t, user)
    else:
        await db.escala_trocas.update_one({"id": tid}, {"$set": {"status": "recusada", "recusada_por": user["name"]}})
        await avisar([t["de_id"], t["para_id"]], "Troca de plantão não aprovada", f"O gerente não aprovou a troca do plantão {t['plantao_desc']}.")
    return {"ok": True}


@router.post("/escala/trocas/{tid}/cancelar")
async def cancelar_troca(tid: str, user=Depends(require("escala.ver"))):
    t = await _troca_doc(tid)
    if t["de_id"] != user["id"] and not gestor(user):
        raise HTTPException(403, "Sem permissão")
    if t["status"] not in ("pendente", "aguardando_gerente"):
        raise HTTPException(400, "Não pode mais ser cancelada")
    await db.escala_trocas.update_one({"id": tid}, {"$set": {"status": "cancelada"}})
    return {"ok": True}


# ---------- ausência ----------
@router.post("/plantoes/{pid}/ausencia")
async def ausencia(pid: str, body: dict, user=Depends(require("escala.ver"))):
    p = await get_pl(pid)
    if p.get("corretor_id") != user["id"]:
        raise HTTPException(403, "Este plantão não é seu")
    motivo = (body.get("motivo") or "").strip()
    if not motivo:
        raise HTTPException(400, "Informe o motivo")
    c = await cfg()
    ini = datetime.fromisoformat(f"{p['data']}T{p['inicio']}").replace(tzinfo=TZ)
    horas = round((ini - datetime.now(TZ)).total_seconds() / 3600, 1)
    antecipado = horas >= float(c["aviso_antecipado_h"])
    await db.escala_ausencias.insert_one({"id": new_id(), "plantao_id": pid, "escala_id": p["escala_id"], "corretor_id": user["id"], "corretor_nome": user["name"],
                                          "plantao_desc": desc_pl(p), "data": p["data"], "motivo": motivo, "horas_antes": horas, "antecipado": antecipado, "created_at": iso()})
    await db.plantoes.update_one({"id": pid}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago", "ausente_id": user["id"],
                                                        "ausente_nome": user["name"], "ausencia_motivo": motivo},
                                               "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Não poderá comparecer: {motivo}"}}})
    await log(p["escala_id"], pid, user, f"Ausência avisada ({'antecipada' if antecipado else 'em cima da hora'}) — {desc_pl(p)}")
    await escala_ofertas.limpar(user)
    await avisar(await cadeia(user["id"]), "Plantão vago: ausência avisada",
                 f"{user['name']} não poderá comparecer ao plantão {desc_pl(p)}. Motivo: {motivo}" + ("" if antecipado else f" (aviso com {horas}h de antecedência)"), link="/escala?aba=geral")
    if c["oferecer_vaga"]:
        await db.escala_trocas.insert_one({"id": new_id(), "tipo": "vaga", "plantao_id": pid, "plantao_desc": desc_pl(p), "de_id": user["id"], "de_nome": user["name"],
                                           "para_id": None, "plantao_contra_id": None, "status": "pendente", "created_at": iso(), "historico": []})
        alvos = [x["id"] for x in await elegiveis(pid, user) if x["id"] != user["id"]]
        await avisar(alvos, "Plantão vago disponível", f"O plantão {desc_pl(p)} ficou vago. Quer assumir? Veja em Minha escala.")
    return {"ok": True, "antecipado": antecipado}


# ---------- solicitações de alteração ----------
class SolIn(BaseModel):
    tipo: str
    plantao_id: Optional[str] = None
    data: Optional[str] = None
    local_id: Optional[str] = None
    periodo_id: Optional[str] = None
    preferencia: str = ""
    motivo: str = ""


@router.post("/escala/solicitacoes")
async def solicitar(body: SolIn, user=Depends(require("escala.ver"))):
    if body.tipo not in SOL_TIPOS:
        raise HTTPException(400, "Tipo de solicitação inválido")
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo/observação")
    pl = None
    if body.plantao_id:
        pl = await get_pl(body.plantao_id)
        if pl.get("corretor_id") != user["id"]:
            raise HTTPException(403, "Este plantão não é seu")
    elif body.tipo in ("mudar_dia", "mudar_local"):
        raise HTTPException(400, "Escolha o plantão a alterar")
    lc = await db.plantao_locais.find_one({"id": body.local_id}, P) if body.local_id else None
    d = {"id": new_id(), "corretor_id": user["id"], "corretor_nome": user["name"], **body.model_dump(), "motivo": body.motivo.strip(),
         "plantao_desc": desc_pl(pl) if pl else None, "local_nome": lc["nome"] if lc else (pl or {}).get("local_nome"),
         "data_ref": body.data or (pl or {}).get("data"), "status": "pendente", "created_at": iso(), "historico": [{"data": iso(), "usuario": user["name"], "descricao": "Solicitação criada"}]}
    await db.escala_solicitacoes.insert_one(dict(d))
    await avisar(await cadeia(user["id"]), "Solicitação de alteração na escala", f"{user['name']}: {SOL_TIPOS[body.tipo]}" + (f" — {d['plantao_desc']}" if pl else "") + f". {d['motivo']}",
                 link="/escala?aba=solicitacoes")
    d.pop("_id", None)
    return d


@router.get("/escala/solicitacoes")
async def list_sol(status: Optional[str] = None, corretor_id: Optional[str] = None, local_id: Optional[str] = None, inicio: Optional[str] = None,
                   fim: Optional[str] = None, user=Depends(require("escala.ver"))):
    q = {}
    if gestor(user):
        pass
    elif "escala.equipe" in user["permissions"]:
        q["corretor_id"] = {"$in": list(await subordinate_ids(user["id"]) | {user["id"]})}
    else:
        q["corretor_id"] = user["id"]
    if corretor_id:
        q["corretor_id"] = corretor_id if not isinstance(q.get("corretor_id"), dict) or corretor_id in q["corretor_id"]["$in"] else "__none__"
    if status:
        q["status"] = status
    if local_id:
        q["local_id"] = local_id
    if inicio or fim:
        q["data_ref"] = {**({"$gte": inicio} if inicio else {}), **({"$lte": fim} if fim else {})}
    return await db.escala_solicitacoes.find(q, P).sort("created_at", -1).to_list(500)


@router.post("/escala/solicitacoes/{sid}/cancelar")
async def cancelar_sol(sid: str, user=Depends(require("escala.ver"))):
    s = await db.escala_solicitacoes.find_one({"id": sid}, P)
    if not s or s["corretor_id"] != user["id"]:
        raise HTTPException(404, "Solicitação não encontrada")
    if s["status"] != "pendente":
        raise HTTPException(400, "Só solicitações pendentes podem ser canceladas")
    await db.escala_solicitacoes.update_one({"id": sid}, {"$set": {"status": "cancelada"}, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": "Cancelada pelo corretor"}}})
    return {"ok": True}


class Alteracao(BaseModel):
    acao: str  # remover | atribuir | mover | incluir
    plantao_id: Optional[str] = None
    corretor_id: Optional[str] = None
    escala_id: Optional[str] = None
    data: Optional[str] = None
    local_id: Optional[str] = None
    periodo_id: Optional[str] = None


async def _afetados(a: Alteracao):
    out = []
    if a.plantao_id:
        p = await get_pl(a.plantao_id)
        if p.get("corretor_id"):
            out.append({"id": p["corretor_id"], "nome": p["corretor_nome"], "efeito": f"sai de {desc_pl(p)}" if a.acao in ("remover", "atribuir", "mover") else ""})
        if a.acao == "atribuir" and a.corretor_id:
            u = await db.users.find_one({"id": a.corretor_id}, {"_id": 0, "name": 1}) or {}
            out.append({"id": a.corretor_id, "nome": u.get("name"), "efeito": f"assume {desc_pl(p)}"})
    if a.acao == "incluir" and a.corretor_id:
        u = await db.users.find_one({"id": a.corretor_id}, {"_id": 0, "name": 1}) or {}
        out.append({"id": a.corretor_id, "nome": u.get("name"), "efeito": f"novo plantão em {a.data and br(a.data)}"})
    return out


async def _aplicar(a: Alteracao, user):
    if a.acao in ("remover", "atribuir"):
        p = await get_pl(a.plantao_id or "")
        return await _set_corretor(p, a.corretor_id if a.acao == "atribuir" else None, user, "Alteração atendida pelo gerente")
    if a.acao in ("mover", "incluir"):
        uid = a.corretor_id
        if a.acao == "mover":
            p = await get_pl(a.plantao_id or "")
            uid = p["corretor_id"]
            esc = p["escala_id"]
            lc = await db.plantao_locais.find_one({"id": a.local_id}, P) or {}
            per = next((x for x in lc.get("periodos", []) if x["id"] == a.periodo_id), None)
            if not per or not uid:
                raise HTTPException(400, "Destino inválido")
            ok, m = await elegivel(uid, {"escala_id": esc, "data": a.data, "local_id": a.local_id, "local_nome": lc["nome"], "periodo_id": per["id"],
                                         "inicio": per["inicio"], "fim": per["fim"]}, ignorar=p["id"])
            if not ok:
                raise HTTPException(400, m)
            await _set_corretor(p, None, user, "Plantão movido (solicitação atendida)", notificar=False)
        else:
            esc = a.escala_id
        vazio = await db.plantoes.find_one({"escala_id": esc, "data": a.data, "local_id": a.local_id, "periodo_id": a.periodo_id, "corretor_id": None}, P)
        if vazio:
            await _set_corretor(vazio, uid, user, "Alteração atendida pelo gerente")
        else:
            await _incluir(PlantaoNovo(escala_id=esc, data=a.data or "", local_id=a.local_id or "", periodo_id=a.periodo_id or "", corretor_id=uid), user)
        return [uid]
    raise HTTPException(400, "Ação inválida")


@router.post("/escala/solicitacoes/{sid}/previa")
async def previa(sid: str, body: Alteracao, user=Depends(require("escala.gerenciar"))):
    return {"afetados": await _afetados(body)}


class DecisaoIn(BaseModel):
    decisao: str  # atendida | parcial | nao_atendida
    justificativa: str = ""
    alteracoes: list[Alteracao] = []


@router.post("/escala/solicitacoes/{sid}/decidir")
async def decidir(sid: str, body: DecisaoIn, user=Depends(require("escala.gerenciar"))):
    s = await db.escala_solicitacoes.find_one({"id": sid}, P)
    if not s:
        raise HTTPException(404, "Solicitação não encontrada")
    if s["status"] != "pendente":
        raise HTTPException(400, "Solicitação já decidida ou cancelada")
    if body.decisao not in ("atendida", "parcial", "nao_atendida"):
        raise HTTPException(400, "Decisão inválida")
    if body.decisao != "atendida" and not body.justificativa.strip():
        raise HTTPException(400, "Justificativa obrigatória")
    afetados = set()
    if body.decisao != "nao_atendida":
        for a in body.alteracoes:
            afetados.update(await _aplicar(a, user))
    lbl = {"atendida": "ATENDIDA", "parcial": "ATENDIDA PARCIALMENTE", "nao_atendida": "NÃO ATENDIDA"}[body.decisao]
    await db.escala_solicitacoes.update_one({"id": sid}, {"$set": {"status": body.decisao, "justificativa": body.justificativa.strip(), "decidido_por": user["name"],
                                                                   "decidido_em": iso()}, "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"{lbl}. {body.justificativa}"}}})
    await avisar([s["corretor_id"]], f"Solicitação de escala {lbl.lower()}", f"{SOL_TIPOS[s['tipo']]}: {lbl}" + (f" — {body.justificativa.strip()}" if body.justificativa.strip() else ""),
                 link="/escala?aba=solicitacoes")
    outros = afetados - {s["corretor_id"]}
    if outros:
        await avisar(outros, "Alteração na sua escala", f"Sua escala foi alterada ao atender uma solicitação de {s['corretor_nome']}. Confira em Minha escala.")
    return {"ok": True}


# ---------- histórico e painel ----------
@router.get("/escala/historico/{uid}")
async def historico(uid: str, user=Depends(require("escala.ver"))):
    if uid != user["id"] and not gestor(user) and uid not in await subordinate_ids(user["id"]):
        raise HTTPException(403, "Sem permissão")
    return {"trocas": await db.escala_trocas.find({"$or": [{"de_id": uid}, {"para_id": uid}]}, P).sort("created_at", -1).to_list(300),
            "ausencias": await db.escala_ausencias.find({"corretor_id": uid}, P).sort("created_at", -1).to_list(300),
            "solicitacoes": await db.escala_solicitacoes.find({"corretor_id": uid}, P).sort("created_at", -1).to_list(300)}


@router.get("/escala/painel")
async def painel(inicio: str, fim: str, user=Depends(require("escala.ver"))):
    if not gestor(user) and "escala.equipe" not in user["permissions"]:
        raise HTTPException(403, "Sem permissão")
    ids = None if gestor(user) else await subordinate_ids(user["id"])
    hoje = datetime.now(TZ).date().isoformat()
    pls = await _publicados({"data": {"$gte": inicio, "$lte": fim}})
    rng = {"$gte": inicio, "$lte": fim + "T99"}
    ids_pl = [p["id"] for p in pls]
    trocas = await db.escala_trocas.find({"status": "concluida", "$or": [{"plantao_id": {"$in": ids_pl}}, {"plantao_contra_id": {"$in": ids_pl}}]}, P).to_list(2000)
    aus = await db.escala_ausencias.find({"data": {"$gte": inicio, "$lte": fim}}, P).to_list(2000)
    sols = await db.escala_solicitacoes.find({"$or": [{"data_ref": {"$gte": inicio, "$lte": fim}}, {"data_ref": None, "created_at": rng}]}, P).to_list(2000)
    out = {}
    for c in await corretores_ativos():
        if ids is not None and c["id"] not in ids:
            continue
        mine = [p for p in pls if p["corretor_id"] == c["id"]]
        out[c["id"]] = {"corretor_id": c["id"], "nome": c["name"], "escalados": len(mine), "realizados": sum(1 for p in mine if p["data"] < hoje),
                        "trocados": sum(1 for t in trocas if t["tipo"] == "troca" and c["id"] in (t["de_id"], t["para_id"])),
                        "cedidos": sum(1 for t in trocas if t["tipo"] in ("cessao", "oferta") and t["de_id"] == c["id"]),
                        "ausencias": sum(1 for a in aus if a["corretor_id"] == c["id"]),
                        "sol_atendidas": sum(1 for s in sols if s["corretor_id"] == c["id"] and s["status"] in ("atendida", "parcial")),
                        "sol_nao_atendidas": sum(1 for s in sols if s["corretor_id"] == c["id"] and s["status"] == "nao_atendida"),
                        "sol_pendentes": sum(1 for s in sols if s["corretor_id"] == c["id"] and s["status"] == "pendente")}
    return {"corretores": list(out.values()), "vagas_nao_preenchidas": sum(1 for p in pls if not p["corretor_id"]),
            "solicitacoes_pendentes": await db.escala_solicitacoes.count_documents({"status": "pendente", **({} if ids is None else {"corretor_id": {"$in": list(ids)}})})}


# ---------- avisos de plantão (véspera e antes do início) ----------
async def escala_tick():
    from plantao_avisos import tick
    try:
        await tick()
    except Exception as e:
        logger.warning(f"aviso plantão: {e}")
