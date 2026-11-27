"""Avisos de plantão ao corretor: véspera (hora parametrizada) e X horas antes do início. Log por corretor/plantão/tipo (sem duplicidade)."""
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from core import db, iso, now, notify, new_id, require

router = APIRouter()
TZ = ZoneInfo("America/Sao_Paulo")
P = {"_id": 0}
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
EVENTO = "escala.aviso_plantao"
FALHAS = ("sem_aparelho", "falhou", "push_desligado", "desativado_pelo_usuario")


async def _cfg():
    from routes_escala import cfg
    c = await cfg()
    return {"vespera_ativo": c.get("aviso_vespera_ativo", True), "vespera_hora": c.get("lembrete_hora") or "18:00",
            "antes_ativo": c.get("aviso_antes_ativo", True), "antes_h": float(c.get("aviso_antes_h") or 2)}


async def _candidatos(q):
    from local_exclusoes import excluido
    pub = [e["id"] async for e in db.escalas.find({"status": "publicada"}, {"_id": 0, "id": 1})]
    out = []
    async for p in db.plantoes.find({**q, "escala_id": {"$in": pub}, "corretor_id": {"$nin": [None, ""]}, "status": {"$nin": ["cancelado", "cancelada", "vago"]}}, P):
        if not p.get("ausente") and not await excluido(p["data"], p["local_id"], p["periodo_id"]):
            out.append(p)
    return await _dia_inteiro(out)


async def _dia_inteiro(ps):
    """Etapa 11: local com 1 corretor no dia → um único aviso (manhã início → tarde fim) em vez de dois."""
    import escala_gen
    ids = {p["local_id"] for p in ps}
    di = {lc["id"]: lc["periodos"] async for lc in db.plantao_locais.find({"id": {"$in": list(ids)}}, {"_id": 0, "id": 1, "periodos": 1, "qtd_corretores_dia": 1}) if escala_gen.dia_inteiro(lc)}
    if not di:
        return ps
    out = []
    for p in ps:
        if p["local_id"] not in di:
            out.append(p)
            continue
        p0, p1 = di[p["local_id"]]
        if p["periodo_id"] == p1["id"] and any(x["periodo_id"] == p0["id"] and x["data"] == p["data"] and x["local_id"] == p["local_id"] and x.get("corretor_id") == p.get("corretor_id") for x in ps):
            continue  # a tarde já vai no aviso da manhã
        if p["periodo_id"] == p0["id"]:
            t = await db.plantoes.find_one({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p1["id"], "corretor_id": p["corretor_id"]}, {"_id": 0, "fim": 1})
            if t:
                p = {**p, "fim": t["fim"], "dia_inteiro": True}
        out.append(p)
    return out


async def _colegas(p):
    return [x["corretor_nome"] async for x in db.plantoes.find({"escala_id": p["escala_id"], "data": p["data"], "local_id": p["local_id"], "periodo_id": p["periodo_id"],
                                                                "corretor_id": {"$nin": [None, "", p["corretor_id"]]}}, P) if x.get("corretor_nome")]


def _hm(h):
    return f"{int(h)} hora{'s' if h != 1 else ''}" if float(h).is_integer() else f"{int(h * 60)} min"


async def enviar(p, tipo, antes_h=2):
    """Envia uma vez por (plantão, corretor, tipo); grava o log e avisa o Gerente quando o corretor não tem push ativo."""
    chave = {"plantao_id": p["id"], "corretor_id": p["corretor_id"], "tipo": tipo}
    if await db.plantao_avisos.find_one(chave, P):
        return None
    d = date.fromisoformat(p["data"])
    local = p.get("local_nome") or "plantão"
    if tipo == "vespera":
        col = await _colegas(p)
        msg = f"Lembrete: amanhã, {DIAS[d.weekday()]} {d.strftime('%d/%m')}, você está de plantão no {local}, das {p['inicio']} às {p['fim']}." + (f" Colega(s) no turno: {', '.join(col)}." if col else "")
        tit = "Plantão amanhã"
    else:
        msg, tit = f"Seu plantão no {local} começa às {p['inicio']} (em {_hm(antes_h)}).", f"Plantão às {p['inicio']}"
    aparelhos = await db.push_subs.count_documents({"user_id": p["corretor_id"]}) + await db.expo_push_tokens.count_documents({"user_id": p["corretor_id"]})
    log = {"id": new_id(), **chave, "corretor_nome": p.get("corretor_nome"), "data": p["data"], "inicio": p["inicio"], "fim": p["fim"], "local_nome": local,
           "escala_id": p["escala_id"], "em": iso(), "canal": "push + painel" if aparelhos else "painel", "status": "enviado" if aparelhos else "falhou",
           "erro": None if aparelhos else "corretor sem push ativo", "mensagem": msg}
    await db.plantao_avisos.insert_one(dict(log))
    await notify(EVENTO, tit, msg, None, extra_users=[p["corretor_id"]], link="/escala", admins=False, chave=f"aviso_plantao|{tipo}|{p['id']}|{p['corretor_id']}",
                 critico=True, extra={"plantao_id": p["id"], "aviso_id": log["id"]})
    if not aparelhos:
        await avisar_falha(log)
    return log


async def avisar_falha(log):
    from routes_escala import cadeia
    if log.get("gerente_avisado"):
        return
    ids = list(await cadeia(log["corretor_id"])) or [u["id"] async for u in db.users.find({"role": {"$in": ["GERENTE", "GERENTE_ADM", "ADMIN"]}, "active": True}, {"_id": 0, "id": 1})]
    d = date.fromisoformat(log["data"]).strftime("%d/%m")
    await notify("escala.aviso_falhou", "Aviso de plantão não recebido", f"{log['corretor_nome']} não recebeu o aviso do plantão de {d} – verificar notificações.",
                 None, extra_users=ids, link="/escala?aba=avisos", admins=False, chave=f"aviso_falhou|{log['id']}")
    await db.plantao_avisos.update_one({"id": log["id"]}, {"$set": {"gerente_avisado": True}})


async def _status_push():
    """Atualiza o status do log pelo resultado do push (entregue/falhou) e avisa o Gerente nas falhas."""
    lim = iso(now() - timedelta(days=2))
    async for lg in db.plantao_avisos.find({"status": "enviado", "em": {"$gte": lim}}, P):
        n = await db.notifications.find_one({"aviso_id": lg["id"]}, {"_id": 0, "push_status": 1})
        st = (n or {}).get("push_status")
        if st == "entregue":
            await db.plantao_avisos.update_one({"id": lg["id"]}, {"$set": {"status": "entregue"}})
        elif st in FALHAS:
            await db.plantao_avisos.update_one({"id": lg["id"]}, {"$set": {"status": "falhou", "erro": st}})
            await avisar_falha(lg)


async def tick(t=None):
    c = await _cfg()
    t = (t or now()).astimezone(TZ)
    hm, hoje = t.strftime("%H:%M"), t.date()
    enviados = []
    if c["vespera_ativo"] and hm >= c["vespera_hora"]:
        for p in await _candidatos({"data": (hoje + timedelta(days=1)).isoformat()}):
            enviados.append(await enviar(p, "vespera"))
    if c["antes_ativo"]:
        ate = (t + timedelta(hours=c["antes_h"])).strftime("%H:%M") if (t + timedelta(hours=c["antes_h"])).date() == hoje else "23:59"
        for p in await _candidatos({"data": hoje.isoformat(), "inicio": {"$gt": hm, "$lte": ate}}):
            enviados.append(await enviar(p, "antes", c["antes_h"]))
    await _status_push()
    return [e for e in enviados if e]


@router.get("/escala/avisos/log")
async def log(dias: int = 7, user=Depends(require("escala.avisos"))):
    ini = (datetime.now(TZ) - timedelta(days=dias)).isoformat()
    return await db.plantao_avisos.find({"em": {"$gte": ini}}, P).sort("em", -1).to_list(2000)


@router.get("/escala/avisos/relatorio")
async def relatorio(dias: int = 7, user=Depends(require("escala.avisos"))):
    """Escala publicada dos últimos N dias: quem deveria ter recebido × quem recebeu (log novo + avisos antigos)."""
    c = await _cfg()
    hoje = datetime.now(TZ).date()
    linhas = []
    for p in sorted(await _candidatos({"data": {"$gte": (hoje - timedelta(days=dias)).isoformat(), "$lte": hoje.isoformat()}}), key=lambda x: (x["data"], x["inicio"])):
        vesp = date.fromisoformat(p["data"]) - timedelta(days=1)
        lg = {x["tipo"]: x async for x in db.plantao_avisos.find({"plantao_id": p["id"], "corretor_id": p["corretor_id"]}, P)}
        antigo_v = await db.notifications.find_one({"user_id": p["corretor_id"], "event": "escala", "title": "Lembrete de plantão", "created_at": {"$gte": vesp.isoformat(), "$lt": p["data"]},
                                                     "message": {"$regex": p.get("local_nome") or "", "$options": "i"}}, P)
        antigo_a = await db.notifications.find_one({"user_id": p["corretor_id"], "chave": f"plantao_lembrete|{p['id']}"}, P)

        def info(novo, ant):
            if novo:
                return {"recebeu": novo["status"] != "falhou", "em": novo["em"], "canal": novo["canal"], "status": novo["status"], "erro": novo.get("erro")}
            if ant:
                return {"recebeu": ant.get("push_status") not in FALHAS, "em": ant["created_at"], "canal": "painel" + (" + push" if ant.get("push_status") == "entregue" else ""),
                        "status": ant.get("push_status") or "painel", "erro": None if ant.get("push_status") not in FALHAS else ant.get("push_status"), "rotina": "antiga"}
            return {"recebeu": False, "em": None, "canal": None, "status": "não enviado", "erro": None}
        linhas.append({"data": p["data"], "local": p.get("local_nome"), "turno": f"{p['inicio']}–{p['fim']}", "corretor": p.get("corretor_nome"),
                       "vespera": info(lg.get("vespera"), antigo_v), "antes": info(lg.get("antes"), antigo_a)})
    return {"rotina": {"vespera": f"diária, a partir das {c['vespera_hora']} (Brasília), {'ligada' if c['vespera_ativo'] else 'desligada'}",
                       "antes": f"a cada minuto, {_hm(c['antes_h'])} antes do início do turno, {'ligada' if c['antes_ativo'] else 'desligada'}"}, "linhas": linhas}
