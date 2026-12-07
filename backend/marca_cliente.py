"""Marca da imobiliária em tudo o que vai ao CLIENTE: ícone quadrado (favicon/atalho), imagem de prévia de link (1200×630),
logo dos e-mails e manifesto das páginas públicas. Gerado do logo cadastrado em Configurações (refeito quando o logo muda);
sem logo, usa o nome da imobiliária em texto (nunca o ícone do Imobi360) e avisa o Administrador."""
import io
from datetime import date

from fastapi import APIRouter, HTTPException, Response
from PIL import Image, ImageDraw, ImageFont

from core import db, logger, nome_marca, notify, read_file

router = APIRouter()
TAMANHOS = (32, 180, 192, 512)
PUBLICAS = ("/o/", "/cadastro/", "/assinar/", "/visita/", "/p/", "/termos", "/privacidade", "/passo-a-passo")


def publica(path, extras=()):
    """Caminho de página pública (segmento exato, sem '..' nem '//')."""
    p = (path or "").split("?")[0]
    if ".." in p or "//" in p:
        return False
    return any(p.startswith(x) if x.endswith("/") else p == x or p.startswith(x + "/") for x in PUBLICAS + tuple(extras))
_cache = {}
FONTE = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"


async def empresa():
    return await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}


async def _logo_bytes(c, icone=False):
    for fid in ((c.get("icone_id"), c.get("icone_auto_id"), c.get("logo_id")) if icone else (c.get("logo_id"),)):
        if fid:
            try:
                _, data, _ = await read_file(fid)
                return fid, data
            except Exception:  # noqa: BLE001
                continue
    return None, None


def _texto(w, h, nome, fundo=(13, 92, 58), cor=(255, 255, 255)):
    im = Image.new("RGB", (w, h), fundo)
    d = ImageDraw.Draw(im)
    if w == h and w <= 64:  # favicon pequeno: iniciais
        nome = "".join(p[0] for p in nome.split()[:2]).upper() or nome[:2]
    linhas = [nome] if len(nome) <= 14 or w > h else nome.split(" ", 1) if " " in nome else [nome]
    tam = max(6, int(h * (0.42 if w == h and len(linhas) == 1 and len(nome) <= 4 else 0.16 if w > h else 0.2)))
    while True:
        f = ImageFont.truetype(FONTE, tam)
        caixas = [d.textbbox((0, 0), ln, font=f) for ln in linhas]
        if max(b[2] - b[0] for b in caixas) <= w * 0.86 or tam <= 6:
            break
        tam -= 2
    alt = sum(b[3] - b[1] for b in caixas) + (len(linhas) - 1) * tam * 0.3
    y = (h - alt) / 2
    for ln, b in zip(linhas, caixas):
        d.text(((w - (b[2] - b[0])) / 2 - b[0], y - b[1]), ln, font=f, fill=cor)
        y += b[3] - b[1] + tam * 0.3
    return im


def _encaixar(data, w, h, margem):
    src = Image.open(io.BytesIO(data)).convert("RGBA")
    if src.getbbox():
        src = src.crop(src.getbbox())
    fundo = Image.new("RGBA", (w, h), (255, 255, 255, 255))
    src.thumbnail((int(w * (1 - 2 * margem)), int(h * (1 - 2 * margem))), Image.LANCZOS)
    fundo.alpha_composite(src, ((w - src.width) // 2, (h - src.height) // 2))
    return fundo.convert("RGB")


async def imagem(tipo, tam=512):
    """tipo: icone (quadrado tam×tam) | og (1200×630) | logo (logo original ou nome em texto)."""
    c, nome = await empresa(), await nome_marca()
    fid, data = await _logo_bytes(c, icone=tipo == "icone")
    if tipo == "logo" and data:
        return data, "image/png" if data[:4] == b"\x89PNG" else "image/jpeg" if data[:2] == b"\xff\xd8" else "image/svg+xml" if data.lstrip()[:1] == b"<" else "image/png"
    k = (tipo, tam, fid, nome)
    if k not in _cache:
        w, h = (tam, tam) if tipo == "icone" else (1200, 630) if tipo == "og" else (480, 120)
        try:
            im = _encaixar(data, w, h, 0.08 if tipo == "icone" else 0.14) if data else None
        except Exception:  # noqa: BLE001  (SVG/arquivo inválido: usa o nome)
            logger.warning("marca_cliente: logo não pôde ser convertido; usando o nome")
            im = None
        im = im or _texto(w, h, nome, *(((255, 255, 255), (13, 92, 58)) if tipo == "logo" else ()))
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        if len(_cache) > 200:
            _cache.clear()
        _cache[k] = b.getvalue()
    if not data:
        await avisar_sem_logo()
    return _cache[k], "image/png"


async def avisar_sem_logo():
    """Sem logo cadastrado: avisa o Administrador (uma vez por dia por imobiliária)."""
    hoje = date.today().isoformat()
    r = await db.settings.update_one({"id": "aviso_sem_logo", "dia": {"$ne": hoje}}, {"$set": {"dia": hoje}}, upsert=False)
    if not r.modified_count:
        if await db.settings.find_one({"id": "aviso_sem_logo"}, {"_id": 1}):
            return
        await db.settings.insert_one({"id": "aviso_sem_logo", "dia": hoje})
    await notify("config.sem_logo", "Cadastre o logo da imobiliária",
                 "O que vai ao cliente (links, páginas e e-mails) está usando só o nome da imobiliária, porque não há logo cadastrado em Configurações → Dados da imobiliária.",
                 link="/configuracoes")


def _resp(data, ct):
    return Response(content=data, media_type=ct, headers={"Cache-Control": "public, max-age=600"})


@router.get("/public/icone/{tam}.png")
async def icone_png(tam: int):
    if tam not in TAMANHOS:
        raise HTTPException(404, "Tamanho inválido")
    return _resp(*await imagem("icone", tam))


@router.get("/public/og.png")
async def og_png():
    return _resp(*await imagem("og"))


@router.get("/public/manifest.webmanifest")
async def manifest(imob: str = "", inicio: str = "/"):
    nome = await nome_marca()
    q = f"?imob={imob}" if imob else ""
    ini = inicio if publica(inicio) else "/"  # atalho abre a página que o cliente salvou
    return {"name": nome, "short_name": nome[:12], "start_url": ini, "display": "browser", "background_color": "#ffffff", "theme_color": "#0D5C3A", "lang": "pt-BR",
            "icons": [{"src": f"/api/public/icone/{t}.png{q}", "sizes": f"{t}x{t}", "type": "image/png"} for t in (192, 512)]}
