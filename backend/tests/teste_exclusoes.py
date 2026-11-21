# Teste da rodada "Datas e períodos de exclusão" — dados fictícios (TEST_EXCL), apagados no fim.
import os, sys
import requests
from pymongo import MongoClient

BASE = "http://localhost:8001/api"
MDB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{BASE}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
U = [u for u in (MDB.users.find_one({"email": f"teste.{k}@luhimoveis.com.br"}) for k in ("ana", "bruno", "carla")) if u]
assert len(U) == 3, "rode scripts/seed_teste_escala.py antes"
ids = [u["id"] for u in U]
locs, eids, falhas = [], [], []
ok = lambda c, m: print(("OK   " if c else "FALHA ") + m) or (c or falhas.append(m))
INI, FIM = "2026-12-01", "2026-12-31"
try:
    L = s.post(f"{BASE}/plantao-locais", json={"nome": "TEST_EXCL Stand", "tipo": "avulso", "dias": [0, 1, 2, 3, 4, 5, 6], "prioridade": 70,
                                                 "periodos": [{"nome": "Manhã", "inicio": "08:00", "fim": "12:00", "vagas": 1}, {"nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 1}]}).json()
    locs.append(L["id"])
    L = next(x for x in s.get(f"{BASE}/plantao-locais").json() if x["id"] == L["id"])
    M, T = L["periodos"][0]["id"], L["periodos"][1]["id"]
    for b in ({"modo": "data", "datas": ["2026-12-25"], "turno": "dia", "motivo": "Natal"},
              {"modo": "periodo", "inicio": "2026-12-26", "fim": "2026-12-31", "turno": "tarde", "motivo": "Stand fechado à tarde"},
              {"modo": "periodo", "inicio": INI, "fim": FIM, "dias": [1], "turno": "manha", "motivo": "Manutenção"}):
        r = s.post(f"{BASE}/plantao-locais/{L['id']}/exclusoes", json=b)
        ok(r.status_code == 200, f"incluir exclusão {b['motivo']} ({r.status_code})")
    xs = s.get(f"{BASE}/plantao-locais/{L['id']}/exclusoes").json()
    print("     ", [x["descricao"] for x in xs])
    e = s.post(f"{BASE}/escalas/gerar", json={"nome": "TEST_EXCL dez", "inicio": INI, "fim": FIM, "local_ids": [L["id"]], "participantes": ids}).json()
    print("     gerar:", str(e)[:300]) if "id" not in e else None
    eids.append(e["id"])
    from datetime import date
    def exc(d, pid):
        seg = date.fromisoformat(d).weekday() == 0
        return d == "2026-12-25" or (d >= "2026-12-26" and pid == T) or (seg and pid == M)
    ruins = [p for p in e["plantoes"] if exc(p["data"], p["periodo_id"])]
    ok(not ruins, f"gerador: nenhum plantão nos dias/turnos excluídos ({len(ruins)})")
    n_exc = sum(1 for d in range(1, 32) for pid in (M, T) if exc(f"2026-12-{d:02d}", pid))
    ok(len(e["exclusoes"]) == n_exc, f"células -x-x-x- na escala: {len(e['exclusoes'])} de {n_exc}")
    ok(len(e["plantoes"]) == 62 - n_exc and all(p["corretor_id"] for p in e["plantoes"]), f"demais vagas preenchidas ({len(e['plantoes'])})")
    cont = {}
    for p in e["plantoes"]:
        cont[p["corretor_id"]] = cont.get(p["corretor_id"], 0) + 1
    ok(max(cont.values()) - min(cont.values()) <= 1, f"equilíbrio só nas vagas reais {sorted(cont.values())}")
    r = s.post(f"{BASE}/escalas/{e['id']}/colocar", json={"corretor_id": ids[0], "celulas": [{"data": "2026-12-25", "local_id": L["id"], "periodo_id": M}]}).json()
    ok("sem plantão" in (r["resultados"][0].get("erro") or ""), f"arrastar p/ dia excluído bloqueado: {r['resultados'][0].get('erro')}")
    r = s.post(f"{BASE}/plantoes", json={"escala_id": e["id"], "data": "2026-12-25", "local_id": L["id"], "periodo_id": T, "corretor_id": ids[0], "confirmar": True, "confirmar_extra": True})
    ok(r.status_code == 400, f"incluir plantão em dia excluído bloqueado ({r.status_code})")
    MDB.plantoes.insert_one({"id": "TEST_EXCL_forcado", "escala_id": e["id"], "data": "2026-12-25", "local_id": L["id"], "local_nome": L["nome"], "periodo_id": M, "periodo_nome": "Manhã",
                             "inicio": "08:00", "fim": "12:00", "turno": "manha", "vaga": 0, "corretor_id": ids[0], "corretor_nome": U[0]["name"], "status": "escalado", "necessario": 0, "imobiliaria_id": "luh"})
    v = s.get(f"{BASE}/escalas/{e['id']}/validar").json()
    ok(any(x["tipo"] == "exclusao" for x in v["erros"]), "VALIDAR mostra ERRO para corretor em dia excluído")
    MDB.plantoes.delete_one({"id": "TEST_EXCL_forcado"})
    r = s.post(f"{BASE}/escalas/{e['id']}/publicar?confirmar=true", json={})
    ok(r.status_code == 200, f"publicar ({r.status_code} {r.text[:120]})")
    g = s.get(f"{BASE}/local-exclusoes/celulas", params={"inicio": INI, "fim": FIM, "local_id": L["id"]}).json()
    ok(len(g) == n_exc, f"Escala Geral: {len(g)} células -x-x-x-")
    pdf = s.get(f"{BASE}/escala/geral.pdf", params={"inicio": "2026-12-24", "fim": "2026-12-26", "local_id": L["id"]})
    ok(pdf.status_code == 200 and pdf.content[:4] == b"%PDF", "PDF gerado")
    import io, re
    try:
        from pypdf import PdfReader
        txt = "".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf.content)).pages)
        ok("-x-x-x-x-x-x-x-" in txt, "PDF com -x-x-x-x-x-x-x-")
    except ImportError:
        print("     (pypdf ausente: texto do PDF não conferido)")
    alvo = next(p for p in e["plantoes"] if p["data"] == "2026-12-10" and p["corretor_id"])
    n0 = MDB.notifications.count_documents({})
    r = s.post(f"{BASE}/plantao-locais/{L['id']}/exclusoes", json={"modo": "data", "datas": ["2026-12-10"], "turno": "dia", "motivo": "Evento"})
    ok(r.status_code == 409 and "Existem corretores escalados" in r.json()["detail"]["message"], f"aviso de corretores escalados: {r.json()['detail']['message'] if r.status_code == 409 else r.status_code}")
    r = s.post(f"{BASE}/plantao-locais/{L['id']}/exclusoes", json={"modo": "data", "datas": ["2026-12-10"], "turno": "dia", "motivo": "Evento", "confirmar": True})
    ok(r.status_code == 200 and r.json()["retirados"] == 2, f"confirmado: {r.json().get('retirados')} retirado(s)")
    xid = r.json()["id"]
    ok(not MDB.plantoes.find_one({"escala_id": e["id"], "data": "2026-12-10"}), "plantões de 10/12 retirados")
    nots = list(MDB.notifications.find({"title": "Plantão cancelado"}).sort("_id", -1).limit(5))
    ok(MDB.notifications.count_documents({}) > n0 and any("cancelado – motivo: Evento" in (n.get("message") or n.get("body") or n.get("msg") or "") for n in nots), "corretores notificados")
    ok(MDB.escala_log.find_one({"escala_id": e["id"], "descricao": {"$regex": "Exclusão de data"}}) is not None, "histórico da escala registrado")
    ok(any("Incluiu exclusão" in h["descricao"] for h in MDB.plantao_locais.find_one({"id": L["id"]}).get("historico", [])), "histórico do local registrado")
    r = s.delete(f"{BASE}/local-exclusoes/{xid}")
    ok(r.status_code == 200 and r.json()["vagas"] == 2, f"remover exclusão: {r.json().get('vagas')} vaga(s) em aberto")
    ok(MDB.plantoes.count_documents({"escala_id": e["id"], "data": "2026-12-10", "corretor_id": None}) == 2, "10/12 voltou como vaga em aberto")
    print("     alvo original era", alvo["corretor_nome"])
finally:
    eids += [x["id"] for x in MDB.escalas.find({"local_ids": {"$in": locs}}, {"id": 1})]
    MDB.plantoes.delete_many({"escala_id": {"$in": eids}})
    MDB.escala_log.delete_many({"escala_id": {"$in": eids}})
    MDB.escalas.delete_many({"id": {"$in": eids}})
    MDB.local_exclusoes.delete_many({"local_id": {"$in": locs}})
    MDB.plantao_locais.delete_many({"id": {"$in": locs}})
    r = MDB.notifications.delete_many({"user_id": {"$in": ids}, "$or": [{"message": {"$regex": "TEST_EXCL"}}, {"link": {"$regex": "|".join(eids) or "-"}}]})
    MDB.escala_snapshots.delete_many({"escala_id": {"$in": eids}})
    print("limpeza:", len(eids), "escalas,", len(locs), "local, notificações", r.deleted_count)
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
