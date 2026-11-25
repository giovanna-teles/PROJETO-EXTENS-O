# 02 — Regras de Negócio

> Legenda de origem: **[PO]** = definido pela Product Owner · **[LEI]** = exigência legal · **[PROP]** = proposta técnica que **precisa de validação** da PO (pode ser alterada sem retrabalho, porque fica parametrizada em Configurações).

## 1. Clientes e cadastro
| ID | Regra | Origem |
|---|---|---|
| RN-CLI-01 | A loja é aberta ao público. Os clientes podem ser PF (CPF) ou PJ (CNPJ). Existe um **único administrador**. | [PO] |
| RN-CLI-02 | CPF, CNPJ e e-mail são **únicos** no sistema e validados por dígito verificador. | [PROP] |
| RN-CLI-03 | O PJ informa a Inscrição Estadual ou marca "Isento". Isso é usado na NF-e. | [LEI] |
| RN-CLI-04 | O cliente só pode comprar com o e-mail confirmado. | [PROP] |
| RN-CLI-05 | A senha precisa ter no mínimo 10 caracteres, com letras e números, e não pode estar em lista de senhas vazadas comuns. | [PROP] |
| RN-CLI-06 | O cliente bloqueado pelo admin não consegue logar nem comprar. | [PROP] |

## 2. Produtos e preços
| ID | Regra | Origem |
|---|---|---|
| RN-PRO-01 | O admin cadastra e atualiza livremente os preços de custo e de venda. | [PO] |
| RN-PRO-02 | Produto inativo não aparece no catálogo, mas continua visível nos pedidos antigos. | [PROP] |
| RN-PRO-03 | Produto já vendido **não pode ser excluído**, apenas inativado. Isso preserva o histórico e a NF-e. | [PROP] |
| RN-PRO-04 | O pedido grava um **snapshot** do produto (nome, SKU, preço e custo da época). Alterar o preço depois não muda pedidos antigos. | [PROP] |
| RN-PRO-05 | Peso e dimensões da embalagem são **obrigatórios** para que o produto possa ser vendido, pois o frete depende deles. | [PROP] |
| RN-PRO-06 | NCM é obrigatório para que o produto possa ser vendido, pois é exigido na NF-e. | [LEI] |

## 3. Descontos
Tudo é cadastrado e aplicado pelo admin [PO]. Mecanismos disponíveis [PROP]:
| ID | Regra |
|---|---|
| RN-DES-01 | **Preço promocional** por produto, com data de início e fim. Fora da vigência, vale o preço normal. |
| RN-DES-02 | **Cupom**: código único, tipo (percentual ou valor fixo), validade, valor mínimo do pedido, limite total de usos, limite de usos por cliente, e se é aplicável a todo o catálogo ou a categorias/produtos específicos. |
| RN-DES-03 | **Desconto por quantidade** (faixas por produto, ex.: 10+ unidades = 5%). |
| RN-DES-04 | **Desconto por forma de pagamento** (ex.: Pix = X%), configurável. |
| RN-DES-05 | **Frete grátis** acima de um valor configurável (liga/desliga), comparado com o valor dos produtos **após** os descontos. Quando atingido, a opção de entrega **mais barata** sai de graça e as demais mantêm o preço. [PROP — validar] |
| RN-DES-06 | Ordem de cálculo: preço vigente (promo ou normal) → desconto por quantidade → cupom → desconto da forma de pagamento → frete. Só **1 cupom por pedido**. O preço final de um item nunca fica abaixo de R$ 0,01. |
| RN-DES-07 | Um alerta é exibido ao admin quando um desconto faz o preço ficar abaixo do custo (margem negativa). O sistema não bloqueia. |

## 4. Estoque — "só vende se tiver estoque"
| ID | Regra | Origem |
|---|---|---|
| RN-EST-01 | **Só é possível vender com estoque disponível.** Disponível = físico − reservado. | [PO] |
| RN-EST-02 | Toda alteração de estoque gera uma **movimentação** registrada (tipo, quantidade, saldo anterior e posterior, motivo, pedido ou documento, usuário, data/hora). O saldo nunca é alterado "na mão". | [PO] "controle de todas as etapas" |
| RN-EST-03 | Tipos de movimentação: `ENTRADA` (compra), `RESERVA` (pedido criado), `LIBERACAO_RESERVA` (pedido cancelado/expirado), `SAIDA` (pagamento confirmado → baixa definitiva), `DEVOLUCAO` (retorno ao estoque), `AJUSTE_POSITIVO`/`AJUSTE_NEGATIVO` (inventário, com motivo obrigatório), `PERDA` (avaria). | [PROP] |
| RN-EST-04 | A reserva acontece **ao criar o pedido**. O estoque fica preso enquanto o pedido aguarda pagamento. | [PROP] |
| RN-EST-05 | Pedido não pago dentro do prazo **expira**: é cancelado automaticamente e libera a reserva. Prazos padrão configuráveis: Pix 30 min, cartão 30 min, boleto 3 dias úteis. | [PROP] |
| RN-EST-06 | O carrinho **não reserva** estoque (o do visitante fica no navegador e é unido ao da conta no login). A disponibilidade é revalidada ao finalizar, numa transação atômica, para que dois clientes não comprem a última unidade. | [PROP] |
| RN-EST-07 | Estoque mínimo por produto: ao ficar abaixo dele, o admin recebe um alerta no dashboard e um e-mail (EM-11). | [PROP] |
| RN-EST-08 | Produto devolvido com defeito entra como `PERDA` (ou fica em quarentena), não volta ao estoque vendável. | [PROP] |

## 5. Pedidos — máquina de estados
Fluxo **confirmado pela PO**:

```
AGUARDANDO_PAGAMENTO ──► PAGO ──► EM_SEPARACAO ──► ENVIADO ──► ENTREGUE
        │                  │            │                         │
        ▼                  ▼            ▼                         ▼
    CANCELADO ◄────────────┴────────────┘                     DEVOLVIDO
```

| ID | Regra |
|---|---|
| RN-PED-01 | Só as transições do diagrama são permitidas. Qualquer outra é rejeitada pela API. |
| RN-PED-02 | `AGUARDANDO_PAGAMENTO → PAGO`: confirmação automática do gateway (webhook) ou manual pelo admin, com comprovante e registro em auditoria. Baixa o estoque (`SAIDA`) e gera a conta a receber como liquidada. |
| RN-PED-03 | `PAGO → EM_SEPARACAO`: ação do admin. |
| RN-PED-04 | `EM_SEPARACAO → ENVIADO`: exige **NF-e autorizada** e **código de rastreio**. Dispara o EM-05. |
| RN-PED-05 | `ENVIADO → ENTREGUE`: pela atualização de rastreio ou manualmente pelo admin. |
| RN-PED-06 | Cada mudança de status grava um histórico (status anterior, novo, data, quem e observação), exibido como linha do tempo para o cliente. |
| RN-PED-07 | Número do pedido: sequencial legível (ex.: `ELC-2026-000123`). |
| RN-PED-08 | Valor mínimo de pedido: configurável (padrão: sem mínimo). [PROP] |

## 6. Cancelamento e devolução — "perante a lei"
Baseado no **CDC (Lei 8.078/1990)** e no **Decreto 7.962/2013 (comércio eletrônico)**.

| ID | Regra | Base legal |
|---|---|---|
| RN-DEV-01 | **Direito de arrependimento**: o cliente pode desistir em até **7 dias corridos** contados do **recebimento** do produto, sem justificar. | CDC art. 49 |
| RN-DEV-02 | No arrependimento, a devolução é **integral**: produto + frete de ida. O custo do frete de retorno é da loja. | CDC art. 49, parágrafo único |
| RN-DEV-03 | O pedido **ainda não enviado** (`AGUARDANDO_PAGAMENTO`, `PAGO`, `EM_SEPARACAO`) pode ser cancelado pelo cliente direto no site. Se já tiver sido pago, o estorno é integral. | CDC art. 49 + Dec. 7.962 art. 5º |
| RN-DEV-04 | O arrependimento deve ser comunicado imediatamente à operadora do cartão ou ao gateway para estorno. O sistema registra a solicitação de estorno. | Dec. 7.962 art. 5º §3º |
| RN-DEV-05 | O site deve confirmar imediatamente o recebimento do pedido de arrependimento. | Dec. 7.962 art. 5º §4º |
| RN-DEV-06 | **Vício (defeito)**: a correia é um bem durável, então o prazo para reclamar é de **90 dias** a partir da entrega (defeito aparente) ou da descoberta (defeito oculto). | CDC art. 26, II e §3º |
| RN-DEV-07 | Defeito não sanado em até 30 dias: o cliente escolhe entre troca, restituição do valor ou abatimento proporcional. | CDC art. 18 §1º |
| RN-DEV-08 | Fluxo da devolução: `SOLICITADA → APROVADA → PRODUTO_RECEBIDO → ESTORNADA` (ou `RECUSADA`, com justificativa obrigatória). Ao estornar, o pedido vai para `DEVOLVIDO`, o estoque é atualizado (RN-EST-03/08) e o financeiro registra a devolução da receita. | [PROP] |
| RN-DEV-09 | O site deve exibir na página de políticas: razão social, CNPJ, endereço, canal de atendimento e política de troca. | Dec. 7.962 art. 2º |

> ✅ **Decidido pela PO (11/11/2026 — P-04):** a mesma política vale para PF e PJ, mesmo quando o PJ compra a correia como insumo.

| ID | Regra (decisões da PO de 11/11/2026) | Origem |
|---|---|---|
| RN-DEV-10 | Estorno de Pix pela chave ou transferência: o cliente informa uma **chave Pix** (guardada cifrada), o admin faz o Pix e registra o estorno **anexando o comprovante**. Pagamento por gateway: o estorno é pedido ao próprio gateway. | [PO] |
| RN-DEV-11 | Devolução **parcial** por item e quantidade. O pedido só vira `DEVOLVIDO` quando todas as unidades forem devolvidas e estornadas; até lá continua `ENTREGUE`. | [PO] |
| RN-DEV-12 | Frete de retorno: ao aprovar a devolução, o admin escreve as **instruções de envio** (ex.: código de postagem reversa), que o cliente vê em "Meus pedidos". | [PO] |
| RN-DEV-13 | Valor do estorno da devolução: sugerido pelo sistema (parte paga pelos itens; o frete de ida entra quando a devolução completa o pedido) e ajustável pelo admin, nunca acima do valor ainda não estornado. | [PROP] P-16 |

## 7. Pagamento
| ID | Regra | Origem |
|---|---|---|
| RN-PAG-01 | As formas de pagamento (Pix, boleto, cartão de crédito, parcelamento) são **habilitadas e configuradas pelo admin**. | [PO] |
| RN-PAG-02 | Dados de cartão **nunca** passam pelo nosso servidor: a tokenização é feita no navegador pelo SDK do gateway. | [LEI/PCI-DSS] |
| RN-PAG-03 | Enquanto não houver gateway contratado, ficam disponíveis o **Pix manual** e a **transferência**: o cliente recebe a chave/dados, envia o comprovante e o admin confirma manualmente (RN-PED-02). | [PROP] |
| RN-PAG-04 | Parcelamento: número máximo de parcelas, valor mínimo da parcela e juros (ou sem juros) configuráveis. | [PROP] |
| RN-PAG-05 | Webhooks do gateway são validados por assinatura e são **idempotentes**: o mesmo evento recebido duas vezes não é processado duas vezes. | [PROP] |

## 8. Frete e envio
| ID | Regra | Origem |
|---|---|---|
| RN-FRE-01 | O frete é calculado com base no CEP de origem (configuração), no CEP de destino, no peso e nas dimensões somados dos itens. | [PROP] |
| RN-FRE-02 | A empresa **não tem contrato com os Correios**. Proposta: integrar com um **agregador de fretes** (Melhor Envio, recomendado), que cota e gera etiquetas dos Correios (PAC, SEDEX) e de transportadoras **sem contrato**, pagando por etiqueta. Até criar a conta, o sistema usa uma **tabela de frete manual** configurável e o admin informa o código de rastreio à mão. | [PROP] — **validar** |
| RN-FRE-03 | O valor do frete cobrado do cliente e o custo real da etiqueta são registrados separadamente (relatório REL-12). | [PROP] |
| RN-FRE-04 | O envio exige NF-e (ou declaração de conteúdo no modo manual). | [LEI] |

## 9. NF-e
| ID | Regra | Origem |
|---|---|---|
| RN-NFE-01 | É **obrigatório** emitir NF-e para as vendas. | [PO/LEI] |
| RN-NFE-02 | A emissão é feita por um **provedor de API de NF-e** (Focus NFe, NFE.io ou PlugNotas), que cuida da comunicação com a SEFAZ. Isso exige o certificado digital A1 da empresa e os dados fiscais. Até lá, o sistema funciona em **modo simulado** e permite anexar manualmente o XML/PDF emitido fora. | [PROP] — **validar** |
| RN-NFE-03 | NF-e cancelada só dentro do prazo legal da SEFAZ (em geral 24h). Depois disso, é necessária nota de devolução. | [LEI] |
| RN-NFE-04 | NCM, CFOP, origem da mercadoria e regime tributário vêm do cadastro do produto e das configurações da empresa, **validados pelo contador**. | [LEI] |

## 10. Financeiro
| ID | Regra | Origem |
|---|---|---|
| RN-FIN-01 | O financeiro cobre **receitas de vendas, custo dos produtos (margem), contas a pagar e a receber, despesas, fluxo de caixa e DRE**. | [PO] |
| RN-FIN-02 | Cada pedido pago gera automaticamente uma **conta a receber** (liquidada no pagamento) e registra o **CMV** = custo do snapshot × quantidade. | [PROP] |
| RN-FIN-03 | Taxas do gateway e custo da etiqueta de frete são lançados como despesas vinculadas ao pedido. | [PROP] |
| RN-FIN-04 | Estorno gera um lançamento de devolução de receita (dedução na DRE). | [PROP] |
| RN-FIN-05 | Contas a pagar: fornecedor, categoria (plano de contas), vencimento, valor, status (`ABERTA`, `PAGA`, `VENCIDA`, `CANCELADA`) e recorrência mensal opcional. | [PROP] |
| RN-FIN-06 | Regime: o **fluxo de caixa** usa a data do pagamento (caixa); a **DRE** usa a data da venda (competência). | [PROP] |
| RN-FIN-07 | Margem = (preço de venda líquido − custo) ÷ preço de venda líquido. | [PROP] |
| RN-FIN-08 | Lançamento financeiro não é excluído: é **estornado/cancelado** com motivo, para manter a trilha de auditoria. | [PROP] |
| RN-FIN-09 | Entrada de estoque com custo atualiza o preço de custo pelo **custo médio ponderado** (estoque × custo atual + entrada × custo) ÷ total. | [PO] P-12 |
| RN-FIN-10 | Impostos na DRE: com **alíquota estimada** configurada, a DRE usa a estimativa sobre a receita bruta; as guias reais (DAS) são lançadas à mão e aparecem no caixa. Com alíquota 0, a DRE usa as guias lançadas. | [PO] |
| RN-FIN-11 | A entrada de estoque pode gerar a conta a pagar ao fornecedor (quantidade × custo). Compra de mercadorias fica **fora da DRE**: o custo entra como CMV quando o produto é vendido. | [PO] |
| RN-FIN-12 | Recorrência mensal mantém sempre **3 ocorrências futuras**; ao encerrar, as futuras em aberto são canceladas. | [PO] |

## 11. Administração
| ID | Regra | Origem |
|---|---|---|
| RN-ADM-01 | Existe **um único administrador**, que não pode ser criado pela tela de cadastro; é criado por um script de instalação. | [PO] |
| RN-ADM-02 | Toda ação de escrita do admin gera um registro de auditoria. | [PROP] |
| RN-ADM-03 | O admin pode **ver** a loja como cliente, mas compras de teste devem ser marcadas como teste e não entram nos relatórios. | [PROP] |
