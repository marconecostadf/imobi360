import asyncio
import logging
import os
from contextlib import suppress

from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from core import db, client, init_storage, logger
from seed import seed
import routes_users
import routes_rodada2
import routes_notif
import routes_leads_edit
import routes_origens
import routes_aniversarios
import escala_regras
import escala_turnos
import local_exclusoes
import escala_erros
import marca_cliente
import routes_impressao
import roleta_painel
import routes_pref_produto
import escala_ciclo
import escala_manual
import escala_lixeira
import escala_vagas
import contas_vinculadas
import lead_exclusao
import orc_limpeza
import lead_reentrada
import notif_horario
import clonar_acesso
import routes_rodada11b
import routes_saidas
import routes_auth
import routes_people
import routes_loteamentos
import routes_mensagens
import routes_extracao
import routes_financeiro
import routes_app
import routes_comercial
import routes_misc
import routes_propostas
import routes_imoveis
import routes_leads
import routes_sdr
import roleta_escala
import escala_vinculo
import represados  # noqa: E402
import captacao  # noqa: E402
import captacao_links  # noqa: E402
import whats_pref
import plantao_avisos
import version_build
import kanban_colunas
import routes_crm
import routes_escala
import routes_meucrm
import roleta_plantao
import fcm
import routes_precontrato
import routes_imobiliarias
import rodada_crm
import avaliacoes
import sessoes_multi
import rodada_import
import tel_import
import chaves
import materiais
import fu_efetividade

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")

app = FastAPI(title="Imobi360 - LUH IMÓVEIS")


@app.middleware("http")
async def _erros_escala(request, call_next):
    import escala_erros
    return await escala_erros.capturar(request, call_next)


APK_LIVRE = {"/api/auth/me", "/api/meta", "/api/sobre", "/api/termos/aceitar"}
APK_LIVRE_PREFIXOS = ("/api/auth/", "/api/app/versao/", "/api/public/")


@app.middleware("http")
async def _apk_substituido(request, call_next):
    """APK antigo (okhttp/Expo): só login, versão e a tela de substituição funcionam; o resto avisa que o app foi substituído."""
    ua = request.headers.get("user-agent", "")
    if request.url.path.startswith("/api/") and (ua.startswith("okhttp") or "CentralVendas" in ua or "Expo" in ua) and request.url.path.rstrip("/") not in APK_LIVRE | {"/api/app/versao"} and not request.url.path.startswith(APK_LIVRE_PREFIXOS):
        from fastapi.responses import JSONResponse
        return JSONResponse({"detail": "Este aplicativo foi substituído. Toque para instalar o Imobi360", "substituido": True}, status_code=410)
    return await call_next(request)


@app.middleware("http")
async def _pedido_publico(request, call_next):
    """Rotas públicas por token: a imobiliária vem do registro encontrado (tenant.publico)."""
    import tenant
    if not request.url.path.startswith("/api/public/"):
        return await call_next(request)
    tenant.publico.set(True)
    origem = {}
    tenant.origem.set(origem)
    imob = request.query_params.get("imob")
    if imob and any(request.url.path.startswith(p) for p in tenant.ROTAS_MARCA) and await db.bruto.imobiliarias.find_one({"id": imob, "status": "ativa"}, {"_id": 1}):
        tenant.definir(imob)
        origem["tid"] = imob
    resp = await call_next(request)
    if origem.get("tid"):
        resp.headers["X-Imobiliaria"] = origem["tid"]
    return resp
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"app": "Imobi360", "ok": True}


import pwa  # noqa: E402
import regressao_api, dados_teste, avaliacao_ficha, aval_tickets, imoveis_terceiros, notif_central, lgpd_backup, novidades, painel_diretor, diag_datas, interesses, flyers, escala_ofertas, proposta_alteracao, cadastro_link, aval_opcoes  # noqa: E402
import corretor_resp  # noqa: E402
import cadencia  # noqa: E402
import termo_visita  # noqa: E402
import lead_auditoria  # noqa: E402
import andamento  # noqa: E402
import site_publico  # noqa: E402
import simulador_app  # noqa: E402
import excluir_usuario  # noqa: E402
import roleta_pedidos  # noqa: E402
for m in (roleta_pedidos, andamento, excluir_usuario, simulador_app, site_publico, lead_auditoria, cadencia, termo_visita, corretor_resp, escala_vinculo, captacao, captacao_links, represados, pwa, aval_opcoes, cadastro_link, proposta_alteracao, escala_ofertas, interesses, flyers, diag_datas, painel_diretor, novidades, lgpd_backup, notif_central, imoveis_terceiros, aval_tickets, avaliacao_ficha, regressao_api, dados_teste, roleta_escala, whats_pref, plantao_avisos, version_build, kanban_colunas, marca_cliente, escala_erros, local_exclusoes, contas_vinculadas, escala_vagas, escala_manual, escala_lixeira, routes_rodada11b, routes_app, routes_users, routes_auth, routes_people, routes_loteamentos, routes_comercial, routes_misc, routes_propostas, routes_imoveis, routes_leads, routes_sdr, routes_crm, routes_escala, routes_meucrm, routes_mensagens, routes_extracao, routes_financeiro, routes_rodada2, routes_notif, routes_leads_edit, routes_saidas, roleta_plantao, fcm, lead_exclusao, lead_reentrada, notif_horario, clonar_acesso, routes_origens, routes_aniversarios, escala_regras, escala_turnos, routes_impressao, roleta_painel, routes_pref_produto, escala_ciclo, routes_precontrato, routes_imobiliarias, rodada_crm, avaliacoes, sessoes_multi, rodada_import, tel_import, chaves, materiais, fu_efetividade):
    api.include_router(m.router)
app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Imobiliaria"],
)


JOBS_IMOBILIARIA = {}


def iniciar_jobs_imobiliaria(tid):
    """Sobe os jobs de dados da imobiliária (idempotente; chamado no início e ao aprovar/reativar)."""
    import tenant
    if tid in JOBS_IMOBILIARIA:
        return
    JOBS_IMOBILIARIA[tid] = [tenant.iniciar_job(f, tid) for f in (
        routes_comercial.reservas_job, routes_imoveis.documentos_job, routes_leads.agenda_job, routes_mensagens.mensagens_job,
        routes_aniversarios.aniversarios_job, escala_regras.conflitos_job, routes_financeiro.fin_job, routes_leads.cadastro_incompleto_job,
        routes_rodada2.lembrete_auto_job, routes_saidas.recontato_job, cadastro_link.job, pwa.job, orc_limpeza.job, lead_auditoria.job)]


def parar_jobs_imobiliaria(tid):
    for t in JOBS_IMOBILIARIA.pop(tid, []):
        t.cancel()


@app.on_event("startup")
async def startup():
    import tenant
    await tenant.migrar(db)
    _r = await db.bruto.plantao_locais.update_many({"um_plantao_por_dia": {"$exists": False}}, {"$set": {"um_plantao_por_dia": False}})
    logging.getLogger("central").info(f"locais: parâmetro um_plantao_por_dia desligado em {_r.modified_count} local(is)")
    n11 = 0  # Etapa 11: locais com 2 períodos recebem a quantidade que reproduz a regra atual (cada turno com as suas vagas)
    async for lc in db.bruto.plantao_locais.find({"qtd_corretores_dia": {"$exists": False}}, {"_id": 0, "id": 1, "periodos": 1}):
        pers = lc.get("periodos") or []
        try:
            v = max(2, sum(int((p or {}).get("vagas") or 1) for p in pers)) if len(pers) == 2 else None
        except (TypeError, ValueError, AttributeError):
            v = 2 if len(pers) == 2 else None
        await db.bruto.plantao_locais.update_one({"id": lc["id"], "qtd_corretores_dia": {"$exists": False}}, {"$set": {"qtd_corretores_dia": v}})
        n11 += 1
    logging.getLogger("central").info(f"locais: quantidade de corretores no dia preenchida em {n11} local(is)")
    _tok = tenant.definir(tenant.LUH)  # rotinas de seed/migração antigas: só nos dados da LUH (nunca gravam em outra imobiliária)
    await seed()
    with suppress(Exception):
        await routes_origens.seed_origens()
        await captacao.garantir_origens()
    from routes_app import pasta_seed
    await pasta_seed()
    with suppress(Exception):
        await novidades.seed()
    from datetime import datetime as _dt, timezone as _tz, timedelta as _td
    agora = _dt.now(_tz.utc)
    await db.webauthn_challenges.delete_many({"expires_at": {"$lt": agora.isoformat()}})
    await db.sessions.delete_many({"$or": [{"expires_at": {"$lt": agora.isoformat()}}, {"revoked": True, "revoked_at": {"$lt": (agora - _td(days=30)).isoformat()}}]})
    await db.sessions.create_index("refresh_hash")
    await db.webauthn_credentials.create_index("credential_id", unique=True)
    perm = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    if perm and perm.get("roles"):
        from core import DEFAULT_ROLE_PERMS
        novas = ["usuarios.excluir", "escala.local_exclusoes", "usuarios.resetar_senha", "leads.gerenciar", "leads.ver", "agenda.ver", "agenda.equipe", "equipe.editar", "roleta.gerenciar", "orcamento.solicitar", "solicitacoes.atender", "comissao.ver", "leads.whatsapp", "leads.distribuir", "roleta.plantao", "config.equipe", "roleta.ordem", "escala.montar", "escala.indisponibilidades", "escala.indisp_escala", "escala.regras_quebradas", "escala.excluir_rascunho", "escala.excluir_publicada", "escala.excluir_total", "escala.restaurar", "escala.local_um_plantao"]
        for r, ps in DEFAULT_ROLE_PERMS.items():
            add = [p for p in novas if p in ps and p not in perm["roles"].get(r, []) and p not in perm.get("migrated", [])]
            if add:
                await db.settings.update_one({"id": "permissions"}, {"$addToSet": {f"roles.{r}": {"$each": add}}})
        await db.settings.update_one({"id": "permissions"}, {"$addToSet": {"migrated": {"$each": novas}}})
        if "sdr_r2" not in perm.get("migrated", []):
            await db.settings.update_one({"id": "permissions"}, {"$pull": {"roles.SDR": "propostas.emitir"}})
            await db.settings.update_one({"id": "permissions"}, {"$addToSet": {"roles.SDR": {"$each": ["agenda.ver", "orcamento.criar"]}, "migrated": "sdr_r2"}})
    for col in ("propostas", "orcamentos"):
        top = await db[col].find_one({}, {"_id": 0, "numero": 1}, sort=[("numero", -1)])
        await db.counters.update_one({"id": col}, {"$max": {"seq": (top or {}).get("numero") or 0}}, upsert=True)
        seen = set()
        async for d in db[col].find({}, {"_id": 0, "id": 1, "numero": 1}).sort("created_at", 1):
            if d.get("numero") in seen:
                c = await db.counters.find_one_and_update({"id": col}, {"$inc": {"seq": 1}}, return_document=True)
                await db[col].update_one({"id": d["id"]}, {"$set": {"numero": c["seq"]}})
            seen.add(d.get("numero"))
        try:  # numeração própria por imobiliária: único por (imobiliaria_id, numero)
            if "numero_1" in await db.bruto[col].index_information():
                await db.bruto[col].drop_index("numero_1")
            await db.bruto[col].create_index([("imobiliaria_id", 1), ("numero", 1)], unique=True)
        except Exception as e:
            logger.error(f"índice numero {col}: {e}")
    import recuperacao
    await recuperacao.executar()
    try:  # indisponibilidades: restrições antigas viram tipo "dias da semana", dia todo (continuam valendo)
        r = await db.bruto.escala_restricoes.update_many({"tipo": {"$exists": False}}, {"$set": {"tipo": "semana", "turno": "dia", "datas": []}})
        if r.modified_count:
            logger.info(f"indisponibilidades: {r.modified_count} restrição(ões) migrada(s)")
    except Exception as e:
        logger.error(f"indisponibilidades migração: {e}")
    try:  # varredura do nome: texto de acesso salvo ainda com o nome antigo
        n = 0
        async for s_ in db.bruto.settings.find({"id": "mensagens"}, {"_id": 0}):
            upd = {k: v.replace("Central de Vendas", "Imobi360").replace("CENTRAL DE VENDAS", "IMOBI360") for k, v in s_.items() if isinstance(v, str) and ("Central de Vendas" in v or "CENTRAL DE VENDAS" in v)}
            if upd:
                await db.bruto.settings.update_one({"id": "mensagens", "imobiliaria_id": s_.get("imobiliaria_id")}, {"$set": upd})
                n += 1
        if n:
            logger.info(f"nome Imobi360: {n} configuração(ões) de mensagens atualizada(s)")
    except Exception as e:
        logger.error(f"nome Imobi360 mensagens: {e}")
    try:  # caso KLESIA: aprovado incompleto já com cadastro completo volta para escala/roleta (só esta marca muda)
        from core import cadastro_faltando
        liberados = 0
        async for u in db.bruto.users.find({"incompleto_aprovado": True, "cadastro_completo": True}, {"_id": 0, "password_hash": 0}):
            if not cadastro_faltando(u):
                r = await db.bruto.users.update_one({"id": u["id"], "incompleto_aprovado": True}, {"$set": {"incompleto_aprovado": False}})
                liberados += r.modified_count
        logger.info(f"correção aprovado incompleto já completo: {liberados} usuário(s) liberado(s)")
    except Exception as e:
        logger.error(f"correção aprovado incompleto: {e}")
    try:
        await asyncio.to_thread(init_storage)
    except Exception as e:
        logger.error(f"Storage init falhou: {e}")
    tenant._atual.reset(_tok)
    # jobs globais (fila de push e avisos de versão): uma vez só
    app.state.job6 = asyncio.create_task(routes_app.versoes_job())
    app.state.job7 = asyncio.create_task(routes_notif.fila_job())
    # jobs de dados: um por imobiliária ativa (leads, corretores, plantões e avisos nunca se misturam)
    import tenant
    import termos_padrao
    n_termos = 0
    for tid in {tenant.LUH, *await tenant.ativas(db)}:
        _tok = tenant._atual.set(tid)
        try:
            n_termos += await termos_padrao.garantir()
        finally:
            tenant._atual.reset(_tok)
    logger.info(f"termos/privacidade padrão: preenchidos em {n_termos} imobiliária(s) (campos vazios)")
    for tid in await tenant.ativas(db):
        iniciar_jobs_imobiliaria(tid)
    await db.agenda.create_index([("corretor_id", 1), ("inicio", 1)])
    await db.leads.create_index([("corretor_id", 1), ("created_at", -1)])
    await db.orc_links.create_index("token", unique=True)
    await db.orc_links.create_index("orcamento_id")


@app.on_event("shutdown")
async def shutdown():
    for tasks in list(JOBS_IMOBILIARIA.values()) + [[app.state.job6, app.state.job7]]:
        for t in tasks:
            t.cancel()
    with suppress(asyncio.CancelledError, AttributeError):
        await app.state.job6
    client.close()
