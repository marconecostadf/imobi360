"""Regressão VERSÃO: um número só (mensagem "Nova versão", botão/tela e Versões do App) – banco isolado."""
import os, sys
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
import server  # noqa: F401
import core, version_build as vb
from starlette.requests import Request
from starlette.responses import Response

db = core.db
OK, FAIL = [], []
SERVIDO = {}


def chk(nome, cond, info=""):
    (OK if cond else FAIL).append(nome + ("" if cond else f" → {info}"))


async def ler(host, fresco=False):
    return SERVIDO.get("j")


def req():
    return Request({"type": "http", "method": "GET", "query_string": b"", "headers": [(b"host", b"teste.local")]})


async def ver(build):
    return await vb.version(req(), Response(), build)


def gerar_build(**mudou):
    """Mesma regra do scripts_version.js (prebuild/prestart): build_id = conteúdo das telas, do servidor e dos arquivos publicados."""
    bid = vb.build_id_do_codigo(**mudou)
    return {"versao": "1.0.29", "base": "1.0.29", "build_id": bid, "build_em": core.iso(), "hash_frontend": vb.hash_frontend()}, bid


async def main():
    vb.ler_build = ler
    vb._cache.clear()
    await db.builds_web.insert_one({"build_id": "antigo-36", "versao": "1.0.36", "registrado_em": core.iso()})
    await db.app_versoes.insert_one({"id": "v36", "numero": "1.0.36", "status": "publicada", "perfis": ["CORRETOR"], "plataformas": ["pwa", "web"], "publicada_em": core.iso()})
    # deploy: o MESMO código é montado duas vezes (build + start / outra réplica) → o bundle de uma e o version.json da outra
    j1, bid1 = gerar_build()
    j2, bid2 = gerar_build()
    sv = "/app/frontend/scripts_version.js"
    chk("build_id vem do conteúdo do código (não de data/sorteio)", not os.path.exists(sv) or ("randomBytes" not in open(sv).read() and "hash_backend, ...hash_arquivos" in open(sv).read()))
    chk("mesmo código montado 2x → mesmo build_id", j1["build_id"] == j2["build_id"] == bid1 == bid2, (j1["build_id"], j2["build_id"]))
    SERVIDO["j"] = j1
    r1 = await ver(bid2)
    chk("mensagem 'Nova versão' e botão com o MESMO número", r1["versao"] == r1["versao_do_build"], r1)
    chk("sem 'Nova versão' falsa (build do aparelho = build implantado)", r1["build_id"] == bid2, r1)
    chk("próxima versão depois da vigente 1.0.36 = 1.0.37", r1["versao"] == "1.0.37", r1)
    chk("um registro só para o deploy", await db.builds_web.count_documents({}) == 2)
    # ajuste manual (produção com números já pulados): Administrador fixa a versão implantada
    await db.builds_web.delete_many({"build_id": {"$ne": "antigo-36"}})
    await db.builds_web.insert_many([{"build_id": "pulado-37", "versao": "1.0.37", "registrado_em": core.iso()}, {"build_id": "pulado-38", "versao": "1.0.38", "registrado_em": core.iso()}])
    r2 = await ver(bid1)
    chk("cenário produção: números pulados → build atual ficaria 1.0.39", r2["versao"] == "1.0.39", r2)
    adm = {"id": "TEST_REG_ADMIN", "name": "TEST Administrador", "role": "ADMIN", "permissions": core.DEFAULT_ROLE_PERMS["ADMIN"]}
    from fastapi import HTTPException
    try:
        await vb.ajustar(vb.AjusteIn(versao="1.0.36"), req(), adm)
        chk("ajuste: não aceita número já publicado", False)
    except HTTPException as e:
        chk("ajuste: não aceita número já publicado", e.status_code == 400, e.detail)
    a = await vb.ajustar(vb.AjusteIn(versao="1.0.37"), req(), adm)
    r3 = await ver(bid1)
    chk("ajuste para 1.0.37: mensagem, botão e build = 1.0.37", r3["versao"] == r3["versao_do_build"] == "1.0.37" and a["versao"] == "1.0.37", (a, r3))
    r4 = await ver("pulado-38")
    chk("aparelho ainda no build pulado (1.0.38): mostra a vigente 1.0.36 e recebe 'Nova versão 1.0.37'", r4["versao_do_build"] == "1.0.36" and r4["versao"] == "1.0.37", r4)
    # próximo deploy com código novo → 1.0.38
    SERVIDO["j"] = {**j1, "build_id": "c-novo", "hash_frontend": "outro"}
    r5 = await ver("c-novo")
    chk("próximo deploy (código novo) → 1.0.38", r5["versao"] == "1.0.38" == r5["versao_do_build"], r5)
    # deploy que muda SÓ o servidor também é versão nova; publicar de novo o mesmo código mantém o número
    j6, bid6 = gerar_build(hb="servidor-novo")
    chk("mudança só no servidor → build_id novo", bid6 != bid1, (bid6, bid1))
    SERVIDO["j"] = j6
    r6 = await ver(bid1)
    chk("deploy só do servidor → 1.0.39 e aparelho antigo recebe 'Nova versão'", r6["versao"] == "1.0.39" and r6["versao_do_build"] == "1.0.37" and r6["build_id"] != bid1, r6)
    r7 = await ver(bid6)
    chk("mesmo código publicado de novo → mesmo número", r7["versao"] == r7["versao_do_build"] == "1.0.39", r7)
    # usuário de outra imobiliária ou em sessão de TESTE vê o MESMO número (registro único)
    import tenant
    t1, t2 = tenant.definir("outra-imobiliaria"), tenant.modo_teste.set(True)
    r8 = await ver(bid6)
    tenant.modo_teste.reset(t2), tenant._atual.reset(t1)
    chk("outra imobiliária/sessão TESTE → mesmo número, sem registro novo", r8["versao"] == "1.0.39" and await db.builds_web.count_documents({"build_id": bid6}) == 1, r8)
    await db.builds_web.delete_many({})
    await db.app_versoes.delete_many({"id": "v36"})
    print("OK", len(OK), OK)
    print("FALHAS", FAIL)
