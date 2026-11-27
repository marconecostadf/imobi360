# Iter121 ETAPA 4 ficha API tests (TEST avaliação from iter121_setup.py; token re-login with forcar)
import json, re, requests, pytest

S = json.load(open('/tmp/iter121.json'))
BASE, AID = S["base"], S["aid"]


@pytest.fixture(scope="module")
def H():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}", "X-Modo-Teste": "1"}


# GET ficha with diferenca computed by backend
def test_get_ficha(H):
    r = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H)
    assert r.status_code == 200
    d = r.json()
    assert d["avaliacao_id"] == AID and d["dados"]["tipo"] == "Casa"
    assert d["diferenca"]["cor"] == "amarelo" and "19% acima" in d["diferenca"]["texto"]


# Photo uid idempotency: re-upload same uid returns same file id
def test_foto_idempotente(H):
    files = lambda: {"file": ("x.jpg", open("/tmp/t1.jpg", "rb"), "image/jpeg")}
    r1 = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/fotos", headers=H, data={"uid": "TEST-uid-iter121"}, files=files())
    if r1.status_code == 500:
        r1 = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/fotos", headers=H, data={"uid": "TEST-uid-iter121"}, files=files())
    assert r1.status_code == 200, r1.text
    r2 = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/fotos", headers=H, data={"uid": "TEST-uid-iter121"}, files=files())
    assert r2.status_code == 200 and r2.json()["id"] == r1.json()["id"] and r2.json().get("repetida")


# Non-image is rejected
def test_foto_nao_imagem(H):
    r = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/fotos", headers=H, data={"uid": "TEST-uid-txt"}, files={"file": ("a.txt", b"hello", "text/plain")})
    assert r.status_code == 400


# Old rev does not overwrite newer
def test_rev_antigo_ignorado(H):
    cur = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H).json()
    r = requests.put(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H, json={"dados": {"obs": "TEST OLD"}, "rev": 5})
    assert r.status_code == 200 and r.json().get("ignorado") is True
    after = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H).json()
    assert after["dados"]["obs"] == cur["dados"]["obs"]


# PDF draft with images
def test_pdf(H):
    r = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha/pdf", headers=H)
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"
    n = len(re.findall(rb"/Subtype\s*/Image", r.content))
    print("images in pdf", n, "size", len(r.content))
    assert n >= 2


# PDF without auth -> 401
def test_pdf_sem_auth():
    assert requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha/pdf").status_code in (401, 403)


# Public link works without auth
def test_pdf_link_publico(H):
    r = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/pdf-link", headers=H)
    assert r.status_code == 200
    url = r.json()["url"]
    print("url", url)
    assert "/api/public/avaliacao-pdf/" in url
    p = requests.get(url)
    assert p.status_code == 200, p.text[:200]
    assert p.content[:4] == b"%PDF"


def test_pdf_link_invalido():
    assert requests.get(f"{BASE}/api/public/avaliacao-pdf/naoexiste123").status_code == 410
