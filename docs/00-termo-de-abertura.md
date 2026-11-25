# 00 — Termo de Abertura do Projeto (Project Charter)

| Campo | Valor |
|---|---|
| Projeto | **Elicibelts** — Loja virtual e gestão de vendas de correias para maquinário |
| Versão do documento | 1.0 (kickoff) |
| Data | 10/11/2026 |
| Patrocinador / Product Owner | Administradora da Elicibelts |
| Repositório | Git **local**, neste computador (por decisão da PO, sem envio ao GitHub) |
| Status | Aguardando aprovação do kickoff |

## 1. Justificativa
Hoje a empresa não tem um sistema único que reúna vendas, estoque, financeiro e envios. Com o Elicibelts, ela passa a ter:
- um canal de vendas online, aberto a pessoas físicas e jurídicas;
- controle de estoque com rastreio de todas as movimentações;
- um financeiro integrado às vendas, com custos, margem, contas a pagar e a receber, fluxo de caixa e DRE;
- integração de frete, etiqueta e rastreio, além de e-mails automáticos.

## 2. Objetivos (SMART)
| # | Objetivo | Métrica de sucesso |
|---|---|---|
| O1 | Permitir que clientes PF/PJ comprem correias online | Fluxo completo do cadastro até o pedido entregue, coberto por teste E2E |
| O2 | Vender somente o que existe em estoque | 0 pedidos com estoque negativo (regra RN-EST-01) |
| O3 | Dar ao admin a visão financeira completa | DRE e fluxo de caixa mensais gerados pelo sistema |
| O4 | Automatizar a comunicação com o cliente | E-mails disparados em 100% dos eventos definidos |
| O5 | Desempenho | p95 < 500 ms com 1.000 usuários simultâneos no teste de carga (Locust) |
| O6 | Qualidade | Cobertura de testes ≥ 80% no back-end e suíte E2E obrigatória passando |

## 3. Escopo
### 3.1 Dentro do escopo (MVP)
**Visão do cliente:** cadastro e login (PF/PJ), home, catálogo com filtros, detalhe do produto, carrinho, checkout com cálculo de frete, pagamento, histórico e acompanhamento de pedidos, solicitação de cancelamento ou devolução, e a área "Meus dados", com exportação e exclusão de dados conforme a LGPD.

**Visão do admin:** tudo o que o cliente vê, mais:
- dashboard;
- cadastro de produtos e categorias;
- estoque e movimentações;
- preços, promoções e cupons;
- formas de pagamento;
- gestão de pedidos;
- tela de envios e frete (Correios/transportadoras);
- NF-e;
- financeiro: contas a pagar e a receber, fluxo de caixa e DRE;
- gestão de usuários (clientes);
- relatórios com exportação em Excel, CSV e PDF;
- configurações gerais;
- log de auditoria.

### 3.2 Fora do escopo (nesta versão)
- Múltiplos administradores ou perfis granulares: **existe um único admin**.
- App mobile nativo. O site é responsivo e funciona no celular.
- Marketplace (Mercado Livre, Shopee etc.).
- Contabilidade completa: o sistema gera dados gerenciais, não substitui o contador.

## 4. Premissas
- O sistema roda **neste computador pessoal (Windows 11)** com banco **SQLite**.
- O código fica versionado com Git **localmente**, sem envio ao GitHub. Recomenda-se uma cópia de segurança periódica da pasta do projeto (ver R-03).
- Integrações que dependem de contrato ou conta (gateway de pagamento, envios, NF-e, e-mail) são construídas por meio de **adaptadores com uma versão simulada (mock)**. O sistema funciona de ponta a ponta antes que os contratos existam, e o provedor real é ligado depois, apenas por configuração.
- A logo será enviada depois. Até lá, usamos um placeholder textual.

## 5. Restrições
- Back-end em Python 3.12; nada de tecnologia legada.
- Interface e código em português do Brasil.
- Responsivo, compatível com os navegadores modernos (Chrome, Edge, Firefox, Safari) e acessível a leitores de tela.

## 6. Partes interessadas
| Parte | Papel |
|---|---|
| Administradora Elicibelts | PO, aprova etapas e regras de negócio |
| Clientes (PF/PJ) | Usuários finais da loja |
| Contador(a) | Valida dados fiscais (NCM, CFOP, regime tributário) |
| Equipe de desenvolvimento (Claude Code) | Arquitetura, implementação, testes e documentação |

## 7. Marcos (milestones)
| Marco | Entrega |
|---|---|
| M0 | Kickoff aprovado (este pacote de documentos) |
| M1 | Fundação técnica rodando localmente, com testes automatizados |
| M2 | Loja navegável: autenticação e catálogo |
| M3 | Compra ponta a ponta (carrinho, frete, pagamento simulado, pedido) |
| M4 | Gestão: pedidos, envios, NF-e e e-mails |
| M5 | Financeiro, relatórios e dashboards |
| M6 | Hardening: segurança, carga, acessibilidade e E2E completo. Go-live local |

Detalhamento em [08-backlog-e-cronograma.md](08-backlog-e-cronograma.md).

## 8. Critério de aceite geral
O sistema é considerado pronto quando:
- todas as funcionalidades do MVP funcionam conforme as regras de [02-regras-de-negocio.md](02-regras-de-negocio.md);
- todos os testes (unitários, integração e E2E) passam;
- nenhuma regressão é introduzida em funcionalidade existente;
- a PO aprova cada etapa.

## 9. Riscos principais
Ver [09-riscos-e-pendencias.md](09-riscos-e-pendencias.md).
