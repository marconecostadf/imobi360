"""ETAPA 8 (dados TESTE; avisos capturados/só TESTE): aceite LGPD (links e cadastro) com data/hora/IP, registro de acesso, CPF mascarado,
exportar/excluir titular de teste, backup manual e automático, restauração em banco separado, falha simulada → Administrador avisado.
Apaga SOMENTE o que criou (o backup real bem-sucedido fica guardado, marcado como do teste)."""
import asyncio, json, sys
from datetime import datetime
sys.path.insert(0, "/app/backend")
from starlette.requests import Request
import server  # noqa: F401
import core, tenant
import routes_people as rp
import routes_rodada2 as r2
import lgpd_backup as lb
from tenant import LUH

NOT = []


async def cap(event, title, message, **k):
    NOT.append({"event": event, "para": set(k.get("extra_users") or []), "critico": k.get("critico")})

lb.notify = cap
db = core.db
OK, FAIL = [], []
U, P = [], []
REQ = lambda ip="203.0.113.7": Request({"type": "http", "headers": [(b"x-forwarded-for", ip.encode())], "client": (ip, 1)})  # noqa: E731


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def user(uid, role):
    u = {"id": uid, "name": f"TEST E8 {role}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True}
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
    bk_ids = []
    try:
        A = await user("TEST_E8_ADM", "ADMIN")
        C = await user("TEST_E8_COR", "CORRETOR")
        base = dict(nome="TEST TITULAR E8", tipos=["cliente"], doc_numero="529.982.247-25", whatsapp="61999990088", email="test_e8@example.invalid", estado_civil="Solteiro(a)", data_nascimento="1990-01-01")
        e = await erro(rp.create_person(rp.PersonIn(**base), REQ(), C))
        chk("cadastro de cliente SEM aceite LGPD é recusado", "aceite LGPD" in str(e), e)
        pid = (await rp.create_person(rp.PersonIn(**base, aceite_lgpd=True), REQ(), C))["id"]
        P.append(pid)
        pe = await db.people.find_one({"id": pid}, {"_id": 0})
        ac = pe.get("lgpd_aceite") or {}
        chk("aceite gravado com data/hora, IP e texto (nome da imobiliária)", ac.get("em") and ac.get("ip") == "203.0.113.7" and "conforme a LGPD" in ac.get("texto", "") and "[nome" not in ac.get("texto", ""), ac)
        chk("cadastro nasce TESTE", pe.get("teste") is True)
        # texto editável pelo Administrador
        await lb.salvar_texto(lb.TextoIn(texto_aceite="TEST Autorizo o uso dos meus dados com a [nome da imobiliária], conforme a LGPD."), A)
        chk("texto do aceite editável pelo Administrador", (await lb.ver_texto(A))["texto"].startswith("TEST Autorizo"))
        chk("corretor não edita o texto", "Administrador" in str(await erro(lb.salvar_texto(lb.TextoIn(texto_aceite="x" * 30), C))))
        D = await user("TEST_E8_DIR", "DIRETOR")
        await lb.salvar_texto(lb.TextoIn(texto_aceite="TEST Autorizo o uso dos meus dados com a [nome da imobiliária], conforme a LGPD."), D)
        chk("Diretor (como Gerente Adm.) edita o texto do aceite e vê a config do backup", (await lb.ver_cfg(D))["retencao_dias"] >= 1)
        chk("Diretor não vê o registro de acessos (somente Administrador)", "Administrador" in str(await erro(lb.acessos(user=D))))
        # link público (autocadastro)
        lk = await r2.gerar_link(r2.AutoLinkIn(nome="TEST Link E8", telefone="", canal="copiar", origem="tela_autocadastro"), C)
        a = await db.autocadastros.find_one({"id": lk["id"]}, {"_id": 0})
        tok = a["token"]
        tenant.modo_teste.reset(t0); tenant._atual.set(None); tenant.publico.set(True)
        pub = await r2.pub_auto(tok)
        chk("link público mostra o texto do aceite", pub.get("lgpd_texto", "").startswith("TEST Autorizo"), pub.get("lgpd_texto"))
        await db.bruto.autocadastros.update_one({"id": lk["id"]}, {"$set": {"aberto_em": core.iso(core.now() - core.timedelta(seconds=30))}})
        dados = {"nome": "TEST Link E8", "doc_numero": "111.444.777-35", "data_nascimento": "1991-02-02", "whatsapp": "+5561999990089", "estado_civil": "Solteiro(a)"}
        chk("link público SEM aceite é recusado", "Privacidade" in str(await erro(r2.enviar_auto(tok, r2.PubAutoIn(dados=dados, aceite_lgpd=False), REQ("198.51.100.4")))))
        await r2.enviar_auto(tok, r2.PubAutoIn(dados=dados, aceite_lgpd=True), REQ("198.51.100.4"))
        a = await db.bruto.autocadastros.find_one({"id": lk["id"]}, {"_id": 0})
        chk("aceite do link gravado com data/hora e IP", (a.get("lgpd_aceite") or {}).get("ip") == "198.51.100.4" and a["lgpd_aceite"].get("em"), a.get("lgpd_aceite"))
        tenant.publico.set(False); tenant.definir(LUH); t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
        # CPF mascarado na lista; completo ao abrir (acesso registrado)
        lst = [x for x in await rp.list_people(q="TEST TITULAR E8", user=C) if x["id"] == pid]
        chk("CPF mascarado na lista (***.982.247-**)", lst and lst[0]["doc_numero"] == "***.982.247-**", lst and lst[0]["doc_numero"])
        full = await rp.get_person(pid, REQ(), C)
        chk("CPF completo ao abrir o registro", full["doc_numero"] == "52998224725")
        ac = await db.acessos_sensiveis.find_one({"registro_id": pid, "acao": "visualizou", "user_id": C["id"]}, {"_id": 0})
        chk("abrir o CPF → acesso registrado (usuário, data/hora, registro, ação, IP)", ac and ac["em"] and ac["ip"] == "203.0.113.7", ac)
        up = {k: v for k, v in full.items() if k not in ("checklist_documentos", "historico", "documentos", "_id")}
        up["doc_numero"] = "52998224725"
        await rp.update_person(pid, rp.PersonIn(**{**up, "profissao": "TEST"}), REQ(), C)
        chk("alterar dados → acesso registrado", await db.acessos_sensiveis.find_one({"registro_id": pid, "acao": "alterou"}))
        f = await core.store_file(b"%PDF TEST E8", "rg-test.pdf", "application/pdf", f"pessoas/{pid}", C["id"])
        await rp.get_file(f["id"], REQ(), C)
        chk("baixar documento anexado → acesso registrado", await db.acessos_sensiveis.find_one({"registro_id": f["id"], "acao": "baixou"}))
        # tela do Administrador (filtros + exportação)
        chk("consulta somente Administrador", "Administrador" in str(await erro(lb.acessos(user=C))))
        q = await lb.acessos(registro_id=pid, user=A)
        chk("consulta com filtro por registro", q["total"] >= 2 and all(x["registro_id"] == pid for x in q["items"]))
        csvr = await lb.acessos_csv(registro_id=pid, user=A)
        chk("exportação CSV", b"Data/hora;Usu" in csvr.body and pid.encode() in csvr.body)
        # exportar / excluir titular
        ex = json.loads((await lb.exportar(pid, REQ(), A)).body)
        chk("exportar dados do titular de teste (dados, arquivos, acessos)", ex["titular"]["doc_numero"] == "52998224725" and ex["arquivos"] and ex["acessos_registrados"])
        await db.propostas.insert_one({"id": "TEST_E8_PROP", "cliente_id": pid, "status": "aprovada"})
        chk("exclusão bloqueada se houver contrato/proposta (registrada)", "obrigação" in str(await erro(lb.excluir(pid, lb.ExcluirIn(motivo="TEST pedido do titular", confirmar=True), REQ(), A))))
        await db.bruto.propostas.delete_one({"id": "TEST_E8_PROP"})
        await lb.excluir(pid, lb.ExcluirIn(motivo="TEST pedido do titular", confirmar=True), REQ(), A)
        pe = await db.people.find_one({"id": pid}, {"_id": 0})
        fr = await db.files.find_one({"id": f["id"]}, {"_id": 0})
        chk("exclusão a pedido: dados anonimizados, documento apagado, registro mantido", pe["nome"].startswith("TITULAR EXCLUÍDO") and not pe.get("doc_numero") and fr["is_deleted"] and await db.lgpd_pedidos.count_documents({"pessoa_id": pid}) == 2)
        # BACKUP
        n0 = await db.bruto.files.count_documents({"is_deleted": False})
        r = await lb.fazer_backup("teste_etapa8_manual", A["name"]); bk_ids.append(r["id"])
        chk("backup manual com sucesso (banco + arquivos)", r["status"] == "sucesso" and r["tamanho"] > 1000 and r["documentos"] > 100 and r["arquivos_total"] >= n0, {k: r.get(k) for k in ("status", "tamanho", "documentos", "arquivos_total", "arquivos_falhas", "erro")})
        chk("backup guardado na área separada do Object Storage", r["caminho"].startswith(lb.BK_PREFIX + "/db/"))
        await db.bruto.backups.update_many({"origem": "automatico", "em": {"$gte": core.iso(core.now() - core.timedelta(hours=24))}}, {"$set": {"origem": "automatico_pausado_teste"}})  # deixa o tick rodar
        hoje = datetime.now(lb.TZ)
        h, m = map(int, (await lb.bk_cfg())["hora"].split(":"))
        antes = await lb.backup_tick(hoje.replace(hour=h, minute=m) - core.timedelta(minutes=1)) if h or m else None
        auto = await lb.backup_tick(hoje.replace(hour=h, minute=m, second=5))
        if auto:
            bk_ids.append(auto["id"])
        chk("backup automático no horário (antes não roda)", antes is None and auto and auto["status"] == "sucesso", (antes, auto and auto.get("status")))
        chk("automático não repete no mesmo dia", await lb.backup_tick(hoje.replace(hour=h, minute=m, second=30)) is None)
        await db.bruto.backups.update_many({"origem": "automatico_pausado_teste"}, {"$set": {"origem": "automatico"}})
        rs = await lb.restaurar_teste("teste_etapa8", A["name"])
        chk("restauração do último backup em banco SEPARADO com dados e arquivos conferidos", rs["status"] == "sucesso" and rs["banco"].endswith("_restauracao_teste") and not rs["divergencias"] and rs["arquivos_conferidos"] and all(x["ok"] for x in rs["arquivos_conferidos"]), rs)
        nomes = await core.client.list_database_names()
        chk("banco separado apagado depois do teste; sistema em uso intacto", rs["banco"] not in nomes and await db.bruto.people.count_documents({}) >= 1)
        lst = await lb.listar(A)
        chk("tela Backup: data/hora, tamanho, status e relatório de restauração", lst["backups"][0].get("tamanho") is not None and lst["restauracoes"] and "Object Storage" in lst["local"])
        chk("tela Backup só Administrador", "Administrador" in str(await erro(lb.listar(C))))
        NOT.clear()
        f2 = await lb.fazer_backup("teste_etapa8_falha", _falhar=True); bk_ids.append(f2["id"])
        al = [x for x in NOT if x["event"] == "backup.falhou"]
        chk("falha simulada → Administrador avisado (URGENTE)", f2["status"] == "falha" and al and al[0]["critico"] and A["id"] in al[0]["para"], (f2["status"], al))
        NOT.clear()
        await db.bruto.backups.insert_one({"id": "TEST_E8_PRESO", "em": core.iso(core.now() - core.timedelta(hours=2)), "origem": "teste_etapa8", "status": "executando"}); bk_ids.append("TEST_E8_PRESO")
        await lb.backup_tick(hoje.replace(hour=h, minute=m, second=40))
        chk("backup interrompido vira falha e avisa o Administrador", (await db.bruto.backups.find_one({"id": "TEST_E8_PRESO"}))["status"] == "falha" and any(x["event"] == "backup.falhou" for x in NOT))
        from notif_central import classificar
        chk("aviso de falha classificado como URGENTE", classificar("backup.falhou")["prioridade"] == "urgente")
        reais = {u["id"] async for u in db.bruto.users.find({"teste": {"$ne": True}, "role": "ADMIN"}, {"_id": 0, "id": 1})}
        chk("falha simulada não avisou administrador real", not (al and (al[0]["para"] & reais)), al and al[0]["para"] & reais)
    finally:
        tenant.publico.set(False); tenant.definir(LUH)
        tenant.modo_teste.reset(t0)
        b = db.bruto
        await b.people.delete_many({"id": {"$in": P}, "teste": True})
        await b.files.delete_many({"folder": {"$in": [f"pessoas/{x}" for x in P]}, "owner_id": {"$in": U}})
        await b.autocadastros.delete_many({"corretor_id": {"$in": U}, "teste": True})
        await b.acessos_sensiveis.delete_many({"user_id": {"$in": U}})
        await b.lgpd_pedidos.delete_many({"pessoa_id": {"$in": P}})
        await b.backups.delete_many({"id": {"$in": bk_ids}, "status": "falha"})
        await b.backups.update_many({"id": {"$in": bk_ids}}, {"$set": {"obs": "feito pelo teste da Etapa 8"}})
        await b.notifications.delete_many({"user_id": {"$in": U}})
        await b.audit.delete_many({"user_id": {"$in": U}})
        await b.activities.delete_many({"actor_id": {"$in": U}})
        await b.users.delete_many({"id": {"$in": U}, "teste": True})
        await b.settings.update_one({"id": "lgpd", "texto_aceite": {"$regex": "^TEST "}}, {"$unset": {"texto_aceite": ""}})
    print("OK", len(OK)); print("FALHAS", FAIL); print("avisos capturados (nenhum real):", len(NOT))

if __name__ == "__main__":
    asyncio.run(main())
