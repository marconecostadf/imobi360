# Corretor altera SOMENTE o nome do lead recebido, no dia (Brasília) em que o lead foi atribuído a ele. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/nome_lead_dia_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timezone
import server, core, tenant, lead_auditoria as la, routes_leads as rl, routes_leads_edit as re_  # noqa: F401
from fastapi import HTTPException
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


CARLA = {"id": "u1", "name": "Carla", "role": "CORRETOR", "permissions": ["leads.ver"]}
PEDRO = {"id": "u2", "name": "Pedro", "role": "CORRETOR", "permissions": ["leads.ver"]}
ADM = {"id": "adm", "name": "Admin", "role": "ADMIN", "permissions": ["auditoria.ver", "leads.gerenciar"]}
# "agora" fixo: 28/12 22:30 em Brasília = 29/12 01:30 UTC (o dia tem de ser o de Brasília, não o UTC)
re_.now = lambda: datetime(2026, 12, 29, 1, 30, tzinfo=timezone.utc)


async def erro(c):
    try:
        await c
    except HTTPException as e:
        return e.status_code, e.detail
    return None


async def main():
    base = {"telefone": "61999998888", "email": "", "produto": {"id": "p1", "nome": "Botânico"}, "corretor_id": "u1", "corretor_nome": "Carla", "status": "atribuido", "historico": [],
            "timer": {"inicio": "2026-12-28T11:00:00+00:00", "prazo_s": 3600, "atendido_em": None}}
    await db.leads.insert_many([
        {**base, "id": "hoje", "nome": "JOAO", "atribuido_em": "2026-12-28T11:00:00+00:00", "created_at": "2026-12-01T11:00:00+00:00"},  # criado antes, recebido hoje
        {**base, "id": "ontem", "nome": "ANA", "atribuido_em": "2026-12-28T02:30:00+00:00", "created_at": "2026-12-28T02:00:00+00:00"},  # 27/12 23:30 em Brasília
        {**base, "id": "semdata", "nome": "LIA"},
        {**base, "id": "proprio", "nome": "RUI", "proprio": True, "created_at": "2026-12-29T01:00:00+00:00"}])
    d = await rl.lead_detail("hoje", CARLA)
    chk("ficha mostra o botão no dia", d["pode_editar_nome"] is True)
    chk("ficha não mostra no dia seguinte", (await rl.lead_detail("ontem", CARLA))["pode_editar_nome"] is False)
    i = await re_.info_edicao("hoje", CARLA)
    chk("tela abre só com o nome", i == {"lead": {"id": "hoje", "nome": "JOAO"}, "so_nome": True}, i)
    r = await re_.editar("hoje", re_.EditIn(nome=" joão da silva "), CARLA)
    ld = await db.leads.find_one({"id": "hoje"})
    chk("nome alterado", r["alterados"] == ["nome"] and ld["nome"] == "JOÃO DA SILVA", ld["nome"])
    chk("histórico guarda de → para", "Nome: JOAO → JOÃO DA SILVA (por Carla" in ld["historico"][-1]["descricao"], ld["historico"])
    chk("cronômetro continua correndo", ld["timer"]["atendido_em"] is None)
    for k, v in {"telefone": "61911112222", "email": "a@b.com", "tipo_imovel": "CASA", "origem": "X", "status": "perdido"}.items():
        e = await erro(re_.editar("hoje", re_.EditIn(**{"nome": "OUTRO", k: v}), CARLA))
        chk(f"não altera {k}", e and e[0] == 403, e)
    chk("nada mudou nas recusas", (await db.leads.find_one({"id": "hoje"}))["nome"] == "JOÃO DA SILVA")
    e = await erro(re_.editar("hoje", re_.EditIn(nome="  "), CARLA))
    chk("nome vazio recusado", e and e[0] == 400, e)
    for x in ("ontem", "semdata"):
        e = await erro(re_.editar(x, re_.EditIn(nome="OUTRO"), CARLA))
        chk(f"{x}: bloqueado com explicação", e and e[0] == 403 and "no dia" in e[1], e)
    for x in ("hoje", "ontem"):
        e = await erro(re_.editar(x, re_.EditIn(produto_id="p2"), CARLA))
        chk(f"{x}: só o produto continua bloqueado como antes", e == (403, "Você não pode alterar este lead"), e)
    e = await erro(re_.editar("hoje", re_.EditIn(nome="OUTRO"), PEDRO))
    chk("outro corretor não altera", e and e[0] == 403, e)
    e = await erro(re_.solicitar("hoje", re_.PedidoTelIn(telefone="61911112222", motivo="x"), CARLA))
    chk("pedido de telefone continua só para lead próprio", e and e[0] == 403, e)
    r = await re_.editar("proprio", re_.EditIn(nome="RUI B", email="rui@b.com"), CARLA)
    chk("lead próprio segue com a edição completa", set(r["alterados"]) == {"nome", "email"}, r)
    r = await re_.editar("ontem", re_.EditIn(nome="ANA B", tipo_imovel="CASA"), ADM)
    chk("gestor altera em qualquer dia", set(r["alterados"]) == {"nome", "tipo_imovel"}, r)
    la.limite = lambda: "2026-01-01"
    r = await la.auditoria_leads(q=None, tipo="edicao", lead_id="hoje", user=ADM)
    chk("alteração do nome aparece no filtro de edição em Atividades", any(x["descricao"].startswith("Nome:") for x in r), r)
    print("OK", len(OK))
    [print("FALHOU", f) for f in FAIL]
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
