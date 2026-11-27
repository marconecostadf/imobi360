"""ETAPA 9 (versão de TESTE 9.9.9 + usuários TESTE; nenhuma versão real publicada): janela uma vez por usuário só com o perfil,
"Ver depois" volta, "Entendi" não volta, sem novidade do perfil → não mostra, histórico em Sobre, edição só Administrador, novidades das Etapas 1–9.
Apaga SOMENTE o que criou."""
import asyncio, sys
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import novidades as nv
from tenant import LUH

db = core.db
OK, FAIL = [], []
U, V = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def user(uid, role):
    u = {"id": uid, "name": f"TEST E9 {role}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True}
    await db.users.insert_one(dict(u)); U.append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return getattr(e, "detail", str(e))


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    prox0 = await db.settings.find_one({"id": "novidades_proxima"}, {"_id": 0})
    try:
        A = await user("TEST_E9_ADM", "ADMIN")
        C = await user("TEST_E9_COR", "CORRETOR")
        C2 = await user("TEST_E9_COR2", "CORRETOR")
        G = await user("TEST_E9_GER", "GERENTE")
        K = await user("TEST_E9_CHV", "CONTROLADOR_CHAVES")
        it = [nv._mk("TEST Novidade corretor", "TEST texto corretor", ["CORRETOR"]), nv._mk("TEST Novidade gestão", "TEST texto gerente", ["GERENTE", "ADMIN"]),
              nv._mk("TEST Para todos", "TEST texto todos", ["CORRETOR", "GERENTE", "ADMIN"])]
        await db.app_versoes.insert_one({"id": "TEST_E9_V", "numero": "9.9.9", "status": "publicada", "publicada_em": core.iso(), "versao_teste": True, "tipo": "opcional", "novidades": it,
                                         "perfis": ["CORRETOR"], "plataformas": ["web"], "notas": "TEST"}); V.append("TEST_E9_V")
        p = await nv.pendente(C)
        chk("janela aparece para o corretor com a versão 9.9.9", p.get("numero") == "9.9.9")
        chk("janela só com as novidades do perfil do corretor", [x["titulo"] for x in p["itens"]] == ["TEST Novidade corretor", "TEST Para todos"], p.get("itens"))
        pg = await nv.pendente(G)
        chk("gerente vê só as dele", [x["titulo"] for x in pg["itens"]] == ["TEST Novidade gestão", "TEST Para todos"])
        chk("perfil sem novidade → não mostra a janela", await nv.pendente(K) == {})
        import routes_app as ra
        from fastapi import Response
        adm_real = await db.bruto.users.find_one({"teste": {"$ne": True}, "active": True, "role": "ADMIN"}, {"_id": 0, "password_hash": 0})
        await db.app_versoes.update_one({"id": "TEST_E9_V"}, {"$set": {"perfis": ["CORRETOR", "ADMIN"]}})
        salvo = await db.bruto.users.find_one({"id": adm_real["id"]}, {"_id": 0, "app_versao": 1, "app_plataforma": 1, "app_visto_em": 1})
        mv = await ra.minha_versao(Response(), versao="1.0.14", plataforma="web", user=adm_real)
        await db.bruto.users.update_one({"id": adm_real["id"]}, {"$set": salvo} if salvo else {"$unset": {"app_versao": ""}})  # não altera o usuário real
        chk("aviso 'Nova versão' do usuário REAL não mostra a versão de TESTE", (mv.get("nova") or {}).get("numero") != "9.9.9", mv.get("nova"))
        mt = await ra.minha_versao(Response(), versao="1.0.14", plataforma="web", user={**C, "teste": True})
        chk("usuário TESTE recebe o aviso da versão de TESTE", (mt.get("nova") or {}).get("numero") == "9.9.9", mt.get("nova"))
        real = await db.bruto.users.find_one({"teste": {"$ne": True}, "active": True, "role": "CORRETOR"}, {"_id": 0, "password_hash": 0})
        if real:
            rp = await nv.pendente(real)
            chk("usuário REAL não vê a versão de TESTE", rp.get("numero") != "9.9.9", rp)
            chk("histórico do usuário REAL sem a versão de TESTE", "9.9.9" not in [x["numero"] for x in await nv.historico(real)])
        await nv.lido("TEST_E9_V", nv.LidoIn(acao="ver_depois"), C)
        chk("'Ver depois' → volta no próximo acesso", (await nv.pendente(C)).get("numero") == "9.9.9")
        await nv.lido("TEST_E9_V", nv.LidoIn(acao="entendi"), C)
        chk("'Entendi' → não aparece mais (uma vez por usuário)", await nv.pendente(C) == {})
        await nv.lido("TEST_E9_V", nv.LidoIn(acao="ver_depois"), C)
        chk("'Ver depois' depois de 'Entendi' não reabre", await nv.pendente(C) == {})
        chk("outro corretor ainda vê (controle por usuário)", (await nv.pendente(C2)).get("numero") == "9.9.9")
        h = await nv.historico(C)
        v9 = next((x for x in h if x["numero"] == "9.9.9"), None)
        chk("histórico em Sobre com a versão e as novidades do perfil", v9 and len(v9["itens"]) == 2 and "perfis" not in v9["itens"][0])
        ha = next(x for x in await nv.historico(A) if x["numero"] == "9.9.9")
        chk("Administrador vê no histórico todas, com os perfis", len(ha["itens"]) == 3 and ha["itens"][0]["perfis_label"])
        chk("histórico em ordem de versão (mais nova primeiro)", h[0]["numero"] == "9.9.9")
        # edição pelo Administrador (antes/depois de publicar)
        body = nv.NovListIn(itens=[nv.NovIn(titulo="TEST Editada", texto="TEST novo texto", perfis=["CORRETOR"])])
        chk("não-Administrador não edita", "Administrador" in str(await erro(nv.editar("TEST_E9_V", body, G))))
        chk("perfil inválido recusado", "Perfis" in str(await erro(nv.editar("TEST_E9_V", nv.NovListIn(itens=[nv.NovIn(titulo="x", texto="y", perfis=["XX"])]), A))))
        await nv.editar("TEST_E9_V", body, A)
        chk("Administrador edita depois de publicar", [x["titulo"] for x in (await nv.pendente(C2))["itens"]] == ["TEST Editada"])
        # anexar automático ao publicar (rascunho de TESTE) – estado real das novidades é restaurado no fim
        await db.app_versoes.insert_one({"id": "TEST_E9_V2", "numero": "9.9.10", "status": "rascunho", "versao_teste": True, "tipo": "opcional", "perfis": ["CORRETOR"], "plataformas": ["web"]}); V.append("TEST_E9_V2")
        await db.settings.update_one({"id": "novidades_proxima"}, {"$unset": {"usada_em": ""}})
        await nv.anexar_ao_publicar("TEST_E9_V2")
        v2 = await db.app_versoes.find_one({"id": "TEST_E9_V2"}, {"_id": 0})
        chk("ao publicar, a versão recebe as novidades das Etapas 1–9", len(v2.get("novidades") or []) == len(nv.ETAPAS))
        await nv.anexar_ao_publicar("TEST_E9_V2")
        chk("novidades anexadas uma única vez", (await db.settings.find_one({"id": "novidades_proxima"}))["usada_em"] == "TEST_E9_V2")
        # conteúdo das Etapas 1–9
        tit = [e[0] for e in nv.ETAPAS]
        chk("novidades cadastradas para as Etapas 1 a 9", len(nv.ETAPAS) == 11 and all(e[2] and all(p in core.ROLES for p in e[2]) for e in nv.ETAPAS), tit)
        por = {r: [e[0] for e in nv.ETAPAS if r in e[2]] for r in ("ADMIN", "CORRETOR", "GERENTE", "SDR", "CONTROLADOR_CHAVES")}
        chk("por perfil: corretor não recebe as do Administrador; gerente recebe o resumo diário", "Dados de teste separados" not in por["CORRETOR"] and "Resumo diário da equipe" in por["GERENTE"] and "Resumo diário da equipe" not in por["CORRETOR"], por)
        print("NOVIDADES POR PERFIL:", {k: len(v) for k, v in por.items()})
    finally:
        tenant.modo_teste.reset(t0)
        b = db.bruto
        await b.app_versoes.delete_many({"id": {"$in": V}, "versao_teste": True})
        await b.novidades_vistas.delete_many({"user_id": {"$in": U}})
        await b.audit.delete_many({"user_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
        if prox0:
            await b.settings.replace_one({"id": "novidades_proxima", "imobiliaria_id": prox0.get("imobiliaria_id")}, prox0) if prox0.get("imobiliaria_id") else await b.settings.replace_one({"id": "novidades_proxima"}, prox0)
    print("OK", len(OK)); print("FALHAS", FAIL)

if __name__ == "__main__":
    asyncio.run(main())
