"""Escala: montagem manual (colocar/mover/retirar), dias sem plantão, completar vagas e VALIDAR."""
from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from core import db, iso, new_id
from escala_ciclo import require_any, MONTAR, hoje
import escala_gen

router = APIRouter()
P = {"_id": 0}
DS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
def _br(d):
    x = date.fromisoformat(d)
    return f"{DS[x.weekday()]} {x.strftime('%d/%m')}"


def _cel(c):
    return (c["data"], c["local_id"], c.get("periodo_id") or None)


def em_sem_plantao(e, p):
    return any(s["data"] == p["data"] and s["local_id"] == p["local_id"] and (not s.get("periodo_id") or s["periodo_id"] == p["periodo_id"]) for s in (e or {}).get("sem_plantao") or [])


async def _esc_editavel(eid):
    from routes_escala import _editavel, get_esc
    await _editavel(eid)
    return await get_esc(eid)


class ManualIn(BaseModel):
    nome: str = ""
    inicio: str
    fim: str
    local_ids: list[str]
    participantes: list[str] = []


@router.post("/escalas/manual")
async def criar_manual(body: ManualIn, user=Depends(require_any(*MONTAR))):
    """Escala vazia (todas as vagas pela configuração dos locais) para o gestor montar arrastando."""
    from escala_ciclo import checar_sobreposicao, nome_auto, parametros_atuais
    from escala_turnos import excecoes_qtd
    from routes_escala import log, escala_full
    try:
        ini, fim = date.fromisoformat(body.inicio), date.fromisoformat(body.fim)
    except ValueError:
        raise HTTPException(400, "Datas inválidas")
    if fim < ini or (fim - ini).days > 62:
        raise HTTPException(400, "Período inválido (a data final deve ser após a inicial, até 2 meses)")
    locais = await db.plantao_locais.find({"id": {"$in": body.local_ids}, "ativo": True}, P).to_list(100)
    if not locais:
        raise HTTPException(400, "Selecione ao menos um local de plantão")
    await checar_sobreposicao(body.local_ids, body.inicio, body.fim)
    eid = new_id()
    doc = {"id": eid, "nome": body.nome.strip() or await nome_auto(body.local_ids, body.inicio, body.fim), "inicio": body.inicio, "fim": body.fim,
           "local_ids": body.local_ids, "participantes": body.participantes, "modo": "igualitario", "pesos": {}, "quantidades": {}, "regras": [], "excecoes": [],
           "avisos": [], "montagem": "manual", "sem_plantao": [], "status": "rascunho",
           "parametros": await parametros_atuais(body.local_ids), "created_at": iso(), "created_by": user["name"], "updated_at": iso(), "updated_by": user["name"]}
    await db.escalas.insert_one(dict(doc))
    slots = escala_gen.montar_slots(body.inicio, body.fim, locais, await excecoes_qtd(body.local_ids))
    for s in slots:
        s.update({"id": new_id(), "escala_id": eid, "status": "vago", "historico": [], "lembrete": False, "corretor_nome": None})
    if slots:
        await db.plantoes.insert_many([dict(s) for s in slots])
    await log(eid, None, user, "Escala criada para montagem manual")
    return await escala_full(eid)


class Celula(BaseModel):
    data: str
    local_id: str
    periodo_id: Optional[str] = None


class ColocarIn(BaseModel):
    corretor_id: str
    celulas: list[Celula]
    de_plantao_id: Optional[str] = None
    confirmar: bool = False  # gerente confirma colocar corretor indisponível como exceção
    motivo: str = ""  # motivo obrigatório da exceção (quebra de regra)


@router.post("/escalas/{eid}/colocar")
async def colocar(eid: str, body: ColocarIn, user=Depends(require_any(*MONTAR))):
    """Solta o corretor em uma ou várias células (dia × turno). Não bloqueia: devolve alertas por célula; a checagem completa é no VALIDAR."""
    from routes_escala import _incluir, PlantaoNovo, log, escala_full, elegivel, desc_pl
    from escala_regras import avaliar, restricoes_de, restrito, msg_indisp
    e = await _esc_editavel(eid)
    u = await db.users.find_one({"id": body.corretor_id, "role": "CORRETOR"}, P)
    if not u:
        raise HTTPException(400, "Corretor inválido")
    res = []
    rs = (await restricoes_de([u["id"]])).get(u["id"])
    lcs = {lc["id"]: lc async for lc in db.plantao_locais.find({"id": {"$in": e["local_ids"]}}, P)}
    for c in body.celulas:
        cel = c.model_dump()
        if cel["local_id"] not in lcs or not cel["periodo_id"]:
            res.append({**cel, "erro": "Local/turno fora desta escala"})
            continue
        if not (e["inicio"] <= cel["data"] <= e["fim"]):
            res.append({**cel, "erro": "Fora do período da escala"})
            continue
        if em_sem_plantao(e, cel):
            res.append({**cel, "erro": "Célula marcada sem plantão"})
            continue
        from local_exclusoes import excluido, msg_bloqueio
        mx = await excluido(cel["data"], cel["local_id"], cel["periodo_id"])
        if mx:
            res.append({**cel, "erro": msg_bloqueio(mx)})
            continue
        pls = await db.plantoes.find({"escala_id": eid, **cel}, P).sort("vaga", 1).to_list(100)
        if not pls and escala_gen.wd(date.fromisoformat(cel["data"])) not in (lcs[cel["local_id"]].get("dias") or []):
            res.append({**cel, "erro": "Dia sem plantão pela configuração do local"})
            continue
        if any(p.get("corretor_id") == u["id"] for p in pls):
            res.append({**cel, "alertas": [f"{u['name']} já está nesta célula"]})
            continue
        per = next((x for x in lcs[cel["local_id"]].get("periodos") or [] if x["id"] == cel["periodo_id"]), None)
        ri = restrito(rs, cel["data"], cel["local_id"], escala_gen.turno_de(per) if per else None)
        if ri and body.confirmar and user["role"] not in ("GERENTE", "GERENTE_ADM", "ADMIN"):
            res.append({**cel, "erro": msg_indisp(u["name"], ri, cel["data"]) + " — somente o Gerente/Administrador pode confirmar como exceção"})
            continue
        if ri and not body.confirmar:
            res.append({**cel, "erro": msg_indisp(u["name"], ri, cel["data"]), "code": "indisponivel"})
            continue
        if ri and not body.motivo.strip():
            res.append({**cel, "erro": "Informe o motivo da exceção", "code": "indisponivel"})
            continue
        from escala_regras import dois_plantoes
        d2 = await dois_plantoes(u["id"], {**cel, "escala_id": eid}, [], u["name"])
        if d2 and (not body.confirmar or user["role"] not in ("GERENTE", "GERENTE_ADM", "ADMIN") or not body.motivo.strip()):
            res.append({**cel, "erro": d2 + " — somente o Gerente/Administrador pode confirmar como exceção", **({} if body.confirmar and body.motivo.strip() else {"code": "indisponivel"})})
            continue
        p = next((p for p in pls if not p.get("corretor_id")), None)
        if not p:
            try:
                p = await _incluir(PlantaoNovo(escala_id=eid, confirmar=True, confirmar_extra=True, **cel), user)
            except HTTPException as ex:
                res.append({**cel, "erro": ex.detail if isinstance(ex.detail, str) else ex.detail.get("message")})
                continue
        await db.plantoes.update_one({"id": p["id"]}, {"$set": {"corretor_id": u["id"], "corretor_nome": u["name"], "status": "escalado", "origem": "manual", "lembrete": False, "vago_confirmado": False, **({"excecao_confirmada": True} if ri else {}), **({"excecao_dois": True} if d2 else {})},
                                                       "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": f"Gestor colocou {u['name']} (montagem manual)" + (f" — exceção confirmada: {msg_indisp(u['name'], ri, cel['data'])}" if ri else "") + (f" — exceção confirmada: {d2}" if d2 else "") + (f" — motivo: {body.motivo.strip()}" if ri or d2 else "")},
                                                                **({"quebras": {"regra": msg_indisp(u["name"], ri, cel["data"]) if ri else d2, "motivo": body.motivo.strip(), "origem": "manual", "por": user["name"], "em": iso()}} if ri or d2 else {})}})
        ok, msg = await elegivel(u["id"], p, ignorar=p["id"], gerente=True)
        bloq, avisos, _ = await avaliar(u["id"], p, p["id"])
        inv = await alerta_inversao(eid, cel["data"], cel["local_id"])
        res.append({**cel, "plantao_id": p["id"], "alertas": inv + ([] if ok else [msg]) + [b if isinstance(b, str) else (b.get("mensagem") if isinstance(b, dict) else b[-1]) for b in bloq if not ((ri and (b[0] if isinstance(b, tuple) else "") == "restricao") or (d2 and (b[0] if isinstance(b, tuple) else "") == "dois_plantoes"))] + [a if isinstance(a, str) else (a.get("mensagem") if isinstance(a, dict) else a[-1]) for a in avisos] })
        await log(e.get("origem_id") or eid, p["id"], user, f"Colocou {u['name']} — {desc_pl(p)}")
    if body.de_plantao_id and any(r.get("plantao_id") for r in res):  # move só se colocou no destino
        await retirar(body.de_plantao_id, user)
    return {"resultados": res, "escala": await escala_full(eid)}


async def retirar(pid, user, descricao="Gestor retirou o corretor (montagem manual)"):
    from routes_escala import get_pl, log, desc_pl
    p = await get_pl(pid)
    await _esc_editavel(p["escala_id"])
    nec = p.get("necessario")
    extra = nec not in (None, "TODOS") and await db.plantoes.count_documents({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"]}) > int(nec)
    if extra:  # vaga acima da quantidade: some junto
        await db.plantoes.delete_one({"id": pid})
    else:
        await db.plantoes.update_one({"id": pid}, {"$set": {"corretor_id": None, "corretor_nome": None, "status": "vago", "excecao_confirmada": False, "excecao_dois": False},
                                                  "$push": {"historico": {"data": iso(), "usuario": user["name"], "descricao": descricao}}})
    await log(p["escala_id"], pid, user, f"Retirou {p.get('corretor_nome') or ''} — {desc_pl(p)}")
    from routes_escala import par_dia_inteiro
    par = await par_dia_inteiro(p) if p.get("corretor_id") and not descricao.endswith("(dia inteiro)") else None
    if par:  # dia inteiro: retira também do outro período
        await retirar(par["id"], user, descricao + " (dia inteiro)")


@router.post("/plantoes/{pid}/retirar")
async def retirar_ep(pid: str, user=Depends(require_any(*MONTAR))):
    from routes_escala import get_pl, escala_full
    eid = (await get_pl(pid))["escala_id"]
    await retirar(pid, user)
    return await escala_full(eid)


class SemIn(BaseModel):
    celulas: list[Celula]
    motivo: str = ""
    remover: bool = False


@router.post("/escalas/{eid}/sem-plantao")
async def marcar_sem(eid: str, body: SemIn, user=Depends(require_any(*MONTAR))):
    from routes_escala import log, escala_full
    e = await _esc_editavel(eid)
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo (ex.: Feriado – Natal)")
    cs = [c.model_dump() for c in body.celulas]
    qs = [{"escala_id": eid, "data": c["data"], "local_id": c["local_id"], **({"periodo_id": c["periodo_id"]} if c.get("periodo_id") else {})} for c in cs]
    if not qs:
        raise HTTPException(400, "Selecione ao menos uma célula")
    com = sum([await db.plantoes.count_documents({**q, "corretor_id": {"$nin": [None, ""]}}) for q in qs])
    if com and not body.remover:
        raise HTTPException(409, {"code": "confirmar_sem_plantao", "message": f"Remover os {com} corretor(es) escalados e marcar sem plantão?"})
    atuais = {_cel(s) for s in e.get("sem_plantao") or []}
    novos = [{"data": c["data"], "local_id": c["local_id"], "periodo_id": c.get("periodo_id") or None, "motivo": body.motivo.strip(), "por": user["name"], "em": iso()}
             for c in cs if _cel(c) not in atuais]
    for q in qs:
        await db.plantoes.delete_many(q)
    await db.escalas.update_one({"id": eid}, {"$push": {"sem_plantao": {"$each": novos}}})
    await log(e.get("origem_id") or eid, None, user, f"Marcado sem plantão ({body.motivo.strip()}): {len(body.celulas)} célula(s){f', {com} corretor(es) removido(s)' if com else ''}")
    return await escala_full(eid)


@router.post("/escalas/{eid}/sem-plantao/desmarcar")
async def desmarcar_sem(eid: str, body: SemIn, user=Depends(require_any(*MONTAR))):
    from routes_escala import log, escala_full
    from escala_turnos import excecoes_qtd
    e = await _esc_editavel(eid)
    cs = [c.model_dump() for c in body.celulas]
    tirar = {_cel(c) for c in cs}
    ficam = [s for s in e.get("sem_plantao") or [] if _cel(s) not in tirar]
    await db.escalas.update_one({"id": eid}, {"$set": {"sem_plantao": ficam}})
    exc = await excecoes_qtd(e["local_ids"])
    novos = []
    for c in cs:
        lc = await db.plantao_locais.find_one({"id": c["local_id"]}, P)
        if not lc:
            continue
        for s in escala_gen.montar_slots(c["data"], c["data"], [lc], exc):
            if c.get("periodo_id") and s["periodo_id"] != c["periodo_id"]:
                continue
            if em_sem_plantao({"sem_plantao": ficam}, s) or await db.plantoes.find_one({"escala_id": eid, "data": s["data"], "local_id": s["local_id"], "periodo_id": s["periodo_id"], "vaga": s["vaga"]}):
                continue
            novos.append({**s, "id": new_id(), "escala_id": eid, "status": "vago", "historico": [], "lembrete": False, "corretor_nome": None})
    if novos:
        await db.plantoes.insert_many([dict(x) for x in novos])
    await log(e.get("origem_id") or eid, None, user, f"Desmarcado sem plantão: {len(body.celulas)} célula(s)")
    return await escala_full(eid)


class CompletarIn(BaseModel):
    celulas: list[Celula] = []  # vazio: todas as vagas em aberto da escala; senão só os dias/turnos marcados
    corretores: list[str] = []  # vazio: participantes da escala; senão só os corretores escolhidos


@router.post("/escalas/{eid}/completar")
async def completar(eid: str, body: CompletarIn | None = None, user=Depends(require_any(*MONTAR))):
    """Completa as vagas em aberto com a distribuição automática (o que o gestor colocou fica como está).
    Com células e corretores: monta automaticamente só os dias/turnos marcados, distribuindo entre os corretores escolhidos."""
    from routes_escala import log, escala_full
    body = body or CompletarIn()
    await _esc_editavel(eid)
    cels = [c.model_dump() for c in body.celulas]
    if body.celulas and not body.corretores:
        raise HTTPException(400, "Escolha os corretores para montar a escala nos dias e turnos marcados")
    n, conf = await preencher_vagos(eid, celulas=cels or None, corretores=body.corretores or None)
    desc = (f"Montagem automática em {len(cels)} dia(s)/turno(s) marcados com {len(body.corretores)} corretor(es): {n} vaga(s) preenchida(s)" if cels
            else f"Completar vagas em aberto: {n} vaga(s) preenchida(s)")
    await log((await db.escalas.find_one({"id": eid}, P)).get("origem_id") or eid, None, user, desc)
    return {"preenchidas": n, "conformidade": conf, "escala": await escala_full(eid)}


async def preencher_vagos(eid, ini=None, fim=None, celulas=None, corretores=None):
    """Mesmo motor e mesmas entradas do "Gerar" (plantões gravados, regras configuradas, dias vizinhos), só para os plantões VAGO.
    celulas: limita às células (data, local, turno) marcadas; corretores: distribui só entre esses corretores."""
    from types import SimpleNamespace
    from routes_escala import corretores_ativos, cfg, _vizinhos
    from escala_regras import restricoes_de
    from escala_turnos import prefs_map, excecoes_qtd
    e = await db.escalas.find_one({"id": eid}, P)
    marcadas = {_cel(c) for c in celulas} if celulas else None
    if marcadas:
        datas = sorted(c[0] for c in marcadas)
        ini, fim = max(ini or "", datas[0]), min(fim or datas[-1], datas[-1])
    ini, fim = max(hoje(), e["inicio"], ini or ""), min(e["fim"], fim or e["fim"])
    ativos = {c["id"]: c for c in await corretores_ativos()}
    part = {c: ativos[c] for c in (corretores or e.get("participantes") or list(ativos)) if c in ativos}
    if corretores and not part:
        raise HTTPException(400, "Nenhum dos corretores escolhidos está ativo")
    locais = await db.plantao_locais.find({"id": {"$in": e["local_ids"]}}, P).to_list(100)
    exist = await db.plantoes.find({"escala_id": eid, "data": {"$gte": ini, "$lte": fim}}, P).to_list(20000)
    vagos = {}
    for p in exist:
        if not p.get("corretor_id") and not p.get("todos") and (marcadas is None or (p["data"], p["local_id"], p["periodo_id"]) in marcadas):
            vagos.setdefault((p["data"], p["local_id"], p["periodo_id"]), []).append(p)

    def faltando(lc, data, per, q):
        return len(vagos.get((data, lc["id"], per["id"]), []))
    outros = [(o["corretor_id"], o["data"], o["local_id"]) async for o in db.plantoes.find({"data": {"$gte": ini, "$lte": fim}, "corretor_id": {"$ne": None}, "escala_id": {"$ne": eid}}, P)]
    ocup = [(p["corretor_id"], p["data"], p["inicio"], p["fim"]) for p in exist if p.get("corretor_id")]
    c_ = await cfg()
    regras_on = {"dupla": c_.get("regra_dupla", True), "consecutivo": c_.get("regra_consecutivo", True)}
    viz = await _vizinhos(locais, (date.fromisoformat(ini) - timedelta(days=1)).isoformat(), SimpleNamespace(escala_id=eid, dias=[]), hoje()) if ini <= fim else []
    slots, avisos = escala_gen.gerar(ini, fim, locais, part, e.get("regras") or [], e.get("modo") or "igualitario", e.get("pesos"), e.get("quantidades"), e.get("excecoes"),
                                     externos=outros + [(p["corretor_id"], p["data"], p["local_id"]) for p in exist if p.get("corretor_id")],
                                     restricoes=await restricoes_de(list(part)), prefs=await prefs_map(list(part), ini), excecoes_qtd=await excecoes_qtd(e["local_ids"]),
                                     ocupados=ocup, faltando=faltando, regras_on=regras_on, vizinhos=viz, existentes=exist)
    n = 0
    for s in slots:
        fila = vagos.get((s["data"], s["local_id"], s["periodo_id"])) or []
        if not s.get("corretor_id") or not fila:
            continue
        p = fila.pop(0)
        await db.plantoes.update_one({"id": p["id"], "corretor_id": None}, {"$set": {"corretor_id": s["corretor_id"], "corretor_nome": s.get("corretor_nome") or ativos[s["corretor_id"]]["name"],
                                                                                    "status": "escalado", "origem": "auto_selecao" if marcadas else "completar", "quebras": s.get("quebras") or [],
                                                                                    **({"excecoes_regra": s["excecoes_regra"]} if s.get("excecoes_regra") else {})},
                                                                           "$push": {"historico": {"data": iso(), "usuario": "Sistema", "descricao": "Vaga preenchida automaticamente (" + ("montagem automática nos dias/turnos marcados" if marcadas else "completar vagas") + ")"}}})
        n += 1
    final = await db.plantoes.find({"escala_id": eid}, P).to_list(20000)
    conf = escala_gen.conformidade(final, avisos, locais, regras_on, e.get("regras") or [], e.get("modo") or "igualitario")
    await db.escalas.update_one({"id": eid}, {"$set": {"conformidade": conf}})
    return n, conf


# ---------- VALIDAR ----------
async def alerta_inversao(eid, data, local_id):
    """Montagem manual: a mesma turma manhã/tarde repetida com o dia anterior ou seguinte (sem inverter)."""
    lc = await db.plantao_locais.find_one({"id": local_id}, {"_id": 0, "periodos": 1}) or {}
    pers = [p["id"] for p in lc.get("periodos") or []]
    if len(pers) != 2:
        return []
    d0 = date.fromisoformat(data)
    dias = [(d0 + timedelta(days=k)).isoformat() for k in (-1, 0, 1)]
    t = {}
    async for p in db.plantoes.find({"escala_id": eid, "local_id": local_id, "data": {"$in": dias}, "corretor_id": {"$ne": None}}, {"_id": 0, "data": 1, "periodo_id": 1, "corretor_id": 1}):
        t.setdefault((p["data"], p["periodo_id"]), []).append(p["corretor_id"])
    st = lambda d, i: sorted(t.get((d, pers[i]), []))
    out = []
    for a, b in ((dias[0], dias[1]), (dias[1], dias[2])):
        if st(a, 0) and st(a, 1) and st(a, 0) == st(b, 0) and st(a, 1) == st(b, 1):
            out.append(f"Inversão manhã/tarde: mesmos corretores de {_br(a)} e {_br(b)} sem inverter")
    return out


QUEBRA_TIPOS = ("quebrada", "percentual", "inversao", "dupla", "consecutivo", "preferencia", "dois_plantoes")


def _quebradas(e, pls, hj, lcs):
    """Regras quebradas registradas (gerador/manual), percentual de período previsto × realizado e turma repetida sem inversão."""
    from datetime import timedelta
    it = []
    for p in pls:
        if p["data"] >= hj and p.get("corretor_id"):
            for q in p.get("quebras") or []:
                quem = "gerador automático" if q.get("origem") == "gerador" else f"alteração manual por {q.get('por') or '—'}"
                it.append(_item("alerta", "quebrada", p, f"Regra quebrada – {q['regra']}. Motivo: {q['motivo']} ({quem})"))
    multi = {lid for lid, lc in lcs.items() if len(lc.get("periodos") or []) == 2}
    idx = {lid: {per["id"]: i for i, per in enumerate(lcs[lid]["periodos"])} for lid in multi}
    for r in e.get("regras") or []:
        pc = escala_gen.pct_val(r.get("percentual"))
        if r.get("tipo") != "periodo" or r.get("periodo") not in ("manha", "tarde") or pc >= 100:
            continue
        mp = [p for p in pls if p.get("corretor_id") == r["corretor_id"] and p["local_id"] in multi]
        if not mp:
            continue
        n = len(mp)
        alvo = n * pc // 100
        m_alvo = alvo if r["periodo"] == "manha" else n - alvo
        m = sum(1 for p in mp if idx[p["local_id"]].get(p["periodo_id"]) == 0)
        if m != m_alvo:
            it.append(_item("alerta", "percentual", mp[0], f"Percentual de período ({pc}% {'manhã' if r['periodo'] == 'manha' else 'tarde'}): Manhã {m}/{m_alvo} – Tarde {n - m}/{n - m_alvo}", corretor=mp[0]["corretor_nome"]))
    cel = {}
    for p in pls:
        if p["local_id"] in multi and p.get("corretor_id"):
            cel.setdefault((p["local_id"], p["data"], idx[p["local_id"]].get(p["periodo_id"])), []).append(p)
    for (lid, d, i), ps in sorted(cel.items()):
        if i != 0 or d < hj:
            continue
        d2 = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
        st = lambda k: sorted(p["corretor_id"] for p in cel.get(k, []))
        if st((lid, d, 1)) and st((lid, d, 0)) == st((lid, d2, 0)) and st((lid, d, 1)) == st((lid, d2, 1)):
            p2 = cel[(lid, d2, 0)][0]
            nomes = " e ".join(sorted({p["corretor_nome"] for p in ps + cel[(lid, d, 1)]}))
            x = _item("alerta", "inversao", p2, f"Mesmos corretores de {_br(d)} sem inverter manhã/tarde ({nomes})", corretor=nomes)
            x["acao"] = {"tipo": "inverter", "data": d2, "local_id": lid}
            it.append(x)
    return it


def _item(nivel, tipo, p, motivo, corretor=None):
    cel = f"{_br(p['data'])} · {p.get('local_nome') or ''} {p.get('periodo_nome') or ''}".strip()
    quem = corretor or p.get("corretor_nome") or ""
    return {"nivel": nivel, "tipo": tipo, "data": p["data"], "local_id": p["local_id"], "periodo_id": p.get("periodo_id"), "plantao_id": p.get("id"),
            "corretor_id": p.get("corretor_id"), "corretor": quem, "celula": cel, "motivo": motivo, "texto": f"{motivo}: {quem + ' – ' if quem else ''}{cel}"}


async def validar(eid, origem_id=None):
    from escala_regras import restricoes_de, restrito, prioridades
    from escala_turnos import prefs_map, aviso_pref
    from routes_escala import motivo_fora, cfg as escala_cfg
    e = await db.escalas.find_one({"id": eid}, P) or {}
    pls = await db.plantoes.find({"escala_id": eid}, P).to_list(20000)
    hj = hoje()
    pr = await prioridades()
    c_ = await escala_cfg()
    ch = [p for p in pls if p.get("corretor_id") and p["data"] >= hj]
    uids = list({p["corretor_id"] for p in ch})
    us = {u["id"]: u async for u in db.users.find({"id": {"$in": uids}}, P)}
    lcs = {lc["id"]: lc async for lc in db.plantao_locais.find({"id": {"$in": e.get("local_ids") or []}}, P)}
    rs, pfs = await restricoes_de(uids), await prefs_map(uids)
    from local_exclusoes import exclusoes as _excl, bate as _bate
    xs = await _excl(e.get("local_ids") or [])
    outras = [x["id"] async for x in db.escalas.find({"status": "publicada", "id": {"$nin": [eid, origem_id]}}, {"_id": 0, "id": 1})]
    oc = {}
    async for o in db.plantoes.find({"escala_id": {"$in": outras}, "corretor_id": {"$in": uids}, "data": {"$gte": hj}}, P):
        oc.setdefault((o["corretor_id"], o["data"]), []).append(o)
    it = []
    por_dia = {}
    for p in ch:
        por_dia.setdefault((p["corretor_id"], p["data"]), []).append(p)
    for p in ch:
        u = us.get(p["corretor_id"]) or {}
        mf = "Usuário não encontrado" if not u else ("Não é corretor" if u.get("role") != "CORRETOR" else motivo_fora(u))
        if mf:
            it.append(_item("erro", "inativo", p, f"Corretor fora da escala ({mf})"))
        if u and not escala_gen.atende(u, lcs.get(p["local_id"]) or {}) and f"{u['id']}|{p['local_id']}" not in (e.get("excecoes") or []):
            it.append(_item("erro", "produto", p, "Corretor não vende o produto desta escala"))
        for o in por_dia[(p["corretor_id"], p["data"])]:
            if o["id"] > p["id"] and o["inicio"] < p["fim"] and o["fim"] > p["inicio"]:
                it.append(_item("erro", "sobreposicao", p, f"Dois turnos sobrepostos no mesmo horário ({o['local_nome']} {o['inicio']}–{o['fim']})"))
        for o in oc.get((p["corretor_id"], p["data"]), []):
            if o["local_id"] != p["local_id"] and pr.get(o["local_id"], 99) < pr.get(p["local_id"], 99):
                it.append(_item("erro", "prioridade", p, f"Escalado em escala de maior prioridade no mesmo dia ({o['local_nome']})"))
            elif o["inicio"] < p["fim"] and o["fim"] > p["inicio"]:
                it.append(_item("erro", "sobreposicao", p, f"Já está em outra escala no mesmo horário ({o['local_nome']})"))
        for r in e.get("regras") or []:
            if r.get("corretor_id") == p["corretor_id"] and r.get("tipo") == "indisponivel" and r.get("data_inicio", "") <= p["data"] <= (r.get("data_fim") or r.get("data_inicio", "")):
                it.append(_item("erro", "folga", p, "Corretor de folga/indisponível nesta data"))
        if p.get("ausente") or (p.get("ausencia") or {}).get("status") in ("aprovada", "confirmada"):
            it.append(_item("erro", "folga", p, "Ausência/folga aprovada neste plantão"))
        if em_sem_plantao(e, p):
            it.append(_item("erro", "sem_plantao", p, "Corretor em célula marcada sem plantão"))
        xe = next((x for x in xs if _bate(x, p["data"], p["local_id"], p.get("turno"))), None)
        if xe:
            it.append(_item("erro", "exclusao", p, f"Corretor escalado em dia/turno excluído do local (sem plantão – {xe.get('motivo') or 'exclusão'})"))
        lc_ = lcs.get(p["local_id"]) or {}
        if lc_.get("um_plantao_por_dia") and len(lc_.get("periodos") or []) > 1:
            outro = next((o for o in por_dia[(p["corretor_id"], p["data"])] if o["local_id"] == p["local_id"] and o["periodo_id"] != p["periodo_id"]), None)
            if outro:
                exc_ = p.get("excecao_dois") or outro.get("excecao_dois")
                it.append(_item("alerta" if exc_ else "erro", "dois_plantoes", p, "Nos dois plantões do mesmo dia (exceção confirmada pelo Gerente)" if exc_ else "Mesmo corretor nos dois plantões do dia (local não permite)"))
        if p.get("excecao_confirmada"):
            continue
        ri = restrito(rs.get(p["corretor_id"]), p["data"], p["local_id"], p.get("turno"))
        if ri:
            it.append(_item("erro", "restricao", p, f"Corretor indisponível{' – motivo: ' + ri['motivo'] if ri.get('motivo') else ''}"))
        b_, a_ = aviso_pref(escala_gen.pref_de(pfs, p["corretor_id"], p["local_id"]), p.get("turno"))
        if b_:
            it.append(_item("erro", "preferencia", p, "Preferência de turno obrigatória violada"))
        elif a_:
            it.append(_item("alerta", "preferencia", p, "Preferência de turno não atendida"))
    cels = {}
    for p in pls:
        if p["data"] >= hj:
            cels.setdefault((p["data"], p["local_id"], p["periodo_id"]), []).append(p)
    for k, ps in cels.items():
        nec = ps[0].get("necessario")
        if nec in (None, "TODOS"):
            continue
        n = sum(1 for p in ps if p.get("corretor_id"))
        vz = [p for p in ps if not p.get("corretor_id")]
        if n < int(nec) and not (vz and all(p.get("vago_confirmado") for p in vz)):
            it.append(_item("alerta", "vaga_aberta", {**(vz[0] if vz else ps[0]), "corretor_id": None, "corretor_nome": ""}, f"Vaga aberta ({int(nec) - n} de {nec}) – preencher ou manter vago"))
        elif n > int(nec):
            it.append(_item("alerta", "vagas", {**ps[0], "id": None, "corretor_id": None, "corretor_nome": ""}, f"Acima da quantidade configurada ({n}/{nec})"))
    dias_u = {}
    for p in ch:
        dias_u.setdefault(p["corretor_id"], {}).setdefault(p["data"], p)
    if c_.get("regra_consecutivo", True):
        for uid, ds in dias_u.items():
            for d, p in ds.items():
                if (date.fromisoformat(d) - timedelta(days=1)).isoformat() in ds:
                    it.append(_item("alerta", "consecutivo", p, "Corretor em dias consecutivos"))
    if c_.get("regra_dupla", True):
        duplas = {}
        for (d, lid, per), ps in cels.items():
            ids = tuple(sorted(p["corretor_id"] for p in ps if p.get("corretor_id")))
            if len(ids) >= 2:
                duplas[(lid, per, d)] = (ids, ps[0])
        for (lid, per, d), (ids, p0) in duplas.items():
            ant = duplas.get((lid, per, (date.fromisoformat(d) - timedelta(days=1)).isoformat()))
            if ant and ant[0] == ids:
                it.append(_item("alerta", "dupla", {**p0, "id": None, "corretor_id": None}, "Dupla repetida em plantões consecutivos", corretor=" e ".join(p["corretor_nome"] for p in cels[(d, lid, per)] if p.get("corretor_id"))))
    cont = {}
    fds = {}
    for p in ch:
        cont[p["corretor_nome"]] = cont.get(p["corretor_nome"], 0) + 1
        if date.fromisoformat(p["data"]).weekday() >= 5:
            fds[p["corretor_nome"]] = fds.get(p["corretor_nome"], 0) + 1
    for nome_, mapa, lim, txt in (("geral", cont, 3, "plantões"), ("fds", fds, 2, "plantões de fim de semana")):
        if len(cont) >= 2:
            vals = {k: mapa.get(k, 0) for k in cont}
            mx, mn = max(vals.values()), min(vals.values())
            if mx - mn >= lim:
                quem = max(vals, key=vals.get)
                it.append({"nivel": "alerta", "tipo": "equilibrio", "data": None, "local_id": None, "periodo_id": None, "plantao_id": None, "corretor_id": None, "corretor": quem,
                           "celula": "", "motivo": f"Distribuição desequilibrada de {txt} ({mn} a {mx})", "texto": f"Distribuição desequilibrada de {txt}: {quem} com {mx}, mínimo {mn}"})
    it += _quebradas(e, pls, hj, lcs)
    it.sort(key=lambda x: (x["nivel"] != "erro", x["data"] or "9999", x["celula"]))
    erros = [x for x in it if x["nivel"] == "erro"]
    for x in it:
        if x["tipo"] in QUEBRA_TIPOS:
            x["quebrada"] = True
    alertas = [x for x in it if x["nivel"] == "alerta"]
    return {"ok": not it, "erros": erros, "alertas": alertas, "quebradas": [x for x in alertas if x.get("quebrada")], "vagas": [x for x in alertas if x["tipo"] == "vaga_aberta"], "bloqueios": [x["texto"] for x in erros][:50], "alertas_txt": [x["texto"] for x in alertas][:50]}


@router.get("/escalas/{eid}/validar")
async def validar_ep(eid: str, user=Depends(require_any(*MONTAR))):
    e = await db.escalas.find_one({"id": eid}, P)
    if not e:
        raise HTTPException(404, "Escala não encontrada")
    return await validar(eid, e.get("origem_id"))


class QuebraIn(BaseModel):
    regra: str
    motivo: str


@router.post("/plantoes/{pid}/quebra")
async def registrar_quebra(pid: str, body: QuebraIn, user=Depends(require_any(*MONTAR))):
    """Alteração manual que quebrou regra (dupla, dias consecutivos, preferência...): registra o motivo informado pelo gestor."""
    from routes_escala import get_pl, log, desc_pl
    p = await get_pl(pid)
    if not body.motivo.strip():
        raise HTTPException(400, "Informe o motivo da quebra de regra")
    q = {"regra": body.regra[:300], "motivo": body.motivo.strip(), "origem": "manual", "por": user["name"], "em": iso()}
    await db.plantoes.update_one({"id": pid}, {"$push": {"quebras": q, "historico": {"data": iso(), "usuario": user["name"], "descricao": f"Regra quebrada: {q['regra']} — motivo: {q['motivo']}"}}})
    await log(p["escala_id"], pid, user, f"Regra quebrada (alteração manual): {q['regra']} — {desc_pl(p)}. Motivo: {q['motivo']}")
    return {"ok": True}
