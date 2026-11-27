# Iter122 RETEST ETAPA 4 ficha: fids persisted, files served, PDF images + pt-BR comma, public link 410 (uses /tmp/iter121.json from iter121_setup.py)
import json, re, zlib, requests, pytest

S = json.load(open('/tmp/iter121.json'))
BASE, AID = S["base"], S["aid"]


def _retry(fn, n=3):
    r = None
    for _ in range(n):
        r = fn()
        if r.status_code < 500:
            return r
    return r


@pytest.fixture(scope="module")
def H():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}", "X-Ver-Teste": "1"}


def _fotos(d):
    out = list(d.get("fachada") or [])
    for c in (d.get("comodos") or {}).values():
        for l in c.get("linhas") or []:
            out += l.get("fotos") or []
    return out


# Ficha: every photo entry keeps its server fid
def test_fids_persistidos(H):
    r = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H)
    assert r.status_code == 200
    fs = _fotos(r.json()["dados"])
    print("fotos", fs)
    assert fs and all(f.get("fid") for f in fs)


# Each fid is served as an image
def test_files_servidos(H):
    fs = _fotos(requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H).json()["dados"])
    for f in fs:
        r = _retry(lambda: requests.get(f"{BASE}/api/files/{f['fid']}", headers=H))
        assert r.status_code == 200, (f, r.status_code)
        assert r.headers.get("content-type", "").startswith("image/")


def _texto_pdf(b):
    import io, pypdf
    return "".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(b)).pages).encode()


# PDF includes all photos and uses pt-BR comma for the difference
def test_pdf_imagens_virgula(H):
    fs = _fotos(requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H).json()["dados"])
    r = _retry(lambda: requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha/pdf", headers=H, timeout=90))
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    n = len(re.findall(rb"/Subtype\s*/Image", r.content))
    t = _texto_pdf(r.content)
    print("images", n, "fotos", len(fs), "comma", b"+19,0%" in t, "dot", b"+19.0%" in t)
    assert n >= len(fs)
    assert b"+19,0%" in t and b"+19.0%" not in t


# Public PDF link works; invalid token -> 410
def test_pdf_publico(H):
    r = requests.post(f"{BASE}/api/avaliacoes/{AID}/ficha/pdf-link", headers=H)
    assert r.status_code == 200
    p = _retry(lambda: requests.get(r.json()["url"], timeout=90))
    assert p.status_code == 200 and p.content[:4] == b"%PDF"


def test_pdf_invalido_410():
    r = requests.get(f"{BASE}/api/public/avaliacao-pdf/naoexiste123")
    assert r.status_code == 410


# Concluded ficha rejects plain PUT, accepts _reabrir and goes back to rascunho
def test_reabrir_api(H):
    f = requests.get(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H).json()
    if f["status"] != "concluida":
        pytest.skip("ficha not concluded")
    import time
    rv = int(time.time() * 1000)
    r = requests.put(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H, json={"dados": f["dados"], "rev": rv})
    assert r.status_code == 400
    r = requests.put(f"{BASE}/api/avaliacoes/{AID}/ficha", headers=H, json={"dados": {**f["dados"], "_reabrir": True}, "rev": rv + 1})
    assert r.status_code == 200 and r.json()["status"] == "rascunho"
    assert "_reabrir" not in r.json()["dados"]
