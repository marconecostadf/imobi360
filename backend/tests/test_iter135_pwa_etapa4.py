# PWA Etapa 4: APK encerrado (substituição, 410 p/ okhttp, publicação só web/PWA) + permissões novas
import os
import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
APK = "okhttp/4.12.0"
BROWSER = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36"
SUB = "Este aplicativo foi substituído. Toque para instalar o Imobi360"


def _login(ua=BROWSER):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True},
                      headers={"User-Agent": ua}, timeout=30)
    return r


@pytest.fixture(scope="module")
def token():
    r = _login()
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    return r.json()["token"]


def H(token, ua=BROWSER):
    return {"Authorization": f"Bearer {token}", "User-Agent": ua}


# Publicação de versão: android recusado
class TestPublicacao:
    def test_android_recusado(self, token):
        import re
        r = requests.post(f"{BASE_URL}/api/app-versoes", json={"numero": "9.9.97", "plataformas": ["android", "pwa"], "notas": "TEST_e4"}, headers=H(token), timeout=30)
        m = re.search(r"\((\d+\.\d+\.\d+)\)", r.json().get("detail", "")) if r.status_code == 400 else None
        if m:  # número é o do build implantado; o _check_versao (android) roda antes de qualquer insert
            r = requests.post(f"{BASE_URL}/api/app-versoes", json={"numero": m.group(1), "plataformas": ["android", "pwa"], "notas": "TEST_e4"}, headers=H(token), timeout=30)
        assert r.status_code == 400, r.text
        assert "O APK foi encerrado" in r.json()["detail"]
        # não persistiu
        lst = requests.get(f"{BASE_URL}/api/app-versoes", headers=H(token), timeout=30)
        assert lst.status_code == 200
        body = lst.json()
        items = body if isinstance(body, list) else body.get("items", body.get("versoes", []))
        assert not any(v.get("numero") == "9.9.97" for v in items)

    def test_apk_atual_vazio(self, token):
        r = requests.get(f"{BASE_URL}/api/app/apk-atual", headers=H(token), timeout=30)
        assert r.status_code == 200 and r.json() == {}


# APK antigo: tela de substituição
class TestSubstituicao:
    def test_versao_android_bloqueada(self, token):
        r = requests.get(f"{BASE_URL}/api/app/versao", params={"plataforma": "android", "versao": "1.0.0"}, headers=H(token, APK), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["bloqueado"] is True and d["substituido"] is True
        assert d["motivo_bloqueio"] == SUB
        assert d["nova"]["id"] == "pwa"

    def test_versao_pwa_nao_bloqueada(self, token):
        r = requests.get(f"{BASE_URL}/api/app/versao", params={"plataforma": "pwa", "versao": "1.0.0"}, headers=H(token), timeout=30)
        assert r.status_code == 200
        assert not r.json().get("substituido")

    def test_download_pwa(self, token):
        r = requests.post(f"{BASE_URL}/api/app/versao/pwa/download", headers=H(token, APK), timeout=30)
        assert r.status_code == 200, r.text
        link = r.json()["link"]
        assert link.endswith("/?origem=apk") and link.startswith("http")
        print("link:", link)


# Middleware okhttp
class TestMiddleware:
    def test_login_okhttp_allowed(self):
        r = _login(APK)
        assert r.status_code == 200, r.text

    def test_leads_okhttp_410(self, token):
        r = requests.get(f"{BASE_URL}/api/leads", headers=H(token, APK), timeout=30)
        assert r.status_code == 410
        assert r.json()["substituido"] is True

    def test_leads_browser_ok(self, token):
        r = requests.get(f"{BASE_URL}/api/leads", headers=H(token), timeout=30)
        assert r.status_code == 200

    @pytest.mark.parametrize("path", ["/api/mensagens-padrao", "/api/meu-extrato", "/api/mensagens"])
    def test_prefix_leak_okhttp(self, token, path):
        # APK_LIVRE contains "/api/me" which also prefix-matches /api/mensagens*, /api/meu-extrato
        r = requests.get(f"{BASE_URL}{path}", headers=H(token, APK), timeout=30)
        assert r.status_code == 410, f"{path} -> {r.status_code} (deveria ser 410 para APK)"


# Permissões
class TestPermissoes:
    def test_catalogo(self, token):
        r = requests.get(f"{BASE_URL}/api/meta", headers=H(token), timeout=30)
        assert r.status_code == 200
        p = r.json()["permissions"]
        for k in ("app.instalar", "notif.teste", "avaliacao.alerta_offline", "equipe.aviso_sem_push", "versoes.gerenciar"):
            assert k in p, k
        assert p["app.instalar"].startswith("Instalar o aplicativo Imobi360 (PWA)")

    def test_roles(self, token):
        r = requests.get(f"{BASE_URL}/api/settings/permissions", headers=H(token), timeout=30)
        assert r.status_code == 200
        roles = r.json()["roles"]
        for role, perms in roles.items():
            for k in ("app.instalar", "notif.teste", "avaliacao.alerta_offline"):
                assert k in perms, f"{role} sem {k}"
        gest = sorted(r_ for r_, p in roles.items() if "equipe.aviso_sem_push" in p)
        assert gest == sorted(["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE"]), gest
        assert [r_ for r_, p in roles.items() if "versoes.gerenciar" in p] == ["ADMIN"]
