# Diagnóstico: reproduz as ações da escala com um clone de TESTE do BOTANICO (mesma configuração) e variações. Apaga tudo no fim.
import copy, os, sys, uuid
import requests
from pymongo import MongoClient

B = "http://localhost:8001/api"
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
BOT = D.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
print("BOTANICO:", {k: BOT.get(k) for k in ("tipo", "dias", "periodos", "prioridade", "qtd", "um_plantao_por_dia", "empreendimento_id")})
locs, eids, erros = [], [], []


def chamar(rot, metodo, url, **kw):
    r = getattr(s, metodo)(B + url, **kw)
    st = "ERRO 500" if r.status_code >= 500 else r.status_code
    if r.status_code >= 500 or (r.status_code >= 400 and len(sys.argv) > 1):
        erros.append((rot, url, r.status_code, r.text[:200]))
    print(f"   {rot:28} {metodo.upper():6} {url[:48]:48} -> {st} {'' if r.status_code < 400 else r.text[:160]}")
    return r


def variante(nome, mut, ini="2026-12-01", fim="2026-12-31"):
    lc = copy.deepcopy(BOT)
    lc.update(id=str(uuid.uuid4()), nome=f"TESTE_DIAG {nome}", imobiliaria_id="luh")
    for p in lc["periodos"]:
        p["id"] = str(uuid.uuid4())
    limpar()
    mut(lc)
    D.plantao_locais.insert_one(dict(lc))
    locs.append(lc["id"])
    print(f"\n== {nome}: periodos={lc['periodos']} qtd={lc.get('qtd')} um_por_dia={lc.get('um_plantao_por_dia')}")
    r = chamar(nome, "post", "/escalas/gerar", json={"nome": f"TESTE_DIAG {nome}", "inicio": ini, "fim": fim, "local_ids": [lc["id"]]})
    if r.status_code != 200:
        return
    e = r.json()
    eids.append(e["id"])
    chamar(nome, "get", f"/escalas/{e['id']}")
    chamar(nome, "get", f"/escalas/{e['id']}/validar")
    chamar(nome, "post", f"/escalas/{e['id']}/completar", json={})
    chamar(nome, "post", "/escalas/gerar", json={"escala_id": e["id"], "nome": e["nome"], "inicio": ini, "fim": fim, "local_ids": [lc["id"]]})
    chamar(nome, "post", "/escalas/gerar", json={"escala_id": e["id"], "nome": e["nome"], "inicio": ini, "fim": fim, "local_ids": [lc["id"]], "dias": ["2026-12-05"]})
    chamar(nome, "post", f"/escalas/{e['id']}/inverter", json={"data": "2026-12-05", "local_id": lc["id"]})
    chamar(nome, "put", f"/escalas/{e['id']}/config", json={"nome": e["nome"], "inicio": ini, "fim": fim, "local_ids": [lc["id"]]})
    chamar(nome, "get", f"/escalas/{e['id']}/verificacao")


def limpar():
    D.plantoes.delete_many({"escala_id": {"$in": eids}})
    D.escala_log.delete_many({"escala_id": {"$in": eids}})
    D.escala_snapshots.delete_many({"escala_id": {"$in": eids}})
    D.escalas.delete_many({"$or": [{"id": {"$in": eids}}, {"local_ids": {"$in": locs}}]})
    D.plantao_locais.delete_many({"id": {"$in": locs}})


try:
    variante("BOT igual", lambda lc: None)
    variante("BOT um por dia", lambda lc: lc.update(um_plantao_por_dia=True))
    variante("BOT turno outro", lambda lc: [p.update(turno="outro") for p in lc["periodos"]])
    variante("BOT qtd por dia (formato da tela)", lambda lc: lc.update(qtd={"6": {lc["periodos"][0]["id"]: 3}, "1": {lc["periodos"][0]["id"]: 0}}))
    variante("BOT prioridade 1.5", lambda lc: lc.update(prioridade="1.5"))
    variante("BOT prioridade texto num", lambda lc: lc.update(prioridade="2"))
    variante("BOT sem vagas", lambda lc: [p.pop("vagas", None) for p in lc["periodos"]])
    variante("BOT vagas texto", lambda lc: [p.update(vagas="2") for p in lc["periodos"]])
    variante("BOT vagas 0", lambda lc: [p.update(vagas=0) for p in lc["periodos"]])
    variante("BOT sem dias", lambda lc: lc.update(dias=[]))
    variante("BOT sem prioridade", lambda lc: lc.update(prioridade=None))
    variante("BOT prioridade texto", lambda lc: lc.update(prioridade="alta"))
    variante("BOT periodo sem horario", lambda lc: [p.update(inicio="", fim="") for p in lc["periodos"]])
    variante("BOT sem periodos", lambda lc: lc.update(periodos=[]))
    variante("BOT 2 periodos M/T", lambda lc: lc.update(periodos=[{"id": str(uuid.uuid4()), "nome": "Manhã", "inicio": "09:00", "fim": "13:00", "vagas": 2}, {"id": str(uuid.uuid4()), "nome": "Tarde", "inicio": "13:00", "fim": "18:00", "vagas": 2}]))
    variante("BOT dias texto", lambda lc: lc.update(dias=["1", "2", "3"]))
    variante("BOT inativo", lambda lc: lc.update(ativo=False))
    variante("BOT empreendimento inexistente", lambda lc: lc.update(empreendimento_id="nao-existe"))
finally:
    limpar()
    print(f"\nlimpeza: {len(eids)} escalas, {len(locs)} locais TESTE_DIAG")
print("\nERROS:", *erros, sep="\n ")
