"""Textos iniciais (literais do pedido) dos modelos editáveis: Pré-contrato Botânico – Verso e Contrato de Corretagem."""

CLAUSULAS = [
    ("Cláusula 1ª:", "Fica convencionado que a comissão de corretagem, conforme mencionado na Forma de pagamento da Comissão Imobiliária no QUADRO 2 da primeira folha do presente pré-contrato, a ser paga a Imobiliária e aos corretores de imóveis associados/autônomos, relativa a intermediação da compra deste imóvel é de responsabilidade do(a,s) COMPROMISSÁRIO(A,S) COMPRADOR(A,ES), nos termos do contrato de corretagem celebrado diretamente com a empresa intermediadora nesta data."),
    ("Cláusula 2:", "O valor da entrada do negócio deverá ser pago no ato da compra do lote. Caso seja VIA BOLETO BANCÁRIO, devera ser em titularidade da PROMITENTE VENDEDORA e o comprovante de pagamento deverá ser enviado pelo responsável a PROMITENTE VENDEDORA juntamente o presente pré-contrato assinado e cópias dos documentos necessários para efetivação do contrato de compra e venda."),
    ("Cláusula 3:", "Caso o pagamento seja efetivado em cheque, a quitação da entrada e/ou primeira parcela do financiamento apenas se dará após compensação do mesmo."),
    ("Cláusula 4:", "É do meu (nosso) conhecimento que a PROMISSÁRIA VENDEDORA se reserva no direito de recusar a presente proposta caso o (a) PROMITENTE COMPRADOR(A) não atenda as condições comerciais ou de crédito, hipótese em que o valor da entrada será restituído a(o) PROMITENTE COMPRADOR(A)."),
    ("Cláusula 5:", "Não se responsabiliza a Promitente Vendedora por pagamentos efetivados pela(os) Promitentes Comprador(es) diretamente ao Corretor, à exceção dos valores correspondentes a comissão de corretagem conforme cláusula primeira que poderão ser pagos em moeda corrente ou cheque nominal a Promitente Vendedora, cruzado e não endossável."),
    ("Cláusula 6:", "O valor da entrada do negócio é efetivada a título de arras nos termos do artigo 417 e seguintes do Código Civil e eventual arrependimento do(s) Promitente(s) Comprador(es) acarretará a perda do sinal do negócio."),
    ("Cláusula 7:", "Declara o Promitente Comprador(es) estar ciente de que o Instrumento Particular de Compra e Venda, que será redigido nos exatos termos da minuta padrão registrada no Serviço de Registro de Imóveis desta Comarca, somente será confeccionado após cumprida analise prevista na clausula 2ª."),
    ("Cláusula 8:", "O presente contrato é pactuado pelas partes, norteados pelo princípio da boa-fé e da recíproca negociação, livre de todo e qualquer vício, de forma irretratável, sendo que a eventual desistência implicará na aplicação da multa penal, que as partes, por ora, fixam em 10% (dez por cento) do valor do contrato"),
    ("Cláusula 9:", "O lote de terreno objeto da proposta me foi apresentado e que tenho ciência de seus marcos, limitações e declínio e que confrontei o lote apresentado com o projeto urbanístico do empreendimento."),
    ("Cláusula 10:", "Tenho ciência de que, tão logo comunicado, por aviso telefônico, e-mail ou qualquer outro meio de comunicação, terei o prazo de até 5 (cinco) dias para assinar o respectivo contrato de compra e venda e seus anexos."),
    ("Cláusula 11:", "Em caso de rescisão por iniciativa do (A,S) COMPROMISSÁRIO(A,S) COMPRADOR(A,ES), estes perderá(ÃO) em favor da PROMITENTE VENDEDORA, uma retenção de 50% (cinquenta por cento) do que tiver sido efetivamente pago pelos COMPRADORES para aquisição deste Lote, e por compensação 0,75% (zero vírgula setenta e cinco por cento) ao mês, ou fração, do preço atualizado do imóvel, pela sua fruição, sem prejuízo da competente ação possessória consubstanciada em impostos, custos administrativos da operação, juros de financiamento e demais despesas suportadas pela PROMITENTE VENDEDORA, à título de danos materiais."),
    ("Cláusula 12:", "O(s) COMPROMISSÁRIO(A,S) COMPRADOR(A,ES) declara(m) assumir as obrigações aqui assumidas, no ato da assinatura deste pré-contrato, e além disso, reconhecer firma de sua(s) assinatura(s), via cartório (caso a(s) assinatura(s) seja eletrônica, não é necessário reconhecimento de firma) no INSTRUMENTO PARTICULAR DE COMPRA E VENDA após cumprido a Cláusula 10ª enviando à PROMITENTE VENDEDORA no prazo de 7 (sete) dias, sob pena de inadimplemento contratual e consequentemente à indenização da multa da cláusula penal."),
    ("Cláusula 13:", "Fica convencionado que quaisquer alteração na titularidade do presente pré contrato ou das referidas datas de pagamento antes da assinatura do instrumento particular de compra e venda acarretará na cobrança de uma taxa administrativa, arbitrada consensualmente entre as partes, no valor de R$200,00 (Duzentos reais)."),
    ("Cláusula 14:", "Para fins da política de dados pessoais e em consonância com o disposto na Lei Geral de Proteção de Dados (Lei nº 13.709, de 14 de agosto de 2018), o(a,s) COMPROMISSÁRIO(A,S) COMPRADOR(A,ES) autoriza expressamente a manutenção de seus dados pessoais no banco de dados da PROMITENTE VENDEDORA para eventuais comunicações inerentes a esse pré-contrato, bem como possibilitar que a PROMITENTE VENDEDORA identifique e entre em contato com o Titular para fins de relacionamento comercial, elabore contratos comerciais e emita cobranças contra o Titular, envie ou forneça ao Titular seus produtos e serviços, de forma remunerada ou gratuita, teste, promova e faça propaganda de produtos e serviços, personalizados ou não ao perfil do Titular, utilize os dados em qualquer tipo de plataforma de vendas, seja em meios físicos ou digitais."),
]

VERSO = "".join(f"<p><b>{t}</b> {x}</p>" for t, x in CLAUSULAS)

I = "[[imob_nome]]"
PAG1 = (
    "<p>Pelo presente Contrato de Prestação de Serviços de Corretagem, as partes citadas abaixo e também na Proposta de Compra de Imóveis abaixo informada, têm entre si avençado de comum acordo e espontânea vontade, ausente de qualquer vício e consentimento, as seguintes cláusulas e condições:</p>"
    f"<p>1º) O(s) PROPONENTE(s) contrata(m) os serviços da {I} e do(s) CORRETOR(es) abaixo para exercerem a intermediação do imóvel identificado na PROPOSTA DE COMPRA DE IMÓVEL;</p>"
    f"<p>2º) A {I} e o(s) CORRETOR(es) obrigam-se a verificar a idoneidade do PROPRIETÁRIO(s) e a legitimidade da documentação do imóvel, conferir sua localização, metragens e auxiliar na formalização de uma proposta concreta, de comum acordo com o(s) PROPONENTE(s), ora CONTRATANTE(s), além de apresentarem demais informações ao(s) PROPONENTE(s) no intuito de concretizarem a transação, praticando todos os atos inerentes à intermediação;</p>"
    f"<p>3º) Pelos serviços ora contratados, o(s) PROPONENTE(s), ora CONTRATANTE(s), pagará(ão) à {I} e ao(s) CORRETOR(es), no ato da aprovação da PROPOSTA DE COMPRA DO IMÓVEL, o valor estipulado abaixo:</p>"
)
DECLARACAO = (
    "<p>A <b><u>[[imob_nome]]</u></b> e o CORRETOR <b><u>[[corretor_nome]]</u></b> CPF: <b><u>[[corretor_cpf]]</u></b> declaram haver recebido diretamente do(s) PROPONENTE(s), ora CONTRATANTE(s) "
    "<b><u>[[adquirente_nome]]</u></b> CPF: <b><u>[[adquirente_cpf]]</u></b>[[se_conjuge]] e do(a) <b><u>[[conjuge_nome]]</u></b> CPF: <b><u>[[conjuge_cpf]]</u></b>[[/se_conjuge]], "
    "a importância citada abaixo, referente ao valor total da intermediação na corretagem do imóvel aqui mencionado, conforme a forma de pagamento a seguir:</p>"
)
PAG2 = (
    f"<p>4º) O(s) PROPONENTE(s), ora CONTRATANTE(s), obriga(m)-se a cumprir todos os itens deste contrato, isentando a {I} e os CORRETOR(es) de quaisquer responsabilidades com o PROPRIETÁRIO após a assinatura do pré-contrato/proposta de compra do imóvel;</p>"
    f"<p>5º) O(s) PROPONENTE(s), ora CONTRATANTE(s), declara(m) estar ciente(s) que após o aceite do PROPRIETÁRIO na Proposta de Compra do Imóvel, o valor pago à {I} e ao(s) CORRETOR(es) pela intermediação do negócio não será passível de restituição em nenhuma hipótese, visto tratar-se de pagamento pelos serviços profissionais de corretagem contratados, não integrando o pagamento do preço do imóvel, nos termo do artigo 725 do Código Civil Brasileiro (Lei Federal n. 10.406/2002);</p>"
    "<p>6º) O(s) PROPONENTE(s), ora CONTRATANTE(s), declara(m) estar ciente(s) que a compra do imóvel dar-se-á após a assinatura do respectivo pré-contrato/proposta de compra de imóvel;</p>"
    "<p><b>7º) Fica eleito o Foro da Comarca de [[foro_cidade]], Estado de [[foro_estado]], para dirimir qualquer litígio decorrente deste contrato, renunciando os(as) contratantes a qualquer outro, mesmo que privilegiado.</b></p>"
    "<p>8º) Este documento é valido como RECIBO da intermediação.</p>"
    f"<p>9º) A {I}, o(s) CORRETOR(es) e o CORRETOR GERENTE são solidariamente responsáveis pelos serviços de corretagem prestados em razão deste contrato</p>"
)

MODELOS = {
    "precontrato_botanico_verso": {"nome": "Pré-contrato Botânico – Verso (Cláusulas)", "secoes": {"verso": VERSO}, "rotulos": {"verso": "Cláusulas (verso)"}},
    "contrato_corretagem": {"nome": "Contrato de Corretagem (Intermediação)", "secoes": {"pagina1": PAG1, "declaracao": DECLARACAO, "pagina2": PAG2},
                            "rotulos": {"pagina1": "Página 001 – parágrafo inicial e 1º a 3º", "declaracao": "Declaração", "pagina2": "Página 002 – 4º a 9º"}},
}

CAMPOS = {
    "imob_nome": "nome da imobiliária", "imob_cnpj": "CNPJ da imobiliária", "imob_email": "e-mail da imobiliária",
    "corretor_nome": "nome do corretor", "corretor_cpf": "CPF do corretor",
    "adquirente_nome": "nome do adquirente", "adquirente_cpf": "CPF do adquirente",
    "conjuge_nome": "nome do cônjuge/2º proponente", "conjuge_cpf": "CPF do cônjuge/2º proponente",
    "se_conjuge": "início do trecho só com cônjuge", "/se_conjuge": "fim do trecho só com cônjuge",
    "empreendimento": "nome do empreendimento", "cidade": "cidade do empreendimento", "uf": "UF do empreendimento",
    "foro_cidade": "cidade do foro", "foro_estado": "estado do foro", "coligada": "coligada",
    "quadra": "quadra", "lote": "lote", "area": "área (m²)",
    "total_intermediacao": "total da intermediação", "total_intermediacao_extenso": "total da intermediação por extenso",
    "valor_imobiliaria": "valor da imobiliária", "valor_corretor": "valor do corretor", "data_proposta": "data da proposta",
}
