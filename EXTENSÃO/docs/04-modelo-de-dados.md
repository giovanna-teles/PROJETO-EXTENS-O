# 04 — Modelo de Dados (SQLite via SQLAlchemy)

Convenções gerais:
- Toda tabela tem `id` (INTEGER PK autoincremento), `criado_em` e `atualizado_em` (UTC).
- Dinheiro em `*_centavos` (INTEGER). Medidas em mm, peso em gramas (INTEGER), para evitar ponto flutuante.
- `NN` = obrigatório · `UQ` = único · `IDX` = indexado · `FK` = chave estrangeira.
- Exclusão: entidades com histórico (produtos, clientes, pedidos, lançamentos) **não são apagadas fisicamente**. Usam `eh_ativo` ou status (regras RN-PRO-03 e RN-FIN-08). Exceção: anonimização LGPD (ver doc 05).

## 1. Diagrama de relacionamentos

```mermaid
erDiagram
    USUARIOS ||--o{ ENDERECOS : possui
    USUARIOS ||--o{ SESSOES : abre
    USUARIOS ||--o{ CONSENTIMENTOS : aceita
    USUARIOS ||--o| CARRINHOS : tem
    CARRINHOS ||--o{ ITENS_CARRINHO : contem
    CATEGORIAS ||--o{ PRODUTOS : agrupa
    MARCAS ||--o{ PRODUTOS : fabrica
    PRODUTOS ||--o{ IMAGENS_PRODUTO : tem
    PRODUTOS ||--o{ FAIXAS_DESCONTO_QTD : tem
    PRODUTOS ||--o{ MOVIMENTACOES_ESTOQUE : registra
    PRODUTOS ||--o{ ITENS_PEDIDO : vendido_em
    USUARIOS ||--o{ PEDIDOS : faz
    PEDIDOS ||--|{ ITENS_PEDIDO : contem
    PEDIDOS ||--o{ HISTORICO_STATUS_PEDIDO : registra
    PEDIDOS ||--o{ PAGAMENTOS : recebe
    PEDIDOS ||--o| ENVIOS : gera
    PEDIDOS ||--o{ NOTAS_FISCAIS : emite
    PEDIDOS ||--o{ DEVOLUCOES : pode_ter
    CUPONS ||--o{ PEDIDOS : aplicado_em
    PEDIDOS ||--o{ LANCAMENTOS_FINANCEIROS : origina
    CATEGORIAS_FINANCEIRAS ||--o{ LANCAMENTOS_FINANCEIROS : classifica
    FORNECEDORES ||--o{ LANCAMENTOS_FINANCEIROS : cobra
    FORNECEDORES ||--o{ MOVIMENTACOES_ESTOQUE : fornece
```

## 2. Identidade e clientes

### `usuarios`
| Coluna | Tipo | Regras |
|---|---|---|
| perfil | TEXT | NN · `ADMIN` \| `CLIENTE` · somente 1 ADMIN (RN-ADM-01) |
| tipo_pessoa | TEXT | `PF` \| `PJ` (nulo para o admin) |
| nome | TEXT | NN · PF: nome completo · PJ: nome do responsável |
| email | TEXT | NN · UQ · minúsculo |
| email_confirmado_em | DATETIME | nulo = não confirmado |
| senha_hash | TEXT | NN · Argon2id |
| cpf | TEXT | UQ · somente dígitos · validado (obrigatório se PF) |
| data_nascimento | DATE | PF |
| cnpj | TEXT | UQ · validado (obrigatório se PJ) |
| razao_social / nome_fantasia | TEXT | PJ (razão social obrigatória) |
| inscricao_estadual | TEXT | PJ · número ou `ISENTO` |
| telefone | TEXT | NN · E.164 |
| totp_segredo_cifrado | TEXT | admin · cifrado (Fernet) |
| eh_bloqueado | BOOL | padrão falso |
| tentativas_login_falhas / bloqueado_ate | INT / DATETIME | proteção contra força bruta |
| anonimizado_em | DATETIME | LGPD |

### `enderecos`
`usuario_id` FK NN · `apelido` · `destinatario` NN · `cep` NN (8 dígitos) · `logradouro` NN · `numero` NN · `complemento` · `bairro` NN · `cidade` NN · `uf` NN (2) · `codigo_ibge` (NF-e) · `eh_principal`.

### `sessoes`
`usuario_id` FK · `token_hash` UQ (SHA-256, o token puro nunca é gravado) · `expira_em` · `ip` · `user_agent` · `revogada_em`.

### `tokens_uso_unico`
`usuario_id` · `finalidade` (`CONFIRMAR_EMAIL` \| `REDEFINIR_SENHA`) · `token_hash` UQ · `expira_em` · `usado_em`.

### `consentimentos`
`usuario_id` · `documento` (`TERMOS` \| `PRIVACIDADE`) · `versao` · `aceito_em` · `ip`.

## 3. Catálogo

### `categorias`
`nome` NN UQ · `slug` UQ · `descricao` · `categoria_pai_id` (subcategorias) · `ordem` · `eh_ativo`.
Carga inicial sugerida: Correias em V (Clássicas) · Correias em V Estreitas (Cunha) · Correias em V Dentadas · Correias Poly-V (Micro-V / Ribbed) · Correias Sincronizadoras (Dentadas) · Correias Planas · Correias Variadoras · Correias Hexagonais (Duplo V) · Correias em Banda Múltipla · Correias Agrícolas.

### `marcas`
`nome` NN UQ · `eh_ativo`. Exemplos: Gates, ContiTech (Continental), Optibelt, Goodyear, Bando, Dayco, Mitsuboshi, Megadyne.

### `produtos` — campos pesquisados no mercado de correias industriais

> Versão inicial para validar com o cliente (conforme combinado). Os campos técnicos são **opcionais**, exceto os marcados NN, porque cada tipo de correia usa um subconjunto deles.

**Identificação**
| Coluna | Tipo | Regras / exemplo |
|---|---|---|
| sku | TEXT | NN · UQ · código interno (ex.: `ELC-V-A32`) |
| nome | TEXT | NN · ex.: "Correia em V Perfil A 32" |
| slug | TEXT | UQ · URL amigável |
| descricao | TEXT | texto rico (sanitizado) |
| categoria_id | FK | NN |
| marca_id | FK | NN |
| codigo_fabricante | TEXT | IDX · ex.: `A32`, `SPZ1000`, `8M-1200-30` |
| referencias_cruzadas | TEXT | códigos equivalentes de outras marcas (melhora a busca) |
| gtin_ean | TEXT | código de barras (opcional; na NF-e: "SEM GTIN") |
| aplicacao | TEXT | `INDUSTRIAL` \| `AGRICOLA` \| `AUTOMOTIVA` \| `LINHA_BRANCA` \| `OUTRA` |

**Especificação técnica**
| Coluna | Tipo | Exemplo / observação |
|---|---|---|
| perfil | TEXT | IDX · V clássica: Z, A, B, C, D, E · V estreita: SPZ, SPA, SPB, SPC, 3V, 5V, 8V · V dentada: AX, BX, CX, XPZ, XPA, XPB · Poly-V: PH, PJ, PK, PL, PM · Sincronizadora: MXL, XL, L, H, XH, T5, T10, AT5, AT10, HTD 3M/5M/8M/14M, GT2 |
| comprimento_mm | INT | IDX · comprimento nominal |
| tipo_medida_comprimento | TEXT | `INTERNO` (Li) \| `PRIMITIVO` (Lp/Ld) \| `EXTERNO` (La) |
| largura_mm | DECIMAL | largura do topo ou da correia |
| altura_mm | DECIMAL | altura/espessura |
| passo_mm | DECIMAL | sincronizadoras |
| numero_dentes | INT | sincronizadoras |
| numero_nervuras | INT | Poly-V (ex.: 6PK = 6 nervuras) |
| numero_bandas | INT | banda múltipla (ex.: 3 bandas) |
| material | TEXT | ex.: borracha EPDM, neoprene (CR), poliuretano (PU) |
| material_cordonel | TEXT | poliéster, aramida (Kevlar), fibra de vidro, aço |
| temperatura_min_c / temperatura_max_c | INT | faixa de operação (ex.: -30 a +80) |
| velocidade_max_ms | DECIMAL | velocidade periférica máxima (m/s) |
| resistente_oleo | BOOL | |
| resistente_calor | BOOL | |
| antiestatica | BOOL | norma ISO 1813 (ambientes com risco de explosão) |
| norma_tecnica | TEXT | ex.: ISO 4184, DIN 2215, DIN 7753, RMA/MPTA |
| especificacoes_extras | JSON | atributos livres (chave → valor) para casos não previstos |

**Fiscal (NF-e)**
| Coluna | Tipo | Observação |
|---|---|---|
| ncm | TEXT | NN para vender · 8 dígitos · correias de transmissão ficam na posição **4010.3x** (ex.: 4010.31.00, 4010.32.00, 4010.35.00, 4010.39.00). **Validar com o contador.** |
| cest | TEXT | quando aplicável |
| origem_mercadoria | INT | 0 nacional, 1 importação direta, 2 adquirida no mercado interno… |
| unidade_comercial | TEXT | `UN` (padrão) \| `PC` \| `JG` (jogo) |

**Logística (frete)**
| Coluna | Tipo | Regras |
|---|---|---|
| peso_gramas | INT | NN para vender (> 0) |
| embalagem_altura_mm / largura_mm / comprimento_mm | INT | NN para vender (> 0) |

**Comercial**
| Coluna | Tipo | Regras |
|---|---|---|
| preco_custo_centavos | INT | NN · ≥ 0 (margem/CMV) |
| preco_venda_centavos | INT | NN · > 0 |
| preco_promocional_centavos | INT | < preço de venda |
| promocao_inicio_em / promocao_fim_em | DATETIME | vigência (RN-DES-01) |
| estoque_fisico | INT | NN · ≥ 0 · **só é alterado via movimentação** |
| estoque_reservado | INT | NN · ≥ 0 · ≤ físico |
| estoque_minimo | INT | alerta (RN-EST-07) |
| localizacao_estoque | TEXT | ex.: "Prateleira B3" |
| eh_ativo | BOOL | IDX |
| eh_destaque | BOOL | aparece na home |

Restrições de banco (CHECK): `estoque_reservado <= estoque_fisico`, `estoque_fisico >= 0` e `preco_venda_centavos > 0`.

### `imagens_produto`
`produto_id` · `caminho_arquivo` · `texto_alternativo` NN (acessibilidade) · `ordem` · `eh_principal`.

### `faixas_desconto_quantidade`
`produto_id` · `quantidade_minima` NN (> 1) · `percentual_desconto` NN (0–100). UQ(produto_id, quantidade_minima).

### `cupons`
`codigo` NN UQ (maiúsculo) · `tipo` (`PERCENTUAL` \| `VALOR_FIXO`) · `valor` · `valido_de` / `valido_ate` · `valor_minimo_pedido_centavos` · `limite_usos_total` · `limite_usos_por_cliente` · `usos_realizados` · `escopo` (`TODOS` \| `CATEGORIAS` \| `PRODUTOS`) · `escopo_ids` JSON · `eh_ativo`.

### `banners`
`titulo` · `texto_alternativo` NN · `imagem` · `link` · `ordem` · `inicio_em` / `fim_em` · `eh_ativo`.

## 4. Estoque

### `movimentacoes_estoque` (somente inserção, imutável)
| Coluna | Regras |
|---|---|
| produto_id | FK NN IDX |
| tipo | NN · `ENTRADA` \| `RESERVA` \| `LIBERACAO_RESERVA` \| `SAIDA` \| `DEVOLUCAO` \| `AJUSTE_POSITIVO` \| `AJUSTE_NEGATIVO` \| `PERDA` |
| quantidade | NN > 0 |
| fisico_antes / fisico_depois / reservado_antes / reservado_depois | NN · auditoria do saldo |
| custo_unitario_centavos | ENTRADA |
| pedido_id / fornecedor_id / documento_referencia | origem da movimentação |
| motivo | NN em AJUSTE e PERDA |
| usuario_id | quem fez |

## 5. Carrinho e pedidos

### `carrinhos` / `itens_carrinho`
Carrinho: `usuario_id` UQ · `cupom_id`. Item: `carrinho_id` · `produto_id` · `quantidade` (> 0) · UQ(carrinho_id, produto_id).

### `pedidos`
| Coluna | Regras |
|---|---|
| numero | NN UQ · `ELC-AAAA-NNNNNN` |
| usuario_id | FK NN IDX |
| status | NN IDX · enum da máquina de estados (RN-PED-01) |
| snapshot do cliente | nome, documento (CPF/CNPJ), IE, e-mail, telefone **na data do pedido** |
| snapshot do endereço de entrega | todos os campos de endereço |
| subtotal_centavos, desconto_produtos_centavos, desconto_cupom_centavos, desconto_pagamento_centavos, frete_centavos, total_centavos | NN · total = subtotal − descontos + frete |
| cupom_id / cupom_codigo | |
| forma_pagamento | `PIX` \| `BOLETO` \| `CARTAO_CREDITO` \| `PIX_MANUAL` \| `TRANSFERENCIA` |
| parcelas | ≥ 1 |
| servico_frete / prazo_entrega_dias | snapshot da opção escolhida |
| expira_em | RN-EST-05 |
| pago_em, enviado_em, entregue_em, cancelado_em | |
| motivo_cancelamento | |
| observacao_interna | visível só ao admin |
| eh_teste | RN-ADM-03 |

### `itens_pedido`
`pedido_id` · `produto_id` · snapshot: `sku`, `nome`, `ncm` · `quantidade` · `preco_unitario_centavos` · `desconto_unitario_centavos` · `custo_unitario_centavos` (CMV) · `total_centavos`.

### `historico_status_pedido`
`pedido_id` · `status_anterior` · `status_novo` · `usuario_id` (nulo = sistema) · `observacao` · `criado_em`.

### `pagamentos`
`pedido_id` · `provedor` (`MOCK`, `MANUAL`, `MERCADO_PAGO`…) · `id_externo` UQ · `metodo` · `status` (`PENDENTE`, `APROVADO`, `RECUSADO`, `ESTORNADO`, `EXPIRADO`) · `valor_centavos` · `taxa_centavos` · `dados_pix` (QR/copia e cola) · `url_boleto` · `comprovante_arquivo` (manual) · `aprovado_em` · `estornado_em`.

### `eventos_webhook` (idempotência, RN-PAG-05)
`provedor` · `id_evento` UQ(provedor, id_evento) · `payload` JSON · `processado_em` · `erro`.

### `envios`
`pedido_id` UQ · `provedor` (`MANUAL`, `MELHOR_ENVIO`…) · `servico` (PAC, SEDEX…) · `id_externo` · `codigo_rastreio` IDX · `etiqueta_arquivo` · `custo_real_centavos` · `status` · `eventos_rastreio` JSON · `postado_em` · `entregue_em`.

### `notas_fiscais`
`pedido_id` · `tipo` (`SAIDA` \| `DEVOLUCAO`) · `provedor` · `numero` · `serie` · `chave_acesso` UQ (44 dígitos) · `status` (`PROCESSANDO`, `AUTORIZADA`, `REJEITADA`, `CANCELADA`) · `xml_arquivo` · `danfe_arquivo` · `mensagem_sefaz` · `autorizada_em` · `cancelada_em`.

### `devolucoes`
`pedido_id` · `tipo` (`ARREPENDIMENTO` \| `DEFEITO`) · `status` (RN-DEV-08) · `motivo` NN · `itens` JSON (produto, quantidade) · `valor_estorno_centavos` · `justificativa_recusa` · `recebido_em` · `estornado_em`.

## 6. Financeiro

### `categorias_financeiras` (plano de contas)
`nome` NN · `tipo` (`RECEITA` \| `DESPESA`) · `grupo_dre` (`RECEITA_BRUTA`, `DEDUCOES`, `CMV`, `DESPESAS_OPERACIONAIS`, `DESPESAS_FINANCEIRAS`, `OUTRAS_RECEITAS`) · `categoria_pai_id` · `eh_ativo`.
Carga inicial: Venda de produtos · Frete cobrado · Devoluções · Impostos sobre vendas · CMV · Frete pago · Taxas de pagamento · Aluguel · Energia · Internet/Telefone · Salários · Pró-labore · Marketing · Compra de mercadorias · Tarifas bancárias · Outros.

### `fornecedores`
`razao_social` NN · `cnpj_cpf` UQ · `contato` · `email` · `telefone` · `eh_ativo`.

### `lancamentos_financeiros` (contas a pagar e a receber)
| Coluna | Regras |
|---|---|
| tipo | NN · `RECEBER` \| `PAGAR` |
| descricao | NN |
| categoria_financeira_id | FK NN |
| pedido_id / fornecedor_id | origem |
| valor_centavos | NN > 0 |
| competencia_em | NN · data da DRE (RN-FIN-06) |
| vencimento_em | NN IDX |
| pago_em | data do caixa |
| valor_pago_centavos | |
| status | `ABERTA` \| `PAGA` \| `VENCIDA` \| `CANCELADA` |
| recorrencia | `NENHUMA` \| `MENSAL` |
| lancamento_origem_id | parcelas e recorrências |
| motivo_cancelamento | RN-FIN-08 |

## 7. Sistema

### `configuracoes` (chave–valor tipado, editável pelo admin)
Dados da empresa (razão social, CNPJ, IE, endereço, regime tributário) · CEP de origem · prazos de expiração por forma de pagamento · frete grátis (ativo e valor) · formas de pagamento habilitadas · parcelas · desconto Pix · provedores ativos (pagamento/frete/NF-e/e-mail) · tabela de frete manual · valor mínimo de pedido · versões dos termos/política. **Credenciais** ficam cifradas ou apenas no `.env`.

### `fila_emails` (outbox, ADR-07)
`destinatario` · `modelo` (EM-xx) · `assunto` · `contexto` JSON · `status` (`PENDENTE`, `ENVIADO`, `FALHOU`) · `tentativas` · `proxima_tentativa_em` · `erro` · `enviado_em`.

### `logs_auditoria` (somente inserção)
`usuario_id` · `acao` (ex.: `PRODUTO_ATUALIZADO`) · `entidade` · `entidade_id` · `dados_antes` JSON · `dados_depois` JSON (dados pessoais mascarados) · `ip` · `id_correlacao` · `criado_em` IDX.

### `sequencias`
`nome` UQ · `ultimo_valor`. Gera os números de pedido sem colisão.

## 8. Dados existentes
Não há planilha de dados existentes. O script `popular_dados_demo.py` cria categorias, marcas, cerca de 30 produtos de exemplo, o plano de contas e as configurações padrão, para desenvolvimento e demonstração. A importação de planilha está prevista em RF-ADM-05.
