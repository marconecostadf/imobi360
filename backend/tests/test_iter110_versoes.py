"""Iteração 110: Versões do App – fonte única 1.0.25, versão por plataforma, só Android, trava do build web."""
import json
import os

import requests
from pymongo import MongoClient

B = os.environ["REACT_APP_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
T = {}


def s():
    if "s" not in T:
        x = requests.Session()
        x.headers["Authorization"] = "Bearer " + x.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
        T["s"] = x
    return T["s"]


def criar(numero, plats, apk=""):
    r = s().post(f"{B}/api/app-versoes", json={"numero": numero, "notas": "TEST_VERSAO110", "versao_apk": apk, "plataformas": plats})
    assert r.status_code == 200, r.text
    vid = r.json()["id"]
    assert s().post(f"{B}/api/app-versoes/{vid}/testar-link").json()["status"] == "ativo"
    return vid


def test_fonte_unica():
    assert requests.get(f"{B}/version.json", params={"t": 1}).json()["versao"] == "1.0.25"
    src = open("/app/frontend/src/version.js").read()
    assert 'APP_VERSION = "1.0.25"' in src and json.load(open("/app/mobile/app.json"))["expo"]["version"] == "1.0.25"


def test_painel_plataformas():
    p = s().get(f"{B}/api/app-versoes/painel").json()
    assert p["build_web"] == "1.0.25" and p["apk"]["versao"] == "1.0.25" and set(p["vale"]) == {"android", "pwa", "web"}
    assert p["alerta_versoes"] is None


def test_trava_e_publicacao():
    adm0 = DB.users.find_one({"email": "admin@luhimoveis.com.br"}, {"_id": 0, "app_versao": 1, "app_plataforma": 1, "app_visto_em": 1, "versao_aviso": 1})
    try:
        v26 = criar("1.0.26", ["pwa", "web"])
        r = s().post(f"{B}/api/app-versoes/{v26}/publicar")
        assert r.status_code == 400 and "build web/PWA implantado é 1.0.25" in r.json()["detail"] and "só no Android" in r.json()["detail"]
        v26a = criar("1.0.27", ["android"], "1.0.27")
        r = s().post(f"{B}/api/app-versoes/{v26a}/publicar")
        assert r.status_code == 400 and "APK da pasta é a versão 1.0.25" in r.json()["detail"]
        v25 = criar("1.0.25", ["android", "pwa", "web"], "1.0.25")
        assert s().post(f"{B}/api/app-versoes/{v25}/publicar").status_code == 200
        p = s().get(f"{B}/api/app-versoes/painel").json()
        assert p["vale"] == {"android": "1.0.25", "pwa": "1.0.25", "web": "1.0.25"}
        for plat in ("android", "pwa"):
            a = s().get(f"{B}/api/app/versao", params={"versao": "1.0.15", "plataforma": plat, "build": "1.0.25" if plat != "android" else ""}).json()
            assert a["nova"]["numero"] == "1.0.25", (plat, a)
            b = s().get(f"{B}/api/app/versao", params={"versao": "1.0.25", "plataforma": plat, "build": "1.0.25" if plat != "android" else ""}).json()
            assert b["nova"] is None and b["atual"]["numero"] == "1.0.25"
    finally:
        DB.app_versoes.delete_many({"notas": "TEST_VERSAO110"})
        DB.audit.delete_many({"action": {"$in": ["versao.criada", "versao.publicada"]}, "details.numero": {"$in": ["1.0.25", "1.0.26", "1.0.27"]}})
        k = ("app_versao", "app_plataforma", "app_visto_em", "versao_aviso")
        DB.users.update_one({"email": "admin@luhimoveis.com.br"}, {"$set": {x: adm0[x] for x in k if x in adm0}, "$unset": {x: "" for x in k if x not in adm0}})
