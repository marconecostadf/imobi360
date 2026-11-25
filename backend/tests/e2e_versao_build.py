"""E2E (preview, dados de TESTE, sem avisos a usuários): controle de versão pelo build implantado. Apaga tudo no fim."""
import json, os, subprocess, time
import requests

API = [l.split("=", 1)[1].strip() for l in open("/app/frontend/.env") if l.startswith("REACT_APP_BACKEND_URL")][0]
FE = "/app/frontend"
OK, FAIL, CRIADAS = [], [], []


def chk(n, c, info=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {info}"))


def build():
    subprocess.run(["node", "scripts_version.js"], cwd=FE, check=True, capture_output=True)
    return json.load(open(f"{FE}/public/version.json"))


s = requests.Session()
tok = s.post(f"{API}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()
s.headers["Authorization"] = f"Bearer {tok.get('token') or tok.get('access_token')}"
ini = json.load(open(f"{FE}/public/version.json"))
v0 = s.get(f"{API}/api/version", params={"build": ini["build_id"]}).json()
existentes = {x["numero"] for x in s.get(f"{API}/api/app-versoes").json()}
try:
    chk("/version = 1.0.29 e versão do build carregado = 1.0.29", v0["versao"] == "1.0.29" and v0["versao_do_build"] == "1.0.29", v0)
    chk("versionCode calculado 1029", v0["version_code"] == 1029, v0)
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("painel: build web 1.0.29", p["build_web"] == "1.0.29", p["build_web"])
    # versão digitada é recusada
    r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.99", "notas": "TEST", "plataformas": ["android"]})
    chk("digitar versão diferente do build → recusado", r.status_code == 400 and "definida pelo build" in r.text, r.text)
    # publicar só no Android e depois PWA/Navegador
    if "1.0.29" not in existentes:
        r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.29", "notas": "TEST versão", "plataformas": ["android"], "versao_apk": "1.0.29", "perfis": ["ADMIN"]})
        chk("cadastrar 1.0.29 só Android", r.ok, r.text)
        vid = r.json()["id"]
        CRIADAS.append(vid)
    else:
        vid = next(x["id"] for x in s.get(f"{API}/api/app-versoes").json() if x["numero"] == "1.0.29")
    t = s.post(f"{API}/api/app-versoes/{vid}/testar-link").json()
    r = s.post(f"{API}/api/app-versoes/{vid}/publicar")
    chk("publicar 1.0.29 no Android sem erro", r.ok, (t, r.text))
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("faltam PWA e Navegador", p["faltam"] == ["pwa", "web"], p["faltam"])
    r = s.post(f"{API}/api/app-versoes/{vid}/publicar-faltantes", json={"plataformas": p["faltam"]})
    chk("publicar a MESMA 1.0.29 para PWA/Navegador sem erro", r.ok, r.text)
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("publicada em todas", p["faltam"] == [] and p["publicada_em_plataformas"] == ["android", "pwa", "web"], p)
    r = s.post(f"{API}/api/app-versoes/{vid}/publicar-faltantes", json={"plataformas": ["android", "pwa", "web"]})
    chk("tentar de novo → mensagem de todas as plataformas", r.status_code == 400 and "já foi publicada em todas as plataformas. Faça um novo Deploy" in r.text, r.text)
    # alteração sem deploy
    f = "/app/backend/version_build.py"
    orig = open(f).read()
    open(f, "w").write(orig + "\n# teste\n")
    time.sleep(4)
    a = s.get(f"{API}/api/version").json()
    open(f, "w").write(orig)
    time.sleep(4)
    chk("alteração sem deploy → aviso", a.get("alteracoes_nao_implantadas") is True, a)
    chk("sem alteração → sem aviso", s.get(f"{API}/api/version").json().get("alteracoes_nao_implantadas") is False)
    # novo deploy (build novo) → 1.0.30 preenchida e bloqueada
    nb = build()
    time.sleep(31)  # cache do /version.json no servidor
    v1 = s.get(f"{API}/api/version", params={"build": ini["build_id"]}).json()
    chk("deploy novo → 1.0.30 automática", v1["versao"] == "1.0.30" and v1["build_id"] == nb["build_id"], v1)
    chk("build antigo continua identificado como 1.0.29 (→ aviso 'Nova versão disponível')", v1["versao_do_build"] == "1.0.29" and v1["build_id"] != ini["build_id"], v1)
    chk("mesmo build_id → mesma versão (sem saltos)", s.get(f"{API}/api/version").json()["versao"] == "1.0.30")
    r = s.post(f"{API}/api/app-versoes", json={"numero": "1.0.30", "notas": "TEST deploy", "plataformas": ["android", "pwa", "web"], "versao_apk": "1.0.30", "perfis": ["ADMIN"]})
    chk("cadastrar 1.0.30 (número do build) sem erro", r.ok, r.text)
    if r.ok:
        CRIADAS.append(r.json()["id"])
    p = s.get(f"{API}/api/app-versoes/painel").json()
    chk("APK 1.0.29 × site 1.0.30 → diz que o APK está desatualizado", (p.get("alerta_versoes") or "").startswith("APK desatualizado") or p["apk"].get("status") != "ok", p.get("alerta_versoes"))
    print("alerta:", p.get("alerta_versoes"), "| apk:", p["apk"])
finally:
    for vid in CRIADAS:
        s.delete(f"{API}/api/app-versoes/{vid}")
    print("criadas", CRIADAS)
print("OK", len(OK))
for o in OK:
    print("  ✓", o)
print("FALHAS", FAIL)
