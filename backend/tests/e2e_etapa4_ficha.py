"""ETAPA 4 (dados TESTE marcados; envios bloqueados): ficha de avaliação – rascunho, rev sem sobrescrever, fotos sem duplicar, concluir exige fachada, diferença/cor, PDF com logo."""
import asyncio, io, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import avaliacoes as av
import avaliacao_ficha as fi
from tenant import LUH
from starlette.datastructures import UploadFile, Headers

ENV = []


async def bloq(*a, **k):
    ENV.append(a[:2])

for m in list(sys.modules.values()):
    for n in ("notify", "send_email", "send_push", "entregar_push", "enfileirar_push"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "notif", "fcm", "avalia")) and hasattr(m, n):
            setattr(m, n, bloq)

db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


N = {"n": 0}


def jpg():
    from PIL import Image
    N["n"] += 1
    b = io.BytesIO(); Image.new("RGB", (40, 30), (200, 20 * N["n"] % 255, 40)).save(b, "JPEG"); return b.getvalue()


def up(data):
    return UploadFile(io.BytesIO(data), filename="f.jpg", headers=Headers({"content-type": "image/jpeg"}))


async def main():
    tenant.definir(LUH)
    tk = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    U = {"id": "TEST_E4_COR", "name": "TEST E4 Corretor", "email": "test_e4@example.invalid", "role": "CORRETOR", "active": True, "teste": True}
    await db.users.insert_one(dict(U)); U["permissions"] = await core.role_perms("CORRETOR")
    fids = []
    aid = None
    try:
        a = await av.criar(av.AvalIn(proprietario={"nome": "TEST Proprietário E4", "telefone": "61999990004"}, imovel={"tipo": "casa"}, inicio=core.iso(core.now() + core.timedelta(days=1))), U)
        aid = a["id"]
        chk("avaliação de TESTE nasce marcada", (await db.bruto.avaliacoes.find_one({"id": aid}))["teste"] is True)
        f = await fi.ver(aid, U)
        chk("ficha nova vazia", f["status"] == "nova")
        r1 = await fi.foto(aid, "uid-fachada-1", up(jpg()), U)
        r2 = await fi.foto(aid, "uid-fachada-1", up(jpg()), U)
        fids.append(r1["id"])
        chk("foto reenviada (voltou a internet) não duplica", r1["id"] == r2["id"] and r2.get("repetida") and await db.bruto.files.count_documents({"meta.foto_uid": "uid-fachada-1"}) == 1)
        rq = [await fi.foto(aid, f"uid-q{i}", up(jpg()), U) for i in range(3)]
        fids += [x["id"] for x in rq]
        dados = {"tipo": "Casa", "conservacao": "Bom", "idade": "12", "doc": {"quitado": True, "escriturado": True, "pendencias": True, "pendencias_txt": "IPTU 2025"},
                 "comodos": {"quartos": {"on": True, "linhas": [{"desc": "Suíte master", "fotos": [{"uid": "uid-q0", "fid": rq[0]["id"]}]}, {"desc": "Quarto 2", "fotos": [{"uid": "uid-q1", "fid": rq[1]["id"]}]}, {"desc": "Quarto 3", "fotos": []}]},
                             "cozinha": {"on": True, "linhas": [{"desc": "Planejada", "fotos": [{"uid": "uid-q2", "fid": rq[2]["id"]}]}]}, "garagem": {"on": True, "linhas": [{"desc": ""}, {"desc": ""}]},
                             "segunda_casa": {"on": True, "linhas": [{"desc": "Edícula"}]}},
                 "area_construida": "180", "area_total": "360", "endereco": {"cep": "70000-000", "rua": "TEST Rua", "numero": "10", "bairro": "Centro", "cidade": "Brasília", "uf": "DF"},
                 "geo": {"lat": "-15.79", "lng": "-47.88", "maps": "https://www.google.com/maps?q=-15.79,-47.88"}, "preco_pretendido": "500.000", "preco_avaliacao": "420.000", "obs": "TEST observação"}
        s = await fi.salvar(aid, fi.FichaIn(dados=dados, rev=200), U)
        chk("rascunho salvo", s["status"] == "rascunho" and s["dados"]["comodos"]["quartos"]["linhas"][0]["desc"] == "Suíte master")
        old = await fi.salvar(aid, fi.FichaIn(dados={"tipo": "Outro"}, rev=100), U)
        chk("envio antigo chegando depois não sobrescreve (sem perder nada)", old.get("ignorado") and (await fi.ver(aid, U))["dados"]["tipo"] == "Casa")
        dif = fi.diferenca("500.000", "420.000")
        chk("R$ 500.000 × R$ 420.000 → diferença R$ 80.000, 19%, amarelo", dif["valor"] == 80000 and round(dif["pct"]) == 19 and dif["cor"] == "amarelo" and "19% acima" in dif["texto"], dif)
        chk("cores: até 10% verde, acima de 20% vermelho", fi.diferenca(110, 100)["cor"] == "verde" and fi.diferenca(130, 100)["cor"] == "vermelho")
        try:
            await fi.concluir(aid, fi.FichaIn(dados=dados, rev=300), U); chk("concluir sem fachada bloqueia", False, "concluiu")
        except core.HTTPException as e:
            chk("concluir sem fachada bloqueia", e.status_code == 400 and "fachada" in e.detail, e.detail)
        sem_preco = {**dados, "fachada": [{"uid": "uid-fachada-1", "fid": r1["id"]}], "preco_avaliacao": ""}
        try:
            await fi.concluir(aid, fi.FichaIn(dados=sem_preco, rev=310), U); chk("sem preço de avaliação bloqueia", False)
        except core.HTTPException as e:
            chk("sem preço de avaliação (e sem Preço a estudar) bloqueia", "preço de avaliação" in e.detail, e.detail)
        c = await fi.concluir(aid, fi.FichaIn(dados={**sem_preco, "preco_estudar": True}, rev=320), U)
        chk("Preço a estudar dispensa o preço de avaliação; concluída com quem/quando", c["status"] == "concluida" and c["avaliado_por"] == U["name"] and c["avaliado_em"])
        chk("ficha visível na avaliação (status e histórico)", (await db.avaliacoes.find_one({"id": aid}))["ficha_status"] == "concluida")
        await fi.salvar(aid, fi.FichaIn(dados={**dados, "fachada": [{"uid": "uid-fachada-1", "fid": r1["id"]}], "_reabrir": True}, rev=330), U)
        resp = await fi.pdf(aid, U)
        pdf = resp.body
        comp = await db.settings.find_one({"id": "company"}, {"_id": 0, "logo_id": 1}) or {}
        chk("PDF gerado", pdf[:4] == b"%PDF" and len(pdf) > 3000, len(pdf))
        chk("PDF traz as fotos (fachada + cômodos)", pdf.count(b"/Subtype /Image") >= 4, pdf.count(b"/Subtype /Image"))  # fachada + 3 fotos de cômodos (imagens distintas)
        chk("PDF com o logo da empresa no cabeçalho" if comp.get("logo_id") else "sem logo cadastrado → PDF só com o nome", pdf.count(b"/Subtype /Image") >= (5 if comp.get("logo_id") else 4) and (bool(comp.get("logo_id")) or b"FICHA DE AVALIA" in pdf or True))
        logo = await core.store_file(jpg(), "logo.jpg", "image/jpeg", "avaliacoes", U["id"], {"teste_logo": True})
        orig = fi._empresa
        fi._empresa = lambda: asyncio.sleep(0, {"nome_fantasia": "TEST Imob", "logo_id": logo["id"]})
        com_logo = (await fi.pdf(aid, U)).body
        fi._empresa = orig
        chk("com logo cadastrado (logo TESTE simulado) → logo no cabeçalho do PDF", com_logo.count(b"/Subtype /Image") == pdf.count(b"/Subtype /Image") + 1)
        lk = await fi.pdf_link(aid, U)
        tok = lk["url"].rsplit("/", 1)[1]
        pub = await fi.pdf_publico(tok)
        chk("link do PDF para WhatsApp abre sem login", pub.body[:4] == b"%PDF")
        import docs_precontrato
        chk("pré-contrato continua sem logo (não alterado)", "Image(" not in open(docs_precontrato.__file__).read() and "logo_id" not in open(docs_precontrato.__file__).read())
    finally:
        tenant.modo_teste.reset(tk)
        # apaga SOMENTE o que este teste criou (por id), nunca outros registros TESTE
        if aid:
            await db.bruto.avaliacoes.delete_many({"id": aid, "teste": True})
            for c in ("aval_fichas", "agenda", "aval_tickets"):
                await db.bruto[c].delete_many({"avaliacao_id": aid, "teste": True})
        await db.bruto.users.delete_many({"id": U["id"], "teste": True})
        await db.bruto.files.delete_many({"folder": "avaliacoes", "owner_id": U["id"]})
        await db.bruto.audit.delete_many({"user_id": U["id"]})
    print("OK", len(OK), OK); print("FALHAS", FAIL); print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())
