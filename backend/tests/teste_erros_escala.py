# Teste: leitura tolerante de dados antigos + mensagens claras + erro inesperado com código + log. Dados TESTE_ERR, apagados no fim.
import copy, os, uuid
import requests
from pymongo import MongoClient

B = "http://localhost:8001/api"
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
BOT = D.plantao_locais.find_one({"nome": "BOTANICO"}, {"_id": 0})
locs, eids, falhas, cods = [], [], [], []


def ok(c, m):
    print(("OK    " if c else "FALHA ") + m)
    c or falhas.append(m)


def local(nome, **mut):
    lc = copy.deepcopy(BOT)
    lc.update(id=str(uuid.uuid4()), nome=f"TESTE_ERR {nome}", imobiliaria_id="luh", **mut)
    D.plantao_locais.insert_one(dict(lc))
    locs.append(lc["id"])
    return lc


def gerar(lc, ini="2026-12-01", fim="2026-12-31"):
    r = s.post(f"{B}/escalas/gerar", json={"nome": lc["nome"], "inicio": ini, "fim": fim, "local_ids": [lc["id"]]})
    if r.status_code == 200:
        eids.append(r.json()["id"])
    return r


try:
    base = gerar(local("base"))
    ok(base.status_code == 200, "Botânico (cópia) gera normal")
    n_ok = len(base.json()["plantoes"])
    ruim = local("prioridade 1.5", prioridade="1.5")
    r = s.get(f"{B}/escalas/{eids[0]}/validar")
    ok(r.status_code == 200, f"VALIDAR de outra escala não quebra com local de prioridade inválida ({r.status_code})")
    ok(s.get(f"{B}/plantao-locais").status_code == 200, "lista de locais não quebra")
    D.escalas.delete_many({"id": {"$in": eids}}); D.plantoes.delete_many({"escala_id": {"$in": eids}})
    r = gerar(ruim)
    ok(r.status_code == 200 and len(r.json()["plantoes"]) == n_ok, f"gera com prioridade '1.5' (mesmo nº de plantões: {len(r.json().get('plantoes', []))})")
    ok(any("Prioridade do local TESTE_ERR prioridade 1.5 inválida" in a["mensagem"] for a in r.json()["avisos"]), "aviso claro de prioridade inválida")
    D.escalas.delete_many({"id": {"$in": eids}}); D.plantoes.delete_many({"escala_id": {"$in": eids}})
    r = gerar(local("qtd ruim", qtd={"1": 3, "2": "x"}))
    ok(r.status_code == 200 and any("Quantidade por dia" in a["mensagem"] for a in r.json()["avisos"]), f"gera com quantidade malformada + aviso ({r.status_code})")
    D.escalas.delete_many({"id": {"$in": eids}}); D.plantoes.delete_many({"escala_id": {"$in": eids}})
    sem = local("sem horario", periodos=[{**BOT["periodos"][0], "id": str(uuid.uuid4()), "nome": "Tarde", "inicio": "", "fim": ""}])
    r = s.post(f"{B}/escalas/gerar", json={"nome": "x", "inicio": "2026-12-20", "fim": "2026-12-10", "local_ids": [sem["id"]],
                                          "regras": [{"tipo": "periodo", "corretor_id": "nao-participa"}]})
    d = r.json()["detail"]
    print("     ", d["message"]); [print("      -", p["o_que"], "|", p["onde"], "|", p["como"]) for p in d["problemas"]]
    ok(r.status_code == 400 and d["code"] == "escala_problemas" and len(d["problemas"]) == 3 and d["codigo"].startswith("ESC-"), "lista TODOS os problemas de uma vez")
    ok(any("o turno 'Tarde' está sem horário cadastrado" in p["o_que"] and p.get("link") for p in d["problemas"]), "mensagem do exemplo do turno sem horário + botão Abrir")
    cods.append(d["codigo"])
    quebra = local("quebrado", periodos=["isto não é um turno"])
    r = gerar(quebra)
    d = r.json().get("detail", {})
    print("     ", r.status_code, d.get("message"), "| técnico:", d.get("tecnico"))
    ok(r.status_code == 500 and d.get("code") == "erro_inesperado" and "Código: ESC-" in d.get("message", "") and "TESTE_ERR quebrado" in d["message"] and d.get("tecnico"), "erro inesperado: mensagem com ação, local e código; técnico para o Admin")
    cods.append(d.get("codigo"))
    log = s.get(f"{B}/escala/erros", params={"local": "TESTE_ERR"}).json()
    x = next((x for x in log if x["codigo"] == d.get("codigo")), {})
    ok(x.get("acao") == "gerar" and x.get("usuario") and "Traceback" in x.get("detalhe", ""), "log com data/hora, usuário, local, ação, mensagem, código e rastreamento")
    ok(len(s.get(f"{B}/escala/erros", params={"acao": "gerar", "local": "TESTE_ERR"}).json()) >= 2, "filtros por local e ação")
    ok(D.notifications.find_one({"title": "Erro inesperado na escala", "message": {"$regex": d.get("codigo") or "-"}}) is not None, "Administrador avisado no painel")
finally:
    D.plantoes.delete_many({"escala_id": {"$in": eids}}); D.escala_log.delete_many({"escala_id": {"$in": eids}})
    D.escala_snapshots.delete_many({"escala_id": {"$in": eids}}); D.escalas.delete_many({"$or": [{"id": {"$in": eids}}, {"local_ids": {"$in": locs}}]})
    D.plantao_locais.delete_many({"id": {"$in": locs}})
    a = D.escala_erros.delete_many({"local": {"$regex": "TESTE_ERR"}}).deleted_count + D.escala_erros.delete_many({"codigo": {"$in": [c for c in cods if c]}}).deleted_count
    n = D.notifications.delete_many({"title": "Erro inesperado na escala", "message": {"$regex": "TESTE_ERR"}}).deleted_count
    print(f"limpeza: {len(locs)} locais, {len(eids)} escalas, {a} registros do log, {n} avisos")
print("FALHAS:", falhas)
