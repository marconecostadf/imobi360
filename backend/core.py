import os
import re
import uuid
import ipaddress
import logging
import asyncio
from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from pathlib import Path

import bcrypt
import jwt
import httpx
import requests
from dotenv import load_dotenv
from fastapi import HTTPException, Request, Depends
from motor.motor_asyncio import AsyncIOMotorClient

load_dotenv(Path(__file__).parent / ".env")
logger = logging.getLogger("central")

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
from tenant import TenantDB, definir as definir_imobiliaria, atual as imobiliaria_atual, LUH  # noqa: E402
db = TenantDB(client[os.environ["DB_NAME"]])

ROLES = ["ADMIN", "GERENTE_ADM", "DIRETOR", "GERENTE", "SUPERVISOR", "CORRETOR", "SDR", "CONTROLADOR_CHAVES"]
ROLE_LABEL = {"ADMIN": "Administrador", "GERENTE_ADM": "Gerente Administrativo", "DIRETOR": "Diretor", "GERENTE": "Gerente", "SUPERVISOR": "Supervisor", "CORRETOR": "Corretor", "SDR": "SDR", "CONTROLADOR_CHAVES": "Controlador de chaves"}
# Cargo exibido aos CLIENTES (masculino, feminino, padrão sem gênero). GERENTE_ADM substituiu o antigo "Financeiro".
CARGOS = {"ADMIN": ("Administrador", "Administradora", "Administrador(a)"), "GERENTE_ADM": ("Gerente Administrativo", "Gerente Administrativa", "Gerente Administrativo(a)"),
          "DIRETOR": ("Diretor", "Diretora", "Diretor(a)"), "GERENTE": ("Gerente", "Gerente", "Gerente"), "SUPERVISOR": ("Supervisor", "Supervisora", "Supervisor(a)"),
          "CORRETOR": ("Corretor", "Corretora", "Corretor(a)"), "SDR": ("SDR", "SDR", "SDR"),
          "CONTROLADOR_CHAVES": ("Controlador de chaves", "Controladora de chaves", "Controlador(a) de chaves")}


def cargo_usuario(u):
    c = CARGOS.get(u.get("perfil") or u.get("role"), ("", "", "Equipe"))
    return c[0] if u.get("genero") == "M" else c[1] if u.get("genero") == "F" else c[2]  # "N" = prefiro não informar


def primeiro_nome(nome):
    return ((nome or "").split() or [""])[0].capitalize()


def remetente(u):
    """Variáveis de quem ENVIA a mensagem ao cliente: só o primeiro nome + cargo."""
    return {"PRIMEIRO_NOME_USUARIO": primeiro_nome((u or {}).get("name")) or "Equipe", "CARGO_USUARIO": cargo_usuario(u or {})}

PERMISSIONS = {
    "painel.ver": "Ver painel",
    "painel.gestor": "Painel de gestão (equipe)",
    "usuarios.gerenciar": "Cadastrar/editar usuários",
    "usuarios.excluir": "Excluir usuário da equipe (leads e clientes passam para outro corretor)",
    "usuarios.transferir": "Transferir clientes/leads",
    "usuarios.whatsapp_pref": "Ver e ajustar no cadastro do usuário o \"WhatsApp que uso\" (celular e computador)",
    "usuarios.resetar_senha": "Resetar senha da equipe (senha provisória via WhatsApp)",
    "pessoas.ver": "Ver clientes/proprietários",
    "pessoas.editar": "Cadastrar/editar pessoas",
    "pessoas.ia": "Leitura de documentos por IA",
    "loteamentos.ver": "Ver produtos",
    "loteamentos.entrada_min": "Editar o Percentual mínimo de entrada do produto",
    "loteamentos.gerenciar": "Cadastrar/editar produtos e regras",
    "loteamentos.arquivos": "Enviar e excluir arquivos dos produtos (aba Arquivos), sem editar o cadastro",
    "tabelas.gerenciar": "Importar/publicar tabelas de preços",
    "espelho.ver": "Ver espelho de lotes",
    "card.enviar": "Enviar card de apresentação",
    "orcamento.criar": "Criar simulações",
    "desconto.aprovar": "Aprovar descontos acima do limite",
    "orcamento.autorizar": "Autorizar simulação fora das regras (crítica, desconto acima do limite): salva sem pedir e decide os pedidos da equipe",
    "desconto.especial": "Dar desconto especial (Unique) sem pedir autorização: só aparece o alerta de desconto fora do padrão",
    "reserva.criar": "Reservar lotes",
    "reserva.aprovar": "Aprovar reservas extras",
    "reserva.prorrogar": "Prorrogar reservas",
    "lote.status": "Marcar vendido/cancelar reserva por contrato",
    "notificacoes.ver": "Ver feed e notificações",
    "mensagens.equipe": "Mensagens para a Equipe (cadastrar e enviar)",
    "mensagens.clientes": "Mensagens para Clientes (corretor: só os seus clientes)",
    "extracao.usar": "Extração de clientes e leads (Excel, CSV, PDF)",
    "propostas.emitir": "Emitir propostas/contratos",
    "propostas.aprovar": "Aprovar/cancelar propostas (loteadora)",
    "imoveis.ver": "Ver carteira de imóveis de terceiros",
    "imoveis.editar": "Cadastrar/captar imóveis",
    "imoveis.aprovar": "Aprovar publicação e transferir captação",
    "leads.gerenciar": "Cadastrar, consultar e atribuir leads",
    "leads.ver": "Ver os próprios leads",
    "leads.cadastrar": "Cadastrar lead à mão (fica atribuído a si mesmo, com o timer iniciado)",
    "agenda.ver": "Agenda (próprios agendamentos)",
    "agenda.equipe": "Agenda e indicadores da equipe",
    "equipe.editar": "Editar cadastro dos corretores da equipe",
    "leads.whatsapp": "Criar lead a partir do WhatsApp (IA)",
    "roleta.gerenciar": "Montar e gerenciar roletas de leads",
    "leads.distribuir": "Distribuir leads: enviar para a roleta ou atribuir direto a um corretor",
    "leads.excluir": "Excluir lead com exclusão em cascata, inclusive vendas (somente ADMINISTRADOR)",
    "leads.transferencia_decidir": "Decidir transferência pendente por agendamento (Gerente e Administrador)",
    "roleta.escala": "Roleta: configurar \"Ligar à escala\" (distribuir só para quem está de plantão)",
    "roleta.quem_recebe": "Botão \"Quem recebe agora?\" na roleta ligada à escala (sem distribuir lead)",
    "escala.avisos": "Parâmetros e log dos avisos de plantão (véspera e antes do início)",
    "roleta.escala_config": "Configurações da roleta ligada à escala: comportamento fora do plantão e prazo do aviso de término",
    "roleta.forma": "Configurar a forma de distribuição da roleta (sequencial/aleatória)",
    "roleta.plantao": "Roleta do Plantão: ver, ajustar participantes do turno e confirmar",
    "roleta.ordem": "Painel da roleta em fila ou caixinhas: mudar a ordem, incluir/retirar do turno e devolver a vez",
    "roleta.autorizar": "Autorizar o pedido do corretor da equipe para participar de uma roleta em andamento (até o fim do plantão)",
    "orcamento.solicitar": "Solicitar simulação ao SDR",
    "solicitacoes.atender": "Atender solicitações de simulação",
    "comissao.ver": "Ver divisão interna da comissão",
    "auditoria.ver": "Ver log de auditoria",
    "config.gerenciar": "Configurações do sistema",
    "config.equipe": "Configurações da equipe: Origens do Lead e Aniversários da equipe (Gerente, Diretor e Administrador)",
    "escala.ver": "Ver a própria escala e a escala geral; trocar, ceder, avisar ausência e solicitar alterações",
    "escala.geral": "Ver somente a Escala geral (consulta, sem as demais abas da escala)",
    "escala.equipe": "Acompanhar a escala e as solicitações da equipe",
    "escala.indisponibilidades": "Cadastrar, editar e aprovar indisponibilidades dos corretores",
    "escala.regras_quebradas": "Percentual de período, inversão manhã/tarde, relatório de regras quebradas e preenchimento/confirmação de plantões vagos na montagem",
    "escala.indisp_escala": "Incluir/editar/excluir indisponibilidade do corretor pela tela da escala (Restrições individuais)",
    "escala.excluir_rascunho": "Excluir escala em rascunho (Supervisor: somente os rascunhos que ele mesmo criou)",
    "escala.excluir_publicada": "Excluir escala publicada (somente os dias futuros, ou inteira se ainda não começou)",
    "escala.excluir_total": "Excluir escala publicada inteira já iniciada, gerenciar a lixeira e excluir definitivamente",
    "escala.restaurar": "Restaurar escala da lixeira (volta como rascunho)",
    "escala.local_exclusoes": "Incluir/editar/excluir datas e períodos de exclusão (sem plantão) no cadastro de locais",
    "escala.local_um_plantao": "Ligar/desligar \"mesmo corretor nos dois plantões do dia\" no cadastro de locais",
    "escala.gerenciar": "Cadastrar locais, montar, publicar e alterar escalas e decidir solicitações",
    "escala.montar": "Montar escala: salvar, abrir, duplicar e excluir rascunhos e preparar alterações pendentes (sem publicar)",
    "propostas.decidir": "Aprovar (emitir = venda), devolver ou recusar propostas da equipe",
    "boletos.solicitar": "Solicitar geração de boletos (financeiro)",
    "boletos.aprovar": "Aprovar/recusar geração de boletos",
    "comissao.regras": "Regras de comissão por produto",
    "modelos_doc.editar": "Modelos de documentos (Pré-contrato Botânico – Verso e Contrato de Corretagem): editar, versões e restaurar",
    "comissoes.gerenciar": "Contas a Pagar – Comissões de todos e montagem dos lotes",
    "comissoes.equipe": "Ver vendas e comissões da equipe/estrutura",
    "lotes.aprovar": "Aprovar e pagar lotes de comissão",
    "integracoes.gerenciar": "Integrações (Asaas, Push) – somente Gerente Master",
    "captacao.integracoes": "Integrações da captação (Meta/WhatsApp): status, teste e passo a passo",
    "captacao.mapeamento": "Mapeamento de origem (formulário/campanha/anúncio/link → produto)",
    "captacao.links": "Links de contato do WhatsApp (criar, QR code e contadores)",
    "triagem.atuar": "Triagem SDR: atender, definir produto e enviar para a roleta, encaminhar e descartar",
    "triagem.mapear": "Triagem SDR: criar mapeamento de origem pela triagem",
    "vendas.minhas": "Minhas Vendas e extrato de comissões",
    "versoes.gerenciar": "Versões do App (web/PWA): cadastrar, publicar, avisar e acompanhar (somente Administrador)",
    "app.instalar": "Instalar o aplicativo Imobi360 (PWA) no celular e no computador",
    "notif.teste": "Ver se as notificações estão ativas no aparelho e enviar notificação de teste",
    "avaliacao.alerta_offline": "Alerta e aviso por push de avaliação guardada no aparelho e não enviada",
    "equipe.aviso_sem_push": "Receber o aviso diário de corretor sem notificações ativas em nenhum aparelho",
    "regressao.rodar": "Testes de regressão da roleta e da escala: rodar e ver o histórico (somente Administrador)",
    "dados_teste.gerenciar": "Dados de teste: ver, marcar/desmarcar e apagar registros marcados como TESTE (somente Administrador)",
    "usuarios.aprovar": "Aprovar, devolver ou recusar cadastros de usuários da equipe",
    "followup.config": "Configurar o Follow-up padrão (sequências, prazos e textos)",
    "followup.equipe": "Follow-ups atrasados da equipe e relatório de Follow-ups (Efetividade do follow-up da equipe/empresa)",
    "followup.canais_config": "Configurações: listas de canais e resultados do follow-up",
    "leads.transferir": "Transferir lead (um ou vários) para outro corretor",
    "crm.todos": "Meu CRM: coluna TODOS com filtros, seleção e atribuição",
    "produtos.excluir": "Desativar/reativar e excluir produto (sem leads/simulações)",
    "produtos.excluir_vinculados": "Excluir produto com leads/simulações vinculadas",
    "avaliacoes.ver": "Avaliações: agendar as próprias e convocar superior",
    "avaliacoes.equipe": "Avaliações da equipe/empresa: aceitar/recusar convocação e registrar parecer",
    "avaliacoes.config": "Configurar os lembretes de Avaliações",
    "avaliacoes.tickets": "Avaliações: ver todos os tickets \"Preço a estudar\" e decidir (descartar, retornar, aprovar como captação)",
    "crm.fileiras": "Configurar as Fileiras do Kanban",
    "crm.colunas_apagar": "Apagar coluna do Kanban (move os leads para a coluna de destino)",
    "leads.importar": "Importar leads por planilha (para si)",
    "leads.importar_equipe": "Importar leads por planilha escolhendo o corretor de destino",
    "leads.corrigir_tel_equipe": "Corrigir telefones de importações anteriores de qualquer corretor",
    "importacao.config": "Parâmetros da importação de planilha e do lembrete do termômetro",
    "leads.termometro": "Alterar o termômetro do cliente (frio/morno/quente)",
    "chaves.retirar": "Chaves: retirar para si ou para cliente que atende e ver as próprias retiradas",
    "chaves.controle": "Chaves: controle total (kits, senhas, devoluções, cobranças, histórico)",
    "chaves.config": "Chaves: parâmetros do Controle de chaves",
    "materiais.retirar": "Materiais: retirar, transferir os que estão com você, confirmar/recusar recebimentos e ver o próprio histórico",
    "materiais.controle": "Materiais: controle total (cadastro, devoluções, divergências, histórico geral)",
    "interesses.gerenciar": "Cadastro de Interesses (filtros do kanban)",
    "propostas.cancelar": "Cancelar proposta aprovada (motivo obrigatório)",
    "flyers.empresa": "Flyers e Mensagens padrão da empresa: cadastrar (para todos os corretores)",
    "followup.metricas_flyer": "Métricas de follow-up por flyer e por mensagem",
}
FIN_PERMS = {"CORRETOR_LEADS": [], "GERENTE": ["usuarios.aprovar", "propostas.decidir", "boletos.solicitar", "boletos.aprovar", "comissoes.equipe", "vendas.minhas"],
             "DIRETOR": ["comissoes.equipe", "vendas.minhas"], "SUPERVISOR": ["vendas.minhas"], "CORRETOR": ["vendas.minhas"]}

ALL = list(PERMISSIONS.keys())
DEFAULT_ROLE_PERMS = {
    "ADMIN": ALL,
    "GERENTE_ADM": [p for p in ALL if p != "escala.excluir_total"],
    "GERENTE": [p for p in ALL if p not in ("usuarios.gerenciar", "config.gerenciar", "loteamentos.gerenciar", "tabelas.gerenciar", "comissao.regras", "comissoes.gerenciar", "lotes.aprovar", "integracoes.gerenciar", "versoes.gerenciar", "modelos_doc.editar", "escala.excluir_total", "loteamentos.arquivos")],
    # novas permissões também entram nos perfis salvos (migrar_permissoes_msg)
    "SUPERVISOR": ["leads.distribuir", "roleta.plantao", "roleta.ordem", "escala.montar", "escala.excluir_rascunho", "escala.indisp_escala", "escala.regras_quebradas", "escala.ver", "escala.equipe", "leads.whatsapp", "orcamento.solicitar", "comissao.ver", "leads.gerenciar", "leads.ver", "agenda.ver", "agenda.equipe", "propostas.emitir", "imoveis.ver", "imoveis.editar", "painel.ver", "painel.gestor", "usuarios.transferir", "pessoas.ver", "pessoas.editar", "pessoas.ia", "loteamentos.ver", "espelho.ver", "card.enviar", "orcamento.criar", "reserva.criar", "notificacoes.ver", "mensagens.clientes", "extracao.usar"],
    "CORRETOR": ["escala.ver", "leads.whatsapp", "orcamento.solicitar", "comissao.ver", "leads.ver", "agenda.ver", "propostas.emitir", "imoveis.ver", "imoveis.editar", "painel.ver", "pessoas.ver", "pessoas.editar", "pessoas.ia", "loteamentos.ver", "espelho.ver", "card.enviar", "orcamento.criar", "reserva.criar", "notificacoes.ver", "mensagens.clientes", "extracao.usar"],
    "SDR": ["leads.distribuir", "roleta.plantao", "roleta.ordem", "leads.whatsapp", "roleta.gerenciar", "solicitacoes.atender", "orcamento.criar", "agenda.ver", "leads.gerenciar", "imoveis.ver", "painel.ver", "pessoas.ver", "pessoas.editar", "loteamentos.ver", "espelho.ver", "card.enviar", "notificacoes.ver", "extracao.usar"],
}
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["GERENTE"] if p not in ("propostas.decidir", "boletos.solicitar", "boletos.aprovar")]
FIN_PERMS.pop("CORRETOR_LEADS")
for _r, _ps in FIN_PERMS.items():
    DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + _ps))
DEFAULT_ROLE_PERMS["CORRETOR"].append("leads.cadastrar")
DEFAULT_ROLE_PERMS["GERENTE"] = [p for p in DEFAULT_ROLE_PERMS["GERENTE"] if p != "leads.excluir"]
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p != "leads.excluir"]
DEFAULT_ROLE_PERMS["GERENTE_ADM"] = [p for p in ALL if p != "leads.excluir"]
DEFAULT_ROLE_PERMS["SDR"].append("roleta.forma")
DEFAULT_ROLE_PERMS["SDR"].append("crm.todos")
PWA_TODOS, PWA_GESTAO = ["app.instalar", "notif.teste", "avaliacao.alerta_offline"], ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")
for _r in DEFAULT_ROLE_PERMS:
    DEFAULT_ROLE_PERMS[_r] = [p for p in dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + PWA_TODOS + (["equipe.aviso_sem_push"] if _r in PWA_GESTAO else []))
                              if p != "equipe.aviso_sem_push" or _r in PWA_GESTAO]
DEFAULT_ROLE_PERMS["CORRETOR"].append("avaliacoes.ver")
DEFAULT_ROLE_PERMS["CORRETOR"] += ["leads.importar", "leads.termometro"]
DEFAULT_ROLE_PERMS["CORRETOR"] += ["chaves.retirar"]
DEFAULT_ROLE_PERMS["SDR"] = DEFAULT_ROLE_PERMS["SDR"] + ["chaves.retirar", "chaves.controle"]
DEFAULT_ROLE_PERMS["CONTROLADOR_CHAVES"] = ["chaves.retirar", "chaves.controle", "imoveis.ver"] if "imoveis.ver" in PERMISSIONS else ["chaves.retirar", "chaves.controle"]
DEFAULT_ROLE_PERMS["CORRETOR"] += ["materiais.retirar"]
for _r in ("GERENTE", "GERENTE_ADM"):
    DEFAULT_ROLE_PERMS[_r] += ["followup.canais_config"]
DEFAULT_ROLE_PERMS["DIRETOR"] = list(dict.fromkeys(DEFAULT_ROLE_PERMS["DIRETOR"] + ["followup.equipe"]))
DEFAULT_ROLE_PERMS["SDR"] += ["materiais.retirar", "materiais.controle"]
SDR_ESCALA_ARQUIVOS = ["escala.geral", "loteamentos.arquivos"]  # SDR: consulta a Escala geral e sobe os arquivos dos produtos
DEFAULT_ROLE_PERMS["SDR"] += SDR_ESCALA_ARQUIVOS
CAPT_PERMS = {"SDR": ["triagem.atuar"], "GERENTE": ["triagem.atuar", "triagem.mapear", "captacao.links"], "GERENTE_ADM": ["triagem.atuar", "triagem.mapear", "captacao.integracoes", "captacao.mapeamento", "captacao.links"],
              "DIRETOR": ["triagem.atuar", "triagem.mapear", "captacao.integracoes", "captacao.mapeamento", "captacao.links"], "ADMIN": ["triagem.atuar", "triagem.mapear", "captacao.integracoes", "captacao.mapeamento", "captacao.links"]}
for _r in DEFAULT_ROLE_PERMS:
    DEFAULT_ROLE_PERMS[_r] = [p for p in DEFAULT_ROLE_PERMS[_r] if not p.startswith(("captacao.", "triagem."))] + CAPT_PERMS.get(_r, [])
DEFAULT_ROLE_PERMS["CONTROLADOR_CHAVES"] += ["materiais.retirar", "materiais.controle"]
for _r in ("SUPERVISOR", "DIRETOR"):
    DEFAULT_ROLE_PERMS[_r] = [p for p in DEFAULT_ROLE_PERMS[_r] if p not in ("chaves.controle", "chaves.config", "materiais.controle")]
DEFAULT_ROLE_PERMS["SUPERVISOR"] += ["leads.importar", "leads.importar_equipe", "leads.termometro"]
for _r in ("SUPERVISOR", "GERENTE", "DIRETOR", "ADMIN"):
    DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + ["leads.corrigir_tel_equipe"]))
for _r, _ps in DEFAULT_ROLE_PERMS.items():
    if "roleta.gerenciar" in _ps and "roleta.escala" not in _ps:
        _ps.append("roleta.escala")
for _r in ("GERENTE", "ADMIN"):
    DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + ["roleta.escala_config", "usuarios.whatsapp_pref"]))
for _r in ("SDR", "SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"):
    if _r in DEFAULT_ROLE_PERMS:
        DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + ["roleta.quem_recebe"] + (["escala.avisos"] if _r in ("GERENTE", "GERENTE_ADM", "ADMIN") else [])))
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p != "escala.avisos"]
NOVAS_INTERESSE_FLYER = {"propostas.cancelar": ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"), "interesses.gerenciar": ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"), "flyers.empresa": ("GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN"),
                         "followup.metricas_flyer": ("SUPERVISOR", "GERENTE", "GERENTE_ADM", "DIRETOR", "ADMIN")}
for _p, _rs in NOVAS_INTERESSE_FLYER.items():
    for _r in DEFAULT_ROLE_PERMS:
        DEFAULT_ROLE_PERMS[_r] = [p for p in DEFAULT_ROLE_PERMS[_r] if p != _p] + ([_p] if _r in _rs else [])
for _r in ("GERENTE_ADM", "DIRETOR", "ADMIN"):
    if _r in DEFAULT_ROLE_PERMS:
        DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + ["crm.colunas_apagar"]))
for _r in ("GERENTE", "SUPERVISOR", "CORRETOR", "SDR"):
    if _r in DEFAULT_ROLE_PERMS:
        DEFAULT_ROLE_PERMS[_r] = [p for p in DEFAULT_ROLE_PERMS[_r] if p != "crm.colunas_apagar"]
for _r in DEFAULT_ROLE_PERMS:  # publicação de versão: somente Administrador
    if _r != "ADMIN":
        DEFAULT_ROLE_PERMS[_r] = [p for p in DEFAULT_ROLE_PERMS[_r] if p not in ("versoes.gerenciar", "regressao.rodar", "dados_teste.gerenciar")]
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p != "importacao.config"]
DEFAULT_ROLE_PERMS["SUPERVISOR"] += ["avaliacoes.ver", "avaliacoes.equipe"]
for _r in ("GERENTE", "GERENTE_ADM", "DIRETOR"):  # Diretor e Gerente Adm.: perfis correlatos
    DEFAULT_ROLE_PERMS[_r] = list(dict.fromkeys(DEFAULT_ROLE_PERMS[_r] + ["avaliacoes.tickets"]))
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p not in ("avaliacoes.config", "crm.fileiras")]
DEFAULT_ROLE_PERMS["SUPERVISOR"] += ["followup.equipe", "leads.transferir", "crm.todos"]
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p not in ("followup.config", "produtos.excluir", "produtos.excluir_vinculados")]
DEFAULT_ROLE_PERMS["GERENTE"] = [p for p in DEFAULT_ROLE_PERMS["GERENTE"] if p != "produtos.excluir_vinculados"]
DEFAULT_ROLE_PERMS["SUPERVISOR"] = [p for p in DEFAULT_ROLE_PERMS["SUPERVISOR"] if p != "leads.transferencia_decidir"]
DEFAULT_ROLE_PERMS["DIRETOR"] = [p for p in DEFAULT_ROLE_PERMS["DIRETOR"] if p not in ("usuarios.excluir", "orcamento.autorizar", "desconto.especial", "roleta.autorizar")]


def now():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now()).isoformat()


def new_id():
    return str(uuid.uuid4())


def only_digits(s):
    """Dígitos; telefone estrangeiro digitado como "+CC ..." fica "+CCnúmero" e "+55 ..." vira o número nacional."""
    s = s or ""
    d = re.sub(r"\D", "", s)
    if s.lstrip().startswith("+"):
        return d[2:] if d.startswith("55") else "+" + d
    return d


def wa_num(p):
    d = only_digits(p)
    return d[1:] if d.startswith("+") else "55" + (d[2:] if d.startswith("55") and len(d) in (12, 13) else d)


def valid_cpf(cpf):
    c = only_digits(cpf)
    if len(c) != 11 or c == c[0] * 11:
        return False
    for i in (9, 10):
        s = sum(int(c[n]) * ((i + 1) - n) for n in range(i))
        d = (s * 10) % 11 % 10
        if d != int(c[i]):
            return False
    return True


def valid_cnpj(cnpj):
    c = only_digits(cnpj)
    if len(c) != 14 or c == c[0] * 14:
        return False
    def dig(base, w):
        s = sum(int(a) * b for a, b in zip(base, w))
        r = s % 11
        return "0" if r < 2 else str(11 - r)
    w1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    w2 = [6] + w1
    return c[12] == dig(c[:12], w1) and c[13] == dig(c[:13], w2)


# ---------- auth ----------
JWT_ALG = "HS256"


def hash_password(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()


def verify_password(p, h):
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except Exception:
        return False


MSG_OUTRO_APARELHO = "Sua sessão foi encerrada porque sua conta foi acessada em outro aparelho"


def create_token(user_id, email, sid=None, escopo=None):
    payload = {"sub": user_id, "email": email, "exp": now() + timedelta(minutes=30 if sid else 12 * 60), "type": "access", **({"sid": sid} if sid else {}), **(escopo or {})}
    return jwt.encode(payload, os.environ["JWT_SECRET"], algorithm=JWT_ALG)


async def revoke_sessions(user_id, motivo):
    await db.sessions.update_many({"user_id": user_id, "revoked": False}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": motivo}})
    await db.users.update_one({"id": user_id}, {"$set": {"sessions_valid_after": iso()}})


async def session_days():
    s = await db.settings.find_one({"id": "sessao"}, {"_id": 0})
    return int((s or {}).get("dias") or 30)


def _hash_rt(rt):
    import hashlib
    return hashlib.sha256(rt.encode()).hexdigest()


def aparelho_label(ua):
    ua = ua or ""
    so = next((n for k, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Mac OS", "Mac"), ("Linux", "Linux")) if k in ua), "")
    if "okhttp" in ua or "Expo" in ua or "CentralVendas" in ua:
        return f"App {so or 'celular'}".strip()
    nav = next((n for k, n in (("Edg/", "Edge"), ("OPR/", "Opera"), ("SamsungBrowser", "Samsung Internet"), ("Firefox", "Firefox"), ("Chrome", "Chrome"), ("Safari", "Safari")) if k in ua), "Navegador")
    return f"{nav} · {so}" if so else nav


async def sessao_unica_cfg():
    d = await db.settings.find_one({"id": "sessao_unica"}, {"_id": 0}) or {}
    return {"ativo": d.get("ativo", True), "excecoes": d.get("excecoes") or []}


async def _encerrar_outras(user, request, tipo=None):
    """Encerra as sessões anteriores (do mesmo tipo de aparelho, quando informado), avisa o aparelho antigo e registra no histórico."""
    flt = {"user_id": user["id"], "revoked": False, "expires_at": {"$gt": iso()}}
    ativas = [s for s in await db.sessions.find(flt, {"_id": 0, "refresh_hash": 0, "prev_hashes": 0}).sort("last_used", -1).to_list(20) if not tipo or tipo_aparelho(s.get("user_agent")) == tipo]
    if not ativas:
        return
    await db.sessions.update_many({"id": {"$in": [a["id"] for a in ativas]}}, {"$set": {"revoked": True, "revoked_at": iso(), "motivo": "novo_acesso", "encerrada_por": user["name"],
                                                                                  "msg": f"Sua sessão foi encerrada porque você entrou em outro {tipo or 'aparelho'}"}})
    novo = aparelho_label((request.headers.get("user-agent") or "") if request else "")
    try:
        await entregar_push(user["id"], "Sua conta foi acessada em outro aparelho", f"Novo acesso em {novo}. Se não foi você, troque sua senha.", "/login")
    except Exception as e:
        logger.warning(f"push sessao unica: {e}")
    if not tipo:  # por tipo de aparelho (corretor), o outro aparelho mantém push e biometria
        await db.push_subs.delete_many({"user_id": user["id"]})
        await db.expo_push_tokens.delete_many({"user_id": user["id"]})
        await db.push_relay_devices.delete_many({"user_id": user["id"]})
        await db.webauthn_credentials.update_many({"user_id": user["id"]}, {"$set": {"bloqueada_ate_login": True}})
    for a in ativas:
        await db.sessoes_hist.insert_one({"id": new_id(), "user_id": user["id"], "evento": "encerrada_novo_acesso", "sessao_id": a["id"], "aparelho": aparelho_label(a.get("user_agent")),
                                          "encerrada_por": user["name"], "novo_aparelho": novo, "em": iso()})
    await audit(user, "sessao.encerrada_novo_acesso", "user", user["id"], {"sessoes": len(ativas), "novo_aparelho": novo})
    if user.get("email") and "@sem-email" not in user["email"]:
        asyncio.create_task(send_email(to=user["email"], subject="Sua conta foi acessada em outro aparelho",
                                       html=email_template("Novo acesso à sua conta", [f"Sua conta da Imobi360 foi acessada em {novo} em {now().astimezone().strftime('%d/%m/%Y %H:%M')} (UTC) e a sessão anterior foi encerrada.",
                                                                                         "Se não foi você, troque sua senha imediatamente e avise o seu gerente."])))


def tipo_aparelho(ua):
    """Regra da sessão do corretor (1 web + 1 celular). CELULAR: iPhone, Android com "Mobile" e o app antigo (APK).
    iPad/tablet conta como COMPUTADOR (acesso web) – decisão do usuário na migração para PWA (Etapa 2)."""
    ua = ua or ""
    if any(k in ua for k in ("okhttp", "Expo", "CentralVendas", "iPhone", "iPod")):
        return "celular"
    if "iPad" in ua or "Tablet" in ua:
        return "computador"
    return "celular" if "Mobile" in ua else "computador"


async def checar_sessao_unica(user, request, forcar):
    """Corretor: 1 sessão por tipo de aparelho (computador + celular). Demais perfis: várias sessões."""
    cfg = await sessao_unica_cfg()
    if not cfg["ativo"] or user["role"] in cfg["excecoes"] or user["role"] != "CORRETOR":
        return
    tipo = tipo_aparelho((request.headers.get("user-agent") or "") if request else "")
    ult = next((s for s in await db.sessions.find({"user_id": user["id"], "revoked": False, "expires_at": {"$gt": iso()}}, {"_id": 0}).sort("last_used", -1).to_list(20)
                if tipo_aparelho(s.get("user_agent")) == tipo), None)
    if not ult:
        return
    if not forcar:
        raise HTTPException(409, {"code": "sessao_ativa", "aparelho": aparelho_label(ult.get("user_agent")), "ultimo_acesso": ult.get("last_used"),
                                  "message": "Você já está conectado em outro aparelho. Deseja entrar aqui e desconectar o outro?"})
    await _encerrar_outras(user, request, tipo)


async def issue_session(user, persistent, request, via="senha", forcar=True):
    import secrets as _s
    tid = user.get("imobiliaria_id") or LUH
    if tid != LUH:
        im = await db.bruto.imobiliarias.find_one({"id": tid}, {"_id": 0, "status": 1})
        if (im or {}).get("status") != "ativa":
            raise HTTPException(403, "Sua imobiliária está " + ("aguardando aprovação do Imobi360" if (im or {}).get("status") == "pendente" else "suspensa") + ". Fale com o suporte do Imobi360.")
    definir_imobiliaria(tid)
    await checar_sessao_unica(user, request, forcar)
    rt = _s.token_urlsafe(48)
    exp = now() + (timedelta(days=await session_days()) if persistent else timedelta(hours=12))
    ua = (request.headers.get("user-agent") or "")[:200] if request else ""
    sid = new_id()
    await db.sessions.insert_one({"id": sid, "user_id": user["id"], "refresh_hash": _hash_rt(rt), "persistent": bool(persistent), "via": via,
                                  "user_agent": ua, "aparelho": aparelho_label(ua), "ip": _ip(request), "created_at": iso(), "last_used": iso(), "expires_at": iso(exp), "revoked": False})
    await db.sessoes_hist.insert_one({"id": new_id(), "user_id": user["id"], "evento": "login", "sessao_id": sid, "aparelho": aparelho_label(ua), "via": via, "ip": _ip(request), "em": iso()})
    asyncio.create_task(_cidade(sid, _ip(request)))
    try:
        from zoneinfo import ZoneInfo as _ZI
        quando = now().astimezone(_ZI("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
        await notify("sessao.novo_acesso", "Novo acesso à sua conta", f"Novo acesso à sua conta: {tipo_aparelho(ua)} – {aparelho_label(ua)} em {quando}", None,
                     extra_users=[user["id"]], link=f"/perfil?novo_acesso={sid}", admins=False, extra={"sessao_id": sid})
    except Exception as e:
        logger.warning(f"aviso novo acesso: {e}")
    u = {k: v for k, v in user.items() if k not in ("password_hash", "temp_password_hash", "sessions_valid_after")}
    u["cadastro_status"] = await cadastro_status(u)
    if u["role"] == "GERENTE_ADM":
        u["perfil"], u["role"] = "GERENTE_ADM", "ADMIN"
    if u["cadastro_status"]:
        u["permissions"] = []
    elif u.get("perfil") == "GERENTE_ADM" or u["role"] == "ADMIN":
        u["permissions"] = [p for p in ALL if p not in ("versoes.gerenciar", "regressao.rodar", "dados_teste.gerenciar")] if u.get("perfil") == "GERENTE_ADM" else await role_perms(u["role"])
    else:
        from clonar_acesso import perms_efetivas
        u["permissions"] = await perms_efetivas(u)
    u["primeiro_nome"], u["cargo"] = primeiro_nome(u.get("name")), cargo_usuario(u)
    u = {**u, "dono_imobi360": await dono_imobi360(u), "imobiliaria_nome": await nome_da(u.get("imobiliaria_id"))}
    return {"token": create_token(u["id"], u["email"], sid), "refresh_token": rt, "persistent": bool(persistent), "user": u}


def _ip(request):
    if not request:
        return ""
    return (request.headers.get("x-forwarded-for") or "").split(",")[0].strip() or (request.client.host if request.client else "")


async def _cidade(sid, ip):
    """Local aproximado pela rede (melhor esforço)."""
    if not ip or ip.startswith(("10.", "127.", "192.168.", "172.")):
        return
    try:
        import httpx
        async with httpx.AsyncClient(timeout=4) as c:
            j = (await c.get(f"http://ip-api.com/json/{ip}?fields=status,city,regionName,country&lang=pt-BR")).json()
        if j.get("status") == "success":
            loc = ", ".join(x for x in (j.get("city"), j.get("regionName")) if x)
            await db.sessions.update_one({"id": sid}, {"$set": {"local": loc}})
            await db.sessoes_hist.update_one({"sessao_id": sid, "evento": "login"}, {"$set": {"local": loc}})
    except Exception:
        pass


async def role_perms(role):
    doc = await db.settings.find_one({"id": "permissions"}, {"_id": 0})
    roles = (doc or {}).get("roles") or DEFAULT_ROLE_PERMS
    return roles.get(role, [])


def minimos_faltando(u):
    """Dados mínimos para aprovar: só nome e e-mail (WhatsApp e o resto vão para "Complete seu cadastro")."""
    return [l for k, l in (("name", "nome"), ("email", "e-mail")) if not str(u.get(k) or "").strip()]


def cadastro_faltando(u):
    """Campos obrigatórios do primeiro acesso que ainda faltam."""
    e = u.get("endereco") or {}
    f = []
    for k, l in (("name", "nome completo"), ("cpf", "CPF"), ("birth_date", "data de nascimento"), ("phone", "WhatsApp"), ("email", "e-mail")):
        if not u.get(k):
            f.append(l)
    if not (e.get("cep") and e.get("logradouro") and e.get("numero") and e.get("bairro") and e.get("cidade") and e.get("uf")):
        f.append("endereço completo")
    if u.get("role") in ("CORRETOR", "SUPERVISOR", "GERENTE", "DIRETOR") and not u.get("creci"):
        f.append("CRECI")
    if not u.get("produto"):
        f.append("produto")
    if not u.get("perfil_atendimento"):
        f.append("perfil de atendimento")
    if not (u.get("pix") or {}).get("chave"):
        f.append("chave Pix")
    if not u.get("termos_aceitos_em"):
        f.append("aceite dos Termos de Uso e da Política de Privacidade")
    return f


_ADMIN_PRINCIPAL = {}


async def admin_principal_id():
    t = imobiliaria_atual() or LUH  # administrador principal de CADA imobiliária
    if t not in _ADMIN_PRINCIPAL:
        a = await db.bruto.users.find_one({"role": "ADMIN", "imobiliaria_id": t}, {"_id": 0, "id": 1}, sort=[("created_at", 1)])
        if not a:
            return None
        _ADMIN_PRINCIPAL[t] = a["id"]
    return _ADMIN_PRINCIPAL[t]


async def dono_imobi360(user):
    """Dono do Imobi360 = administrador principal da LUH (primeira imobiliária)."""
    a = await db.bruto.users.find_one({"role": "ADMIN", "imobiliaria_id": LUH}, {"_id": 0, "id": 1}, sort=[("created_at", 1)])
    return bool(a) and user.get("id") == a["id"]


def _tit(n):
    return " ".join(w if len(w) <= 3 else w.capitalize() for w in n.split()) if n.isupper() else n


async def empresa_nomes():
    """Nome da empresa ligada (Dados da imobiliária): completo e primeiro nome (LUH IMÓVEIS LTDA → LUH)."""
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    n = (c.get("nome_fantasia") or c.get("razao_social") or "").strip()
    if not n:
        return {"completo": "LUH Imóveis", "curto": "LUH"} if (imobiliaria_atual() or LUH) == LUH else {"completo": await nome_marca(), "curto": (await nome_marca()).split()[0]}
    return {"completo": _tit(n), "curto": n.split()[0].upper() if n.split()[0].isupper() else n.split()[0]}


async def nome_marca():
    t = imobiliaria_atual() or LUH
    if t == LUH:
        c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
        n = (c.get("nome_fantasia") or c.get("razao_social") or "").strip()
        return _tit(n) if n else "LUH Imóveis"
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    im = await db.bruto.imobiliarias.find_one({"id": t}, {"_id": 0, "nome": 1}) or {}
    return c.get("nome") or c.get("nome_fantasia") or c.get("razao_social") or im.get("nome") or "Imobi360"


async def nome_da(tid):
    """Nome exibido da imobiliária (mesma regra em login, /auth/me e convite)."""
    tid = tid or LUH
    if tid == LUH:
        return ((await db.bruto.imobiliarias.find_one({"id": LUH}, {"_id": 0, "nome": 1})) or {}).get("nome")
    tok = definir_imobiliaria(tid)
    try:
        return await nome_marca()
    finally:
        from tenant import _atual
        _atual.reset(tok)


async def marca_txt(s):
    """Textos padrão escritos com "LUH": usam o nome da empresa ligada (igual ao de hoje enquanto for a LUH Imóveis)."""
    if not s or "LUH" not in s.upper():
        return s
    n = await empresa_nomes() if (imobiliaria_atual() or LUH) == LUH else {"completo": await nome_marca(), "curto": (await nome_marca()).split()[0]}
    s = re.sub(r"LUH IM[ÓO]VEIS", n["completo"].upper(), s)
    s = re.sub(r"LUH Im[óo]veis", n["completo"], s, flags=re.I)
    return re.sub(r"\bLUH\b", n["curto"], s)


async def nome_guerra(uid=None, nome=None):
    """Nome profissional do corretor (simulações/cenários); vazio = primeiro e último nome."""
    u = await db.users.find_one({"id": uid}, {"_id": 0, "nome_guerra": 1, "name": 1}) if uid else None
    if u and (u.get("nome_guerra") or "").strip():
        return u["nome_guerra"].strip()
    p = ((u or {}).get("name") or nome or "").split()
    return " ".join(x.capitalize() if x.isupper() else x for x in ([p[0], p[-1]] if len(p) > 1 else p))


async def proximo_numero(col):
    """Numeração própria: a LUH segue no contador original; cada imobiliária nova começa do 1."""
    t = imobiliaria_atual() or LUH
    cid = col if t == LUH else f"{col}:{t}"
    return (await db.counters.find_one_and_update({"id": cid}, {"$inc": {"seq": 1}}, upsert=True, return_document=True))["seq"]


async def cadastro_status(user):
    if user.get("must_change_password"):
        return "senha"
    st = None if user["id"] == await admin_principal_id() else _status_cadastro(user)
    if st:
        return st
    from termos_padrao import versao_atual
    v = await versao_atual()
    return "termos" if v and user.get("termos_versao_aceita") != v else None


def _status_cadastro(user):
    if user.get("cadastro_status") == "devolvido":
        return "completar"
    if user.get("pending"):
        return "completar" if user.get("cadastro_completo") is not True else "analise"
    if user.get("cadastro_completo") is not True:
        return "completar"
    return None


LIBERADO_SEM_CADASTRO = ("/api/auth/", "/api/me/completar-cadastro", "/api/me/cadastro-rascunho", "/api/me/cadastro-opcoes", "/api/produtos", "/api/public/", "/api/files/", "/api/me/photo", "/api/meta", "/api/push/", "/api/termos/")


async def get_current_user(request: Request):
    token = None
    h = request.headers.get("Authorization", "")
    if h.startswith("Bearer "):
        token = h[7:]
    token = token or request.cookies.get("access_token") or request.query_params.get("auth")
    if not token:
        raise HTTPException(401, "Não autenticado")
    try:
        payload = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sessão expirada")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token inválido")
    user = await db.users.find_one({"id": payload["sub"]}, {"_id": 0, "password_hash": 0, "temp_password_hash": 0})
    if not user or not user.get("active", True):
        raise HTTPException(401, "Usuário inativo ou inexistente")
    tid = user.get("imobiliaria_id") or LUH
    if tid != LUH:
        im = await db.bruto.imobiliarias.find_one({"id": tid}, {"_id": 0, "status": 1})
        if (im or {}).get("status") != "ativa":
            raise HTTPException(403, {"code": "imobiliaria_" + ((im or {}).get("status") or "inexistente"), "message": "Imobiliária pendente de aprovação ou suspensa. Fale com o suporte do Imobi360."})
    definir_imobiliaria(tid)
    import tenant as _tn
    if user.get("teste") or (user.get("role") == "ADMIN" and request.headers.get("X-Modo-Teste") == "1"):
        _tn.modo_teste.set(True)  # sessão de TESTE: tudo o que gravar nasce marcado como TESTE
        _tn.ver_teste.set(True)
    elif user.get("role") == "ADMIN" and request.headers.get("X-Ver-Teste") == "1":
        _tn.ver_teste.set(True)
    if payload.get("esc") == "sim":  # acesso do simulador instalado: só as telas da simulação, e só enquanto a chave do aparelho valer
        from simulador_app import sim_permitido
        if not sim_permitido(request.url.path, request.method):
            raise HTTPException(403, "Disponível só no sistema")
        k = await db.simulador_chaves.find_one({"id": payload.get("kid")}, {"_id": 0, "revoked": 1})
        if not k or k.get("revoked"):
            raise HTTPException(401, "Simulador desconectado. Entre de novo com seu usuário.")
    elif payload.get("sid"):
        ses = await db.sessions.find_one({"id": payload["sid"]}, {"_id": 0, "revoked": 1, "motivo": 1, "msg": 1})
        if not ses or ses.get("revoked"):
            raise HTTPException(401, ((ses or {}).get("msg") or MSG_OUTRO_APARELHO) if (ses or {}).get("motivo") == "novo_acesso" else "Sessão encerrada")
    elif user.get("sessions_valid_after") and datetime.fromtimestamp(payload["exp"], timezone.utc) - timedelta(hours=12) < datetime.fromisoformat(user["sessions_valid_after"]):
        raise HTTPException(401, "Sessão encerrada")
    user.pop("sessions_valid_after", None)
    request.state.sid = payload.get("sid")
    request.state.usuario = {"id": user["id"], "name": user.get("name"), "role": user.get("role"), "imob": tid}
    if user["role"] == "GERENTE_ADM":
        user["perfil"], user["role"] = "GERENTE_ADM", "ADMIN"
    user["cadastro_status"] = await cadastro_status(user)
    if user["cadastro_status"] and not request.url.path.startswith(LIBERADO_SEM_CADASTRO):
        raise HTTPException(403, {"code": "cadastro_pendente", "message": "Conclua o primeiro acesso (senha, cadastro e aprovação) para usar o sistema."})
    if user["cadastro_status"]:
        user["permissions"] = []
    elif user.get("perfil") == "GERENTE_ADM" or user["role"] == "ADMIN":
        user["permissions"] = [p for p in ALL if p not in ("versoes.gerenciar", "regressao.rodar", "dados_teste.gerenciar")] if user.get("perfil") == "GERENTE_ADM" else await role_perms(user["role"])
    else:
        from clonar_acesso import perms_efetivas
        user["permissions"] = await perms_efetivas(user)
    user["primeiro_nome"], user["cargo"] = primeiro_nome(user.get("name")), cargo_usuario(user)
    user["sid"] = payload.get("sid")
    user["simulador"] = payload.get("esc") == "sim"
    return user


def require(perm):
    async def dep(user=Depends(get_current_user)):
        if perm not in user["permissions"]:
            raise HTTPException(403, "Sem permissão para esta ação")
        return user
    return dep


def require_any(*perms):
    async def dep(user=Depends(get_current_user)):
        if not any(p in user["permissions"] for p in perms):
            raise HTTPException(403, "Sem permissão para esta ação")
        return user
    return dep


async def subordinate_ids(user_id):
    ids, frontier = set(), [user_id]
    while frontier:
        subs = await db.users.find({"superior_id": {"$in": frontier}}, {"_id": 0, "id": 1}).to_list(5000)
        frontier = [s["id"] for s in subs if s["id"] not in ids]
        ids.update(frontier)
    return ids


async def visible_owner_ids(user):
    """None = everything."""
    if user["role"] == "ADMIN":
        return None
    if user["role"] in ("GERENTE", "SUPERVISOR", "DIRETOR"):
        return list(await subordinate_ids(user["id"]) | {user["id"]})
    return [user["id"]]


async def manager_of(user_id):
    """Walk up the hierarchy to find the GERENTE."""
    seen = set()
    cur = await db.users.find_one({"id": user_id}, {"_id": 0})
    while cur and cur.get("superior_id") and cur["id"] not in seen:
        seen.add(cur["id"])
        cur = await db.users.find_one({"id": cur["superior_id"]}, {"_id": 0})
        if cur and cur["role"] == "GERENTE":
            return cur
    return None


# ---------- audit & notifications ----------
async def audit(user, action, entity, entity_id, details=None):
    await db.audit.insert_one({
        "id": new_id(), "actor_id": user.get("id") if user else None,
        "actor_name": user.get("name") if user else "Sistema", "action": action,
        "entity": entity, "entity_id": entity_id, "details": details or {}, "created_at": iso(),
    })


NOTIF_TIPOS = {"leads": "Leads", "agenda": "Agenda/Visitas", "plantoes": "Plantões", "propostas": "Propostas e Vendas", "financeiro": "Boletos e Comissões",
               "equipe": "Equipe/Aprovações", "mensagens": "Mensagens", "sistema": "Sistema"}
_TIPO_PREFIXO = [("lote.montado", "financeiro"), ("lote.aprovado", "financeiro"), ("lote.pago", "financeiro"), ("aprovacao.imovel", "equipe"),
                 ("lead", "leads"), ("roleta", "leads"), ("cliente", "leads"), ("autocadastro", "leads"), ("solicitacao", "leads"),
                 ("agenda", "agenda"), ("visita", "agenda"), ("crm", "agenda"), ("escala", "plantoes"), ("plantao", "plantoes"),
                 ("proposta", "propostas"), ("contrato", "propostas"), ("lote", "propostas"), ("reserva", "propostas"), ("orcamento", "propostas"),
                 ("aprovacao", "propostas"), ("tabela", "propostas"), ("boleto", "financeiro"), ("comiss", "financeiro"),
                 ("usuario", "equipe"), ("imovel", "equipe"), ("equipe", "equipe"), ("documento", "equipe"), ("mensagem", "mensagens")]
NOTIF_CRITICOS = {"lead.atribuido", "roleta.oferta", "roleta.plantao_confirmar", "proposta.aprovacao", "aprovacao.imovel", "aprovacao.reserva_extra", "aprovacao.desconto",
                  "usuario.autocadastro", "agenda.lembrete_2h", "app.versao_obrigatoria", "autocadastro.recebido", "autocadastro.lembrete", "autocadastro.nao_validado"}


def tipo_notif(event):
    return next((t for p, t in _TIPO_PREFIXO if (event or "").startswith(p)), "sistema")


async def notify(event, title, message, actor_id=None, extra_users=None, link=None, admins=True, telefone=None, chave=None, critico=None, extra=None, gerente=True):
    title, message = await marca_txt(title), await marca_txt(message)
    targets = set(extra_users or [])
    if admins:
        adm = await db.users.find({"role": {"$in": ["ADMIN", "GERENTE_ADM"]}, "active": True, "imobiliaria_id": imobiliaria_atual() or LUH}, {"_id": 0, "id": 1}).to_list(100)
        targets.update(a["id"] for a in adm)
    if actor_id and gerente:
        g = await manager_of(actor_id)
        if g:
            targets.add(g["id"])
    import tenant as _tn
    if _tn.modo_teste.get() and targets:  # sessão de TESTE: nunca avisa usuários reais
        targets = {u["id"] for u in await db.bruto.users.find({"id": {"$in": list(targets)}, "teste": True}, {"_id": 0, "id": 1}).to_list(500)}
    created = iso()
    tipo = tipo_notif(event)
    crit = event in NOTIF_CRITICOS if critico is None else critico
    chave = chave or f"{event}|{link}|{title}|{message}"
    janela = iso(now() - timedelta(hours=6))
    docs = []
    for t in targets:
        if await db.notifications.find_one({"user_id": t, "chave": chave, "created_at": {"$gte": janela}}, {"_id": 0, "id": 1}):
            continue
        docs.append({"id": new_id(), "user_id": t, "event": event, "tipo": tipo, "critico": crit, "chave": chave, "title": title, "message": message,
                     "link": link, "read": False, "created_at": created, "canais": ["dashboard"], "push_status": "pendente",
                     **({"telefone": telefone} if telefone else {}), **(extra or {})})
    from notif_central import marcar
    for d in docs:
        marcar(d)
    if docs or not targets:
        await db.activities.insert_one({"id": new_id(), "event": event, "title": title, "message": message, "actor_id": actor_id, "link": link, "created_at": created})
    if docs:
        await db.notifications.insert_many([dict(d) for d in docs])
        await enfileirar_push(docs)


async def enfileirar_push(docs):
    """Fila de push (com nova tentativa) a partir das notificações já gravadas na dashboard."""
    await db.push_fila.insert_many([{"id": new_id(), "notif_id": d["id"], "user_id": d["user_id"], "event": d["event"], "tipo": d.get("tipo") or tipo_notif(d["event"]),
                                     "critico": bool(d.get("critico")), "prioridade": d.get("prioridade"), "categoria": d.get("categoria"), "title": d["title"], "message": d["message"], "link": d.get("link") or "/",
                                     "status": "pendente", "tentativas": 0, "proxima": iso(), "created_at": iso(), **({"qualquer_hora": True} if d.get("qualquer_hora") else {})} for d in docs])
    asyncio.create_task(processar_fila_push())


async def send_push(user_ids, title, body, link=None):
    """Compat: pushes de quem grava a notificação direto (associa à notificação recém-criada)."""
    docs = []
    for uid in user_ids:
        n = await db.notifications.find_one({"user_id": uid, "title": title, "created_at": {"$gte": iso(now() - timedelta(minutes=2))}}, {"_id": 0}, sort=[("created_at", -1)])
        if n:
            await db.notifications.update_one({"id": n["id"]}, {"$set": {"push_status": "pendente", "tipo": n.get("tipo") or tipo_notif(n["event"])}})
            docs.append(n)
        else:
            docs.append({"id": None, "user_id": uid, "event": "sistema.push", "title": title, "message": body, "link": link})
    if docs:
        await enfileirar_push(docs)


def _em_silencio(prefs):
    s = (prefs or {}).get("silencio") or {}
    if not s.get("ativo"):
        return False
    from zoneinfo import ZoneInfo
    h = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%H:%M")
    ini, fim = s.get("inicio") or "22:00", s.get("fim") or "07:00"
    return (ini <= h or h < fim) if ini > fim else (ini <= h < fim)


async def push_icone():
    """Ícone do app (i360) nos avisos, para reconhecer o app na hora."""
    return f"{os.environ['APP_PUBLIC_URL'].rstrip('/')}/icon-192.png"


async def entregar_push(user_id, title, body, link="/", device_id=None):
    """Envia para todos os aparelhos do usuário. Retorna {'ok': n, 'aparelhos': n, 'erros': [...]}."""
    import json
    import httpx
    from pywebpush import webpush, WebPushException
    out = {"ok": 0, "aparelhos": 0, "erros": []}
    q = {"user_id": user_id, **({"id": device_id} if device_id else {})}
    payload = json.dumps({"title": title, "body": body, "link": link or "/", "icon": await push_icone()})
    for s in await db.push_subs.find(q, {"_id": 0}).to_list(50):
        out["aparelhos"] += 1
        try:
            await asyncio.to_thread(webpush, subscription_info=s["subscription"], data=payload, ttl=86400,
                                    vapid_private_key=os.environ["VAPID_PRIVATE_KEY"], vapid_claims={"sub": os.environ["VAPID_SUBJECT"]})
            out["ok"] += 1
            await db.push_subs.update_one({"endpoint": s["endpoint"]}, {"$set": {"ultimo_ok": iso(), "falhas": 0}})
        except WebPushException as e:
            if e.response is not None and e.response.status_code in (404, 410):
                await db.push_subs.delete_one({"endpoint": s["endpoint"]})
            else:
                await db.push_subs.update_one({"endpoint": s["endpoint"]}, {"$inc": {"falhas": 1}})
            out["erros"].append(f"web: {str(e)[:120]}")
        except Exception as e:
            out["erros"].append(f"web: {str(e)[:120]}")
    toks = await db.expo_push_tokens.find(q, {"_id": 0}).to_list(50)
    if toks:
        out["aparelhos"] += len(toks)
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.post("https://exp.host/--/api/v2/push/send", headers={"Accept": "application/json"},
                                 json=[{"to": t["token"], "title": title, "body": body, "sound": "default", "data": {"link": link or "/"}} for t in toks])
                for t, res in zip(toks, (r.json() or {}).get("data", [])):
                    if res.get("status") == "ok":
                        out["ok"] += 1
                    elif (res.get("details") or {}).get("error") == "DeviceNotRegistered":
                        await db.expo_push_tokens.delete_one({"token": t["token"]})
                    else:
                        out["erros"].append(f"expo: {res.get('message', '')[:120]}")
        except Exception as e:
            out["erros"].append(f"expo: {str(e)[:120]}")
    # app Android/iOS: somente direto pelo Firebase (service-account.json em Integrações)
    from fcm import push_app
    r = await push_app(user_id, title, body, link, device_id)
    out["aparelhos"] += r["aparelhos"]
    out["ok"] += r["ok"]
    out["erros"] += [f"app: {e}" for e in r["erros"]]
    return out


PUSH_KEY_OK = lambda: (os.environ.get("EMERGENT_PUSH_KEY") or "placeholder") != "placeholder"  # noqa: E731


async def relay_push(recipients, data, idem=None):
    """Push gerenciado pela Emergent (app Android/iOS). Retorna True ou o motivo da falha."""
    import httpx
    if not PUSH_KEY_OK():
        return "chave do push do app ainda não configurada (definida no build/publicação)"
    try:
        async with httpx.AsyncClient(base_url="https://integrations.emergentagent.com", headers={"X-Push-Key": os.environ["EMERGENT_PUSH_KEY"]}, timeout=10) as c:
            r = await c.post("/api/v1/push/trigger", json={"recipients": recipients, "data": data, **({"$idempotency_key": idem} if idem else {})})
        code = r.json().get("code", "") if r.headers.get("content-type", "").startswith("application/json") else ""
        if r.status_code < 300:
            return True
        return f"{r.status_code} {code}".strip()
    except Exception as e:
        return f"erro: {type(e).__name__}"


_fila_lock = asyncio.Lock()


async def _faixa_ok(uid, u):
    from notif_horario import permite_push, em_plantao_roleta
    return permite_push({**u, "id": uid}) or bool(await em_plantao_roleta(uid))


async def processar_fila_push():
    if _fila_lock.locked():
        return
    from notif_central import bloqueio_push, classificar as classificar_notif
    async with _fila_lock:
        integ = await db.settings.find_one({"id": "integracoes"}, {"_id": 0}) or {}
        while True:
            it = await db.push_fila.find_one_and_update({"status": "pendente", "proxima": {"$lte": iso()}}, {"$set": {"status": "enviando"}}, sort=[("proxima", 1)])
            if not it:
                return
            u = await db.users.find_one({"id": it["user_id"]}, {"_id": 0, "notif_prefs": 1, "role": 1, "notif_horario": 1}) or {}
            prefs = u.get("notif_prefs") or {}
            st, extra = None, {}
            urgente = it.get("prioridade") == "urgente" or (not it.get("prioridade") and classificar_notif(it.get("event"), it.get("critico"))["prioridade"] == "urgente")
            bloq = bloqueio_push(it, u, prefs)
            if integ.get("push_ativo") is False:
                st = "push_desligado"
            elif bloq:
                st = bloq
            elif not (it["critico"] or urgente) and _em_silencio(prefs):
                st = "horario_silencio"
            elif it["event"] != "escala.aviso_plantao" and not it.get("qualquer_hora") and not await _faixa_ok(it["user_id"], u):
                st = "fora_horario"
                if it["event"].startswith("imovel."):  # aviso de imóvel: push sai no início da faixa (o painel já registrou na hora)
                    from notif_horario import inicio_proxima_faixa
                    await db.push_fila.update_one({"id": it["id"]}, {"$set": {"status": "pendente", "proxima": iso(inicio_proxima_faixa(u))}})
                    continue
            else:
                try:
                    r = await entregar_push(it["user_id"], ("URGENTE · " if urgente else "Info · " if it.get("prioridade") == "informativa" else "") + it["title"], it["message"], it["link"])
                except Exception as e:
                    r = {"ok": 0, "aparelhos": 1, "erros": [str(e)[:120]]}
                if r["ok"]:
                    st, extra = "entregue", {"entregue_em": iso(), "canais": ["dashboard", "push"]}
                elif not r["aparelhos"]:
                    st = "sem_aparelho"
                elif it["tentativas"] + 1 >= 5:
                    st, extra = "falhou", {"push_erro": "; ".join(r["erros"])[:300]}
                else:
                    n = it["tentativas"] + 1
                    await db.push_fila.update_one({"id": it["id"]}, {"$set": {"status": "pendente", "tentativas": n, "proxima": iso(now() + timedelta(minutes=2 ** n)),
                                                                             "erro": "; ".join(r["erros"])[:300]}})
                    continue
            await db.push_fila.update_one({"id": it["id"]}, {"$set": {"status": st, "processado_em": iso()}})
            if it.get("notif_id"):
                await db.notifications.update_one({"id": it["notif_id"]}, {"$set": {"push_status": st, **extra}})


# ---------- storage (S3-compatible proxy, endpoint configurable) ----------
STORAGE_BASE = (os.environ.get("STORAGE_ENDPOINT") or os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
STORAGE_PREFIX = os.environ.get("STORAGE_APP_PREFIX", "central-vendas")
_storage_key = None


def init_storage(force=False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": os.environ.get("EMERGENT_LLM_KEY")}, timeout=30)
    r.raise_for_status()
    _storage_key = r.json()["storage_key"]
    return _storage_key


def _put(path, data, ct):
    r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(), "Content-Type": ct}, data=data, timeout=120)
    if r.status_code == 404:
        r = requests.put(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage(True), "Content-Type": ct}, data=data, timeout=120)
    r.raise_for_status()
    return r.json()


def _get(path):
    r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": init_storage()}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")


async def store_file(data, filename, content_type, folder, owner_id, meta=None):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "bin"
    path = f"{STORAGE_PREFIX}/{folder}/{new_id()}.{ext}"
    res = await asyncio.to_thread(_put, path, data, content_type or "application/octet-stream")
    rec = {"id": new_id(), "storage_path": res["path"], "filename": filename, "content_type": content_type,
           "size": res.get("size", len(data)), "owner_id": owner_id, "folder": folder, "is_deleted": False,
           "meta": meta or {}, "created_at": iso()}
    await db.files.insert_one(dict(rec))
    return rec


def wipe_object(path):
    # storage has no DELETE API: overwrite with 0 bytes so the content is physically erased
    return _put(path, b"", "application/octet-stream")


async def purge_file(file_id, motivo="excluido"):
    if not file_id:
        return False
    rec = await db.files.find_one({"id": file_id}, {"_id": 0, "storage_path": 1, "conteudo_apagado_em": 1})
    if not rec:
        return False
    if not rec.get("conteudo_apagado_em"):
        await asyncio.to_thread(wipe_object, rec["storage_path"])
    await db.files.update_one({"id": file_id}, {"$set": {"is_deleted": True, "size": 0, "conteudo_apagado_em": iso(), "motivo_exclusao": motivo}})
    return True


async def read_file(file_id):
    rec = await db.files.find_one({"id": file_id, "is_deleted": False}, {"_id": 0})
    if not rec:
        raise HTTPException(404, "Arquivo não encontrado")
    data, ct = await asyncio.to_thread(_get, rec["storage_path"])
    return rec, data, rec.get("content_type") or ct


# ---------- email (Emergent managed Resend) ----------
EMAIL_BASE_URL = "https://integrations.emergentagent.com"
_SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "is.gd", "cutt.ly", "goo.gl", "rebrand.ly")
_CRED_ASK = ("reply with your password", "reply with the code", "send your password", "cvv",
             "send us your password", "enter your password below", "confirm your card number",
             "your full card number", "seed phrase", "recovery phrase", "verify your card",
             "social security number", "confirm your bank details")
_HOSTISH = re.compile(r"\b(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)


def _host_ok(host):
    if not host or "xn--" in host:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        pass
    return not any(host == s or host.endswith("." + s) for s in _SHORTENERS)


def _same_site(shown, real):
    return shown == real or real.endswith("." + shown) or shown.endswith("." + real)


class _EmailScan(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.urls, self.anchors = set(), [], []
        self._href, self._text = None, []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag.lower())
        self.urls += [v for k, v in attrs if k.lower() in ("href", "src") and v]
        if tag.lower() == "a":
            self._href = dict((k.lower(), v) for k, v in attrs).get("href")
            self._text = []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            self.anchors.append((self._href, "".join(self._text)))
            self._href, self._text = None, []


def _assert_safe_email(subject, html):
    scan = _EmailScan()
    scan.feed(html)
    if scan.tags & {"form", "input", "textarea", "select"}:
        raise ValueError("No forms or input fields in email (G2)")
    body = f"{subject}\n{html}".lower()
    for p in _CRED_ASK:
        if p in body:
            raise ValueError(f"Email asks the recipient for credentials: {p!r} (G2)")
    for url in scan.urls:
        low = url.strip().lower()
        if low.startswith(("mailto:", "tel:", "cid:", "#")):
            continue
        if not low.startswith("https://"):
            raise ValueError(f"Email links/assets must be absolute https: {url!r} (G3)")
        host = urlparse(low).hostname or ""
        if not _host_ok(host) or urlparse(low).username is not None:
            raise ValueError(f"Shortened, numeric-host or credential-bearing URL: {url!r} (G3)")
    for href, text in scan.anchors:
        real = urlparse(href.strip().lower()).hostname or ""
        if not real:
            continue
        for m in _HOSTISH.finditer(text):
            if not _same_site(m.group(1).lower(), real):
                raise ValueError(f"Anchor text {m.group(1)!r} != real link host {real!r} (G3)")


async def _rodape_email():
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    end = c.get("endereco")
    end = ", ".join(str(v) for v in end.values() if v) if isinstance(end, dict) else (end or "")
    partes = [escape(c.get("nome") or c.get("razao_social") or "LUH Imóveis")] + [escape(x) for x in (f"Tel. {c['telefone']}" if c.get("telefone") else "", f"WhatsApp {c['whatsapp']}" if c.get("whatsapp") else "", end) if x]
    return " · ".join(partes)


async def send_email(*, to, subject, html, cliente=False):
    """Returns (ok, message). Never raises to callers. cliente=True: remetente e assinatura com o nome da imobiliária (sem Imobi360)."""
    import tenant as _tn
    if _tn.modo_teste.get():  # sessão de TESTE: nenhum e-mail real sai
        logger.info("e-mail bloqueado (sessão de TESTE): %s", subject)
        return False, "Sessão de TESTE: e-mail não enviado"
    try:
        subject, html = await marca_txt(subject), await marca_txt(html)
        if "{{RODAPE_EMPRESA}}" in html:
            html = html.replace("{{RODAPE_EMPRESA}}", await _rodape_email())
        rem = await nome_marca() if cliente else os.environ["EMAIL_FROM_NAME"]
        html = html.replace("{{REMETENTE}}", escape(rem))
        if cliente:
            c = await db.settings.find_one({"id": "company"}, {"_id": 0, "logo_id": 1}) or {}
            if not c.get("logo_id"):
                import marca_cliente
                await marca_cliente.avisar_sem_logo()
        _assert_safe_email(subject, html)
        payload = {"to": [to], "subject": subject, "html": html, "from_name": rem}
        async with httpx.AsyncClient(timeout=30) as c:
            r = await c.post(f"{EMAIL_BASE_URL}/api/v1/email/send", headers={"X-Email-Key": os.environ["EMERGENT_EMAIL_KEY"]}, json=payload)
        r.raise_for_status()
        return True, r.json().get("id")
    except httpx.HTTPStatusError as e:
        logger.warning(f"Email falhou: {e.response.status_code} {e.response.text}")
        return False, "Falha no envio de e-mail"
    except Exception as e:
        logger.error(f"Email erro: {e}")
        return False, str(e)


def email_template(title, paragraphs, button_text=None, button_url=None):
    name = escape(os.environ["EMAIL_FROM_NAME"])
    body = "".join(f'<p style="margin:0 0 14px;font-size:15px;color:#1e293b">{p}</p>' for p in paragraphs)
    btn = ""
    if button_url:
        btn = (f'<p style="margin:22px 0"><a href="{escape(button_url)}" style="background:#0D5C3A;color:#fff;'
               f'padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold">{escape(button_text)}</a></p>')
    t = imobiliaria_atual()
    logo = f'{os.environ["APP_PUBLIC_URL"].rstrip("/")}/api/public/logo' + (f"?imob={t}" if t and t != LUH else "")
    return (f'<table role="presentation" width="100%" style="background:#f8fafc"><tr><td style="padding:28px;font-family:Arial,sans-serif">'
            f'<table role="presentation" width="560" align="center" style="background:#fff;border-radius:12px;border:1px solid #e2e8f0"><tr><td align="center" style="padding:24px 28px 0">'
            f'<img src="{logo}" alt="{{REMETENTE}}" width="160" style="display:block;max-width:160px;height:auto;border:0"></td></tr><tr><td style="padding:20px 28px 28px">'
            f'<h2 style="margin:0 0 18px;color:#0D5C3A">{escape(title)}</h2>{body}{btn}'
            f'<p style="font-size:12px;color:#64748b;margin-top:24px">Enviado por {{{{REMETENTE}}}}. Nunca pedimos sua senha por e-mail.</p>'
            f'<p style="font-size:12px;color:#64748b;margin:8px 0 0;border-top:1px solid #e2e8f0;padding-top:10px;text-align:center">{{{{RODAPE_EMPRESA}}}}</p>'
            f'</td></tr></table></td></tr></table>')


# ---------- AI (Claude) ----------
async def ai_settings():
    doc = await db.settings.find_one({"id": "ai"}, {"_id": 0}) or {}
    key = doc.get("anthropic_key") or os.environ.get("EMERGENT_LLM_KEY")
    model = doc.get("model") or "claude-sonnet-5-5"
    return key, model


async def ai_extract_json(instruction, text=None, image_b64=None, pdf_b64=None, images=None):
    import json
    from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent, FileContent
    key, model = await ai_settings()
    chat = LlmChat(api_key=key, session_id=new_id(),
                   system_message="Você extrai dados de documentos brasileiros. Responda SOMENTE com JSON válido, sem comentários nem markdown.").with_model("anthropic", model)
    files = [ImageContent(image_base64=b) for b in (images or [])]
    if image_b64:
        files.append(ImageContent(image_base64=image_b64))
    if pdf_b64:
        files.append(FileContent("application/pdf", pdf_b64))
    prompt = instruction + (f"\n\nCONTEÚDO:\n{text}" if text else "")
    resp = await chat.send_message(UserMessage(text=prompt, file_contents=files))
    raw = resp if isinstance(resp, str) else str(resp)
    m = re.search(r"(\{.*\}|\[.*\])", raw, re.S)
    if not m:
        raise HTTPException(502, "A IA não retornou dados estruturados")
    try:
        return json.loads(m.group(1))
    except Exception:
        raise HTTPException(502, "Não foi possível interpretar a resposta da IA")
