"""PWA Etapa 4: APK encerrado (tela de substituição, API bloqueada para o APK, publicação só web/PWA) e permissões. Só TESTE; avisos capturados."""
import asyncio, os, sys
sys.path.insert(0, "/app/backend")
import httpx
import server  # noqa: F401
import core, tenant
import pwa, routes_app as ra
from fastapi import HTTPException
from starlette.responses import Response
from tenant import LUH

NOT = []


async def cap(*a, **k):
    NOT.append((a, k))

pwa.notify = cap
db = core.db
OK, FAIL, U = [], [], []
APK = "okhttp/4.12.0"


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def usuario(uid, role, sup=None):
    u = {"id": uid, "name": f"TEST {uid}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, "superior_id": sup}
    await db.users.insert_one(dict(u)); U.append(uid)
    return {**u, "permissions": await core.role_perms(role)}


async def main():
    tenant.definir(LUH)
    tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        C = await usuario("TEST_E4_COR", "CORRETOR")
        r = await ra.minha_versao(Response(), versao="1.9.0", plataforma="android", user=C)
        chk("APK antigo: bloqueado com a tela de substituição", r["bloqueado"] and r["substituido"] and r["motivo_bloqueio"] == "Este aplicativo foi substituído. Toque para instalar o Imobi360", r)
        d = await ra.download("pwa", user=C)
        chk("APK antigo: botão abre o PWA (endereço deste ambiente)", d["link"].startswith(os.environ["APP_PUBLIC_URL"].rstrip("/")) and "origem=apk" in d["link"], d)
        r = await ra.minha_versao(Response(), versao="", plataforma="pwa", user=C)
        chk("PWA não é bloqueado como APK", not r.get("substituido"), r)
        chk("download de APK não é mais oferecido", await ra.apk_atual(user=C) == {})
        try:
            ra._check_versao(ra.VersaoIn(numero="9.9.9", plataformas=["android", "pwa"]))
            chk("nova versão com Android é recusada", False, "aceitou")
        except HTTPException as e:
            chk("nova versão com Android é recusada", e.status_code == 400 and "APK foi encerrado" in e.detail, e.detail)
        chk("versão nova padrão = só PWA + navegador (sem link de APK)", ra.VersaoIn(numero="9.9.9").plataformas == ["pwa", "web"] and ra._check_versao(ra.VersaoIn(numero="9.9.9")) is None)
        url = "http://127.0.0.1:8001/api"
        async with httpx.AsyncClient(timeout=20) as h:
            a = await h.get(f"{url}/leads", headers={"User-Agent": APK})
            chk("APK antigo: demais telas recebem 410 'substituído'", a.status_code == 410 and a.json().get("substituido"), (a.status_code, a.text[:120]))
            a = await h.get(f"{url}/app/versao", headers={"User-Agent": APK})
            chk("APK antigo: a consulta de versão continua liberada (401 sem login, não 410)", a.status_code == 401, a.status_code)
            a = await h.get(f"{url}/leads", headers={"User-Agent": "Mozilla/5.0 (Linux; Android 14) Chrome/131.0 Mobile Safari/537.36"})
            chk("PWA/navegador não é afetado (401 sem login, não 410)", a.status_code == 401, a.status_code)
        perms = {r: await core.role_perms(r) for r in ("ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR")}
        chk("todos os perfis: instalar, notificação de teste e alerta de avaliação", all({"app.instalar", "notif.teste", "avaliacao.alerta_offline"} <= set(p) for p in perms.values()))
        chk("aviso de corretor sem notificações: só Gerente, Ger. Adm., Diretor e Administrador", [r for r, p in perms.items() if "equipe.aviso_sem_push" in p] == ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE"])
        chk("publicação de versão: somente Administrador", [r for r, p in perms.items() if "versoes.gerenciar" in p] == ["ADMIN"])
        G = await usuario("TEST_E4_GER", "GERENTE")
        D = await usuario("TEST_E4_DIR", "DIRETOR")
        await db.users.update_one({"id": C["id"]}, {"$set": {"superior_id": G["id"]}})
        NOT.clear(); await pwa.avisar_sem_push()
        dest = {i for x in NOT for i in x[1]["extra_users"]}
        chk("aviso sem notificações chega ao Gerente da equipe e ao Diretor (TESTE)", {G["id"], D["id"]} <= dest, dest)
    finally:
        await db.users.delete_many({"id": {"$in": U}, "teste": True})
    print("OK", len(OK)); [print("  ✓", x) for x in OK]
    print("FALHAS", FAIL)
    print("avisos capturados (nenhum real):", len(NOT))

asyncio.run(main())
