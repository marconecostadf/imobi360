# ETAPA 1 (rodada 2ª vaga): reproduz geração/regeração/completar com cópias TEST do Botânico e apaga tudo no fim.
import os, sys, json, uuid, requests
from datetime import date, timedelta
from pymongo import MongoClient

BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
H = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]}
bot = DB.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
INI = (date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7))  # próxima segunda
FIM = INI + timedelta(days=13)
CRIADOS = {"locais": [], "escalas": []}


def local(nome, pers, um=False, qtd=None):
    lid = str(uuid.uuid4())
    DB.plantao_locais.insert_one({**{k: v for k, v in bot.items() if k not in ("id", "nome")}, "id": lid, "nome": f"TEST_{nome}", "periodos": pers, "um_plantao_por_dia": um,
                                  "qtd": qtd or {}, "imobiliaria_id": "luh", "prioridade": 2})
    CRIADOS["locais"].append(lid)
    return lid


def per(nome, ini, fim, vagas, turno=None):
    return {"id": str(uuid.uuid4()), "nome": nome, "inicio": ini, "fim": fim, "vagas": vagas, **({"turno": turno} if turno else {})}


def gerar(lid, eid=None):
    r = requests.post(f"{BASE}/escalas/gerar", headers=H, json={"inicio": INI.isoformat(), "fim": FIM.isoformat(), "local_ids": [lid], **({"escala_id": eid} if eid else {})})
    assert r.status_code == 200, r.text
    e = r.json()
    if e["id"] not in CRIADOS["escalas"]:
        CRIADOS["escalas"].append(e["id"])
    return e


def tabela(eid, titulo, dias=None):
    pls = list(DB.plantoes.find({"escala_id": eid}, {"_id": 0}).sort([("data", 1), ("inicio", 1), ("vaga", 1)]))
    cel = {}
    for p in pls:
        cel.setdefault((p["data"], p["periodo_nome"]), []).append(p)
    print(f"\n### {titulo}")
    tot = ab = 0
    for (d, pn), ps in cel.items():
        nec = ps[0].get("necessario")
        nomes = [p.get("corretor_nome") or "VAGO" for p in ps]
        falta = max(0, int(nec) - len(ps)) if str(nec).isdigit() else 0
        tot += 1
        ab += falta + nomes.count("VAGO")
        if dias is None or d in dias:
            print(f"  {d} {pn:6} nec={nec} plantões={len(ps)} -> {nomes}" + (f" + {falta}x 'VAGA ABERTA – PREENCHER MANUALMENTE'" if falta else "") + f" origem={[p.get('origem') for p in ps]} vaga={[p.get('vaga') for p in ps]}")
    print(f"  células={tot} vagas abertas(VAGO+faltantes)={ab}")
    return pls


def avisos(e):
    for a in e.get("avisos") or []:
        if a["tipo"] in ("vaga_aberta", "resumo", "qtd_menor"):
            print("   aviso:", a["mensagem"][:220])


try:
    seg, sab = INI.isoformat(), (INI + timedelta(days=5)).isoformat()
    cenarios = sys.argv[1:] or ["A", "B", "C", "D", "I"]
    if "A" in cenarios:  # configuração do preview: 1 turno "dia" 2 vagas
        lid = local("BOT_A", [per("dia", "09:00", "18:00", 2)])
        e = gerar(lid); tabela(e["id"], "A) preview: turno único 2 vagas – gerar", [seg, sab]); avisos(e)
    for um in [x == "B1" for x in cenarios if x in ("B0", "B1")]:
        if True:
            lid = local(f"BOT_B_{um}", [per("Manhã", "09:00", "13:30", 2), per("Tarde", "13:30", "18:00", 2)], um)
            e = gerar(lid); tabela(e["id"], f"B) manhã+tarde 2 vagas, um_plantao_por_dia={um} – gerar", [seg, sab]); avisos(e)
            e = gerar(lid, e["id"]); tabela(e["id"], f"B) idem – gerar novamente", [seg, sab])
    if "T" in cenarios:  # rastreamento da 2ª vaga: dia de semana e sábado
        lid = local("BOT_T", [per("Manhã", "09:00", "13:30", 2), per("Tarde", "13:30", "18:00", 2)], True)
        r = requests.post(f"{BASE}/escala/diagnostico", headers=H, json={"inicio": INI.isoformat(), "fim": FIM.isoformat(), "local_ids": [lid]}).json()
        nomes = sorted(c["nome"] for c in r["corretores"])
        for ln in r["linhas"]:
            if ln["data"] in (seg, sab):
                desc = {x["nome"]: x["motivo"] for x in ln["descartados"]}
                print(f"\n  {ln['data']} {ln['periodo']}: configuradas={ln['configuradas']} ({ln['origem']}) preenchidas={ln['preenchidas']} motivo_vaga_aberta={ln['motivo']}")
                for n in nomes:
                    print(f"     {n:38} {'DESCARTADO – ' + desc[n] if n in desc else 'APTO'}")
    if "C" in cenarios:  # grade do local com 1 por célula (vagas do período = 2)
        pm, pt = per("Manhã", "09:00", "13:30", 2), per("Tarde", "13:30", "18:00", 2)
        lid = local("BOT_C", [pm, pt], False, {str(w): {pm["id"]: 1, pt["id"]: 1} for w in range(7)})
        e = gerar(lid); tabela(e["id"], "C) grade 1 por célula, vagas do período 2 – gerar", [seg, sab]); avisos(e)
    if "I" in cenarios or "D" in cenarios:  # (i): gerada com 1 vaga, publicada, local passa a 2 → recalc cria VAGO; depois regerar/completar
        pm, pt = per("Manhã", "09:00", "13:30", 1), per("Tarde", "13:30", "18:00", 1)
        lid = local("BOT_I", [pm, pt], True)
        e = gerar(lid)
        DB.escalas.update_one({"id": e["id"]}, {"$set": {"status": "publicada"}})  # sem avisar corretores reais
        lc = DB.plantao_locais.find_one({"id": lid}, {"_id": 0})
        body = {k: lc.get(k) for k in ("nome", "endereco", "dias", "ativo", "prioridade", "qtd", "um_plantao_por_dia", "empreendimento_id")}
        body["periodos"] = [{**p, "vagas": 2} for p in lc["periodos"]]
        r = requests.put(f"{BASE}/plantao-locais/{lid}", headers=H, json=body); print("\nPUT local vagas=2:", r.status_code, r.text[:200])
        cp = DB.escalas.find_one({"origem_id": e["id"], "status": "alteracao"}, {"_id": 0, "id": 1})
        CRIADOS["escalas"] += [cp["id"]] if cp else []
        tabela(e["id"], "I) publicada original após recalc", [seg, sab])
        if cp:
            tabela(cp["id"], "I) cópia de alterações pendentes (VAGO criados pela correção anterior)", [seg, sab])
            r = requests.post(f"{BASE}/escalas/{cp['id']}/completar", headers=H); print("completar:", r.status_code, r.text[:160] if r.status_code != 200 else r.json()["preenchidas"])
            tabela(cp["id"], "I) cópia após 'Completar vagas em aberto'", [seg, sab])
            dup = [(p["data"], p["corretor_nome"]) for p in DB.plantoes.find({"escala_id": cp["id"], "corretor_id": {"$ne": None}}, {"_id": 0})]
            print("   MESMO CORRETOR MANHÃ E TARDE (um_plantao_por_dia=True) após Completar:", sorted({x for x in dup if dup.count(x) > 1})[:6], "total", len({x for x in dup if dup.count(x) > 1}))
            r = requests.post(f"{BASE}/escalas/{cp['id']}/aplicar?confirmar=true", headers=H); print("aplicar:", r.status_code, r.text[:150])
            tabela(e["id"], "I) PUBLICADA depois de o Gerente Adm aplicar as alterações pendentes", [seg, sab])
            cp2 = requests.post(f"{BASE}/escalas/{e['id']}/editar", headers=H).json(); CRIADOS["escalas"].append(cp2["id"])
            e2 = gerar(lid, cp2["id"]); tabela(cp2["id"], "I) nova cópia (Editar) após 'Gerar novamente'", [seg, sab]); avisos(e2)
        r = requests.post(f"{BASE}/escalas/gerar", headers=H, json={"inicio": INI.isoformat(), "fim": FIM.isoformat(), "local_ids": [lid], "escala_id": e["id"]}); print("Gerar novamente direto na PUBLICADA:", r.status_code, r.text[:120])
finally:
    eids = CRIADOS["escalas"] + [x["id"] for x in DB.escalas.find({"local_ids": {"$in": CRIADOS["locais"]}}, {"id": 1})]
    DB.plantoes.delete_many({"escala_id": {"$in": eids}}); DB.escalas.delete_many({"id": {"$in": eids}})
    DB.escala_log.delete_many({"escala_id": {"$in": eids}}) if "escala_log" in DB.list_collection_names() else None
    for c in ("notifications", "push_fila", "activities"):
        DB[c].delete_many({"$or": [{"title": {"$regex": "TEST_BOT_"}}, {"message": {"$regex": "TEST_BOT_"}}]})
    DB.plantao_locais.delete_many({"id": {"$in": CRIADOS["locais"]}})
    DB.audit.delete_many({"entity_id": {"$in": CRIADOS["locais"] + eids}})
    print("\nlimpo:", len(eids), "escalas,", len(CRIADOS["locais"]), "locais TEST")
