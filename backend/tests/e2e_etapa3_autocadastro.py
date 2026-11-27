"""ETAPA 3 (dados TESTE marcados; envios bloqueados): botão "Enviar link do autocadastro" – mensagem pronta, telefone, link público, status enviado→aberto→preenchido, link usado/vencido."""
from starlette.requests import Request
import asyncio, sys
from urllib.parse import unquote
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
import routes_rodada2 as r2
from tenant import LUH

ENV = []


async def bloq(*a, **k):
    ENV.append(a[:2])
    return (False, "bloqueado") if k.get("to") else None

for m in list(sys.modules.values()):
    for n in ("send_email", "send_push", "entregar_push", "enfileirar_push"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "notif", "fcm")) and hasattr(m, n):
            setattr(m, n, bloq)

db = core.db
OK, FAIL = [], []


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def main():
    tenant.definir(LUH)
    tk = tenant.modo_teste.set(True)
    tenant.ver_teste.set(True)
    U = {"id": "TEST_E3_COR", "name": "TEST E3 Corretor", "email": "test_e3@example.invalid", "role": "CORRETOR", "active": True, "teste": True}
    await db.users.insert_one(dict(U))
    U["permissions"] = await core.role_perms("CORRETOR")
    try:
        r = await r2.gerar_link(r2.AutoLinkIn(nome="TEST Cliente Etapa3", telefone="+5561999990001", canal="whatsapp", origem="tela_autocadastro"), U)
        msg = unquote(r["whatsapp_url"].split("text=", 1)[1])
        chk("mensagem pronta da tela Autocadastros", msg == f"Olá! Segue o link para você fazer o seu cadastro: {r['link']}", msg)
        chk("WhatsApp com telefone tratado (55 + DDD + 9)", r["whatsapp_url"].startswith("https://wa.me/5561999990001?"), r["whatsapp_url"][:40])
        a = await db.autocadastros.find_one({"id": r["id"]}, {"_id": 0})
        chk("registro nasce marcado TESTE", a.get("teste") is True)
        chk("envio registrado (quem, telefone, data/hora, canal)", a["corretor_nome"] == U["name"] and a["enviado_para"] == "61999990001" and a["created_at"] and a["canal"] == "whatsapp", a)
        chk("status inicial: enviado", a["status"] == "enviado" and not a.get("aberto_em"))
        r_cp = await r2.gerar_link(r2.AutoLinkIn(nome="TEST Cliente Copia", telefone="", canal="copiar", origem="tela_autocadastro"), U)
        chk("copiar link sem telefone", r_cp["link"] and r_cp["whatsapp_url"] is None)
        r_out = await r2.gerar_link(r2.AutoLinkIn(nome="TEST Outra tela", telefone="61999990002", canal="whatsapp"), U)
        cfg = await r2.auto_cfg()
        chk("outras telas continuam com a mensagem de Configurações", "{LINK}" in cfg["mensagem"] and unquote(r_out["whatsapp_url"]).find("Segue o link para você fazer o seu cadastro") < 0)
        tok = a["token"]
        tenant.modo_teste.reset(tk)
        tenant._atual.set(None)
        tenant.publico.set(True)  # como a página pública, sem login
        p = await r2.pub_auto(tok)
        chk("link abre o formulário público sem login", bool(p), p)
        a = await db.bruto.autocadastros.find_one({"id": r["id"]}, {"_id": 0})
        chk("status: aberto (aberto_em gravado)", a["status"] == "enviado" and a.get("aberto_em"))
        await db.bruto.autocadastros.update_one({"id": r["id"]}, {"$set": {"aberto_em": core.iso(core.now() - core.timedelta(seconds=30))}})
        dados = {"nome": "TEST Cliente Etapa3", "doc_numero": "529.982.247-25", "data_nascimento": "1990-01-01", "whatsapp": "+5561999990001", "estado_civil": "Solteiro(a)"}
        await r2.enviar_auto(tok, r2.PubAutoIn(dados=dados, aceite_lgpd=True), Request({"type": "http", "headers": [(b"x-forwarded-for", b"203.0.113.9")], "client": ("203.0.113.9", 1)}))
        a = await db.bruto.autocadastros.find_one({"id": r["id"]}, {"_id": 0})
        chk("preenchimento entra como hoje: status recebido (preenchido – aguardando validação)", a["status"] == "recebido" and a["dados"]["nome"] == "TEST CLIENTE ETAPA3", a["status"])
        try:
            await r2.pub_auto(tok); chk("link usado → mensagem", False, "abriu")
        except core.HTTPException as e:
            chk("link já usado → 'Link expirado – fale com seu corretor'", e.status_code == 410 and "Link expirado" in e.detail, e.detail)
        await db.bruto.autocadastros.update_one({"id": r_cp["id"]}, {"$set": {"expires_at": "2000-01-01T00:00:00+00:00"}})
        a2 = await db.bruto.autocadastros.find_one({"id": r_cp["id"]})
        try:
            await r2.pub_auto(a2["token"]); chk("link vencido → mensagem", False, "abriu")
        except core.HTTPException as e:
            chk("link vencido → 'Link expirado – fale com seu corretor'", e.status_code == 410 and "Link expirado" in e.detail, e.detail)
        ns = await db.bruto.notifications.find({"chave": {"$regex": r["id"]}}, {"_id": 0, "user_id": 1}).to_list(10)
        chk("aviso do preenchimento só para o corretor TESTE", all(n["user_id"] == U["id"] for n in ns), ns)
    finally:
        tenant.publico.set(False)
        tenant.definir(LUH)
        # apaga SOMENTE o que este teste criou (registros do corretor TEST_E3_COR)
        await db.bruto.autocadastros.delete_many({"corretor_id": U["id"], "teste": True})
        await db.bruto.leads.delete_many({"$or": [{"corretor_id": U["id"]}, {"created_by": U["id"]}], "teste": True})
        await db.bruto.activities.delete_many({"actor_id": U["id"], "teste": True})
        await db.bruto.users.delete_many({"id": U["id"], "teste": True})
        await db.bruto.notifications.delete_many({"user_id": U["id"]})
        await db.bruto.audit.delete_many({"user_id": U["id"]})
    print("OK", len(OK)); print("FALHAS", FAIL); print("envios bloqueados:", len(ENV))

if __name__ == "__main__":
    asyncio.run(main())
