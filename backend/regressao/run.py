"""Conjunto FIXO de testes de regressão (roleta e escala).

Roda num BANCO ISOLADO (<DB_NAME>_regressao), apagado antes e depois: nunca lê nem altera dados reais e os envios
(push, e-mail, WhatsApp, notificações) ficam bloqueados. Uso: DB_NAME=<base>_regressao python -m regressao.run
Imprime uma linha final 'RESULTADO_JSON <json>'.
"""
import asyncio, contextlib, importlib, io, json, os, sys, time, traceback
sys.path.insert(0, "/app/backend")
from dotenv import dotenv_values
for k, v in dotenv_values("/app/backend/.env").items():
    os.environ.setdefault(k, v)
if not os.environ["DB_NAME"].endswith("_regressao"):
    sys.exit("DB_NAME precisa terminar em _regressao (banco isolado)")

GRUPOS = [("Escala – montagem automática e regras", "regressao.escala_pura"),
          ("Roleta – sequencial, aleatória, desmarcados e presença", "regressao.roleta_basico"),
          ("Roleta – ligar à escala (turnos, troca, exclusão, fora do plantão)", "regressao.roleta_escala"),
          ("Roleta – corretor pede para entrar, gerente autoriza e ele sai no fim do plantão", "regressao.roleta_pedidos"),
          ("Roleta – crítica de escala publicada ao ligar", "regressao.ligar_escala"),
          ("Escala – diagnóstico, edição manual, quem recebe e avisos de plantão", "regressao.escala_rodada"),
          ("Sessão do corretor – 1 web + 1 celular com o PWA (iPad/tablet = computador)", "regressao.sessao_aparelho"),
          ("Captação – entrada comum, duplicidade, mapeamento e Triagem SDR", "regressao.captacao"),
          ("Versão – um número só (mensagem, botão e Versões do App)", "regressao.versao_unica"),
          ("Reserva – vender só com proposta emitida; cancelar pelo espelho", "regressao.reserva_venda"),
          ("Botânico – entrada: parcelas de 1 a 6", "regressao.entrada_botanico"),
          ("Unique – máx. de parcelas da entrada pelo cadastro do produto", "regressao.entrada_unique_max"),
          ("Simulador instalado – acesso limitado às telas da simulação", "regressao.simulador_escopo"),
          ("Desconto do corretor soma com o da construtora", "regressao.desconto_soma"),
          ("Simulação – % de entrada trazido: um só % no produto vem fixo (sem 5,4%)", "regressao.entrada_pct_tabela"),
          ("Simulação – data do 1º pagamento do financiamento: mês seguinte à entrada, mesmo dia, editável", "regressao.financiamento_simulacao"),
          ("Unique – datas das parcelas da imobiliária editáveis (padrão nas datas da Urba)", "regressao.imob_datas_unique"),
          ("Unique – valor da entrada editado não pode ser menor que o Ato Urba", "regressao.ato_urba_minimo"),
          ("Simulação – crítica que o gerente autoriza x erro de preenchimento", "regressao.autorizar_critica"),
          ("Simulação – valor informado no lugar do valor do lote: base de toda a conta e limite de desconto", "regressao.valor_informado"),
          ("Composição dos pagamentos – parcelas agrupadas (4 × valor) com as datas abaixo", "regressao.composicao_grupo"),
          ("Orçamentos – exclusão automática lógica (vencidos 5 dias / venda)", "regressao.orc_limpeza"),
          ("Reserva vencida/cancelada volta ao preço do mês, sem \"antes R$\" no espelho", "regressao.preco_mes"),
          ("Tabelas – lote fora da tabela sai do espelho; só a última tabela fica", "regressao.tabela_ultima"),
          ("Escalas vinculadas – participam juntas da roleta com as regras da Etapa 0", "regressao.escala_vinculo"),
          ("Plantão – GPS: precisão, tentativa, coordenadas do empreendimento e raio", "regressao.gps_presenca", {"PRESENCA_SO_COLETA": False}),
          ("Autocadastro (regime de bens), WhatsApp agendado, corretor responsável e localização do produto", "regressao.sync5"),
          ("Presença: rede de internet (IP/Wi-Fi) e grade 'Montar automático nos marcados'", "regressao.sync8", {"PRESENCA_SO_COLETA": False}),
          ("Importação de leads – telefone ajustado não é erro; + ou 00 antes de número brasileiro", "regressao.sync9"),
          ("Roleta – ligar à escala (PRESENCA_SO_COLETA = True)", "regressao.roleta_escala", {"PRESENCA_SO_COLETA": True}),
          ("Escalas vinculadas (PRESENCA_SO_COLETA = True)", "regressao.escala_vinculo", {"PRESENCA_SO_COLETA": True}),
          ("Presença – rotina temporária só coleta (PRESENCA_SO_COLETA = True)", "regressao.gps_so_coleta", {"PRESENCA_SO_COLETA": True}),
          ("Produtos – subdivisões no cadastro sem mudar os produtos em uso", "regressao.sync12"),
          ("Produtos – produto em uso vira subdivisão levando as ligações (roleta/escala/presença no principal)", "regressao.sync13", {"PRESENCA_SO_COLETA": False}),
          ("Presença – erro de localização não barra o corretor; gerente recebe o erro e o link (PRESENCA_NAO_BARRA = True)", "regressao.presenca_nao_barra", {"PRESENCA_SO_COLETA": True, "PRESENCA_NAO_BARRA": True}),
          ("Presença pelo notebook – confere a internet do local (IP público); gerente marca a internet do plantão", "regressao.presenca_notebook", {"PRESENCA_NAO_BARRA": True})]
FLAGS = ("PRESENCA_SO_COLETA", "PRESENCA_NAO_BARRA")  # desligadas em cada grupo, salvo indicado


async def preparar(db):
    await db.client.drop_database(db.name)
    await db.users.insert_one({"id": "TEST_REG_ADMIN", "name": "TEST Administrador regressão", "email": os.environ["ADMIN_EMAIL"], "role": "ADMIN", "active": True, "imobiliaria_id": "luh"})
    await db.loteamentos.insert_one({"id": "99475aa1-0ad1-428f-8839-e565634a9fc1", "nome": "TEST Residencial Horizontal Botânico", "parent_id": None, "imobiliaria_id": "luh"})


async def main():
    from motor.motor_asyncio import AsyncIOMotorClient
    raw = AsyncIOMotorClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    await preparar(raw)
    out, t0 = [], time.time()
    try:
        import roleta_plantao, core as _core
        flag0, agora = {f: getattr(roleta_plantao, f) for f in FLAGS}, _core.now
        for nome, mod, *cfg in GRUPOS:
            log = io.StringIO()
            ti = time.time()
            for f in FLAGS:  # GPS: regras exatas, salvo indicado
                setattr(roleta_plantao, f, (cfg[0] if cfg else {}).get(f, False))
            if mod in sys.modules:  # rodar o mesmo grupo de novo: desfaz o relógio falso das rodadas anteriores
                for mm in list(sys.modules.values()):
                    if getattr(getattr(mm, "now", None), "__module__", "").startswith("regressao"):
                        mm.now = agora
            try:
                with contextlib.redirect_stdout(log):
                    m = importlib.reload(sys.modules[mod]) if mod in sys.modules else importlib.import_module(mod)
                    await m.main()
                testes = [{"nome": x, "ok": True} for x in m.OK] + [{"nome": x.split(" → ")[0], "ok": False, "motivo": x.split(" → ", 1)[1] if " → " in x else "falhou"} for x in m.FAIL]
            except Exception as e:  # noqa: BLE001
                testes = [{"nome": "execução do grupo", "ok": False, "motivo": f"{type(e).__name__}: {e}"}]
                log.write(traceback.format_exc())
            out.append({"grupo": nome, "testes": testes, "segundos": round(time.time() - ti, 1), "log": log.getvalue()[-6000:]})
    finally:
        for f, v in flag0.items():
            setattr(roleta_plantao, f, v)
        await raw.client.drop_database(raw.name)
    if os.path.exists("/tmp/regressao_forcar_falha"):  # só para provar o bloqueio da publicação
        out.append({"grupo": "Falha simulada (prova do bloqueio)", "testes": [{"nome": "teste simulado", "ok": False, "motivo": "falha forçada de propósito"}], "segundos": 0, "log": ""})
    tot = sum(len(g["testes"]) for g in out)
    falhas = sum(1 for g in out for t in g["testes"] if not t["ok"])
    print("RESULTADO_JSON " + json.dumps({"grupos": out, "total": tot, "falhas": falhas, "ok": falhas == 0 and tot > 0, "segundos": round(time.time() - t0, 1)}, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
