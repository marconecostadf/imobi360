"""PWA Etapa 2: avaliações não enviadas (push enquanto houver pendência) e gerente avisado de corretor sem notificações. Só TESTE; avisos capturados."""
import asyncio, sys
from datetime import timedelta
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import pwa
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append((a, k))

pwa.notify = cap
db = core.db
OK, FAIL, U = [], [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def usuario(uid, role, sup=None):
    u = {"id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "superior_id": sup}
    await db.users.insert_one(dict(u)); U.append(uid)
    return u


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        G = await usuario("TEST_PW_GER", "GERENTE")
        C1 = await usuario("TEST_PW_COR1", "CORRETOR", G["id"])
        C2 = await usuario("TEST_PW_COR2", "CORRETOR", G["id"])
        await db.push_subs.insert_one({"id": "TEST_PW_SUB", "user_id": C2["id"], "endpoint": "https://example.invalid/test", "teste": True})
        await pwa.pendencias(pwa.PendIn(n=2, ids=["a1", "a2"], aparelho="Chrome · Android"), C1)
        u = await db.users.find_one({"id": C1["id"]})
        chk("aparelho informa 2 avaliações não enviadas", u["fichas_pendentes"]["n"] == 2, u.get("fichas_pendentes"))
        NOT.clear(); await pwa.avisar_pendencias()
        m = [x for x in NOT if x[0][0] == "avaliacao.nao_sincronizada"]
        chk("push ao corretor: 'Você tem 2 avaliação(ões) não enviada(s)'", len(m) == 1 and "2 avaliação" in m[0][0][1] and m[0][1]["extra_users"] == [C1["id"]], m)
        NOT.clear(); await pwa.avisar_pendencias()
        chk("não repete antes de 3h", not NOT, NOT)
        await db.users.update_one({"id": C1["id"]}, {"$set": {"fichas_pendentes.avisado_em": core.iso(core.now() - timedelta(hours=4))}})
        NOT.clear(); await pwa.avisar_pendencias()
        chk("repete a cada 3h enquanto houver pendência", len(NOT) == 1, NOT)
        await pwa.pendencias(pwa.PendIn(n=0), C1)
        await db.users.update_one({"id": C1["id"]}, {"$set": {"fichas_pendentes.avisado_em": core.iso(core.now() - timedelta(hours=4))}})
        u = await db.users.find_one({"id": C1["id"]})
        NOT.clear(); await pwa.avisar_pendencias()
        chk("sincronizou (0) → para de avisar", "n" not in (u.get("fichas_pendentes") or {}) and not NOT, (u.get("fichas_pendentes"), NOT))
        NOT.clear(); g = await pwa.avisar_sem_push()
        meus = g.get(G["id"], [])
        m = [x for x in NOT if x[0][0] == "equipe.sem_push" and x[1]["extra_users"] == [G["id"]]]
        chk("gerente avisado: corretor sem notificações em nenhum aparelho", meus == [C1["name"]] and len(m) == 1 and C1["name"] in m[0][0][2], (meus, m))
        chk("corretor com aparelho ativo não entra no aviso", C2["name"] not in meus)
        chk("avisos só para usuários de TESTE", all(set(x[1].get("extra_users") or []) <= set(U) and not x[1].get("admins") for x in NOT if x[1].get("extra_users")), NOT)
    finally:
        await db.push_subs.delete_many({"id": "TEST_PW_SUB", "teste": True})
        await db.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())
