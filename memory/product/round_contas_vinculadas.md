# Rodada — Cadastro de usuário: duplicidade de CPF/telefone permitida quando um dos cargos for GERENTE (máx. 2 contas)
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.)
Notas do orquestrador: NÃO mexer na roleta (`git diff f348cce` nos arquivos da roleta deve continuar vazio). Funciona dentro da mesma imobiliária (multi-imobiliária já existe). Se o usuário responder se GERENTE_ADM conta como "Gerente", a resposta será anexada abaixo.

Texto do usuário, literal:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE o que está descrito abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. CADASTRO DE CORRETOR/USUÁRIO – PERMITIR DUPLICIDADE QUANDO UM DOS CARGOS FOR GERENTE (MÁXIMO 2 USUÁRIOS)
REGRA
- Hoje o cadastro não permite dois usuários com o mesmo CPF ou o mesmo telefone. Passa a ser PERMITIDO ter mais de um usuário com o MESMO CPF e o MESMO TELEFONE, desde que:
  a) UM DOS CARGOS seja GERENTE (ex.: a mesma pessoa tem um usuário como Gerente e outro como Corretor);
  b) o E-MAIL seja DIFERENTE em cada usuário (o e-mail continua ÚNICO no sistema, pois é o login);
  c) no MÁXIMO 2 (DOIS) USUÁRIOS para o mesmo CPF/telefone: um Gerente + um usuário de outro cargo (não pode haver dois usuários com o mesmo cargo para o mesmo CPF).
- Em qualquer outra combinação sem Gerente (ex.: Corretor + SDR, Corretor + Corretor), a duplicidade de CPF/telefone continua BLOQUEADA, como hoje.
VALIDAÇÃO NO CADASTRO (cadastro pelo Gerente/Administrador, "Crie a sua conta" e edição)
- Ao informar um CPF ou telefone que já existe:
  - se a combinação for permitida (um dos cargos é Gerente, e-mail diferente e ainda só existe 1 usuário com esse CPF/telefone): mostrar o aviso "Já existe o usuário [nome] ([cargo]) com este CPF/telefone. Este novo usuário será vinculado como conta adicional da mesma pessoa." e permitir salvar;
  - se já existirem 2 usuários com esse CPF/telefone: bloquear com a mensagem "Este CPF/telefone já possui o limite de 2 usuários ([nome] – [cargo] e [nome] – [cargo]).";
  - se não for permitida por falta de Gerente ou cargo repetido: bloquear com a mensagem "Já existe um usuário com este CPF/telefone ([nome] – [cargo]). Só é permitido repetir CPF/telefone quando um dos cargos for Gerente, com cargos diferentes e e-mail diferente.";
  - se o e-mail for igual ao de outro usuário: sempre bloquear ("Este e-mail já está em uso – use um e-mail diferente para a conta adicional").
- Ao alterar o cargo de um usuário vinculado (ex.: o Gerente deixa de ser Gerente), revalidar: se a combinação deixar de ser permitida, avisar e não salvar até resolver.
CONTAS VINCULADAS
- No cadastro de cada usuário, mostrar a seção "Conta vinculada (mesmo CPF)", com nome, cargo, e-mail e situação da outra conta, e link para abrir.
- Cada conta é independente: login (e-mail e senha), perfil de acesso, sessão, notificações, preferências, leads, escalas, roletas, comissões e chave Pix próprios.
- Somente a conta com cargo CORRETOR participa de escalas, roletas e recebimento de leads como corretor; a conta de Gerente segue as regras do perfil Gerente.
AJUSTES NAS ROTINAS QUE USAM CPF/TELEFONE (SEM ALTERAR O RESTO)
- Recuperação/envio de senha por WhatsApp/telefone: quando o telefone pertencer às 2 contas, perguntar para qual conta (mostrando cargo e e-mail mascarado) antes de enviar.
- Aviso de aniversário da equipe: considerar a pessoa uma única vez (pelo CPF), sem aviso duplicado.
- Relatórios e contagens de equipe: contar cada conta no seu cargo, sem somar a mesma pessoa duas vezes como corretor.
- A verificação de duplicidade de LEADS (por telefone, e-mail ou CPF) não muda.
Testes (com usuários de TESTE):
- Cadastrar um Gerente e depois um Corretor com o mesmo CPF e telefone e e-mail diferente → permitido, com o aviso, e a conta vinculada aparece nos dois cadastros.
- Tentar um 3º usuário com o mesmo CPF/telefone (qualquer cargo) → bloqueado pelo limite de 2.
- Mesmo CPF e telefone com o mesmo e-mail → bloqueado.
- Dois Corretores com o mesmo CPF, ou Corretor + SDR, ou Gerente + Gerente → bloqueado com a mensagem.
- Logar em cada conta pelo seu e-mail → cada uma com seu perfil; só a conta Corretor aparece na escala e na roleta.
- Recuperar senha pelo telefone compartilhado → pergunta qual conta.
- Mudar o cargo do Gerente para Corretor → aviso de combinação não permitida.
- Conferir que a roleta, as escalas e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova regra nos perfis de acesso (cadastro de conta vinculada pelo Gerente e Administrador; validação também no "Crie a sua conta") e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (usuários, contas vinculadas e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe e os demais dados reais já cadastrados.

### Resposta do usuário (Gerente Administrativo conta como Gerente?)
"a" → Sim, vale para GERENTE e GERENTE_ADM (Gerente Administrativo). Em qualquer lugar acima onde diz "Gerente", considerar os dois cargos. Gerente + Gerente Administrativo para o mesmo CPF continua bloqueado? Não definido pelo usuário; tratar como "cargo repetido de gerente" = bloqueado (o par permitido é um cargo de gerência + um cargo de outro tipo).
