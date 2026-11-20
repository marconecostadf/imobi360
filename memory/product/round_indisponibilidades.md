# Rodada — Escala: Indisponibilidades do corretor (dias da semana, período, data específica)
(Regra contínua: web/PWA E app Android Expo. Versão continua 1.0.15.)
Nota do orquestrador: alterar SOMENTE as regras de escala descritas. NÃO mexer na roleta (código da roleta foi restaurado ao commit f348cce e deve permanecer idêntico — confirmar com git diff ao final). Integrar ao que já existe (restrições por dia da semana com validade, folgas/ausências/férias/indisponibilidade, solicitações), sem duplicar telas; migrar/manter as restrições reais existentes de forma segura e idempotente (vale também na produção ao publicar).

Texto do usuário, literal:

No sistema Imobi360, faça o seguinte ajuste (alterar SOMENTE as regras de escala descritas abaixo; não mexer em nenhuma outra rotina, principalmente na roleta):
1. REGRAS DE ESCALA – INDISPONIBILIDADE DO CORRETOR (DIAS DA SEMANA, PERÍODO OU DATA ESPECÍFICA)
ANTES DE IMPLEMENTAR
- Verifique o que já existe hoje de restrição/folga/férias/indisponibilidade do corretor (ex.: "Dias em que NÃO pode ser escalado" por dia da semana, com período de validade) e INTEGRE a nova regra a isso, sem duplicar telas ou cadastros. As restrições já cadastradas devem ser migradas/mantidas e continuar valendo.
CADASTRO DA INDISPONIBILIDADE
- Nas regras da escala e no cadastro do corretor, incluir a seção "INDISPONIBILIDADES", com o botão "+ Nova indisponibilidade", onde se escolhe o TIPO:
  a) DIAS DA SEMANA (recorrente): seleção MÚLTIPLA de dias (Dom, Seg, Ter, Qua, Qui, Sex, Sáb), com período de validade opcional (data inicial e final; sem data final = vale até ser removida).
     Ex.: "Toda segunda e quarta" ou "Todo sábado, de 01/12 a 31/01".
  b) PERÍODO: data inicial e data final, ficando indisponível em TODOS os dias do intervalo.
     Ex.: "De 22/12 a 05/01" (viagem, férias, curso).
  c) DATA ESPECÍFICA: uma ou várias datas avulsas, escolhidas no calendário (seleção múltipla).
     Ex.: "10/12, 17/12 e 24/12".
- Para todos os tipos:
  - TURNO: "Dia todo" (padrão), "Somente manhã" ou "Somente tarde" (conforme os turnos das escalas);
  - ESCALAS: "Todas as escalas" (padrão) ou somente as escalas escolhidas (seleção múltipla);
  - MOTIVO (opcional, ex.: "Faculdade", "Viagem", "Consulta médica") e observação;
  - o corretor pode ter várias indisponibilidades ao mesmo tempo, de tipos diferentes.
- Lista das indisponibilidades do corretor (tipo, dias/datas, turno, escalas, validade, motivo), com editar e excluir, e filtro "vigentes / futuras / encerradas".
QUEM CADASTRA
- Gerente e Administrador cadastram, editam e excluem.
- O Corretor pode SOLICITAR uma indisponibilidade pelo próprio perfil (mesmos tipos, com motivo); fica "Pendente de aprovação" e só passa a valer depois que o Gerente aprovar (o Corretor é avisado da aprovação ou recusa).
- Registrar no histórico quem cadastrou/aprovou/alterou e quando.
COMO A ESCALA USA A INDISPONIBILIDADE
- É REGRA OBRIGATÓRIA (não é preferência): o corretor NUNCA é escalado em dia/turno em que estiver indisponível.
- Geração automática: o gerador exclui o corretor dos dias/turnos indisponíveis; se faltar corretor para completar a vaga, deixa a vaga em aberto ("Vaga sem corretor disponível") e informa no resumo da geração.
- Montagem/edição manual e trocas de plantão: ao tentar colocar o corretor num dia/turno indisponível, mostrar "[Corretor] está indisponível em [data/turno] – motivo: [motivo]"; somente o Gerente/Administrador pode confirmar como exceção (registrada no histórico); para o Corretor, a troca é bloqueada.
- Validação da escala / verificação de conflitos: listar como ERRO o corretor escalado em dia/turno indisponível.
- Se uma indisponibilidade nova for cadastrada/aprovada para datas que já têm escala publicada com o corretor: avisar o Gerente ("[Corretor] ficou indisponível em [datas] e está escalado – substituir?"), com sugestão de substituto; não retirar automaticamente sem a confirmação do Gerente.
- Na tela da escala, ao lado do nome do corretor, ícone de indisponibilidade (ao passar o mouse/tocar, mostra as indisponibilidades do período); nos dias indisponíveis, o corretor aparece desabilitado na lista de disponíveis.
Testes (em escalas e corretores de TESTE):
- Cadastrar: indisponibilidade por dias da semana (Seg e Qua, sem data final), por período (22/12 a 05/01), por datas específicas (10/12 e 17/12) e uma "somente manhã" só para uma escala → gerar a escala do mês → o corretor não aparece em nenhum desses dias/turnos e as demais regras continuam valendo.
- Restrições que já existiam antes → continuam valendo e aparecem na nova lista.
- Tentar colocá-lo manualmente num dia indisponível → aviso; Gerente confirma como exceção; troca pelo Corretor → bloqueada.
- Corretor solicita indisponibilidade → fica pendente; Gerente aprova → passa a valer e o corretor é avisado; recusa → não vale.
- Cadastrar indisponibilidade em data já publicada com o corretor escalado → Gerente avisado com sugestão de substituto.
- Conferir que a roleta e as demais rotinas continuam funcionando exatamente como antes.
FINALIZAÇÃO
- Inclua a nova função nos perfis de acesso (cadastro, edição e aprovação de indisponibilidades para Gerente e Administrador; solicitação e consulta das próprias indisponibilidades para o Corretor) e nos planos do sistema.
- Ao terminar, apague todos os dados criados para teste durante a implementação (escalas, indisponibilidades e notificações de teste), mantendo apenas o usuário ADMINISTRADOR principal, os corretores reais da equipe (com as restrições reais já cadastradas), as escalas reais e os demais dados reais já cadastrados.
