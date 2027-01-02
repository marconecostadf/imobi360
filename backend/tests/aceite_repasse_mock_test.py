# Prazo para aceitar o lead da roleta: contagem para a tela, aviso ao gerente e repasse ao próximo (ligado/desligado na roleta). Sem Mongo real.
# Requer: pip install mongomock-motor. Rodar: python backend/tests/aceite_repasse_mock_test.py
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("MONGO_URL", "mongodb://x"); os.environ.setdefault("DB_NAME", "t"); [os.environ.setdefault(k, "x") for k in ("JWT_SECRET","ADMIN_EMAIL","ADMIN_PASSWORD","APP_PUBLIC_URL","EMAIL_FROM_NAME","EMERGENT_EMAIL_KEY","EMERGENT_PUSH_KEY","VAPID_PRIVATE_KEY","VAPID_PUBLIC_KEY","VAPID_SUBJECT")]
import motor.motor_asyncio as mm
from mongomock_motor import AsyncMongoMockClient
mm.AsyncIOMotorClient = AsyncMongoMockClient
import asyncio
from datetime import timedelta
import server, core, tenant, routes_sdr as rs  # noqa: F401
tenant.definir("luh")
db = core.db
OK, FAIL, AVISOS = [], [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" -> {i}"))


async def notify(ev, titulo, msg, *a, **k):
    AVISOS.append((ev, titulo, msg, k.get("extra_users"), k.get("link")))
rs.notify = notify


def U(i, role, sup=None):
    return {"id": i, "name": i, "role": role, "superior_id": sup, "active": True, "email": f"{i}@x.com", "permissions": core.DEFAULT_ROLE_PERMS[role], "produto": {"modo": "todos", "itens": []}, "perfil_atendimento": ["Todos"]}


async def cenario(rid, membros="ABC", **x):
    """Envia um lead, deixa o prazo vencer e devolve (1º corretor, lead depois do vencimento, avisos ao gerente)."""
    await db.roletas.insert_one({"id": rid, "nome": rid, "produto_id": "p1", "produto_nome": "P1", "tipo": "normal", "status": "ativa", "dias": list(range(7)), "h24": True, "created_by": "s1",
                                 "membros": [{"user_id": k, "nome": k, "qtd": None, "ausente": False} for k in membros], "qtd_padrao": 1, "prazo_aceite_min": 15, "forma": "sequencial",
                                 "fora_horario": "fila", "perde_vez": True, "pos": 0, "na_vez": 0, "volta": {}, "rodada": 1, "historico": [], **x})
    ld = {"id": f"L{rid}", "nome": f"Lead {rid}", "telefone": "6199", "origem": "x", "produto": {"id": "p1", "nome": "P1"}, "status": "novo", "corretor_id": None, "created_at": core.iso(), "historico": [], "passagens": []}
    await db.leads.insert_one(dict(ld))
    m = await rs.enviar_para_roleta(ld, await db.roletas.find_one({"id": rid}, {"_id": 0}))
    AVISOS.clear()
    await rs.roleta_tick()
    chk(f"{rid}: dentro do prazo nada muda", (await ler(rid))["oferta"]["corretor_id"] == m["user_id"] and not AVISOS, AVISOS)
    await vencer(rid)
    return m["user_id"], await ler(rid), [a for a in AVISOS if a[0] == "roleta.alerta"]


async def ler(rid):
    return await db.leads.find_one({"id": f"L{rid}"}, {"_id": 0})


async def vencer(rid):
    await db.leads.update_one({"id": f"L{rid}"}, {"$set": {"oferta.expira_em": core.iso(core.now() - timedelta(seconds=1))}})
    await rs.roleta_tick()


async def main():
    us = [U("s1", "SDR", "g1"), U("g1", "GERENTE")] + [U(k, "CORRETOR", "g1") for k in "ABC"]
    await db.users.insert_many([dict(u) for u in us])
    A = next(u for u in us if u["id"] == "A")
    await db.leads.insert_one({"id": "T", "nome": "T", "produto": {"id": "p1", "nome": "P1"}, "oferta": {"corretor_id": "A", "nome": "A", "em": core.iso(), "expira_em": core.iso(core.now() + timedelta(minutes=15))}})
    of = (await rs.minhas_ofertas(A))[0]["oferta"]
    chk("tela recebe o tempo restante e o total", 895 < of["restante_s"] <= 900 and 899 < of["total_s"] <= 901, of)
    await db.leads.delete_one({"id": "T"})

    de, ld, av = await cenario("padrao")  # roleta antiga, sem o campo novo
    chk("roleta já existente repassa ao próximo", de == "A" and ld["oferta"]["corretor_id"] == "B", ld["oferta"])
    chk("gerente avisado no repasse", len(av) == 1 and "g1" in av[0][3] and av[0][4] == "/roleta", av)

    de, ld, av = await cenario("desl", repassar_expirado=False)
    chk("desligado: lead fica sem corretor, fora da fila", ld["oferta"] is None and not ld["corretor_id"] and ld["roleta_fila"] is False and len(ld["passagens"]) == 1, ld)
    chk("desligado: gerente avisado com link", len(av) == 1 and "g1" in av[0][3] and "Aguardando distribuição" in av[0][2] and av[0][4] == "/leads?tab=aguardando", av)
    await rs.roleta_tick()
    chk("desligado: não é reoferecido depois", (await ler("desl"))["oferta"] is None)

    de, ld, _ = await cenario("dois", qtd_padrao=2)
    chk("2 por vez: o mesmo lead não volta para quem deixou vencer", de == "A" and ld["oferta"]["corretor_id"] == "B", ld["oferta"])
    de, ld, _ = await cenario("so", membros="A")
    chk("único corretor: continua com a oferta", ld["oferta"]["corretor_id"] == "A", ld["oferta"])

    de, ld, _ = await cenario("rec", repassar_expirado=False, membros="ABC")
    await db.leads.update_one({"id": "Lrec"}, {"$set": {"oferta": {"corretor_id": "A", "nome": "A", "roleta_id": "rec", "em": core.iso(), "expira_em": core.iso(core.now() + timedelta(minutes=5))}}})
    await rs.recusar("Lrec", A)
    chk("recusa continua indo para o próximo", ((await ler("rec"))["oferta"] or {}).get("corretor_id") == "B", (await ler("rec"))["oferta"])
    print("OK", len(OK)); print("FALHAS", FAIL)
    sys.exit(bool(FAIL))

asyncio.run(main())
