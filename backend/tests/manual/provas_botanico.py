"""ETAPA 1/3 – provas do Botânico com cópias de TESTE (geração → gravação → tela → Roleta do Plantão). Apaga tudo no fim."""
import asyncio, os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
import requests
sys.path.insert(0, "/app/backend")
from core import db
from roleta_plantao import turno_atual, sync

API = os.environ["API"].rstrip("/") + "/api"
H = {"Authorization": "Bearer " + os.environ["T"]}
TZ = ZoneInfo("America/Sao_Paulo")
INI, FIM = os.environ.get("INI", "2026-12-01"), os.environ.get("FIM", "2026-12-31")
NOME = os.environ.get("LOCAL", "BOTANICO")


async def main():
    real = await db.plantao_locais.find_one({"nome": NOME}, {"_id": 0})
    print(f"(a) {NOME} gravado no banco (plantao_locais): periodos=", [(p["nome"], p["inicio"], p["fim"], "vagas", p.get("vagas")) for p in real["periodos"]], "qtd(grade)=", real.get("qtd"), "dias=", real["dias"])
    body = {k: real[k] for k in ("tipo", "empreendimento_id", "dias", "periodos", "ativo") if k in real}
    if os.environ.get("VAGAS"):
        body["periodos"] = [{**p, "vagas": int(os.environ["VAGAS"])} for p in body["periodos"]]
    body.update(nome=f"TEST {NOME} COPIA", prioridade=real.get("prioridade") or 99, qtd=real.get("qtd") or {}, um_plantao_por_dia=real.get("um_plantao_por_dia", False))
    r = requests.post(API + "/plantao-locais", headers=H, json=body); r.raise_for_status(); lid = r.json()["id"]
    tela = next(x for x in requests.get(API + "/plantao-locais", headers=H).json() if x["id"] == lid)
    print("    cópia TEST lida pela tela (GET /plantao-locais):", [(p["nome"], p.get("vagas")) for p in tela["periodos"]], "qtd=", tela.get("qtd"))
    eid = None
    try:
        g = {"inicio": INI, "fim": FIM, "local_ids": [lid], "nome": "TEST provas"}
        d = requests.post(API + "/escala/diagnostico", headers=H, json=g).json()
        for alvo in ("sábado", "terça"):
            wd = {"sábado": 5, "terça": 1}[alvo]
            ln = next(x for x in d["linhas"] if datetime.fromisoformat(x["data"]).weekday() == wd)
            print(f"(b) {alvo} {ln['data']} {ln['periodo']}: vagas consideradas={ln['configuradas']} (origem: {ln['origem']}) preenchidas na simulação={ln['preenchidas']} motivo={ln['motivo']}")
            print("    descartados:", ln["descartados"] or "nenhum")
        e = requests.post(API + "/escalas/gerar", headers=H, json=g); e.raise_for_status(); ej = e.json(); eid = ej["id"]
        gravado = {}
        async for p in db.plantoes.find({"escala_id": eid}, {"_id": 0}):
            k = (p["data"], p["periodo_nome"]); gravado.setdefault(k, []).append(p.get("corretor_nome") or "VAGA ABERTA")
        tela_e = requests.get(API + f"/escalas/{eid}", headers=H).json()["plantoes"]
        por_tela = {}
        for p in tela_e:
            por_tela.setdefault((p["data"], p["periodo_nome"]), []).append(p.get("corretor_nome") or "VAGA ABERTA")
        await db.escalas.update_one({"id": eid}, {"$set": {"status": "publicada"}})  # só a TEST, em datas futuras (a roleta real lê só o dia de hoje)
        rt = {"id": "TEST_ROLETA_NAO_GRAVADA", "nome": "TEST Roleta do Plantão", "tipo": "plantao", "locais": [lid], "membros": [], "turno": {}}
        print("(c) dia/turno | vagas | gravado no banco | tela da escala | roleta lê (escalados) | na roleta sem presença | com presença dos 2")
        abertas = 0
        for k in sorted(gravado):
            per = next(p for p in body["periodos"] if p["nome"] == k[1])
            t = datetime.fromisoformat(f"{k[0]}T{per['inicio']}").replace(tzinfo=TZ)
            tu = await turno_atual(rt, t)
            esc = [x["nome"] for x in (tu or {}).get("escalados", [])]
            r1 = {**rt, "turno": {}, "membros": []}
            import roleta_plantao as rp
            orig = rp.turno_atual
            rp.turno_atual = lambda r, tt=None, _t=t, _o=orig: _o(r, _t)
            await sync(r1); sem = [m["nome"] for m in r1["membros"]]
            await db.plantoes.update_many({"escala_id": eid, "data": k[0], "corretor_id": {"$ne": None}}, {"$set": {"presenca": {"hora": per["inicio"], "em": "TEST"}}})
            r2 = {**rt, "turno": {}, "membros": []}
            await sync(r2); com = [m["nome"] for m in r2["membros"]]
            rp.turno_atual = orig
            abertas += gravado[k].count("VAGA ABERTA")
            print(f"    {k[0]} {k[1]} | {per.get('vagas')} | {gravado[k]} | {por_tela.get(k)} | {esc} | {sem} | {com}")
        av = [a for a in ej["avisos"] if a["tipo"] in ("vaga_aberta", "regra_quebrada", "qtd_menor")]
        print("    vagas abertas:", abertas, "| avisos:", [a["mensagem"][:140] for a in av][:8])
    finally:
        if eid:
            for c in ("plantoes", "escala_log", "escala_snapshots"):
                await db[c].delete_many({"escala_id": eid})
            await db.escalas.delete_one({"id": eid})
        await db.plantao_locais.delete_one({"id": lid})
        print("limpo: escalas", await db.escalas.count_documents({}), "locais", await db.plantao_locais.count_documents({}), "plantoes", await db.plantoes.count_documents({}))


asyncio.run(main())
