"""ETAPA 6 (dados TESTE; notificações capturadas, nenhuma real): código, vitrine, autorização/exclusividade, parceiro, site, aviso a todos (só TESTE), Tenho cliente.
Apaga SOMENTE os registros TESTE que ele mesmo criou."""
import asyncio, io, sys
from datetime import datetime
sys.path.insert(0, "/app/backend")
import server  # noqa: F401
import core, tenant
from fastapi import UploadFile
import avaliacoes as av
import avaliacao_ficha as fi
import aval_tickets as tk
import imoveis_terceiros as it
import routes_imoveis as ri
import notif_horario as nh
from tenant import LUH

NOT = []


async def cap(event, title, message, **k):
    NOT.append({"event": event, "msg": message, "para": set(k.get("extra_users") or []), "link": k.get("link")})

for m in (core, av, fi, tk, it):
    m.notify = cap
for m in list(sys.modules.values()):
    for n in ("send_email", "send_push", "entregar_push", "enfileirar_push"):
        if getattr(m, "__name__", "").startswith(("core", "routes", "notif", "fcm")) and hasattr(m, n):
            setattr(m, n, cap)

db = core.db
OK, FAIL = [], []
IDS = {"users": [], "avaliacoes": [], "imoveis": []}


def chk(n, c, i=""):
    (OK if c else FAIL).append(n + ("" if c else f" → {i}"))


async def user(uid, role, **x):
    u = {"id": uid, "name": f"TEST E6 {role}", "email": f"{uid.lower()}@example.invalid", "role": role, "active": True, "teste": True, **x}
    await db.users.insert_one(dict(u)); IDS["users"].append(uid)
    u["permissions"] = await core.role_perms(role)
    return u


def arq(nome):
    return UploadFile(file=io.BytesIO(b"%PDF-1.4 TEST"), filename=nome, headers={"content-type": "application/pdf"})


async def erro(coro):
    try:
        await coro
    except Exception as e:  # noqa: BLE001
        return getattr(e, "detail", str(e))


async def novo_imovel(C, GA, nome):
    a = await av.criar(av.AvalIn(proprietario={"nome": nome, "telefone": "61999990066"}, imovel={"tipo": "casa"}, inicio=core.iso(core.now() + core.timedelta(days=1))), C)
    IDS["avaliacoes"].append(a["id"])
    dados = {"tipo": "Casa", "conservacao": "Bom", "fachada": [{"uid": "x", "fid": None}], "endereco": {"rua": "TEST Rua", "bairro": "Centro", "cidade": "Brasília", "uf": "DF"},
             "comodos": {"quartos": {"on": True, "linhas": [{}, {}]}, "suite": {"on": True, "linhas": [{}]}, "garagem": {"on": True, "linhas": [{}, {}]}},
             "area_construida": "150", "area_total": "300", "preco_pretendido": "500.000", "preco_estudar": True, "preco_avaliacao": "", "obs": "TEST"}
    await fi.concluir(a["id"], fi.FichaIn(dados=dados, rev=1), C)
    r = await tk.aprovar(a["id"], tk.CapIn(preco="480.000", obs="TEST"), GA)
    IDS["imoveis"].append(r["imovel_id"])
    return r["imovel_id"]


async def main():
    tenant.definir(LUH)
    t0 = tenant.modo_teste.set(True); tenant.ver_teste.set(True)
    try:
        G = await user("TEST_E6_GER", "GERENTE")
        C = await user("TEST_E6_COR", "CORRETOR", superior_id=G["id"])
        C2 = await user("TEST_E6_COR2", "CORRETOR", superior_id=G["id"])
        GA = await user("TEST_E6_GADM", "GERENTE_ADM")
        D = await user("TEST_E6_DIR", "DIRETOR")
        S = await user("TEST_E6_SUP", "SUPERVISOR")
        reais = {u["id"] async for u in db.bruto.users.find({"teste": {"$ne": True}}, {"_id": 0, "id": 1})}
        iid = await novo_imovel(C, GA, "TEST Prop E6")
        im = await ri.detalhe(iid, C)
        chk("código único gerado automaticamente (TESTE-IMV-nnnn)", im["codigo"].startswith("TESTE-IMV-"), im.get("codigo"))
        chk("descrição curta sugerida pela ficha", "3 quarto(s)" in im["descricao_curta"] and "2 vaga(s)" in im["descricao_curta"] and "Centro" in im["descricao_curta"], im.get("descricao_curta"))
        chk("nasce 'Aguardando autorização' sem aviso", im["status"] == "aguardando_autorizacao" and not im.get("avisos") and not im["liberado"])
        chk("aguardando autorização invisível a outro corretor", (await erro(ri.detalhe(iid, C2))) == "Imóvel não encontrado")
        chk("visível ao captador e perfis acima (Gerente)", (await ri.detalhe(iid, G))["id"] == iid)
        chk("busca pelo código", iid in [x["id"] for x in await ri.listar(codigo=im["codigo"][-4:], user=C)])
        chk("site bloqueado antes da autorização assinada", "ASSINADA" in str(await erro(it.site(iid, it.SiteIn(on=True), C))))
        chk("assinada sem emitir é recusada", "Emita" in str(await erro(it.assinada(iid, arq("a.pdf"), C))))
        chk("comissão inválida recusada", "comissão" in str(await erro(it.emitir(iid, it.AutIn(preco=480000, comissao_pct=0, inicio="2026-12-01"), C))))
        r = await it.emitir(iid, it.AutIn(preco=480000, comissao_pct=6, inicio="2026-12-01", prazo_dias=180, exclusividade=True, excl_dias=90, condicoes="TEST", matricula="TEST-123"), C)
        chk("autorização emitida com exclusividade por dias (fim calculado)", r["autorizacao"]["excl_fim"] == "2027-03-01" and r["autorizacao"]["numero"] == 1, r)
        pdf = await it.aut_pdf(iid, C)
        chk("PDF da autorização gerado", pdf.body[:4] == b"%PDF" and len(pdf.body) > 1500)
        chk("emitida ainda NÃO libera nem avisa", not any(x["event"].startswith("imovel.") for x in NOT))
        await it.assinada(iid, arq("assinada.pdf"), C)
        im = await ri.detalhe(iid, C)
        chk("assinada → Disponível + selo AUTORIZAÇÃO ASSINADA + EXCLUSIVIDADE", im["status"] == "disponivel" and im["publicacao"] == "aprovado" and "AUTORIZAÇÃO ASSINADA" in im["selos"] and "EXCLUSIVIDADE" in im["selos"], im["selos"])
        av_ = [x for x in NOT if x["event"] == "imovel.novo"]
        chk("aviso de novo imóvel enviado UMA vez", len(av_) == 1)
        para = av_[0]["para"] if av_ else set()
        chk("aviso chega a corretores, supervisor, gerente, Gerente Adm. e Diretor (TESTE)", {C["id"], C2["id"], S["id"], G["id"], GA["id"], D["id"]} <= para, para)
        chk("aviso NÃO chega a nenhum usuário real", not (para & reais), para & reais)
        chk("texto: código, descrição, preço e COM EXCLUSIVIDADE até", av_ and im["codigo"] in av_[0]["msg"] and "480.000" in av_[0]["msg"] and "COM EXCLUSIVIDADE até 01/03/2027" in av_[0]["msg"], av_ and av_[0]["msg"])
        chk("link do aviso abre o resumo", av_ and av_[0]["link"] == f"/imoveis/resumo/{iid}")
        rs = await it.resumo(iid, C2)
        chk("resumo mostra SÓ foto, código, descrição, valor e selos", set(rs) == {"id", "codigo", "descricao", "valor", "foto_principal_id", "selos", "texto"} and im["codigo"] in rs["texto"])
        chk("abertura registrada", C2["id"] in [x["user_id"] for x in (await db.imoveis.find_one({"id": iid}))["aberto_por"]])
        await it.assinada(iid, arq("assinada2.pdf"), C)
        chk("reanexar não repete o aviso", len([x for x in NOT if x["event"] == "imovel.novo"]) == 1)
        n0 = len(NOT)
        rr = await it.tenho_cliente(iid, it.ClienteIn(obs="TEST cliente quer visitar"), C2)
        chk("Tenho cliente → avisa captador e Gerente", set(rr["avisados"]) == {C["id"], G["id"]} and NOT[n0]["event"] == "imovel.tenho_cliente")
        chk("interessado registrado no imóvel", (await db.imoveis.find_one({"id": iid}))["interessados"][0]["corretor_id"] == C2["id"])
        s = await it.site(iid, it.SiteIn(on=True), C)
        chk("publicar no site (aguardando integração) + histórico", s["site"]["status"] == "aguardando_integracao" and "NO SITE" in (await ri.detalhe(iid, C))["selos"])
        sd = await it.site_dados(iid, C)
        chk("dados p/ site sem proprietário e sem número", "proprietarios" not in sd and "numero" not in sd and sd["bairro"] == "Centro")
        await it.site(iid, it.SiteIn(on=False), C)
        chk("desmarcar → marcado para sair", (await db.imoveis.find_one({"id": iid}))["site"]["status"] == "marcado_para_sair")
        chk("Tenho cliente com lead não visível é recusado", "Lead" in str(await erro(it.tenho_cliente(iid, it.ClienteIn(lead_id="TEST_LEAD_INEXISTENTE"), C2))))
        await it.emitir(iid, it.AutIn(preco=490000, comissao_pct=6, inicio="2026-12-01", prazo_dias=180, exclusividade=True, excl_dias=90), C)
        im = await ri.detalhe(iid, C)
        chk("reemitir autorização (preço novo) mantém o imóvel liberado, nova pendente de assinatura", im["liberado"] and im["autorizacao"]["nova_pendente_assinatura"] and im["autorizacao"]["numero"] == 2)
        await it.assinada(iid, arq("assinada3.pdf"), C)
        chk("nova assinada anexada e aviso de novo não se repete", not (await db.imoveis.find_one({"id": iid}))["autorizacao"]["nova_pendente_assinatura"] and len([x for x in NOT if x["event"] == "imovel.novo"]) == 1)
        fotos = ["TEST_F1", "TEST_F2"]
        await db.imoveis.update_one({"id": iid}, {"$set": {"fotos": fotos}})
        await it.vitrine(iid, it.VitrineIn(descricao_curta="TEST Casa 3 quartos", foto_principal_id="TEST_F2"), C)
        chk("escolher foto principal e editar descrição", (await db.imoveis.find_one({"id": iid}))["foto_principal_id"] == "TEST_F2")
        chk("foto principal fora do imóvel recusada", "fotos" in str(await erro(it.vitrine(iid, it.VitrineIn(foto_principal_id="X"), C))))
        chk("outro corretor não altera", "permissão" in str(await erro(it.vitrine(iid, it.VitrineIn(descricao_curta="x"), C2))))
        # exclusividade: cronômetro e avisos 30/15/7/0 (dias simulados)
        n0 = len(NOT)
        from datetime import date
        for d, cor in ((date(2026, 12, 15), "verde"), (date(2027, 1, 30), "amarelo"), (date(2027, 2, 20), "vermelho")):
            chk(f"cronômetro {cor} ({d})", it.excl_info(await db.imoveis.find_one({"id": iid}), d)["cor"] == cor)
        for d in (date(2026, 12, 15), date(2027, 1, 30), date(2027, 1, 30), date(2027, 2, 14), date(2027, 2, 22), date(2027, 3, 1), date(2027, 3, 5)):
            await it.exclusividade_tick(d, so_ids=[iid])
        ex = [x for x in NOT[n0:] if x["event"] == "imovel.exclusividade_prazo"]
        chk("avisos 30, 15, 7 e vencimento – uma vez cada", len(ex) == 4 and "VENCEU" in ex[-1]["msg"], [x["msg"] for x in ex])
        chk("avisos ao captador e ao Gerente", all(x["para"] == {C["id"], G["id"]} for x in ex))
        chk("vencida → selo EXCLUSIVIDADE VENCIDA", "EXCLUSIVIDADE VENCIDA" in it.selos({**await db.imoveis.find_one({"id": iid}, {"_id": 0}), "autorizacao": {**(await db.imoveis.find_one({"id": iid}))["autorizacao"], "excl_fim": "2026-01-01"}}))
        # parceiro
        iid2 = await novo_imovel(C, GA, "TEST Prop E6 Parceiro")
        chk("divisão que não soma 100% recusada", "100%" in str(await erro(it.parceiro(iid2, it.ParcIn(on=True, nome="TEST Imob Parceira", div_imobiliaria=60, div_parceiro=30), C))))
        await it.parceiro(iid2, it.ParcIn(on=True, nome="TEST Imob Parceira", creci="TEST-1", telefone="(61) 99999-0000", div_imobiliaria=50, div_parceiro=50), C)
        chk("parceiro salvo e reaproveitável", any(p["nome"] == "TEST Imob Parceira" for p in await it.parceiros(C)))
        n0 = len(NOT)
        await it.parceria(iid2, arq("acordo.pdf"), C)
        im2 = await ri.detalhe(iid2, C)
        chk("PARCERIA CONFIRMADA libera sem autorização + selo PARCEIRO", im2["status"] == "disponivel" and "PARCEIRO" in im2["selos"] and im2["liberado"])
        a2 = [x for x in NOT[n0:] if x["event"] == "imovel.novo"]
        chk("aviso do imóvel de parceiro diz PARCEIRO e só TESTE", len(a2) == 1 and "PARCEIRO" in a2[0]["msg"] and not (a2[0]["para"] & reais))
        # push fora da faixa → início da próxima faixa
        t = datetime(2026, 12, 1, 23, 30, tzinfo=nh.TZ)
        p = nh.inicio_proxima_faixa({"notif_horario": {"inicio": "08:00", "fim": "20:00"}}, t)
        chk("push fora da faixa adiado para 08:00 do dia seguinte", p.isoformat().startswith("2026-12-02T08:00"), p)
        p = nh.inicio_proxima_faixa({"notif_horario": {"inicio": "08:00", "fim": "20:00"}}, datetime(2026, 12, 1, 6, 0, tzinfo=nh.TZ))
        chk("antes da faixa → 08:00 do mesmo dia", p.isoformat().startswith("2026-12-01T08:00"), p)
        dp = lambda r: {x for x in core.DEFAULT_ROLE_PERMS[r] if x.startswith("imoveis")}  # noqa: E731
        chk("padrão: Diretor e Gerente Adm. com as mesmas permissões de imóveis", dp("DIRETOR") == dp("GERENTE_ADM") == {"imoveis.ver", "imoveis.editar", "imoveis.aprovar"})
        sem = sorted(set(x for x in GA["permissions"] if x.startswith("imoveis")) - set(D["permissions"]))
        if sem:
            print("ATENÇÃO: na configuração salva desta imobiliária o DIRETOR está sem:", sem)
    finally:
        tenant.modo_teste.reset(t0)
        for aid in IDS["avaliacoes"]:
            for col in ("aval_fichas", "aval_tickets", "agenda", "aval_excluidas"):
                await db.bruto[col].delete_many({"avaliacao_id": aid, "teste": True})
            await db.bruto.avaliacoes.delete_many({"id": aid, "teste": True})
        await db.bruto.imoveis.delete_many({"id": {"$in": IDS["imoveis"]}, "teste": True})
        await db.bruto.files.delete_many({"meta.imovel_id": {"$in": IDS["imoveis"]}, "owner_id": {"$in": IDS["users"]}})
        await db.bruto.parceiros.delete_many({"nome": "TEST Imob Parceira", "creci": "TEST-1"})
        await db.bruto.users.delete_many({"id": {"$in": IDS["users"]}, "teste": True})
        await db.bruto.audit.delete_many({"user_id": {"$in": IDS["users"]}})
        await db.bruto.activities.delete_many({"user_id": {"$in": IDS["users"]}, "teste": True})
    print("OK", len(OK)); print("FALHAS", FAIL); print("notificações capturadas (nenhuma real):", len(NOT))

if __name__ == "__main__":
    asyncio.run(main())
