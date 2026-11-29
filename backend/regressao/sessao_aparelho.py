"""Regressão SESSÃO do corretor (1 acesso web + 1 celular) com o PWA: tipo de aparelho e quem é derrubado. iPad/tablet = COMPUTADOR."""
import asyncio, os, sys
from datetime import timedelta
from types import SimpleNamespace
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, tenant
from fastapi import HTTPException

db = core.db
TEN, P = "test_sessao_aparelho", "TEST_SA_"
OK, FAIL = [], []
UA = {
    "Android (Chrome/PWA)": ("Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36", "celular"),
    "Android outro celular": ("Mozilla/5.0 (Linux; Android 13; moto g84) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36", "celular"),
    "iPhone (Safari/PWA)": ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1", "celular"),
    "APK antigo": ("okhttp/4.12.0", "celular"),
    "iPad (iOS antigo)": ("Mozilla/5.0 (iPad; CPU OS 12_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/12.1 Mobile/15E148 Safari/604.1", "computador"),
    "iPad (iPadOS)": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15", "computador"),
    "Tablet Android": ("Mozilla/5.0 (Linux; Android 13; SM-X200) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "computador"),
    "Windows Chrome/PWA": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36", "computador"),
    "Windows Edge": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0", "computador"),
    "Mac Safari": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15", "computador"),
}


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def sessao(uid, nome):
    await db.sessions.insert_one({"id": core.new_id(), "user_id": uid, "revoked": False, "user_agent": UA[nome][0], "last_used": core.iso(),
                                  "expires_at": core.iso(core.now() + timedelta(days=1)), "created_at": core.iso()})


async def entra(user, nome):
    try:
        await core.checar_sessao_unica(user, SimpleNamespace(headers={"user-agent": UA[nome][0]}, client=SimpleNamespace(host="203.0.113.7")), False)
        return "entra"
    except HTTPException as e:
        return "pede para derrubar" if e.status_code == 409 else f"erro {e.status_code}"


async def caso(user, ativo, novo, esperado):
    await db.sessions.delete_many({"user_id": user["id"]})
    await sessao(user["id"], ativo)
    r = await entra(user, novo)
    chk(f"{user['role'].lower()}: sessão em {ativo} + entrar em {novo} → {esperado}", r == esperado, r)


async def main():
    tenant.definir(TEN)
    try:
        for nome, (ua, tipo) in UA.items():
            chk(f"tipo de aparelho: {nome} = {tipo}", core.tipo_aparelho(ua) == tipo, core.tipo_aparelho(ua))
        await db.settings.update_one({"id": "sessao_unica"}, {"$set": {"ativo": True, "excecoes": []}}, upsert=True)
        cor = {"id": f"{P}COR", "name": "TEST Corretor", "role": "CORRETOR"}
        ger = {"id": f"{P}GER", "name": "TEST Gerente", "role": "GERENTE"}
        await caso(cor, "Android (Chrome/PWA)", "Windows Chrome/PWA", "entra")
        await caso(cor, "Windows Chrome/PWA", "Android (Chrome/PWA)", "entra")
        await caso(cor, "iPhone (Safari/PWA)", "Mac Safari", "entra")
        await caso(cor, "Android (Chrome/PWA)", "iPad (iPadOS)", "entra")
        await caso(cor, "Android (Chrome/PWA)", "Android outro celular", "pede para derrubar")
        await caso(cor, "Windows Chrome/PWA", "Windows Edge", "pede para derrubar")
        await caso(cor, "iPad (iOS antigo)", "Windows Chrome/PWA", "pede para derrubar")
        await caso(cor, "APK antigo", "Android (Chrome/PWA)", "pede para derrubar")
        await caso(ger, "Android (Chrome/PWA)", "Android outro celular", "entra")
    finally:
        for c in ("sessions", "settings"):
            await db[c].delete_many({})  # só a imobiliária de TESTE
        tenant.definir(tenant.LUH)
    print("\nOK", len(OK))
    print("FALHAS", FAIL)

if __name__ == "__main__":
    asyncio.run(main())
