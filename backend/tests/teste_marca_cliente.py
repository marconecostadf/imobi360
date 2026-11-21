# Teste: tudo o que vai ao cliente usa o logo/ícone da imobiliária. Logo/orçamento/cliente de TESTE, restaurados/apagados no fim.
import asyncio, io, os, re, sys, uuid
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
import requests
from PIL import Image
from pymongo import MongoClient

B = "http://localhost:8001"
D = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
s = requests.Session()
s.headers["Authorization"] = "Bearer " + s.post(f"{B}/api/auth/login", json={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True}).json()["token"]
falhas, oids, pids, fids = [], [], [], []
Q = {"id": "company", "imobiliaria_id": {"$in": ["luh", None]}}
comp0 = D.settings.find_one(Q)


def ok(c, m):
    print(("OK    " if c else "FALHA ") + m)
    c or falhas.append(m)


def cor(png, xy):
    return Image.open(io.BytesIO(png)).convert("RGB").getpixel(xy)


def og(html):
    return dict(re.findall(r'<meta (?:property|name)="((?:og|twitter):[a-z_:]+)" content="([^"]*)"', html))


try:
    sem = s.get(f"{B}/api/public/og.png").content
    ok(cor(sem, (20, 20)) == (13, 92, 58), "sem logo: prévia com o NOME da imobiliária (não o ícone do Imobi360)")
    ok(D.notifications.find_one({"event": "config.sem_logo"}) is not None or D.settings.find_one({"id": "aviso_sem_logo"}) is not None, "sem logo: Administrador avisado")
    im = Image.new("RGB", (600, 200), (200, 20, 20)); b = io.BytesIO(); im.save(b, "PNG")
    r = s.post(f"{B}/api/settings/identidade/principal", files={"file": ("TESTE_logo.png", b.getvalue(), "image/png")}, data={"recortar": "false"})
    ok(r.status_code == 200, f"trocar o logo (teste) em Configurações ({r.status_code} {r.text[:120]})")
    fids.append(r.json().get("file_id"))
    c = D.settings.find_one(Q); fids.append(c.get("icone_auto_id"))
    o_png, i_png = s.get(f"{B}/api/public/og.png").content, s.get(f"{B}/api/public/icone/192.png").content
    ok(Image.open(io.BytesIO(o_png)).size == (1200, 630) and cor(o_png, (600, 315))[0] > 150 and cor(o_png, (5, 5)) == (255, 255, 255), "prévia 1200×630 gerada do NOVO logo")
    ok(Image.open(io.BytesIO(i_png)).size == (192, 192) and cor(i_png, (96, 96))[0] > 150, "ícone quadrado gerado do novo logo")
    ok(cor(s.get(f"{B}/api/public/logo").content, (300, 100))[0] > 150, "logo dos e-mails = novo logo")
    # orçamento de teste enviado pelo WhatsApp
    pid = str(uuid.uuid4()); pids.append(pid)
    D.people.insert_one({"id": pid, "nome": "TESTE_LOGO Cliente", "tipo": "cliente", "tipos": ["cliente"], "imobiliaria_id": "luh", "whatsapp": "61999990000", "email": "cli@teste.local", "historico": []})
    lt = D.loteamentos.find_one({"ativo": {"$ne": False}, "motor": {"$ne": "unique"}}, {"_id": 0, "id": 1})
    lote = D.lotes.find_one({"loteamento_id": lt["id"], "status": "disponivel"}, {"_id": 0, "id": 1, "quadra": 1, "lote": 1})
    body = {"loteamento_id": lt["id"], "cliente_id": pid, "cenarios": [{"nome": "C1", "params": {"entrada_tipo": "pct", "entrada_valor": 10, "prazo": 60}}],
            **({"lote_id": lote["id"]} if lote else {"valor_simulacao": 100000})}
    oid = s.post(f"{B}/api/orcamentos", json=body).json()["id"]; oids.append(oid)
    url = s.post(f"{B}/api/orcamentos/{oid}/links", json={"canal": "whatsapp", "destino": "+5561999990000"}).json()["url"]
    h = requests.get(url).text
    m = og(h)
    print("     ", url[:110]); print("     ", m)
    esperado = f"LUH Imóveis – Seu orçamento QD {lote['quadra']} LT {lote['lote']}" if lote else "LUH Imóveis – Sua simulação de orçamento"
    ok(m.get("og:title") == esperado and m.get("og:site_name") == "LUH Imóveis" and m.get("og:image", "").endswith("/api/public/og.png") and "icon-512" not in h, f"prévia do link do orçamento: {m.get('og:title')}")
    tok = re.search(r"/o/([^?&\"]+)", h).group(1)
    pdf = requests.get(f"{B}/api/public/orc/{tok}/pdf").content
    ok(pdf[:4] == b"%PDF" and b"/Image" in pdf, "PDF do orçamento com o logo da imobiliária no cabeçalho")
    # e-mail ao cliente (sem enviar de verdade)
    import core
    from unittest import mock
    cap = {}

    class Fake:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def post(self, url, headers=None, json=None):
            cap.update(json); r = mock.Mock(); r.raise_for_status = lambda: None; r.json = lambda: {"id": "x"}; return r

    async def mail():
        with mock.patch.object(core.httpx, "AsyncClient", Fake):
            await core.send_email(to="cli@teste.local", subject="Orçamento", html=core.email_template("Seu orçamento", ["Olá"], "Ver", url), cliente=True)
            c1 = dict(cap)
            await core.send_email(to="corretor@teste.local", subject="Interno", html=core.email_template("Aviso", ["Olá"]))
            return c1, dict(cap)
    c1, c2 = asyncio.run(mail())
    ok(c1["from_name"] == "LUH Imóveis" and "Imobi360" not in c1["html"] and "/api/public/logo" in c1["html"] and "Enviado por LUH Imóveis" in c1["html"], "e-mail ao cliente: logo, remetente e assinatura da imobiliária (sem Imobi360)")
    ok(c2["from_name"] == os.environ["EMAIL_FROM_NAME"], "e-mail interno continua com o remetente Imobi360")
    lk = requests.get(f"{B}/api/public/link", params={"to": "/cadastro/xyz", "t": "Cadastro"}).text
    ok(og(lk).get("og:title") == "LUH Imóveis – Cadastro" and og(lk).get("og:image", "").endswith("/api/public/og.png"), "prévia do link de autocadastro")
    ok(requests.get(f"{B}/api/public/manifest.webmanifest").json()["name"] == "LUH Imóveis", "ícone de atalho (manifesto) da imobiliária")
finally:
    D.settings.replace_one({"_id": comp0["_id"]}, comp0)
    D.files.delete_many({"id": {"$in": [f for f in fids if f]}})
    D.orc_links.delete_many({"orcamento_id": {"$in": oids}}); D.orcamentos.delete_many({"id": {"$in": oids}})
    D.people.delete_many({"id": {"$in": pids}}); D.audit.delete_many({"entity_id": {"$in": oids}})
    if lote:
        D.lotes.update_one({"id": lote["id"]}, {"$set": {"status": "disponivel"}})
    print(f"limpeza: logo real restaurado, {len([f for f in fids if f])} arquivo(s) de teste, {len(oids)} orçamento, {len(pids)} cliente")
print("FALHAS:", falhas)
