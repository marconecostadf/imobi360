"""Ciclo da escala: rascunho salvo, lista "Escalas salvas", períodos sem sobreposição por local, verificação na publicação,
alterações pendentes em escala publicada (cópia de trabalho), aplicar/descartar, histórico com fotos (snapshots)."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from core import db, iso, new_id, audit

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}
MESES = ["Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho", "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"]
CAMPOS = ("corretor_id", "corretor_nome", "status", "data", "local_id", "local_nome", "periodo_id", "periodo_nome", "inicio", "fim", "turno", "necessario", "vaga")


def require_any(*perms):
    from routes_leads import require_any as r
    return r(*perms)


MONTAR = ("escala.gerenciar", "escala.montar")
PUB_ADM = ("ADMIN", "GERENTE_ADM")  # alterar/excluir escala PUBLICADA: só Gerente Administrativo (e o Administrador principal)


def _br(d):
    return f"{d[8:10]}/{d[5:7]}/{d[:4]}"


def hoje():
    return datetime.now(TZ).date().isoformat()


def periodo_nome(ini, fim):
    a, b = date.fromisoformat(ini), date.fromisoformat(fim)
    ult = (b.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    if a.day == 1 and b == ult and a.month == b.month and a.year == b.year:
        return f"{MESES[a.month - 1]}/{a.year}"
    if a.month == b.month and a.year == b.year and a.day == 1 and b.day == 15:
        return f"1ª quinzena de {MESES[a.month - 1]}/{a.year}"
    if a.month == b.month and a.year == b.year and a.day == 16 and b == ult:
        return f"2ª quinzena de {MESES[a.month - 1]}/{a.year}"
    return f"{_br(ini)[:5]} a {_br(fim)}"


async def nome_auto(local_ids, ini, fim):
    ls = [x["nome"] async for x in db.plantao_locais.find({"id": {"$in": local_ids}}, {"_id": 0, "nome": 1})]
    return f"{' + '.join(sorted(ls)) or 'Escala'} – {periodo_nome(ini, fim)}"


async def checar_sobreposicao(local_ids, ini, fim, exceto=None):
    """Mesmo local: períodos não podem coincidir (encostados podem). Cópias de trabalho não contam."""
    ex = [x for x in (exceto if isinstance(exceto, list) else [exceto]) if x]
    ex += [c["id"] async for c in db.escalas.find({"status": "alteracao", "origem_id": {"$in": ex}}, {"_id": 0, "id": 1})]
    ex += [c["origem_id"] async for c in db.escalas.find({"id": {"$in": ex}, "status": "alteracao"}, {"_id": 0, "origem_id": 1})]
    q = {"local_ids": {"$in": local_ids}, "inicio": {"$lte": fim}, "fim": {"$gte": ini}, "status": {"$in": ["rascunho", "publicada"]}, "id": {"$nin": ex}}
    o = await db.escalas.find_one(q, P)
    if o:
        sit = "publicada" if o["status"] == "publicada" else "rascunho"
        raise HTTPException(409, {"code": "escala_sobreposta", "escala_id": o["id"],
                                  "message": f"Já existe a escala {o['nome']} ({sit}) para este local no período de {_br(o['inicio'])} a {_br(o['fim'])}. Escolha outro período ou abra a escala existente."})


async def tocar(eid, user):
    await db.escalas.update_one({"id": eid}, {"$set": {"updated_at": iso(), "updated_by": user["name"] if user else "Sistema"}})


async def snapshot(eid, user, motivo):
    pls = await db.plantoes.find({"escala_id": eid}, {"_id": 0, **{k: 1 for k in CAMPOS}}).to_list(20000)
    await db.escala_snapshots.insert_one({"id": new_id(), "escala_id": eid, "em": iso(), "por": user["name"], "motivo": motivo, "plantoes": pls})


async def parametros_atuais(local_ids):
    """Foto dos parâmetros usados na montagem (gravada na escala)."""
    from routes_escala import cfg
    from escala_turnos import excecoes_qtd
    c = await cfg()
    ls = await db.plantao_locais.find({"id": {"$in": list(local_ids)}}, P).to_list(100)
    return {"regra_dupla": c.get("regra_dupla", True), "regra_consecutivo": c.get("regra_consecutivo", True), "em": iso(),
            "locais": [{k: l.get(k) for k in ("id", "nome", "prioridade", "dias", "periodos", "qtd")} for l in ls],
            "excecoes_qtd": [x for x in await excecoes_qtd(local_ids) if not x.get("exclusao")]}


class ConfigIn(BaseModel):
    nome: str = ""
    inicio: str
    fim: str
    local_ids: list[str]
    participantes: list[str] = []
    modo: str = "igualitario"
    pesos: dict = {}
    quantidades: dict = {}
    regras: list[dict] = []
    excecoes: list[str] = []


@router.put("/escalas/{eid}/config")
async def salvar_config(eid: str, body: ConfigIn, user=Depends(require_any(*MONTAR))):
    """Salva cabeçalho e parâmetros na MESMA escala sem regerar (rascunho ou cópia de alterações pendentes)."""
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    if e["status"] not in ("rascunho", "alteracao"):
        raise HTTPException(400, "Escala publicada: abra pelo botão Editar")
    try:
        a, b = date.fromisoformat(body.inicio), date.fromisoformat(body.fim)
    except ValueError:
        raise HTTPException(400, "Datas inválidas")
    if b < a or (b - a).days > 62:
        raise HTTPException(400, "Período inválido (a data final deve ser após a inicial, até 2 meses)")
    if not body.local_ids:
        raise HTTPException(400, "Selecione ao menos um local de plantão")
    hj = hoje()
    if e["status"] == "alteracao" and user["role"] != "ADMIN" and ((body.inicio != e["inicio"] and min(body.inicio, e["inicio"]) < hj) or (body.fim != e["fim"] and min(body.fim, e["fim"]) < hj)):
        raise HTTPException(400, "Dias que já passaram estão bloqueados")
    nome = body.nome.strip() or e["nome"]
    await db.escalas.update_one({"id": eid}, {"$set": {**body.model_dump(), "nome": nome}})
    fora = {"escala_id": eid, "data": {"$gte": hj}, "$or": [{"data": {"$lt": body.inicio}}, {"data": {"$gt": body.fim}}, {"local_id": {"$nin": body.local_ids}}]}
    n = (await db.plantoes.delete_many(fora)).deleted_count
    await tocar(eid, user)
    from routes_escala import log, escala_full
    await log(e.get("origem_id") or eid, None, user, f"Parâmetros da escala salvos ({nome})" + (f" — {n} vaga(s) fora do novo período/locais removidas" if n else ""))
    import escala_ofertas
    await escala_ofertas.limpar(user)
    return {**await escala_full(eid), "removidas": n}


# ---------- lista "Escalas salvas" ----------
@router.get("/escalas-salvas")
async def salvas(user=Depends(require_any(*MONTAR))):
    es = await db.escalas.find({"status": {"$in": ["rascunho", "publicada"]}}, {"_id": 0, "regras": 0, "pesos": 0, "quantidades": 0}).sort("inicio", -1).to_list(500)
    copias = {c["origem_id"]: c["id"] async for c in db.escalas.find({"status": "alteracao"}, {"_id": 0, "id": 1, "origem_id": 1})}
    vagas = {x["_id"]: x["n"] async for x in db.plantoes.aggregate([{"$match": {"corretor_id": None}}, {"$group": {"_id": "$escala_id", "n": {"$sum": 1}}}])}
    nomes = {x["id"]: x["nome"] async for x in db.plantao_locais.find({}, {"_id": 0, "id": 1, "nome": 1})}
    for e in es:
        e["vagas_abertas"] = vagas.get(e["id"], 0)
        e["alertas"] = sum(1 for a in e.pop("avisos", None) or [] if a.get("tipo") not in ("resumo", "todos"))
        e["copia_id"] = copias.get(e["id"])
        e["situacao"] = "PUBLICADA – ALTERAÇÕES PENDENTES" if e["copia_id"] else e["status"].upper()
        e["locais_nomes"] = [nomes.get(i, "?") for i in e.get("local_ids") or []]
    return es


class SalvarIn(BaseModel):
    nome: str


@router.put("/escalas/{eid}")
async def salvar(eid: str, body: SalvarIn, user=Depends(require_any(*MONTAR))):
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    nome = body.nome.strip() or await nome_auto(e["local_ids"], e["inicio"], e["fim"])
    await db.escalas.update_one({"id": eid}, {"$set": {"nome": nome}})
    await tocar(eid, user)
    from routes_escala import log
    await log(e.get("origem_id") or eid, None, user, f"Escala salva ({nome})")
    return {"ok": True, "nome": nome, "updated_at": iso()}


class DupIn(BaseModel):
    nome: str = ""  # vazio = nome automático (locais + período)
    inicio: str
    fim: str


@router.post("/escalas/{eid}/duplicar")
async def duplicar(eid: str, body: DupIn, request: Request, user=Depends(require_any(*MONTAR))):
    from routes_escala import GerarIn, corretores_ativos, gerar
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    ativos = {c["id"] for c in await corretores_ativos()}
    part = set(e.get("participantes") or []) & ativos or ativos
    # regras de quem saiu da equipe ficam de fora (senão a cópia seria recusada); indisponibilidades são do período antigo
    regras = [r for r in e.get("regras") or [] if r.get("tipo") != "indisponivel" and r.get("corretor_id") in part]
    g = GerarIn(nome=body.nome, inicio=body.inicio, fim=body.fim, local_ids=e["local_ids"], participantes=e.get("participantes") or [], modo=e.get("modo") or "igualitario",
                pesos=e.get("pesos") or {}, quantidades=e.get("quantidades") or {}, regras=regras, excecoes=e.get("excecoes") or [])
    return await gerar(g, request, user)


# ---------- verificação (publicar / aplicar) ----------
async def verificacao(eid, origem_id=None):
    from escala_manual import validar
    v = await validar(eid, origem_id)
    return {"bloqueios": v["bloqueios"], "alertas": v["alertas_txt"], "itens": v["erros"] + v["alertas"]}


async def verificacao_antiga(eid, origem_id=None):
    from escala_regras import restricoes_de, restrito, prioridades
    from escala_turnos import prefs_map, aviso_pref
    import escala_gen
    e = await db.escalas.find_one({"id": eid}, P)
    pls = await db.plantoes.find({"escala_id": eid}, P).to_list(20000)
    hj = hoje()
    pr = await prioridades()
    outras = [x["id"] async for x in db.escalas.find({"status": "publicada", "id": {"$nin": [eid, origem_id]}}, {"_id": 0, "id": 1})]
    ch = [p for p in pls if p.get("corretor_id") and p["data"] >= hj]
    uids = list({p["corretor_id"] for p in ch})
    rs = await restricoes_de(uids)
    pfs = await prefs_map(uids)
    oc = {}
    async for o in db.plantoes.find({"escala_id": {"$in": outras}, "corretor_id": {"$in": uids}, "data": {"$gte": hj}}, P):
        oc.setdefault((o["corretor_id"], o["data"]), []).append(o)
    bloq, alert = [], []
    for p in ch:
        quem = f"{p.get('corretor_nome')} – {_br(p['data'])} {p['local_nome']} {p['periodo_nome']}"
        for o in oc.get((p["corretor_id"], p["data"]), []):
            if o["local_id"] != p["local_id"] and pr.get(o["local_id"], 99) < pr.get(p["local_id"], 99):
                bloq.append(f"Conflito com escala de maior prioridade ({o['local_nome']}): {quem}")
        if p.get("excecao_confirmada"):
            continue
        if restrito(rs.get(p["corretor_id"]), p["data"], p["local_id"]):
            bloq.append(f"Restrição de dia violada: {quem}")
        b_, a_ = aviso_pref(escala_gen.pref_de(pfs, p["corretor_id"], p["local_id"]), p.get("turno"))
        if b_:
            bloq.append(f"Preferência obrigatória de turno violada: {quem}")
    vag = sum(1 for p in pls if not p.get("corretor_id"))
    if vag:
        alert.append(f"{vag} vaga(s) em aberto")
    tipos = {"excecao_regra": "Exceção às regras (dupla/dias consecutivos)", "preferencia": "Preferência de turno", "falta": "Falta de corretor"}
    for a in (e or {}).get("avisos") or []:
        if a.get("tipo") in tipos:
            alert.append(a["mensagem"])
    return {"bloqueios": bloq[:50], "alertas": alert[:50]}


@router.get("/escalas/{eid}/verificacao")
async def ver_verificacao(eid: str, user=Depends(require_any(*MONTAR))):
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    return await verificacao(eid, e.get("origem_id"))


def _exigir(v, confirmar):
    if v["bloqueios"]:
        raise HTTPException(409, {"code": "publicacao_bloqueada", "message": "Resolva antes de publicar: " + " · ".join(v["bloqueios"][:5]), **v})
    if v["alertas"] and not confirmar:
        raise HTTPException(409, {"code": "confirmar_publicacao", "message": "Publicar mesmo assim? " + " · ".join(v["alertas"][:5]), **v})


# ---------- alterações pendentes em escala publicada ----------
@router.post("/escalas/{eid}/editar")
async def editar(eid: str, user=Depends(require_any(*MONTAR))):
    """Abre a escala publicada para edição: devolve a cópia de trabalho (criada na primeira vez)."""
    e = await db.escalas.find_one({"id": eid}, P)
    if not e or e["status"] != "publicada":
        raise HTTPException(400, "Só escalas publicadas usam alterações pendentes")
    c = await db.escalas.find_one({"status": "alteracao", "origem_id": eid}, P)
    if not c:
        c = {**e, "id": new_id(), "status": "alteracao", "origem_id": eid, "pendente_desde": iso(), "pendente_por": user["name"]}
        await db.escalas.insert_one(dict(c))
        pls = await db.plantoes.find({"escala_id": eid}, P).to_list(20000)
        if pls:
            await db.plantoes.insert_many([{**p, "id": new_id(), "orig_id": p["id"], "escala_id": c["id"]} for p in pls])
    from routes_escala import escala_full
    return await escala_full(c["id"])



@router.get("/escalas-pendentes")
async def pendentes(user=Depends(require_any(*MONTAR))):
    """Escalas publicadas com alterações pendentes: vagas preenchidas/abertas na cópia e por célula (para a grade da publicada)."""
    out = []
    async for c in db.escalas.find({"status": "alteracao"}, {"_id": 0, "id": 1, "origem_id": 1, "nome": 1, "pendente_desde": 1, "pendente_por": 1}):
        velhos = {p["id"]: p async for p in db.plantoes.find({"escala_id": c["origem_id"]}, {"_id": 0, "id": 1, "corretor_id": 1})}
        pre, ab, cel = 0, 0, {}
        async for p in db.plantoes.find({"escala_id": c["id"], "data": {"$gte": hoje()}}, {"_id": 0}):
            o = velhos.get(p.get("orig_id"))
            if o and o.get("corretor_id"):
                continue
            if p.get("corretor_id"):
                pre += 1
                k = f"{p['data']}|{p['local_id']}|{p['periodo_id']}"
                cel[k] = cel.get(k, 0) + 1
            elif not o:
                ab += 1
        out.append({**c, "copia_id": c["id"], "vagas_preenchidas": pre, "vagas_abertas": ab, "celulas": cel, "pode_aplicar": user["role"] in PUB_ADM})
    return out


@router.post("/escalas/{cid}/descartar")
async def descartar(cid: str, user=Depends(require_any(*MONTAR))):
    c = await db.escalas.find_one({"id": cid, "status": "alteracao"}, P)
    if not c:
        raise HTTPException(404, "Não há alterações pendentes")
    await db.plantoes.delete_many({"escala_id": cid})
    await db.escalas.delete_one({"id": cid})
    from routes_escala import log
    await log(c["origem_id"], None, user, "Alterações pendentes descartadas")
    return {"ok": True, "escala_id": c["origem_id"]}


class AplicarIn(BaseModel):
    confirmar: bool = False
    motivo: str = ""


def _desc(p):
    return f"{_br(p['data'])} {p['local_nome']} {p['periodo_nome']}"


@router.post("/escalas/{cid}/aplicar")
async def aplicar(cid: str, body: AplicarIn, user=Depends(require_any(*MONTAR))):
    """SALVAR E ATUALIZAR A ESCALA PUBLICADA (somente Gerente Administrativo / Administrador principal)."""
    from routes_escala import avisar, log
    if user["role"] not in PUB_ADM:
        raise HTTPException(403, "Somente o Gerente Administrativo pode alterar escala publicada. Suas alterações ficam pendentes para ele aplicar.")
    c = await db.escalas.find_one({"id": cid, "status": "alteracao"}, P)
    if not c:
        raise HTTPException(404, "Não há alterações pendentes")
    oid = c["origem_id"]
    velha = await db.escalas.find_one({"id": oid}, P) or {}
    novos = await db.plantoes.find({"escala_id": cid}, P).to_list(20000)
    velhos = {p["id"]: p async for p in db.plantoes.find({"escala_id": oid}, P)}
    hj = hoje()
    mud, ins, rem = [], [], []
    for n in novos:
        o = velhos.get(n.get("orig_id"))
        if not o:
            ins.append(n)
        elif any(n.get(k) != o.get(k) for k in CAMPOS):
            mud.append((o, n))
    vistos = {n.get("orig_id") for n in novos}
    rem = [o for i, o in velhos.items() if i not in vistos]
    passados = [x for x in [o for o, _ in mud] + [n for n in ins] + rem if x["data"] < hj]
    if passados:
        if user["role"] != "ADMIN":
            raise HTTPException(403, f"Dias que já passaram estão bloqueados ({', '.join(sorted({_br(x['data']) for x in passados})[:5])}): somente o Administrador pode corrigir, com motivo")
        if not body.motivo.strip():
            raise HTTPException(400, "Informe o motivo da correção de dias que já passaram")
    campos_mud = [k for k in ("nome", "inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes") if (c.get(k) or None) != (velha.get(k) or None)]
    if not (mud or ins or rem or campos_mud):
        await descartar(cid, user)
        return {"ok": True, "alteracoes": 0, "avisados": 0}
    _exigir(await verificacao(cid, oid), body.confirmar)
    msgs, linhas = {}, [f"Parâmetros alterados: {', '.join(campos_mud)}"] if campos_mud else []
    for o, n in mud:
        await db.plantoes.update_one({"id": o["id"]}, {"$set": {k: n.get(k) for k in CAMPOS} | {"excecao_confirmada": n.get("excecao_confirmada", False), "excecao_dois": n.get("excecao_dois", False)},
                                                      "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Alteração aplicada: {o.get('corretor_nome') or 'VAGO'} → {n.get('corretor_nome') or 'VAGO'}"}}})
        linhas.append(f"{_desc(o)}: {o.get('corretor_nome') or 'VAGO'} → {n.get('corretor_nome') or 'VAGO'}" + (f" (agora {_desc(n)})" if _desc(n) != _desc(o) else ""))
        if o.get("corretor_id") != n.get("corretor_id"):
            if o.get("corretor_id"):
                msgs.setdefault(o["corretor_id"], []).append(f"{_desc(o)} – retirado")
            if n.get("corretor_id"):
                msgs.setdefault(n["corretor_id"], []).append(f"{_desc(n)} – incluído")
        elif n.get("corretor_id"):
            msgs.setdefault(n["corretor_id"], []).append(f"{_desc(o)} – alterado para {_desc(n)} {n['inicio']}–{n['fim']}")
    for n in ins:
        d = {k: v for k, v in n.items() if k not in ("orig_id",)}
        d.update(id=new_id(), escala_id=oid)
        await db.plantoes.insert_one(d)
        linhas.append(f"{_desc(n)}: vaga incluída ({n.get('corretor_nome') or 'VAGO'})")
        if n.get("corretor_id"):
            msgs.setdefault(n["corretor_id"], []).append(f"{_desc(n)} – incluído")
    for o in rem:
        await db.plantoes.delete_one({"id": o["id"]})
        linhas.append(f"{_desc(o)}: vaga excluída ({o.get('corretor_nome') or 'VAGO'})")
        if o.get("corretor_id"):
            msgs.setdefault(o["corretor_id"], []).append(f"{_desc(o)} – retirado")
    await db.escalas.update_one({"id": oid}, {"$set": {"nome": c["nome"], "avisos": c.get("avisos") or [], "updated_at": iso(), "updated_by": user["name"],
                                                      **{k: c[k] for k in ("inicio", "fim", "local_ids", "participantes", "modo", "pesos", "quantidades", "regras", "excecoes", "parametros") if k in c}}})
    await db.plantoes.delete_many({"escala_id": cid})
    await db.escalas.delete_one({"id": cid})
    for uid, ls in msgs.items():
        await avisar([uid], "Sua escala foi alterada", "Sua escala foi alterada: " + "; ".join(ls), link="/escala")
    mot = f" — motivo: {body.motivo.strip()}" if body.motivo.strip() else ""
    await log(oid, None, user, f"Alterações aplicadas na escala publicada ({len(linhas)}){mot}: " + " | ".join(linhas[:40]))
    await audit(user, "escala.alterada", "escala", oid, {"alteracoes": linhas[:100], "motivo": body.motivo.strip()})
    await snapshot(oid, user, "Alterações aplicadas")
    from escala_regras import verificar_e_avisar
    await verificar_e_avisar(user)
    import escala_ofertas
    await escala_ofertas.limpar(user)
    return {"ok": True, "alteracoes": len(linhas), "avisados": len(msgs)}


# ---------- histórico ----------
@router.get("/escalas/{eid}/historico")
async def historico(eid: str, user=Depends(require_any(*MONTAR))):
    logs = await db.escala_log.find({"escala_id": eid, "plantao_id": None}, P).sort("em", -1).to_list(300)
    snaps = await db.escala_snapshots.find({"escala_id": eid}, {"_id": 0, "plantoes": 0}).sort("em", -1).to_list(100)
    return {"eventos": logs, "versoes": snaps}


@router.get("/escalas/{eid}/versao/{sid}")
async def versao(eid: str, sid: str, user=Depends(require_any(*MONTAR))):
    s = await db.escala_snapshots.find_one({"id": sid, "escala_id": eid}, P)
    if not s:
        raise HTTPException(404, "Versão não encontrada")
    return s
