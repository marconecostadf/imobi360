"""Roleta comum "LIGAR À ESCALA": distribui só para quem está DE PLANTÃO agora nas escalas publicadas dos locais ligados.
A roleta só LÊ a escala (nunca altera). Desligado (padrão) = nenhuma mudança no funcionamento da roleta."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from core import db, iso, now, require, notify, get_current_user, audit

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
PADRAO = {"aviso_dias": 7, "represado_aviso_min": 15}  # "fora do plantão" substituído pela regra nova (Etapa 0): fora do horário segue a ordem da roleta


def ligada(r):
    return bool((r or {}).get("tipo") != "plantao" and ((r or {}).get("escala") or {}).get("ativo"))


def _br(d):
    return datetime.fromisoformat(d).strftime("%d/%m/%Y") if d else ""


async def esc_cfg():
    d = await db.settings.find_one({"id": "roleta_escala_cfg"}, {"_id": 0}) or {}
    return {k: d.get(k, v) for k, v in PADRAO.items()}


async def _locais(produto_id, ids=None):
    q = {"id": {"$in": ids}} if ids else ({} if produto_id in (None, "", "todos") else {"empreendimento_id": produto_id})
    return await db.plantao_locais.find(q, {"_id": 0, "id": 1, "nome": 1, "empreendimento_id": 1, "periodos": 1}).to_list(200)


def _dm(d):
    return date.fromisoformat(d).strftime("%d/%m")


async def _desc_escala(e, prods=None):
    """produto, local, período e status da escala (para a crítica mostrar o que encontrou)."""
    ls = await db.plantao_locais.find({"id": {"$in": e.get("local_ids") or []}}, {"_id": 0, "nome": 1, "empreendimento_id": 1}).to_list(20)
    pr = sorted({(prods or {}).get(x.get("empreendimento_id"), "sem produto") for x in ls}) or ["sem produto"]
    st = {"publicada": "publicada", "rascunho": "rascunho", "alteracao": "alterações pendentes"}.get(e["status"], e["status"])
    return f"{', '.join(pr)} / {', '.join(x['nome'] for x in ls) or 'sem local'} – {_dm(e['inicio'])} a {_dm(e['fim'])} ({st})"


async def verificar(produto_id, produto_nome, locais, hoje=None):
    """Existe escala PUBLICADA dos locais (do produto) que cubra HOJE ou uma data FUTURA? (datas de Brasília)"""
    from routes_sdr import produtos
    hoje = (hoje or datetime.now(TZ).date()).isoformat()
    ls = await _locais(produto_id, locais or None)
    ids = [x["id"] for x in ls]
    outros = [x["nome"] for x in ls if produto_id not in (None, "", "todos") and x.get("empreendimento_id") != produto_id]
    out = {"ok": False, "hoje": hoje, "locais": [{"id": x["id"], "nome": x["nome"]} for x in ls], "nao_do_produto": outros, "escala": None, "aviso_fim": None, "aviso_inicio": None}
    prods = {p["id"]: p["nome"] for p in await produtos()}
    campos = {"_id": 0, "id": 1, "nome": 1, "status": 1, "inicio": 1, "fim": 1, "local_ids": 1}
    es = await db.escalas.find({"local_ids": {"$in": ids}, "fim": {"$gte": hoje}, "status": "publicada"}, campos).sort("inicio", 1).to_list(50) if ids else []
    if not es:
        achadas = await db.escalas.find({"local_ids": {"$in": ids}}, campos).sort("fim", -1).to_list(5) if ids else []
        if not achadas:
            achadas = await db.escalas.find({"fim": {"$gte": hoje}, "status": {"$in": ["publicada", "rascunho", "alteracao"]}}, campos).sort("inicio", 1).to_list(5)
        lista = "; ".join([await _desc_escala(e, prods) for e in achadas]) or "nenhuma"
        loc = ", ".join(x["nome"] for x in ls) or "nenhum local cadastrado para o produto"
        return {**out, "mensagem": f"Não encontrei escala publicada para {produto_nome} / {loc} em {_br(hoje)} ou depois. Escalas encontradas: {lista}",
                "rascunho": any(e["status"] in ("rascunho", "alteracao") and set(e.get("local_ids") or []) & set(ids) for e in achadas)}
    vig = [e for e in es if e["inicio"] <= hoje]
    e = vig[0] if vig else es[0]
    cfg = await esc_cfg()
    fim = date.fromisoformat(e["fim"])
    aviso = f"A escala termina em {fim.strftime('%d/%m')} – publique a próxima para a roleta continuar distribuindo" \
        if vig and (fim - date.fromisoformat(hoje)).days < int(cfg["aviso_dias"]) and not any(x["inicio"] > hoje for x in es) else None
    ini = None if vig else f"A escala começa em {_dm(e['inicio'])}; até lá a roleta não distribui pela escala"
    from escala_vinculo import vinculadas_dos_locais
    junto = [x["nome"] for x in await vinculadas_dos_locais(ids)]
    return {**out, "ok": True, "escala": e, "aviso_fim": aviso, "aviso_inicio": ini, "futura": not vig, "escalas_vinculadas": junto,
            "mensagem": f"Escala vinculada: {e['nome']} – {await _desc_escala(e, prods)}" + (f" · participam juntas (escalas vinculadas): {', '.join(junto)}" if junto else "")}


async def plantao_agora(r, t=None):
    """Quem está de plantão AGORA nos locais ligados (escala publicada, trocas aprovadas, sem ausência e sem dia/turno excluído)."""
    from roleta_plantao import turno_atual
    from local_exclusoes import excluido
    locais = (r.get("escala") or {}).get("locais") or [x["id"] for x in await _locais(r.get("produto_id"))]
    tu = await turno_atual({"locais": locais}, t)
    if not tu:
        return None
    pls = {p["id"]: p async for p in db.plantoes.find({"id": {"$in": [e["plantao_id"] for e in tu["escalados"]]}}, {"_id": 0})}
    esc = []
    for e in tu["escalados"]:
        p = pls.get(e["plantao_id"]) or {}
        if not await excluido(p.get("data"), p.get("local_id"), p.get("periodo_id")):
            esc.append(e)
    return {**tu, "escalados": esc} if esc else None


async def vaga_agora(r, t=None):
    """Horário de plantão AGORA nos locais ligados, mas com a vaga VAZIA (ninguém escalado). Ex.: Unique 13:30–18:00 com 0/1
    em 10/12/2026: não é "fora do horário" — a roleta não deve seguir a ordem normal (o lead foi para quem não estava de plantão)."""
    from local_exclusoes import excluido
    t = (t or now()).astimezone(TZ)
    hm, dia = t.strftime("%H:%M"), t.date().isoformat()
    locais = (r.get("escala") or {}).get("locais") or [x["id"] for x in await _locais(r.get("produto_id"))]
    if not locais:
        return None
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    from escala_vinculo import filtro_plantoes
    async for p in db.plantoes.find({"data": dia, "escala_id": {"$in": pub}, **await filtro_plantoes(locais), "inicio": {"$lte": hm}, "fim": {"$gt": hm},
                                     "status": {"$nin": ["cancelado", "cancelada"]}}, {"_id": 0}).sort("inicio", 1):
        if not await excluido(p.get("data"), p.get("local_id"), p.get("periodo_id")):
            return {"data": dia, "inicio": p["inicio"], "fim": p["fim"], "local": p.get("local_nome")}
    return None


async def proxima_troca(r, t=None):
    t = (t or now()).astimezone(TZ)
    hm, dia = t.strftime("%H:%M"), t.date().isoformat()
    locais = (r.get("escala") or {}).get("locais") or [x["id"] for x in await _locais(r.get("produto_id"))]
    pub = [e["id"] for e in await db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1}).to_list(500)]
    from escala_vinculo import filtro_plantoes
    ps = await db.plantoes.find({"data": dia, "escala_id": {"$in": pub}, **await filtro_plantoes(locais), "inicio": {"$gt": hm}, "corretor_id": {"$nin": [None, ""]},
                                 "status": {"$nin": ["cancelado", "cancelada", "vago"]}}, {"_id": 0}).sort("inicio", 1).to_list(200)
    if not ps:
        return None
    ini = ps[0]["inicio"]
    return {"hora": ini, "entram": sorted({p.get("corretor_nome") or "" for p in ps if p["inicio"] == ini})}


async def sync_escala(r, ignorar=False, t=None, gravar=True):
    """Ajusta r['membros'] (in-place) ao MODO do momento (r['_modo']):
    ESCALA – turno em andamento: recebem só os escalados que marcaram "Estou no plantão" (presença confirmada);
    REPRESAR – turno em andamento e ninguém marcou presença: ninguém recebe (lead represado);
    PEDIDO – corretor autorizado pelo gerente (roleta_pedidos) recebe junto com os escalados, mesmo sem presença deles ou com a vaga vazia;
    LIBERACAO – o gerente liberou os represados deste turno: ordem da roleta, sem os escalados faltosos;
    VAGO – horário de plantão com a vaga vazia (ninguém escalado): ninguém recebe; o lead fica aguardando distribuição pelo SDR;
    ROLETA – fora do horário da escala: ordem normal entre os participantes da roleta (contador próprio)."""
    from roleta_pedidos import aplicar
    aplicar(r, t)  # corretor autorizado pelo gerente até o fim do plantão
    temps = {m["user_id"] for m in r.get("membros") or [] if (m.get("temporario") or {}).get("plantao") and not m.get("ausente")}
    tu = await plantao_agora(r, t)
    vago = await vaga_agora(r, t) if not tu and not ignorar else None
    todos_esc = (tu or {}).get("escalados") or []
    pres = {e["user_id"] for e in todos_esc if e.get("presenca")}
    lib = bool(tu) and bool(r.get("liberacao")) and r["liberacao"].get("key") == tu["key"]
    modo = "roleta" if ignorar or not (tu or vago) else "escala" if pres else "liberacao" if lib else "escala" if temps else "vago" if vago else "represar"
    esc = {e["user_id"]: e for e in todos_esc if e["user_id"] in pres}
    escalado = {e["user_id"] for e in todos_esc}
    falt = escalado - pres if modo == "liberacao" else set()
    todos = ((r.get("escala") or {}).get("participantes") or "todos") == "todos"
    antigos, pos, novos = r.get("membros") or [], r.get("pos", 0), []
    for i, m in enumerate(antigos):
        if m.get("via_escala") and (modo != "escala" or m["user_id"] not in esc or not todos):
            if i < pos:
                pos -= 1
            elif i == pos:
                r["na_vez"] = 0
            continue
        fora = (m["user_id"] not in esc and m["user_id"] not in temps) if modo in ("escala", "represar", "vago") else m["user_id"] in falt
        mot = ("vaga do plantão vazia: ninguém escalado agora" if modo == "vago" else "faltoso: escalado sem presença (liberação)" if m["user_id"] in falt else "escalado, sem presença marcada" if fora and m["user_id"] in escalado
               else "não está de plantão neste local/turno" if fora else None)
        novos.append({**m, "fora_plantao": fora, "motivo_fora": mot, **({"local": esc[m["user_id"]].get("local")} if m["user_id"] in esc else {})})
    r["_modo"] = modo
    if todos and modo == "escala":
        na = {m["user_id"] for m in novos}
        novos += [{"user_id": u, "nome": e["nome"], "photo_id": None, "qtd": None, "ausente": False, "excecao": None, "via_escala": True, "fora_plantao": False, "local": e.get("local")}
                  for u, e in esc.items() if u not in na]
    key = (tu or {}).get("key") or (f"vago|{vago['data']}|{vago['inicio']}-{vago['fim']}" if vago else None)
    ant = (r.get("escala_turno") or {}).get("key")
    if key != ant and not ignorar:
        r.setdefault("historico", []).append({"data": iso(), "usuario": "Sistema", "descricao":
                                              f"Troca de plantão (escala): {tu['inicio']}–{tu['fim']} – {', '.join(e['nome'] for e in tu['escalados'])}" if tu else
                                              f"Vaga do plantão vazia ({vago['inicio']}–{vago['fim']}): ninguém recebe pela roleta, leads aguardam distribuição pelo SDR" if vago else
                                              "Fim do plantão (escala): ninguém de plantão agora"})
    r["membros"], r["pos"] = novos, max(0, min(pos, len(novos)))
    if not ignorar:
        r["escala_turno"] = {"key": key, "modo": modo, **({k: (tu or vago)[k] for k in ("data", "inicio", "fim")} if (tu or vago) else {}),
                             "escalados": [{"user_id": e["user_id"], "nome": e["nome"], "local": e.get("local"), "presenca": e.get("presenca")} for e in todos_esc]}
    if gravar:
        await db.roletas.update_one({"id": r["id"]}, {"$set": {k: r.get(k) for k in ("membros", "pos", "na_vez", "historico", "escala_turno")}})
    return tu


def dist_info(r, uid):
    e = next((x for x in (r.get("escala_turno") or {}).get("escalados") or [] if x["user_id"] == uid), None)
    t = r.get("escala_turno") or {}
    return {"local": e.get("local"), "turno": f"{t.get('inicio')}–{t.get('fim')}", "corretor": e["nome"]} if e and t.get("key") else None


async def gestores():
    from roleta_plantao import gestores_ids
    return await gestores_ids()


async def fora_do_plantao(lead, r):
    """Roleta ligada à escala que não pode distribuir agora: turno sem presença → REPRESADO; fora do horário sem participantes → aguardando + aviso."""
    from roleta_plantao import avisar_sem_plantao
    from represados import represar
    if r.get("_modo") == "represar":
        return await represar(lead, r)
    await db.leads.update_one({"id": lead["id"]}, {"$set": {"roleta_fila": True}})
    await avisar_sem_plantao(r, lead)
    return None


async def escala_tick():
    """Diário e a cada troca de turno: sincroniza e avisa Gerente/SDR quando a roleta ligada fica sem escala publicada para hoje."""
    async for r in db.roletas.find({"status": "ativa", "tipo": {"$ne": "plantao"}, "escala.ativo": True}, {"_id": 0}):
        await sync_escala(r)
        v = await verificar(r.get("produto_id"), r.get("produto_nome") or r["nome"], (r.get("escala") or {}).get("locais"))
        await db.roletas.update_one({"id": r["id"]}, {"$set": {"escala.verificacao": {k: v.get(k) for k in ("ok", "mensagem", "aviso_fim", "aviso_inicio", "escala", "hoje")}}})
        if not v["ok"]:
            await notify("roleta.sem_escala", f"Roleta {r['nome']} sem escala para hoje", v["mensagem"], None, extra_users=await gestores(), link="/roleta", admins=False,
                         chave=f"roleta_sem_escala|{r['id']}|{v['hoje']}")


# ---------------- API ----------------
class VerificarIn(BaseModel):
    produto_id: str
    locais: list[str] = []


@router.get("/roletas/escala/locais")
async def locais(produto_id: str = "", user=Depends(require("roleta.gerenciar"))):
    ls = await db.plantao_locais.find({"ativo": {"$ne": False}}, {"_id": 0, "id": 1, "nome": 1, "empreendimento_id": 1}).to_list(300)
    for x in ls:
        x["do_produto"] = produto_id in ("", "todos") or x.get("empreendimento_id") == produto_id
    return sorted(ls, key=lambda x: (not x["do_produto"], x["nome"]))


@router.post("/roletas/escala/verificar")
async def verificar_api(body: VerificarIn, user=Depends(require("roleta.gerenciar"))):
    from routes_sdr import produtos
    nome = {p["id"]: p["nome"] for p in await produtos()}.get(body.produto_id, "Todos os produtos")
    return await verificar(body.produto_id, nome, body.locais)


@router.get("/roletas/{rid}/escala")
async def status(rid: str, user=Depends(get_current_user)):
    r = await db.roletas.find_one({"id": rid}, {"_id": 0})
    if not r or not ligada(r):
        raise HTTPException(404, "Roleta não ligada à escala")
    tu = await sync_escala(r)
    v = await verificar(r.get("produto_id"), r.get("produto_nome") or r["nome"], r["escala"].get("locais"))
    nomes = [x["nome"] for x in v["locais"]]
    return {"locais": nomes, "participantes": r["escala"].get("participantes") or "todos", "verificacao": v,
            "turno": {"inicio": tu["inicio"], "fim": tu["fim"], "locais": sorted({e.get("local") or "" for e in tu["escalados"]})} if tu else None,
            "vaga_vazia": {k: r["escala_turno"].get(k) for k in ("inicio", "fim")} if r.get("_modo") == "vago" else None,
            "de_plantao": [{"nome": m["nome"], "local": m.get("local")} for m in r["membros"] if not m.get("fora_plantao") and not m.get("ausente")],
            "fora": [m["nome"] for m in r["membros"] if m.get("fora_plantao")], "proxima_troca": await proxima_troca(r)}


@router.get("/roletas/{rid}/quem-recebe")
async def quem_recebe(rid: str, data: str = "", hora: str = "", user=Depends(require("roleta.quem_recebe"))):
    """Somente leitura: quem recebe agora (ou na data/hora simulada), na ordem da roleta, e quem não recebe com o motivo. Não distribui nem grava."""
    import copy
    from routes_sdr import marcar_notif
    r = await db.roletas.find_one({"id": rid}, {"_id": 0})
    if not r or not ligada(r):
        raise HTTPException(404, "Roleta não ligada à escala")
    simulado = bool(data or hora)
    t = now().astimezone(TZ)
    if simulado:
        try:
            t = datetime.fromisoformat(f"{data or t.date().isoformat()}T{hora or t.strftime('%H:%M')}").replace(tzinfo=TZ)
        except ValueError:
            raise HTTPException(400, "Data/hora inválida")
    x = copy.deepcopy(r)
    tu = await sync_escala(x, t=t, gravar=False)
    if not simulado:
        await marcar_notif(x)
    ms, pos = x["membros"], x.get("pos", 0)
    ordem = ms[pos:] + ms[:pos]
    if (x.get("atual") or {}).get("user_id"):
        ordem.sort(key=lambda m: m["user_id"] != x["atual"]["user_id"])
    recebem, nao = [], []
    esc_ids = {e["user_id"] for e in (tu or {}).get("escalados") or []}
    for m in ordem:
        mot = ((m.get("motivo_fora") or "não está de plantão neste local/turno") if m.get("fora_plantao") else "presença não confirmada / ausente" if m.get("ausente")
               else "notificações desligadas" if m.get("sem_notificacao") else None)
        (nao if mot else recebem).append({"nome": m["nome"], "local": m.get("local"), **({"motivo": mot} if mot else {})})
    for e in (tu or {}).get("escalados") or []:
        if e["user_id"] not in {m["user_id"] for m in ms}:
            nao.append({"nome": e["nome"], "local": e.get("local"), "motivo": "de plantão, mas não marcado na roleta"})
    fora_esc = []
    if tu:
        from escala_vinculo import filtro_plantoes
        async for p in db.plantoes.find({"data": t.date().isoformat(), **await filtro_plantoes((r.get("escala") or {}).get("locais") or []), "inicio": {"$lte": t.strftime("%H:%M")},
                                         "fim": {"$gt": t.strftime("%H:%M")}, "corretor_id": {"$nin": [None, ""]}}, {"_id": 0}):
            if p["corretor_id"] not in esc_ids and p.get("ausente"):
                fora_esc.append({"nome": p.get("corretor_nome"), "motivo": "ausência registrada no turno"})
    return {"simulado": simulado, "momento": t.strftime("%d/%m/%Y %H:%M"), "distribuiu": False,
            "turno": {"inicio": tu["inicio"], "fim": tu["fim"], "locais": sorted({e.get("local") or "" for e in tu["escalados"]})} if tu else None,
            "proxima_troca": await proxima_troca(r, t), "recebem": recebem, "nao_recebem": nao + fora_esc,
            "sem_plantao": None if tu or x.get("_modo") == "escala" else f"Vaga do plantão vazia ({x['escala_turno']['inicio']}–{x['escala_turno']['fim']}): ninguém recebe pela roleta – o lead fica aguardando distribuição pelo SDR" if x.get("_modo") == "vago" else "Ninguém de plantão neste local/horário pela escala publicada – o lead segue a ordem normal da roleta",
            "modo": {"escala": f"Plantão – segue a escala ({', '.join(sorted({e.get('local') or '' for e in tu['escalados']}))}, até {tu['fim']})" if tu else "Vaga do plantão vazia – recebe o corretor autorizado pelo gerente até o fim do turno",
                     "represar": f"Plantão sem presença – leads REPRESADOS ({tu['inicio']}–{tu['fim']})" if tu else "",
                     "vago": "Vaga do plantão vazia – ninguém recebe pela roleta; o lead fica aguardando distribuição pelo SDR",
                     "liberacao": "Plantão sem presença – represados LIBERADOS pelo gerente (ordem da roleta, sem os faltosos)",
                     "roleta": "Fora do horário – segue a ordem da roleta" + (f" (próximo plantão às {(await proxima_troca(r, t) or {}).get('hora')})" if await proxima_troca(r, t) else "")}[x.get("_modo", "roleta")],
            "presencas": [{"nome": e["nome"], "local": e.get("local"), "presenca": e.get("presenca") or None} for e in (tu or {}).get("escalados") or []],
            "represados": await db.leads.count_documents({"represado.roleta_id": rid, "corretor_id": {"$in": [None, ""]}})}


class CfgIn(BaseModel):
    aviso_dias: int = 7
    represado_aviso_min: int = 15


@router.get("/roletas/escala/config")
async def get_cfg(user=Depends(get_current_user)):
    return await esc_cfg()


@router.put("/roletas/escala/config")
async def put_cfg(body: CfgIn, user=Depends(require("roleta.escala_config"))):
    if not 1 <= body.aviso_dias <= 60 or not 5 <= body.represado_aviso_min <= 240:
        raise HTTPException(400, "Parâmetros inválidos")
    d = body.model_dump()
    await db.settings.update_one({"id": "roleta_escala_cfg"}, {"$set": {**d, "atualizado_por": user["name"], "atualizado_em": iso()}}, upsert=True)
    await audit(user, "config.roleta_escala", "settings", "roleta_escala_cfg", d)
    return d


async def validar_montagem(body, user, atual):
    """Chamado ao salvar a roleta: só permite ligar com escala publicada cobrindo hoje."""
    e = dict(body.escala or {})
    antes = (atual or {}).get("escala") or {}
    if not e.get("ativo"):
        return {**antes, "ativo": False} if antes else {}
    if "roleta.escala" not in (user.get("permissions") or []) and user.get("role") != "ADMIN" and \
            (not antes.get("ativo") or antes.get("locais") != e.get("locais") or antes.get("participantes") != e.get("participantes")):
        raise HTTPException(403, "Sem permissão para configurar \"Ligar à escala\"")
    if body.tipo == "plantao":
        raise HTTPException(400, "A Roleta do Plantão já segue a escala")
    if e.get("participantes", "todos") not in ("todos", "marcados"):
        raise HTTPException(400, "Escolha os corretores participantes")
    from routes_sdr import produtos
    nome = {p["id"]: p["nome"] for p in await produtos()}.get(body.produto_id, "Todos os produtos")
    v = await verificar(body.produto_id, nome, e.get("locais") or [])
    if v["nao_do_produto"] and not body.confirmar_escala:
        raise HTTPException(409, {"code": "escala_outro_produto", "message": "; ".join(f"A escala {n} não é do produto {nome}" for n in v["nao_do_produto"]) + ". Confirma?"})
    if not v["ok"]:
        raise HTTPException(400, {"code": "escala_bloqueio", "message": v["mensagem"], "link": "/escala"})
    return {"ativo": True, "locais": e.get("locais") or [], "participantes": e.get("participantes") or "todos",
            "verificacao": {k: v.get(k) for k in ("ok", "mensagem", "aviso_fim", "aviso_inicio", "escala", "hoje")}}
