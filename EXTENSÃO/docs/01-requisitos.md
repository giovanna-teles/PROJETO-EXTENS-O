# 01 — Requisitos

Cada requisito tem um ID rastreável. Os testes e os commits devem citar esse ID.
Prioridades: **P1** = MVP obrigatório, **P2** = importante, **P3** = desejável.

## 1. Perfis
| Perfil | Descrição |
|---|---|
| Visitante | Navega no catálogo sem login |
| Cliente PF | Pessoa física (CPF) |
| Cliente PJ | Pessoa jurídica (CNPJ, IE opcional/isento) |
| Administrador | Único. Acesso total, com 2FA obrigatório |

## 2. Requisitos Funcionais — Visão Cliente

| ID | Requisito | Prior. |
|---|---|---|
| RF-CLI-01 | Cadastro PF (nome, CPF, nascimento, e-mail, telefone, senha) e PJ (razão social, nome fantasia, CNPJ, IE ou "isento", responsável, e-mail, telefone, senha), com validação de dígitos verificadores | P1 |
| RF-CLI-02 | Aceite obrigatório dos Termos de Uso e da Política de Privacidade no cadastro (LGPD), com registro de data e versão | P1 |
| RF-CLI-03 | Confirmação de e-mail por link com validade | P1 |
| RF-CLI-04 | Login com e-mail e senha; "esqueci minha senha" com token de uso único | P1 |
| RF-CLI-05 | Gestão de endereços (vários endereços, um principal), com preenchimento automático pelo CEP | P1 |
| RF-CLI-06 | Home: banners, produtos em destaque, promoções e categorias | P1 |
| RF-CLI-07 | Catálogo com busca textual e filtros (tipo, perfil, comprimento, marca, faixa de preço, disponibilidade) e ordenação | P1 |
| RF-CLI-08 | Página do produto com ficha técnica, fotos, preço, promoção, disponibilidade e simulação de frete por CEP | P1 |
| RF-CLI-09 | Carrinho: adicionar, alterar quantidade e remover, limitado ao estoque disponível | P1 |
| RF-CLI-10 | Aplicar cupom de desconto no carrinho | P1 |
| RF-CLI-11 | Checkout: escolher endereço, opção de frete e forma de pagamento, e revisar o pedido | P1 |
| RF-CLI-12 | Pagamento conforme as formas habilitadas pelo admin (Pix, boleto, cartão, parcelamento) | P1 |
| RF-CLI-13 | "Meus pedidos": lista, detalhe, linha do tempo de status, código de rastreio e download da NF-e (DANFE) | P1 |
| RF-CLI-14 | Cancelar um pedido ainda não enviado e solicitar devolução (arrependimento ou defeito) | P1 |
| RF-CLI-15 | "Meus dados": editar perfil, trocar senha, exportar meus dados (JSON) e solicitar exclusão da conta (LGPD) | P1 |
| RF-CLI-16 | Página de políticas: trocas e devoluções, privacidade, termos e contato | P1 |

## 3. Requisitos Funcionais — Visão Admin

| ID | Requisito | Prior. |
|---|---|---|
| RF-ADM-01 | Login do admin com 2FA (TOTP: Google Authenticator ou similar) | P1 |
| RF-ADM-02 | Dashboard: vendas do dia/mês, ticket médio, pedidos por status, produtos com estoque baixo, contas vencendo, gráfico de faturamento | P1 |
| RF-ADM-03 | Cadastro de **categorias** de produto | P1 |
| RF-ADM-04 | Cadastro de **produtos** (ficha técnica, fiscal, logística, preço, imagens), com ativar e inativar. Ver [04-modelo-de-dados.md](04-modelo-de-dados.md) | P1 |
| RF-ADM-05 | Importação e exportação de produtos por planilha (Excel/CSV) | P2 |
| RF-ADM-06 | **Estoque**: entradas (compra/NF do fornecedor), ajustes de inventário, histórico de movimentações por produto, estoque mínimo e alerta | P1 |
| RF-ADM-07 | **Preços e descontos**: preço de venda, preço promocional com vigência, cupons e desconto por quantidade | P1 |
| RF-ADM-08 | **Formas de pagamento**: habilitar/desabilitar Pix, boleto, cartão; parcelas máximas; juros; desconto à vista; credenciais do gateway | P1 |
| RF-ADM-09 | **Pedidos**: lista com filtros, detalhe, alterar status (respeitando a máquina de estados), observações internas | P1 |
| RF-ADM-10 | **Envios**: cotação de frete, geração de etiqueta, impressão, código de rastreio e atualização de rastreio | P1 |
| RF-ADM-11 | **NF-e**: emitir, consultar, cancelar e baixar XML e DANFE do pedido | P1 |
| RF-ADM-12 | **Devoluções e cancelamentos**: aprovar ou recusar solicitação, registrar recebimento, estornar e devolver ao estoque | P1 |
| RF-ADM-13 | **Contas a receber**: geradas automaticamente pelas vendas, mais lançamentos manuais | P1 |
| RF-ADM-14 | **Contas a pagar**: despesas, fornecedores, vencimento, pagamento e recorrência | P1 |
| RF-ADM-15 | **Fluxo de caixa** realizado e previsto | P1 |
| RF-ADM-16 | **DRE** gerencial mensal (receita bruta, deduções, CMV, despesas e resultado) | P1 |
| RF-ADM-17 | **Plano de contas / categorias financeiras** configurável | P1 |
| RF-ADM-18 | **Gestão de usuários (clientes)**: listar, ver detalhe, bloquear/desbloquear, histórico de compras e atendimento a solicitações LGPD | P1 |
| RF-ADM-19 | **Relatórios** com exportação em Excel, CSV e PDF (ver seção 4) | P1 |
| RF-ADM-20 | **Configurações**: dados da empresa, CEP de origem, e-mail (SMTP), provedores de frete, pagamento e NF-e, frete grátis, prazos de expiração | P1 |
| RF-ADM-21 | **Auditoria**: consulta ao log de ações do admin e de eventos sensíveis | P1 |
| RF-ADM-22 | **Banners e destaques** da home | P2 |
| RF-ADM-23 | **Backup**: gerar e restaurar o backup do banco pela tela | P2 |

## 4. Relatórios (todos exportáveis em Excel, CSV e PDF)
| ID | Relatório |
|---|---|
| REL-01 | Vendas por período (dia/semana/mês), com totais, ticket médio e descontos |
| REL-02 | Vendas por produto / categoria / marca (curva ABC) |
| REL-03 | Vendas por cliente (PF/PJ), com ranking |
| REL-04 | Pedidos por status e tempo médio em cada etapa |
| REL-05 | Posição de estoque e valorização (custo × quantidade) |
| REL-06 | Movimentações de estoque por período |
| REL-07 | Produtos abaixo do estoque mínimo |
| REL-08 | Margem de lucro por produto e por pedido |
| REL-09 | Contas a pagar e a receber (abertas, vencidas, pagas) |
| REL-10 | Fluxo de caixa |
| REL-11 | DRE |
| REL-12 | Fretes: custo cobrado × custo real, por serviço |
| REL-13 | Cupons e promoções: uso e impacto |
| REL-14 | Cancelamentos e devoluções (motivos) |
| REL-15 | Notas fiscais emitidas e canceladas |

## 5. E-mails automáticos
| ID | Evento | Destinatário |
|---|---|---|
| EM-01 | Cadastro realizado / confirmação de e-mail | Cliente |
| EM-02 | Recuperação de senha | Cliente / Admin |
| EM-03 | Pedido recebido (aguardando pagamento) | Cliente |
| EM-04 | Pagamento aprovado | Cliente |
| EM-05 | Pedido enviado + código de rastreio + NF-e | Cliente |
| EM-06 | Pedido entregue | Cliente |
| EM-07 | Pedido cancelado / estorno | Cliente |
| EM-08 | Atualização de devolução | Cliente |
| EM-09 | Novo pedido | Admin |
| EM-10 | Pagamento aprovado | Admin |
| EM-11 | Estoque abaixo do mínimo | Admin |
| EM-12 | Solicitação de cancelamento/devolução | Admin |
| EM-13 | Contas a pagar vencendo (resumo diário) | Admin |

## 6. Requisitos Não Funcionais
| ID | Requisito |
|---|---|
| RNF-01 | **Desempenho**: p95 < 500 ms nas rotas de leitura com 1.000 usuários simultâneos (teste com Locust). Catálogo com paginação e índices. |
| RNF-02 | **Segurança**: ver [05-seguranca-lgpd.md](05-seguranca-lgpd.md) |
| RNF-03 | **LGPD**: consentimento, minimização, direitos do titular, retenção e logs sem dados pessoais em claro |
| RNF-04 | **Acessibilidade**: WCAG 2.1 nível AA; HTML semântico; ARIA; navegação por teclado; contraste ≥ 4.5:1; compatível com leitores de tela (NVDA, VoiceOver); botão "ouvir página" com a Web Speech API para narração |
| RNF-05 | **Responsivo**: mobile-first, de 320 px a 1920 px |
| RNF-06 | **Compatibilidade**: últimas 2 versões de Chrome, Edge, Firefox e Safari (desktop e mobile) |
| RNF-07 | **Logs**: logs estruturados (JSON) com ID de correlação por requisição; erros sem stack trace exposto ao usuário |
| RNF-08 | **Disponibilidade e backup**: backup automático diário do SQLite com retenção de 30 dias |
| RNF-09 | **Testes**: cobertura ≥ 80% no back-end; E2E obrigatório antes de cada entrega (commit na branch principal) |
| RNF-10 | **Manutenibilidade**: lint e formatação automáticos, tipagem estática, documentação da API (OpenAPI) |
| RNF-11 | **Portabilidade**: o banco é acessado via ORM, e a troca de SQLite para PostgreSQL deve exigir apenas configuração |
