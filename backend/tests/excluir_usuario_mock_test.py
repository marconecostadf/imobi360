# Teste de excluir usuário pelo gerente, sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/excluir_usuario_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from fastapi import HTTPException
import server, core, tenant, excluir_usuario as ex, routes_users, contas_vinculadas
tenant.definir("luh")
db = core.db
OK, FAIL, AV = [], [], []
async def aviso(*a, **k): AV.append((a, k))
ex.notify = aviso
def chk(n, c, i=""): (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))
async def erro(co):
    try: await co
    except HTTPException as e: return e.status_code
    return None
def lead(i, st, cid="c1", **k):
    return {"id": i, "nome": f"Lead {i}", "produto": {"id": "p", "nome": "P"}, "corretor_id": cid, "corretor_nome": "Carla Souza", "status": st, "encerrado": None, "historico": [], "timer": {"atendido_em": None if st == "atribuido" else core.iso(), "vencido_em": None}, **k}
async def main():
    U = lambda i, n, r, s=None, **k: {"id": i, "name": n, "role": r, "superior_id": s, "active": True, "email": f"{i}@x.com", "phone": "61999990000" if i == "c1" else "", "cpf": "52998224725" if i == "c1" else "", "creci": "C1" if i == "c1" else "", "password_hash": "h", **k}
    await db.users.insert_many([U("adm", "Adm", "ADMIN"), U("g1", "Gil", "GERENTE"), U("g2", "Gal", "GERENTE"), U("s1", "Sup", "SUPERVISOR", "g1"), U("c1", "Carla Souza", "CORRETOR", "s1"),
                                U("c2", "Beto Lima", "CORRETOR", "s1"), U("c3", "Outro", "CORRETOR", "g2")])
    g1 = {**await db.users.find_one({"id": "g1"}, {"_id": 0}), "permissions": core.DEFAULT_ROLE_PERMS["GERENTE"]}
    adm = {**await db.users.find_one({"id": "adm"}, {"_id": 0}), "permissions": core.ALL}
    chk("permissão: gerente e adm sim; supervisor, diretor e corretor não", [("usuarios.excluir" in core.DEFAULT_ROLE_PERMS[r]) for r in ("GERENTE", "GERENTE_ADM", "ADMIN", "SUPERVISOR", "DIRETOR", "CORRETOR", "SDR")] == [True] * 3 + [False] * 4)
    await db.leads.insert_many([lead("L1", "em_atendimento", proprio=True), lead("L2", "atribuido"), lead("L3", "perdido", encerrado={"corretor_id": "c1"}), lead("L4", "em_atendimento", "c2")])
    await db.people.insert_one({"id": "P1", "owner_id": "c1", "nome": "Cli"})
    await db.propostas.insert_one({"id": "V1", "corretor_id": "c1"})
    await db.agenda.insert_many([{"id": "A1", "corretor_id": "c1", "status": "agendado", "inicio": "2999-01-01"}, {"id": "A0", "corretor_id": "c1", "status": "realizado", "inicio": "2020-01-01"}])
    await db.escalas.insert_one({"id": "E", "status": "rascunho", "participantes": ["c1", "c2"]})
    pl = {"escala_id": "E", "local_id": "X", "local_nome": "Loc", "periodo_id": "m", "periodo_nome": "Manhã", "inicio": "08:00", "fim": "12:00", "corretor_id": "c1", "corretor_nome": "Carla Souza", "status": "escalado"}
    await db.plantoes.insert_many([{**pl, "id": "F", "data": "2999-01-01"}, {**pl, "id": "V", "data": "2020-01-01"}])
    await db.roletas.insert_one({"id": "R", "pos": 2, "atual": {"user_id": "c1"}, "membros": [{"user_id": "c1"}, {"user_id": "c2"}, {"user_id": "z"}]})
    await db.sessions.insert_one({"id": "S", "user_id": "c1", "revoked": False})
    chk("não exclui a si mesmo", await erro(ex.previa("g1", g1)) == 400)
    chk("não exclui de outra equipe", await erro(ex.previa("c3", g1)) == 403)
    chk("não exclui outro gerente nem o adm", await erro(ex.previa("g2", g1)) == 403 and await erro(ex.previa("adm", g1)) == 403)
    p = await ex.previa("c1", g1)
    chk("prévia conta o que está em aberto", (p["contagem"]["leads"], p["contagem"]["clientes"], p["contagem"]["agendamentos"], p["contagem"]["plantoes"]) == (2, 1, 1, 1), p)
    chk("destinos só da equipe do gerente", {d["id"] for d in p["destinos"]} == {"g1", "s1", "c2"}, p["destinos"])
    chk("exige quem assume", await erro(ex.excluir("c1", ex.ExcluirIn(), g1)) == 400)
    chk("recusa destino de fora", await erro(ex.excluir("c1", ex.ExcluirIn(destino_id="c3"), g1)) == 400)
    chk("recusas não mexem no usuário", (await db.users.find_one({"id": "c1"}))["active"] is True)
    await ex.excluir("c1", ex.ExcluirIn(destino_id="c2"), g1)
    l = {x["id"]: x async for x in db.leads.find({}, {"_id": 0})}
    chk("leads abertos passam; perdido fica", [l[i]["corretor_id"] for i in ("L1", "L2", "L3")] == ["c2", "c2", "c1"], l)
    chk("em atendimento mantém a etapa; cronômetro recomeça nos dois", l["L1"]["status"] == "em_atendimento" and not l["L1"]["timer"]["atendido_em"] and l["L1"]["timer"].get("prazo_s") and l["L2"]["status"] == "atribuido" and l["L2"]["timer"].get("prazo_s"), l)
    chk("um aviso só, sem o nome de quem saiu", len(AV) == 1 and "2 leads" in AV[0][0][2] and "Carla" not in str(AV), AV)
    import json
    from origem_lead import mascarar
    chk("quem recebe não vê a origem no lead", "Carla" not in json.dumps(mascarar(dict(l["L1"]), {"id": "c2", "name": "Beto Lima", "role": "CORRETOR"})), l["L1"])
    chk("cliente e agenda futura passam; passada fica", (await db.people.find_one({"id": "P1"}))["owner_id"] == "c2" and (await db.agenda.find_one({"id": "A1"}))["corretor_id"] == "c2" and (await db.agenda.find_one({"id": "A0"}))["corretor_id"] == "c1")
    chk("venda continua com o nome dele", (await db.propostas.find_one({"id": "V1"}))["corretor_id"] == "c1")
    chk("plantão futuro vago; passado fica", (await db.plantoes.find_one({"id": "F"}))["corretor_id"] is None and (await db.plantoes.find_one({"id": "V"}))["corretor_id"] == "c1")
    r = await db.roletas.find_one({"id": "R"})
    chk("saiu da roleta e a vez não pula ninguém", [m["user_id"] for m in r["membros"]] == ["c2", "z"] and r["pos"] == 1 and r["atual"] is None, r)
    u = await db.users.find_one({"id": "c1"})
    chk("sem acesso e sessão encerrada", u["excluido"] and not u["active"] and (await db.sessions.find_one({"id": "S"}))["revoked"], u)
    chk("some das listas", "c1" not in {x["id"] for x in await routes_users.list_users(g1)} and "c1" not in {x["id"] for x in await routes_users.user_options(None, g1)})
    chk("e-mail e CPF livres para novo cadastro", not await db.users.find_one({"email": "c1@x.com"}) and await contas_vinculadas.avaliar("52998224725", "61999990000", "c1@x.com", "CORRETOR") == (None, None))
    chk("não exclui duas vezes", await erro(ex.excluir("c1", ex.ExcluirIn(), g1)) == 404)
    await db.leads.delete_many({"id": "L4"}); await db.leads.update_many({}, {"$set": {"corretor_id": "c2"}})
    await ex.excluir("s1", ex.ExcluirIn(), g1)
    chk("supervisor excluído: equipe sobe para o gerente", (await db.users.find_one({"id": "c2"}))["superior_id"] == "g1")
    chk("adm exclui gerente; gerente adm não exclui gerente adm", await erro(ex.previa("g2", adm)) is None and await erro(ex.previa("adm", {**adm, "id": "ga", "perfil": "GERENTE_ADM"})) == 403)
    chk("auditoria", await db.audit.count_documents({"action": "usuario.excluido"}) == 2)
    print("OK", len(OK)); [print("FALHOU", f) for f in FAIL]; sys.exit(bool(FAIL))
asyncio.run(main())
