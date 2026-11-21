"""Termos de Uso e Política de Privacidade aprovados (texto literal), preenchidos com os dados da imobiliária."""
from core import db, iso, LUH

LUH_DADOS = {"EMPRESA": "Luciana Alencar Venancio Imobiliária", "CNPJ": "12.314.900/0001-92", "EMAIL": "luhimoveis@gmail.com"}

PRIVACIDADE = """Esta Política de Privacidade explica como a {EMPRESA} trata os dados pessoais de quem usa o Imobi360, conforme a Lei Geral de Proteção de Dados (LGPD – Lei 13.709/2018).

1. Quem somos
O Imobi360 é operado, para esta imobiliária, por {EMPRESA}, CNPJ {CNPJ}. Contato sobre privacidade e dados pessoais: {EMAIL}.

2. Dados que coletamos
- Dos usuários (corretores, gerentes e equipe): nome, CPF, data de nascimento, telefone/WhatsApp, e-mail, endereço, CRECI, foto, chave Pix e dados para pagamento de comissões.
- Dos clientes e interessados: nome, telefone, e-mail, CPF e os dados informados para orçamentos, propostas, reservas e contratos.
- Dados de uso do sistema: escalas de plantão, distribuição de atendimentos, histórico de ações e registros de acesso.
- Assinaturas e aceites feitos pelo sistema, com data e hora.

3. Para que usamos os dados
- Operar a gestão de vendas da imobiliária: atendimentos, orçamentos, propostas, reservas, contratos, escalas e comissões.
- Enviar avisos e notificações sobre plantões, atendimentos e documentos.
- Cumprir obrigações legais, contratuais e fiscais.

4. Compartilhamento com terceiros
Compartilhamos dados apenas com quem nos ajuda a operar o serviço:
- Google Firebase: envio de notificações no celular.
- WhatsApp: envio de links e documentos, quando o usuário escolhe essa opção.
- Provedor de hospedagem e envio de e-mails do sistema.
- Incorporadoras e loteadoras, só com os dados necessários para propostas e contratos dos imóveis negociados.
Não vendemos dados pessoais.

5. Separação entre imobiliárias
Cada imobiliária que usa o Imobi360 tem seus dados separados. Uma imobiliária não acessa os dados de outra, e cada uma é responsável pelos dados que cadastra.

6. Armazenamento e segurança
Os dados são protegidos por senha, controle de acesso por perfil de usuário e conexão criptografada (HTTPS).

7. Por quanto tempo guardamos
Os dados ficam guardados enquanto a conta estiver ativa ou enquanto a lei exigir, por exemplo para obrigações fiscais e contratuais.

8. Seus direitos (LGPD)
Você pode pedir acesso, correção, exclusão, revogação do consentimento e portabilidade dos seus dados pelo e-mail {EMAIL}.

9. Exclusão da conta
Para excluir sua conta e seus dados, envie um e-mail para {EMAIL} a partir do e-mail cadastrado, com o assunto "Excluir minha conta". Confirmamos o pedido e concluímos a exclusão em até 15 dias, mantendo apenas o que a lei obriga guardar.

10. Cookies
Usamos apenas os cookies e armazenamentos locais necessários para manter o seu login e as suas preferências.

11. Alterações desta política
Esta política pode ser atualizada. A data no topo da página indica a última versão."""

TERMOS = """Estes Termos de Uso regulam o uso do Imobi360 operado por {EMPRESA}, CNPJ {CNPJ}. Ao criar uma conta ou usar o sistema, você concorda com estes termos.

1. O serviço
O Imobi360 é um sistema de gestão de vendas para imobiliárias: espelho de disponibilidade, atendimentos e distribuição de leads, orçamentos, propostas, reservas, contratos, escalas de plantão e comissões.

2. Contas e acesso
- Cada usuário pertence a uma imobiliária e só acessa os dados dela.
- O acesso de cada usuário depende do perfil definido pela imobiliária (corretor, gerente, administrador etc.).
- A imobiliária pode aprovar, suspender ou desativar os usuários da sua equipe.

3. Planos e cobrança
As condições de uso, valores e formas de pagamento, quando houver, são informadas antes da contratação.

4. Responsabilidades do usuário
- Manter a senha em sigilo e não compartilhar o acesso.
- Cadastrar dados verdadeiros e ter autorização para tratar os dados de clientes que inserir no sistema.
- Conferir os valores e as condições de orçamentos, propostas e contratos antes de enviá-los ao cliente.
- O usuário é responsável pelos dados que cadastra e pelo uso que faz deles.

5. Uso proibido
- Usar o sistema para fins ilegais ou para fraudes.
- Tentar acessar dados de outras imobiliárias ou usuários.
- Copiar, revender ou fazer engenharia reversa do sistema.
- Cadastrar dados falsos ou de terceiros sem autorização.

6. Cancelamento e suspensão
O usuário pode pedir o encerramento da sua conta pelo e-mail {EMAIL}. Podemos suspender ou encerrar contas que violem estes termos.

7. Privacidade
O tratamento de dados pessoais segue a nossa Política de Privacidade.

8. Alterações
Estes termos podem ser atualizados. A data no topo da página indica a última versão.

9. Foro
Fica eleito o foro de Brasília/DF para resolver qualquer questão relacionada a estes termos.

Contato: {EMAIL}."""

_cache = {}


async def _dados(tid):
    if tid == LUH:
        return LUH_DADOS
    import re
    c = await db.settings.find_one({"id": "company"}, {"_id": 0}) or {}
    cnpj = re.sub(r"\D", "", c.get("cnpj") or "")
    cnpj = f"{cnpj[:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:]}" if len(cnpj) == 14 else (c.get("cnpj") or "")
    return {"EMPRESA": c.get("razao_social") or c.get("nome_fantasia") or c.get("nome") or "", "CNPJ": cnpj, "EMAIL": c.get("email") or ""}


def _preencher(txt, d):
    for k, v in d.items():
        txt = txt.replace("{" + k + "}", v)
    return txt


async def garantir():
    """Na imobiliária atual: preenche os textos padrão só nos campos vazios (idempotente, nunca sobrescreve). True se preencheu."""
    from tenant import atual
    tid = atual() or LUH
    s = await db.settings.find_one({"id": "sobre"}, {"_id": 0}) or {}
    d, agora, novo = await _dados(tid), iso(), {}
    if not (s.get("termos_texto") or "").strip():
        novo.update(termos_texto=_preencher(TERMOS, d), termos_atualizado_em=agora)
    if not (s.get("privacidade_texto") or "").strip():
        novo.update(privacidade_texto=_preencher(PRIVACIDADE, d), privacidade_atualizado_em=agora)
    if not s.get("termos_versao"):
        novo["termos_versao"] = max(filter(None, [novo.get("termos_atualizado_em"), novo.get("privacidade_atualizado_em"), s.get("termos_atualizado_em"), s.get("privacidade_atualizado_em"), agora]))
    for k in ("termos_atualizado_em", "privacidade_atualizado_em"):
        if not s.get(k) and k not in novo:
            novo[k] = novo.get("termos_versao") or s.get("termos_versao") or agora
    if novo:
        await db.settings.update_one({"id": "sobre"}, {"$set": novo}, upsert=True)
        _cache.pop(tid, None)
    return bool(novo.get("termos_texto") or novo.get("privacidade_texto"))


async def versao_atual():
    """Versão vigente dos textos na imobiliária atual (cache curto)."""
    import time
    from tenant import atual
    tid = atual() or LUH
    v = _cache.get(tid)
    if v and v[1] > time.time():
        return v[0]
    s = await db.settings.find_one({"id": "sobre"}, {"_id": 0, "termos_versao": 1}) or {}
    _cache[tid] = (s.get("termos_versao"), time.time() + 30)
    return s.get("termos_versao")


def limpar_cache():
    _cache.clear()
