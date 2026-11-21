# Iter92: marca do cliente — manifest start_url, /api/public/link destinos públicos e truncamento, identidade/nome único
import os, re, html
import pytest, requests
from urllib.parse import quote

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
S = requests.Session()


def link(to, t="", d=""):
    return S.get(f"{BASE_URL}/api/public/link", params={"to": to, "t": t, "d": d}, allow_redirects=False)


def meta(h, p):
    m = re.search(rf'<meta (?:property|name)="{re.escape(p)}" content="([^"]*)"', h)
    return html.unescape(m.group(1)) if m else None


@pytest.fixture(scope="module")
def nome():
    r = S.get(f"{BASE_URL}/api/public/identidade")
    assert r.status_code == 200
    return r.json()["nome"]


# manifest start_url
@pytest.mark.parametrize("ini,exp", [("/o/abc123", "/o/abc123"), ("/termos", "/termos"), ("/p/l/xyz", "/p/l/xyz"),
                                     ("/cadastro/x", "/cadastro/x"), ("/usuarios", "/"), ("/", "/"), ("https://evil.com", "/")])
def test_manifest_start_url(ini, exp, nome):
    r = S.get(f"{BASE_URL}/api/public/manifest.webmanifest", params={"inicio": ini})
    assert r.status_code == 200
    j = r.json()
    assert j["start_url"] == exp
    assert j["name"] == nome
    assert all("/api/public/icone/" in i["src"] for i in j["icons"])


def test_manifest_dotdot_traversal():
    r = S.get(f"{BASE_URL}/api/public/manifest.webmanifest", params={"inicio": "/o/../usuarios"})
    print("dotdot start_url:", r.json()["start_url"])


# /api/public/link: allowed destinations
@pytest.mark.parametrize("to", ["/o/tok", "/cadastro/x", "/assinar/x", "/p/l/abc", "/termos", "/privacidade", "/passo-a-passo", "/login"])
def test_link_publicos_ok(to, nome):
    r = link(to, "Teste")
    assert r.status_code == 200, r.text
    assert meta(r.text, "og:site_name") == nome
    assert meta(r.text, "og:title") == f"{nome} – Teste"
    assert f"url={BASE_URL}{to}" in html.unescape(r.text)


@pytest.mark.parametrize("to", ["/usuarios", "/", "/configuracoes", "//evil.com", "https://evil.com", "/o//evil.com", "javascript:alert(1)", ""])
def test_link_bloqueados(to):
    r = link(to)
    assert r.status_code in (400, 422), (to, r.status_code)


def test_link_truncamento(nome):
    r = link("/o/tok", "A" * 300, "B" * 500)
    assert r.status_code == 200
    t = meta(r.text, "og:title")
    d = meta(r.text, "og:description")
    assert len(d) == 160
    assert t == f"{nome} – " + "A" * 90


def test_link_titulo_ja_com_nome(nome):
    r = link("/o/tok", f"{nome} – Algo")
    assert meta(r.text, "og:title") == f"{nome} – Algo"


def test_link_xss_escape():
    r = link("/o/tok", '"><script>alert(1)</script>')
    assert "<script>alert" not in r.text


def test_nome_unico(nome):
    c = S.get(f"{BASE_URL}/api/public/contato").json()
    print("identidade.nome:", nome, "| contato.nome:", c.get("nome"))
    m = S.get(f"{BASE_URL}/api/public/manifest.webmanifest").json()
    assert m["name"] == nome
