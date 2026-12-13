"""E2E (imobiliária de TESTE isolada; envios bloqueados): janela obrigatória do agendamento vencido antes de novo agendamento."""
import asyncio, os, sys
from datetime import timedelta
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant, routes_leads as rl
from fastapi import HTTPException

ENV = []


async def bloq(*a, **k):
    ENV.append(a[1] if len(a) > 1 else "")
for m in list(sys.modules.values()):
    if getattr(m, "__name__", "").startswith(("core", "routes", "roleta", "escala", "notif", "plantao", "lead", "rodada")):
        for n in ("notify", "send_push", "enfileirar_push", "send_email"):
            if hasattr(m, n):
                setattr(m, n, bloq)

db = core.db
TEN, P = "test_ag_vencido", "TEST_AV_"
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


def t(h):
    return (core.now() + timedelta(hours=h)).isoformat()


async def lead(n):
    lid = f"{P}lead{n}"
    await db.leads.insert_one({"id": lid, "nome": f"{P}Cliente {n}", "telefone": f"61988880{n:03d}", "produto": {"id": "x", "nome": "Unique"}, "status": "agendado",
                               "corretor_id": f"{P}cor", "corretor_nome": "TEST Corretor", "historico": [], "created_at": core.iso()})
    return lid


async def ag(lid, h, st="agendado"):
    a = {"id": core.new_id(), "lead_id": lid, "lead_nome": "x", "lead_telefone": "x", "produto_nome": "Unique", "corretor_id": f"{P}cor", "corretor_nome": "TEST Corretor",
         "inicio": t(h), "tipo": "visita", "descricao": "Stand Unique", "status": st, "alertas": [], "lembretes": [], "historico": [], "created_at": core.iso()}
    await db.agenda.insert_one(dict(a))
    return a["id"]


async def novo(lid, **x):
    return await rl.create_ag(rl.AgIn(lead_id=lid, inicio=t(48), tipo="visita", descricao="Nova visita", **x), USER)


async def bloqueia(lid):
    try:
        await novo(lid)
        return None
    except HTTPException as e:
        return e.detail if e.status_code == 409 else ("outro", e.detail)


async def main():
    global USER
    tenant.definir(TEN)
    await db.users.insert_one({"id": f"{P}cor", "name": "TEST Corretor", "email": "av@example.invalid", "role": "CORRETOR", "active": True})
    USER = {"id": f"{P}cor", "name": "TEST Corretor", "role": "CORRETOR", "permissions": await core.role_perms("CORRETOR")}
    try:
        # 1) ontem ainda "Agendado" → janela obrigatória → "Não compareceu" → liberado e histórico
        l1 = await lead(1)
        a1 = await ag(l1, -24)
        d = await bloqueia(l1)
        chk("1) agendamento de ontem → janela obrigatória (409)", isinstance(d, dict) and d.get("code") == "agendamento_vencido" and [x["id"] for x in d["vencidos"]] == [a1], d)
        chk("1) mensagem com data, hora, local e corretor", d and d["message"].startswith("Este cliente tem um agendamento em ") and "às" in d["message"] and "(Stand Unique, com TEST Corretor)" in d["message"] and "Informe o que realmente aconteceu" in d["message"], d and d["message"])
        await rl.ag_status(a1, rl.AgStatusIn(status="no_show", observacao="Status atualizado antes de novo agendamento"), USER)
        n1 = await novo(l1)
        chk("1) após 'Não compareceu' → novo agendamento liberado", n1["status"] == "agendado")
        o1 = await db.agenda.find_one({"id": a1}, {"_id": 0})
        ld1 = await db.leads.find_one({"id": l1}, {"_id": 0})
        chk("1) histórico do agendamento (quem/quando)", o1["status"] == "no_show" and o1["status_por"] == "TEST Corretor" and o1.get("status_em") and any("Não compareceu" in str(h) for h in o1["historico"]), o1["historico"])
        chk("1) histórico do lead", any("Não compareceu" in str(h) for h in ld1["historico"]), ld1["historico"][-2:])
        # 2) Remarcado → antigo ligado ao novo
        l2 = await lead(2)
        a2 = await ag(l2, -5)
        n2 = await novo(l2, remarcar_de=[a2], remarcar_obs={a2: "cliente pediu outra data"})
        o2 = await db.agenda.find_one({"id": a2}, {"_id": 0})
        chk("2) Remarcado: antigo → remarcado_para = novo", o2["status"] == "remarcado" and o2["remarcado_para"] == n2["id"], o2)
        chk("2) novo → remarcado_de = antigo", n2.get("remarcado_de") == a2, n2.get("remarcado_de"))
        chk("2) histórico 'remarcado para [nova data]'", any("remarcado para" in str(h) for h in o2["historico"]), o2["historico"])
        # 3) dois vencidos listados juntos
        l3 = await lead(3)
        b1, b2 = await ag(l3, -72), await ag(l3, -3)
        d = await bloqueia(l3)
        chk("3) dois vencidos na mesma janela", d and {x["id"] for x in d["vencidos"]} == {b1, b2} and "2 agendamentos" in d["message"], d)
        await rl.ag_status(b1, rl.AgStatusIn(status="visitou", observacao="Status atualizado antes de novo agendamento", realizado_em=(await db.agenda.find_one({"id": b1}))["inicio"]), USER)
        d = await bloqueia(l3)
        chk("3) só um atualizado → ainda bloqueia o outro", d and [x["id"] for x in d["vencidos"]] == [b2], d)
        n3 = await novo(l3, remarcar_de=[b2])
        chk("3) segundo como Remarcado → liberado", n3["remarcado_de"] == b2)
        # 4) futuro "Agendado" ou passado já atualizado → direto
        l4 = await lead(4)
        await ag(l4, 30)
        await ag(l4, -30, "visitou")
        await ag(l4, -60, "cancelado")
        chk("4) futuro/passado atualizado → agenda direto, sem janela", (await novo(l4))["status"] == "agendado")
        # 5) remarcar_de com id de outro lead não libera
        l5 = await lead(5)
        a5 = await ag(l5, -2)
        d = await bloqueia(l5)
        try:
            await novo(l5, remarcar_de=["inexistente"])
            chk("5) id inválido não libera", False)
        except HTTPException as e:
            chk("5) id inválido não libera", e.status_code == 409)
        chk("GET vencidos", [x["id"] for x in await rl.get_vencidos(l5, USER)] == [a5])
    finally:
        tenant.definir(TEN)
        for c in ("leads", "agenda", "users", "audit", "activities", "notifications"):
            await db[c].delete_many({})
        tenant.definir(tenant.LUH)
    print("OK", len(OK)); [print("  ✓", o) for o in OK]
    print("FALHAS", FAIL)
    print("envios bloqueados:", len(ENV))

asyncio.run(main())
