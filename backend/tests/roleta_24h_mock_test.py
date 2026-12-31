# Roleta 24 horas: ligada, recebe o dia todo nos dias marcados; desligada, volta ao período guardado. Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/roleta_24h_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import datetime, timedelta
import server, core, tenant, routes_crm as rc, routes_sdr as rs  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


ADM = {"id": "adm", "name": "Adm", "role": "ADMIN", "superior_id": None, "active": True, "email": "a@x.com", "permissions": list(core.ALL)}
CARLA = {"id": "c1", "name": "Carla", "role": "CORRETOR", "superior_id": None, "active": True, "email": "c@x.com", "produto": {"modo": "todos", "itens": []}, "permissions": core.DEFAULT_ROLE_PERMS["CORRETOR"]}


def em(h, m, dia=5):  # 05/01/2099 = segunda-feira
    return datetime(2099, 1, dia, h, m, tzinfo=rs.TZ)


async def main():
    seg = {"dias": [1], "hora_ini": "08:00", "hora_fim": "20:00"}
    chk("sem o campo (roletas atuais): segue o período", rs.dentro_horario(seg, em(9, 0)) and not rs.dentro_horario(seg, em(3, 0)))
    chk("24h: 00:00, 03:00 e 23:59", all(rs.dentro_horario({**seg, "h24": True}, em(*x)) for x in ((0, 0), (3, 0), (23, 59))))
    chk("24h: dia desmarcado continua fora", not rs.dentro_horario({**seg, "h24": True}, em(9, 0, 6)))

    dia_todo = {"dias": list(range(7)), "hora_ini": "00:00", "hora_fim": "24:00"}
    chk("cronômetro 24h conta a virada do dia inteira", rc._trabalhado(em(23, 50), em(0, 20, 6), dia_todo) == 1800, rc._trabalhado(em(23, 50), em(0, 20, 6), dia_todo))
    tm = {"inicio": core.iso(em(23, 50)), "modo": "horario", "horario": dia_todo, "prazo_s": 3600}
    chk("cronômetro 24h não pausa às 23:59", rc.timer_info(tm, em(23, 59)) == (3060, False), rc.timer_info(tm, em(23, 59)))

    async def produtos():  # o banco simulado não ordena com collation
        return [{"id": "bot", "nome": "Botânico"}]
    rs.produtos = produtos
    await db.users.insert_many([dict(ADM), dict(CARLA)])
    fora = (core.now().astimezone(rs.TZ) + timedelta(hours=3))  # período que não inclui agora
    ini, fim = fora.strftime("%H:%M"), (fora + timedelta(minutes=1)).strftime("%H:%M")
    corpo = dict(nome="Botânico", produto_id="todos", membros=[{"user_id": "c1"}], dias=list(range(7)), hora_ini=ini, hora_fim=fim)
    rid = (await rs.criar_roleta(rs.RoletaIn(**corpo), user=ADM))["id"]
    await db.leads.insert_one({"id": "L", "nome": "Cliente", "origem": "Site", "status": "novo", "corretor_id": None, "oferta": None, "produto": {"id": "todos", "nome": "Todos"}, "created_at": core.iso(), "historico": []})
    r = await db.roletas.find_one({"id": rid}, {"_id": 0})
    m = await rs.enviar_para_roleta(await db.leads.find_one({"id": "L"}, {"_id": 0}), r)
    ld = await db.leads.find_one({"id": "L"})
    chk("fora do período: lead fica na fila", m is None and ld.get("roleta_fila") is True, ld)
    await rs.editar_roleta(rid, rs.RoletaIn(**corpo, h24=True), user=ADM)
    r, ld = await db.roletas.find_one({"id": rid}), await db.leads.find_one({"id": "L"})
    chk("ligar 24h: o lead da fila sai na hora para o corretor", (ld.get("oferta") or {}).get("corretor_id") == "c1", ld)
    chk("ligar 24h: guarda o período e registra no histórico", r["h24"] and r["hora_ini"] == ini and any("24 horas ligado" in h["descricao"] for h in r["historico"]), r["historico"])

    enviados = []
    async def entregar(uid, titulo, *a, **k):
        enviados.append(titulo)
        return {"ok": 1, "aparelhos": 1, "erros": []}
    core.entregar_push = entregar
    async def oferta(h24):  # corretora fora do horário de notificações
        await db.users.update_one({"id": "c1"}, {"$set": {"notif_horario": {"inicio": ini, "fim": fim}}})
        for c in (db.push_fila, db.notifications):
            await c.delete_many({})
        enviados.clear()
        await db.leads.update_one({"id": "L"}, {"$set": {"oferta": None, "corretor_id": None}})
        await db.roletas.update_one({"id": rid}, {"$set": {"h24": h24}})
        await rs.ofertar(await db.leads.find_one({"id": "L"}, {"_id": 0}), {"id": rid})
        await asyncio.sleep(0.1)
        await core.processar_fila_push()
        return (await db.push_fila.find_one({"event": "roleta.oferta"}))["status"], len(enviados)
    s = await oferta(True)
    chk("24h: aviso sai no celular fora do horário do corretor", s == ("entregue", 1), s)
    s = await oferta(False)
    chk("sem 24h: continua respeitando o horário do corretor", s == ("fora_horario", 0), s)
    await db.roletas.update_one({"id": rid}, {"$set": {"h24": True}})

    await db.leads.update_one({"id": "L"}, {"$set": {"corretor_id": "c1"}})
    await rc.iniciar_timer("L")
    h = (await db.leads.find_one({"id": "L"}))["timer"]["horario"]
    chk("cronômetro do lead usa o dia todo", (h["hora_ini"], h["hora_fim"]) == ("00:00", "24:00"), h)
    await rs.editar_roleta(rid, rs.RoletaIn(**corpo), user=ADM)
    r = await db.roletas.find_one({"id": rid})
    chk("desligar: volta ao período de antes", not r["h24"] and not rs.dentro_horario(r) and any("24 horas desligado" in x["descricao"] for x in r["historico"]), r)
    print("OK", len(OK)); print("FALHAS", FAIL)
    sys.exit(1 if FAIL else 0)
asyncio.run(main())
