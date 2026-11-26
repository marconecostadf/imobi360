"""Reproduz a PRODUÇÃO no preview (build 1.0.29 + APK 1.0.30 na pasta + registro 1.0.29 antigo) e publica 1.0.30 só no Android. Apaga tudo no fim."""
import asyncio, json, os, sys
import requests
from motor.motor_asyncio import AsyncIOMotorClient
from dotenv import dotenv_values

E = dotenv_values("/app/backend/.env")
API = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
db = AsyncIOMotorClient(E["MONGO_URL"])[E["DB_NAME"]]
OK, FAIL = [], []
chk = lambda n, c, i="": (OK if c else FAIL).append(n + ("" if c else f" → {i}"))  # noqa: E731
run = asyncio.get_event_loop().run_until_complete
s = requests.Session()
t = s.post(f"{API}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s.headers["Authorization"] = f"Bearer {t.get('token') or t.get('access_token')}"
bid = json.load(open("/app/frontend/public/version.json"))["build_id"]
antes = run(db.builds_web.find_one({"build_id": bid}, {"_id": 0}))
criadas = []
try:
    run(db.builds_web.update_one({"build_id": bid}, {"$set": {"versao": "1.0.29"}}))
    import time; time.sleep(1)
    p = s.get(f"{API}/api/app-versoes/painel").json()
    print("estado:", p["build_web"], p["apk"].get("versao"), p["apk"].get("codigo"), "| alerta:", p.get("alerta_versoes"))
    chk("estado produção: build 1.0.29 × APK 1.0.30", p["build_web"] == "1.0.29" and p["apk"].get("versao") == "1.0.30", (p["build_web"], p["apk"]))
    r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.29", "notas": "TEST registro antigo", "plataformas": ["android", "pwa", "web"], "versao_apk": "1.0.29"})
    chk("registro antigo 1.0.29 c/ Android criado (como na produção)", r.ok, r.text)
    criadas.append(r.json()["id"])
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("painel: registro do build existe (botão Nova versão bloqueado → agora COM motivo)", p["registro_build"] and p["registro_build"]["numero"] == "1.0.29")
    s.post(f"{API}/api/app-versoes/{criadas[0]}/testar-link")
    r = s.post(f"{API}/api/app-versoes/{criadas[0]}/publicar")
    chk("publicar 1.0.29 c/ Android com APK 1.0.30 → recusado com motivo", r.status_code == 400 and "1.0.30" in r.text, r.text)
    r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.30", "notas": "TEST", "plataformas": ["android", "pwa", "web"], "versao_apk": "1.0.30"})
    chk("1.0.30 para PWA/navegador antes do deploy → recusado", r.status_code == 400, r.text)
    r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.30", "notas": "TEST Android", "plataformas": ["android"], "versao_apk": "1.0.30"})
    chk("cadastrar 1.0.30 só Android (APK na frente)", r.ok, r.text)
    if r.ok:
        criadas.append(r.json()["id"])
        tl = s.post(f"{API}/api/app-versoes/{criadas[-1]}/testar-link").json()
        r = s.post(f"{API}/api/app-versoes/{criadas[-1]}/publicar")
        chk("publicar 1.0.30 só no Android sem erro", r.ok, (tl.get("label"), r.text))
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("painel: registro_apk 1.0.30 publicado", (p.get("registro_apk") or {}).get("status") == "publicada", p.get("registro_apk"))
    # após o redeploy: build 1.0.30 → registro do build = o 1.0.30 já publicado no Android; faltam PWA/Navegador
    run(db.builds_web.update_one({"build_id": bid}, {"$set": {"versao": "1.0.30"}}))
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("após redeploy (1.0.30): faltam PWA e Navegador", p["build_web"] == "1.0.30" and p["faltam"] == ["pwa", "web"] and not p.get("alerta_versoes"), (p["build_web"], p["faltam"], p.get("alerta_versoes")))
    r = s.post(f"{API}/api/app-versoes/{criadas[-1]}/publicar-faltantes", json={"plataformas": ["pwa", "web"]})
    chk("após redeploy: publicar 1.0.30 para PWA/Navegador", r.ok, r.text)
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("após redeploy: publicada em todas", p["faltam"] == [], p["faltam"])
finally:
    run(db.app_versoes.delete_many({"id": {"$in": criadas}}))
    run(db.audit.delete_many({"entity_id": {"$in": criadas}}))
    if antes:
        run(db.builds_web.update_one({"build_id": bid}, {"$set": {"versao": antes["versao"]}}))
    print("limpeza:", criadas, "| registro restaurado:", antes and antes["versao"])
print("OK", len(OK)); [print("  ✓", o) for o in OK]
print("FALHAS", FAIL)
