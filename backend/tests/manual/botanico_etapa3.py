# ETAPA 3 (rodada 2ª vaga): prova com cópias TEST do Botânico (gerar, regerar, quantidade 1→2 publicada, roleta) e limpeza total.
import asyncio, os, sys, uuid, requests
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
BASE = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
H = {"Authorization": "Bearer " + requests.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]}
bot = DB.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
uni = DB.plantao_locais.find_one({"nome": "UNIQUE"}, {"_id": 0})
INI = date.today() + timedelta(days=(7 - date.today().weekday()) % 7 or 7)
FIM = INI + timedelta(days=13)
CR = {"locais": [], "escalas": []}
ERROS = []


def local(nome, base, vagas, um):
    lid = str(uuid.uuid4())
    pers = [{"id": str(uuid.uuid4()), "nome": "Manhã", "inicio": "09:00", "fim": "13:30", "vagas": vagas}, {"id": str(uuid.uuid4()), "nome": "Tarde", "inicio": "13:30", "fim": "18:00", "vagas": vagas}]
    DB.plantao_locais.insert_one({**{k: v for k, v in base.items() if k not in ("id", "nome")}, "id": lid, "nome": f"TEST_{nome}", "periodos": pers, "um_plantao_por_dia": um, "qtd": {}, "imobiliaria_id": "luh", "prioridade": 2, "dias": [1, 2, 3, 4, 5, 6]})
    CR["locais"].append(lid)
    return lid


def gerar(lid, eid=None):
    r = requests.post(f"{BASE}/escalas/gerar", headers=H, json={"inicio": INI.isoformat(), "fim": FIM.isoformat(), "local_ids": [lid], **({"escala_id": eid} if eid else {})})
    assert r.status_code == 200, r.text
    CR["escalas"].append(r.json()["id"])
    return r.json()


def tabela(eid, titulo, um, conf=None):
    print(f"\n### {titulo}")
    print("  data       turno  vagas  escalados                                  abertas  regras quebradas")
    cel = {}
    for p in DB.plantoes.find({"escala_id": eid}, {"_id": 0}).sort([("data", 1), ("inicio", 1), ("vaga", 1)]):
        cel.setdefault((p["data"], p["periodo_nome"]), []).append(p)
    dia = {}
    for (d, pn), ps in cel.items():
        nomes = [p["corretor_nome"] for p in ps if p.get("corretor_id")]
        nec = int(ps[0]["necessario"])
        ab = nec - len(nomes)
        qb = "; ".join(sorted({q["regra"] for p in ps for q in p.get("quebras") or []})) or "—"
        print(f"  {d} {pn:6} {nec:^5}  {', '.join(nomes):42} {ab:^7}  {qb}")
        if len(set(nomes)) != len(nomes) or ab:
            ERROS.append(f"{titulo} {d} {pn}: {nomes} abertas={ab}")
        dia.setdefault(d, []).append(set(p["corretor_id"] for p in ps if p.get("corretor_id")))
    if um:
        rep = [d for d, ts in dia.items() if len(ts) == 2 and ts[0] & ts[1]]
        print("  mesmo corretor manhã e tarde:", rep or "nenhum")
        ERROS.extend(f"{titulo}: mesmo corretor nos dois turnos {d}" for d in rep)
    for i in conf or []:
        print(f"  [{i['status']}] {i['regra']}" + (f" – {len(i['ocorrencias'])} ocorrência(s): " + "; ".join(f"{o['onde']} {o['quem']} ({o['motivo'][:60]})" for o in i["ocorrencias"][:2]) if i["ocorrencias"] else ""))


async def roleta(lid, dia):
    import tenant
    tenant.definir("luh")
    from roleta_plantao import turno_atual
    return await turno_atual({"locais": [lid]}, datetime.fromisoformat(f"{dia}T10:00").replace(tzinfo=ZoneInfo("America/Sao_Paulo")))


try:
    for um in (False, True):
        lid = local(f"BOT_UM_{um}", bot, 2, um)
        e = gerar(lid); tabela(e["id"], f"Botânico TEST 2 vagas, um plantão por dia={'LIGADO' if um else 'DESLIGADO'} – GERAR", um, e.get("conformidade"))
        e = gerar(lid, e["id"]); tabela(e["id"], f"idem – GERAR NOVAMENTE", um, e.get("conformidade"))
        DB.plantoes.delete_many({"escala_id": e["id"]}); DB.escalas.delete_one({"id": e["id"]})
    # quantidade 1 → 2 numa escala PUBLICADA
    lid = local("BOT_1PARA2", bot, 1, True)
    e = gerar(lid)
    DB.escalas.update_one({"id": e["id"]}, {"$set": {"status": "publicada"}})  # sem avisar corretores reais
    lc = DB.plantao_locais.find_one({"id": lid}, {"_id": 0})
    body = {k: lc.get(k) for k in ("nome", "endereco", "dias", "ativo", "prioridade", "qtd", "um_plantao_por_dia", "empreendimento_id")}
    body["periodos"] = [{**p, "vagas": 2} for p in lc["periodos"]]
    print("\nLocal TEST passa de 1 para 2 vagas:", requests.put(f"{BASE}/plantao-locais/{lid}", headers=H, json=body).status_code)
    cp = DB.escalas.find_one({"origem_id": e["id"], "status": "alteracao"}, {"_id": 0})
    CR["escalas"].append(cp["id"])
    tabela(cp["id"], "Cópia de alterações pendentes (preenchida automaticamente)", True, cp.get("conformidade"))
    pend = [x for x in requests.get(f"{BASE}/escalas-pendentes", headers=H).json() if x["origem_id"] == e["id"]]
    print("\nBanner:", f"Há alterações pendentes ({pend[0]['vagas_preenchidas']} vagas preenchidas) – Aplicar alterações", "pode_aplicar=", pend[0]["pode_aplicar"])
    notif = DB.notifications.find_one({"type": "escala.vagas_pendentes", "message": {"$regex": "TEST_BOT_1PARA2"}}, {"_id": 0, "title": 1, "message": 1})
    print("Aviso aos gestores:", notif)
    r = requests.post(f"{BASE}/escalas/{cp['id']}/aplicar", headers=H, json={"confirmar": True, "motivo": ""}); print("Aplicar:", r.status_code, r.text[:120])
    tabela(e["id"], "PUBLICADA depois de aplicar", True)
    t = asyncio.run(roleta(lid, INI.isoformat()))
    print(f"\nRoleta do Plantão TEST – {INI.isoformat()} 10:00 (manhã):", [x["nome"] for x in t["escalados"]] if t else None)
    if not t or len(t["escalados"]) != 2:
        ERROS.append("roleta sem 2 corretores")
    DB.plantoes.delete_many({"escala_id": e["id"]}); DB.escalas.delete_one({"id": e["id"]})
    # outro local com 2 vagas
    lid = local("UNIQUE_2", uni, 2, True)
    e = gerar(lid); tabela(e["id"], "Outro local (UNIQUE TEST) 2 vagas, um plantão por dia LIGADO – GERAR", True, e.get("conformidade"))
finally:
    eids = CR["escalas"] + [x["id"] for x in DB.escalas.find({"local_ids": {"$in": CR["locais"]}}, {"id": 1})]
    DB.plantoes.delete_many({"$or": [{"escala_id": {"$in": eids}}, {"local_id": {"$in": CR["locais"]}}]}); DB.escalas.delete_many({"id": {"$in": eids}})
    for c in ("escala_log", "escala_historico", "escala_snapshots"):
        DB[c].delete_many({"escala_id": {"$in": eids}})
    for c in ("notifications", "push_fila", "activities"):
        DB[c].delete_many({"$or": [{"title": {"$regex": "TEST_BOT_|TEST_UNIQUE_"}}, {"message": {"$regex": "TEST_BOT_|TEST_UNIQUE_"}}]})
    DB.plantao_locais.delete_many({"id": {"$in": CR["locais"]}})
    DB.audit.delete_many({"entity_id": {"$in": CR["locais"] + eids}})
    print("\nERROS:", ERROS or "nenhum", "\nlimpo:", len(set(eids)), "escalas e", len(CR["locais"]), "locais TEST")
