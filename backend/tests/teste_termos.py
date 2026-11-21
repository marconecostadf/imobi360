# Teste da rodada Termos/Privacidade + aceite. Dados fictícios (TESTE_TERMOS), restaurados/apagados no fim.
import asyncio, os, sys, uuid, json, urllib.request
sys.path.insert(0, "/app/backend")
from dotenv import load_dotenv
load_dotenv("/app/backend/.env")
from motor.motor_asyncio import AsyncIOMotorClient
from core import hash_password
API = "http://localhost:8001/api"
raw = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
falhas = []


def ok(c, m):
    print(("OK    " if c else "FALHA ") + m)
    c or falhas.append(m)


def req(path, token=None, body=None, method=None):
    r = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None, method=method,
                               headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        return 200, json.loads(urllib.request.urlopen(r).read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


async def main():
    sobre0 = await raw.settings.find_one({"id": "sobre", "imobiliaria_id": {"$in": ["luh", None]}})
    uid, email, fake = "TESTE_TERMOS-" + uuid.uuid4().hex[:6], f"teste.termos.{uuid.uuid4().hex[:6]}@teste.local", "teste-termos-imob"
    admin = await raw.users.find_one({"email": "admin@luhimoveis.com.br"}, {"termos_aceitos_em": 1, "termos_versao_aceita": 1, "termos_aceites": 1})
    await raw.users.insert_one({"id": uid, "name": "TESTE TERMOS CORRETOR", "email": email, "role": "CORRETOR", "active": True, "imobiliaria_id": "luh",
                                "cadastro_completo": True, "termos_aceitos_em": "2025-01-01T00:00:00+00:00", "password_hash": hash_password("Teste@123"), "must_change_password": False})
    try:
        _, idn = req("/public/identidade")
        ok("Luciana Alencar Venancio Imobiliária, CNPJ 12.314.900/0001-92" in idn["termos_texto"] and "luhimoveis@gmail.com" in idn["privacidade_texto"] and "{EMPRESA}" not in idn["termos_texto"], "LUH: textos padrão preenchidos")
        ok(bool(idn.get("termos_atualizado_em") and idn.get("privacidade_atualizado_em")), f"data da última versão: {idn.get('termos_atualizado_em')}")
        _, t = req("/auth/login", body={"email": email, "password": "Teste@123", "forcar": True})
        tk = t["token"]
        _, me = req("/auth/me", tk)
        ok(me["cadastro_status"] == "termos", f"aceite antigo sem versão -> tela de aceite ({me['cadastro_status']})")
        c, _ = req("/leads", tk)
        ok(c == 403, f"outras telas bloqueadas até aceitar ({c})")
        c, a = req("/termos/aceitar", tk, {})
        ok(c == 200 and a["termos_versao_aceita"] == idn["termos_versao"], "Li e aceito registra data/hora e versão")
        _, me = req("/auth/me", tk)
        ok(me["cadastro_status"] is None, "depois do aceite: acesso liberado")
        u = await raw.users.find_one({"id": uid})
        ok(len(u.get("termos_aceites", [])) == 1, "histórico de aceites gravado")
        _, ta = req("/auth/login", body={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
        _, s = req("/sobre", ta["token"])
        body = {k: s.get(k, "") for k in ("suporte_whatsapp", "suporte_email", "termos_url", "privacidade_url", "termos_texto", "privacidade_texto")}
        c, r = req("/config/sobre", ta["token"], {**body, "termos_texto": body["termos_texto"] + "\n(teste)"}, "PUT")
        ok(c == 200 and r["nova_versao"], "editar texto gera nova versão")
        import termos_padrao  # noqa
        await asyncio.sleep(0.1)
        _, me = req("/auth/me", tk)
        ok(me["cadastro_status"] == "termos", "versão nova -> corretor aceita de novo")
        c, r = req("/config/sobre", ta["token"], {**body, "termos_texto": body["termos_texto"] + "\n(teste)", "suporte_email": "x@y.z"}, "PUT")
        ok(c == 200 and not r["nova_versao"], "mudar só o suporte não gera nova versão")
        # nova imobiliária: padrão com os dados dela; nunca sobrescreve texto existente
        import tenant
        tok = tenant._atual.set(fake)
        try:
            await raw.settings.insert_one({"id": "company", "imobiliaria_id": fake, "razao_social": "IMOB TESTE LTDA", "cnpj": "11222333000181", "email": "contato@imobteste.local"})
            p1 = await termos_padrao.garantir()
            s1 = await raw.settings.find_one({"id": "sobre", "imobiliaria_id": fake})
            ok(p1 and "IMOB TESTE LTDA, CNPJ 11.222.333/0001-81" in s1["termos_texto"] and "contato@imobteste.local" in s1["privacidade_texto"], "nova imobiliária: texto com nome/CNPJ/e-mail dela")
            await raw.settings.update_one({"_id": s1["_id"]}, {"$set": {"termos_texto": "TEXTO PRÓPRIO"}})
            p2 = await termos_padrao.garantir()
            s2 = await raw.settings.find_one({"id": "sobre", "imobiliaria_id": fake})
            ok(not p2 and s2["termos_texto"] == "TEXTO PRÓPRIO" and s2["termos_versao"] == s1["termos_versao"], "idempotente: não sobrescreve nem muda versão")
        finally:
            tenant._atual.reset(tok)
    finally:
        await raw.settings.replace_one({"_id": sobre0["_id"]}, sobre0)
        try:  # limpa o cache do servidor (versão vigente) passando pela API, sem mudar nada
            _, ta2 = req("/auth/login", body={"email": "admin@luhimoveis.com.br", "password": "Admin@123", "forcar": True})
            _, s0 = req("/sobre", ta2["token"])
            req("/config/sobre", ta2["token"], {k: s0.get(k, "") for k in ("suporte_whatsapp", "suporte_email", "termos_url", "privacidade_url", "termos_texto", "privacidade_texto")}, "PUT")
        except Exception as e:
            print("aviso: cache do servidor expira em 30s", e)
        await raw.settings.delete_many({"imobiliaria_id": fake})
        await raw.users.update_one({"_id": admin["_id"]}, {"$set": {k: admin.get(k) for k in ("termos_aceitos_em", "termos_versao_aceita")}, **({"$unset": {"termos_aceites": ""}} if "termos_aceites" not in admin else {})})
        await raw.users.delete_one({"id": uid})
        await raw.sessions.delete_many({"user_id": uid})
        import termos_padrao
        termos_padrao.limpar_cache()
        print("limpeza: sobre restaurado, usuário TESTE e imobiliária fictícia removidos")
    print("FALHAS:", falhas)

asyncio.run(main())
