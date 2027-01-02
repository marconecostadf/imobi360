# Alterar andamento do lead: autor até 24 h, gerência a qualquer momento; cadência volta e reaplica. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/andamento_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import timedelta
import server, core, tenant, andamento as A, cadencia as C, routes_leads as rl, routes_meucrm as M, routes_crm, fu_efetividade as F  # noqa: F401
from fastapi import HTTPException
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


async def mudo(*a, **k):
    pass
for m in (C, core, rl, M, routes_crm):
    if hasattr(m, "notify"):
        m.notify = mudo


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver", "agenda.ver"]}
PEDRO = {"id": "u2", "name": "Pedro", "role": "CORRETOR", "permissions": ["leads.ver"]}
GER = {"id": "g1", "name": "Gerente", "role": "GERENTE", "permissions": ["leads.ver", "leads.gerenciar", "agenda.ver"]}


async def erro(c):
    try:
        await c
    except HTTPException as e:
        return e.status_code
    return None


def alt(tipo, rid, user=CARLA, lid="L", **k):
    return A.alterar(lid, tipo, rid, A.AlterarIn(**k), user)


async def ler(lid="L"):
    return await db.leads.find_one({"id": lid}, {"_id": 0})


async def regs(user=CARLA, lid="L"):
    return await A.listar(lid, user)


async def main():
    await db.users.insert_many([{"id": "u1", "name": "Carla", "role": "CORRETOR", "active": True, "superior_id": "g1"}, {"id": "u2", "name": "Pedro", "role": "CORRETOR", "active": True, "superior_id": "g1"},
                                {"id": "g1", "name": "Gerente", "role": "GERENTE", "active": True}])
    base = {"nome": "ANA", "telefone": "61999998888", "produto": {"id": "p1", "nome": "Botânico"}, "corretor_id": "u1", "corretor_nome": "Carla", "status": "atribuido", "crm_etapa": "novo",
            "encerrado": None, "created_at": core.iso(), "historico": [], "timer": {"inicio": core.iso(), "prazo_s": 3600, "atendido_em": None}}
    velho = (core.now() - timedelta(hours=25)).isoformat()
    await db.leads.insert_many([{**base, "id": "L", "observacoes": [
        {"id": "o1", "data": core.iso(), "autor_id": "u1", "autor": "Carla", "texto": "quer 2 quartos"},
        {"id": "o2", "data": velho, "autor_id": "u1", "autor": "Carla", "texto": "antiga"},
        {"id": "o3", "data": core.iso(), "autor_id": "g1", "autor": "Gerente", "texto": "do gerente"}]}, {**base, "id": "X", "corretor_id": "u9"}])
    # observação
    d = await rl.lead_detail("L", CARLA)
    chk("marca o que o corretor pode alterar", [o["pode_alterar"] for o in d["observacoes"]] == [True, False, False], d["observacoes"])
    chk("gerente pode tudo", all(o["pode_alterar"] for o in (await rl.lead_detail("L", GER))["observacoes"]))
    await alt("observacao", "o1", texto="quer 3 quartos")
    l = await ler()
    chk("observação alterada e no histórico", l["observacoes"][0]["texto"] == "quer 3 quartos" and "quer 2 quartos" in l["historico"][-1]["descricao"] and l["historico"][-1]["usuario"] == "Carla", l["historico"])
    chk("após 24 h o corretor não altera", await erro(alt("observacao", "o2", texto="x")) == 403)
    chk("registro de outro não altera", await erro(alt("observacao", "o3", texto="x")) == 403)
    chk("lead de outro corretor não aparece", await erro(alt("observacao", "o1", PEDRO, texto="x")) == 404)
    chk("vazia não", await erro(alt("observacao", "o1", texto=" ")) == 400)
    chk("gerente altera a antiga", await erro(alt("observacao", "o2", GER, texto="corrigida")) is None and (await ler())["observacoes"][1]["texto"] == "corrigida")
    # contato do kanban
    await M.registrar_contato("L", M.ContatoIn(canal="ligacao", resultado="conversou", texto="ok"), CARLA)
    ct = (await F.contatos_lead("L", CARLA))[0]
    await alt("contato", ct["id"], canal="whatsapp", resultado="nao_atendeu", texto="sem retorno")
    x = await db.fu_contatos.find_one({"id": ct["id"]})
    lc = (await ler())["contatos"][-1]
    chk("contato alterado nos dois lugares", ct["pode_alterar"] and x["canal"] == "whatsapp" and x["efetivo"] is False and lc["resultado"] == "nao_atendeu" and lc["texto"] == "sem retorno", (x, lc))
    await db.fu_contatos.update_one({"id": ct["id"]}, {"$set": {"em": velho}})
    chk("contato velho: corretor não, gerente sim", await erro(alt("contato", ct["id"], canal="ligacao", resultado="conversou")) == 403 and await erro(alt("contato", ct["id"], GER, canal="ligacao", resultado="conversou")) is None)
    # cadência: não atendeu -> atendeu
    await C.acao("L", C.AcaoIn(acao="iniciar"), CARLA)
    n0 = len((await ler())["contatos"])
    await C.acao("L", C.AcaoIn(acao="ligou", resultado="nao_atendeu"), CARLA)
    r = (await regs())[0]
    chk("registro da cadência listado", r["descricao"] == "Ligou, não atendeu" and r["pode_alterar"] and not r["so_texto"], r)
    await alt("cadencia", r["id"], resultado="atendeu")
    l = await ler()
    chk("volta para a ligação, sem espera do WhatsApp", l["cadencia"]["etapa"] == "ligar" and not l["cadencia"]["wpp_libera"] and len(l["contatos"]) == n0 + 1, l["cadencia"])
    await alt("cadencia", r["id"], resultado="nao_atendeu")
    l = await ler()
    chk("e de novo para não atendeu", l["cadencia"]["etapa"] == "wpp_espera" and len(l["contatos"]) == n0 + 1)
    # sem resposta por engano: desfaz e volta ao dia 1
    await C.acao("L", C.AcaoIn(acao="semresp"), CARLA)
    rs = await regs()
    chk("dia 2", (await ler())["cadencia"]["dia"] == 2 and rs[1]["so_texto"])
    await alt("cadencia", rs[1]["id"], resultado="atendeu")
    l = await ler()
    chk("registro com outro depois: só o texto muda", l["cadencia"]["dia"] == 2 and (await regs())[1]["resultado"] == "atendeu", l["cadencia"])
    chk("não desfaz o do meio", await erro(alt("cadencia", rs[1]["id"], desfazer=True)) == 400)
    await alt("cadencia", rs[0]["id"], desfazer=True)
    l = await ler()
    chk("desfeito volta ao dia 1", l["cadencia"]["dia"] == 1 and l["cadencia"]["etapa"] == "wpp_espera", l["cadencia"])
    chk("desfeito não altera de novo", await erro(alt("cadencia", rs[0]["id"], desfazer=True)) == 404)
    # respondeu "não tenho interesse" por engano -> pediu para ligar
    await C.acao("L", C.AcaoIn(acao="respondeu", resposta="r_nao"), CARLA)
    chk("perdido", (await ler())["status"] == "perdido")
    r = (await regs())[0]
    antes = await ler()
    ontem = (core.now() - timedelta(days=1)).isoformat()
    chk("data passada recusada sem mexer no lead", await erro(alt("cadencia", r["id"], resposta="r_liga", quando=ontem)) == 400 and {k: (await ler()).get(k) for k in A.CAMPOS} == {k: antes.get(k) for k in A.CAMPOS})
    await alt("cadencia", r["id"], resposta="r_liga", quando=(core.now() + timedelta(days=1)).isoformat())
    l = await ler()
    ag = await db.agenda.find_one({"lead_id": "L"})
    chk("deixa de ser perdido e agenda o retorno", l["status"] == "agendado" and not l.get("motivo_perda") and l["cadencia"]["status"] == "resp" and ag["tipo"] == "retorno", l)
    await alt("cadencia", r["id"], desfazer=True)
    l = await ler()
    chk("desfazer cancela o retorno e devolve à cadência", (await db.agenda.find_one({"lead_id": "L"}))["status"] == "cancelado" and l["cadencia"]["ativo"] and l["status"] == "em_atendimento", (l["status"], l["cadencia"]))
    # depois de 24 h: só o gerente; lead com outro corretor: cadência não mexe
    await C.acao("L", C.AcaoIn(acao="wpp"), CARLA)
    r = (await regs())[0]
    await db.cadencia_regs.update_one({"id": r["id"]}, {"$set": {"em": velho}})
    chk("cadência após 24 h: corretor não", await erro(alt("cadencia", r["id"], desfazer=True)) == 403)
    await db.cadencia_regs.update_one({"id": r["id"]}, {"$set": {"em": r["em"]}})
    await db.leads.update_one({"id": "L"}, {"$set": {"corretor_id": "u2", "corretor_nome": "Pedro", "anterior_ate": core.iso()}})
    chk("lead transferido não desfaz", await erro(alt("cadencia", r["id"], GER, desfazer=True)) == 400)
    lp = await regs(PEDRO)
    chk("novo corretor não altera nem vê quem registrou", not any(i["pode_alterar"] for i in lp) and "Carla" not in str(lp), lp)
    # objeção
    await C.registrar_objecao("L", C.ObjecaoIn(objecao=0, leitura=0), PEDRO)
    o = next(i for i in await regs(PEDRO) if i["tipo"] == "objecao")
    await alt("objecao", o["id"], PEDRO, objecao=1, leitura=0)
    l = await ler()
    chk("objeção alterada", l["objecoes"][0]["objecao"] != o["objecao"] and "Andamento alterado (objeção" in l["historico"][-1]["descricao"])
    await alt("objecao", o["id"], PEDRO, desfazer=True)
    chk("objeção desfeita", not (await ler())["objecoes"])


asyncio.run(main())
print(f"{len(OK)} ok, {len(FAIL)} falha(s)")
for f in FAIL:
    print("FALHOU", f)
sys.exit(1 if FAIL else 0)
