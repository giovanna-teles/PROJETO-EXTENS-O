# 08 — Backlog e Cronograma

Método: **entregas incrementais por etapa**, cada uma com demonstração e aprovação da PO (CONTEXTO §11). Uma etapa só começa depois da aprovação da anterior.

| Etapa | Nome | Entregas | Requisitos | Marco |
|---|---|---|---|---|
| **0** | Kickoff | Esta documentação | — | **M0** |
| **1** | Fundação técnica | Estrutura de pastas, ambiente Python (uv) e Node, FastAPI "olá", React com layout base e identidade visual, SQLite + Alembic, logs, tratamento de erros, pre-commit, Playwright configurado com o 1º E2E, scripts `iniciar.ps1` / `testar_tudo.ps1`, repositório Git local (sem envio ao GitHub, por decisão da PO) | RNF-07, RNF-10 | **M1** |
| **2** | Autenticação e clientes | Cadastro PF/PJ, confirmação de e-mail (e-mail em modo console), login/logout, redefinição de senha, endereços com ViaCEP, admin com 2FA, consentimentos LGPD, "Meus dados" (exportar/excluir), auditoria | RF-CLI-01..05, 15 · RF-ADM-01, 18, 21 | |
| **3** | Catálogo e estoque | CRUD de categorias, marcas e produtos (com imagens); estoque e movimentações; home, catálogo com filtros e página do produto; dados demo | RF-CLI-06..08 · RF-ADM-03, 04, 06, 22 | **M2** |
| **4** | Carrinho, descontos e frete | Carrinho, preços promocionais, cupons, faixas por quantidade, frete por tabela manual + adaptador Melhor Envio (sandbox), checkout; **1º teste de carga** | RF-CLI-09..11 · RF-ADM-07 | |
| **5** | Pagamentos e pedidos | Formas de pagamento configuráveis, Pix manual/transferência, adaptador de gateway (mock + 1 real a definir), webhooks, criação de pedido com reserva atômica, expiração automática, "Meus pedidos" com linha do tempo | RF-CLI-12, 13 · RF-ADM-08, 09 | **M3** |
| **6** | Envios, NF-e e pós-venda | Tela de envios (etiqueta e rastreio), NF-e (mock + provedor), cancelamento e devolução conforme o CDC, estornos | RF-CLI-14, 16 · RF-ADM-10..12 | |
| **7** | E-mails | Outbox, modelos HTML responsivos e acessíveis, todos os eventos EM-01..13, SMTP configurável | §5 dos requisitos | **M4** |
| **8** | Financeiro | Plano de contas, fornecedores, contas a pagar/receber (automáticas e manuais), recorrência, fluxo de caixa, DRE, margem | RF-ADM-13..17 | |
| **9** | Relatórios e dashboard | Dashboard do admin, REL-01..15, exportação Excel/CSV/PDF, importação de produtos por planilha | RF-ADM-02, 05, 19 | **M5** |
| **10** | Hardening | Revisão de segurança (OWASP), teste de carga com 1.000 usuários, auditoria de acessibilidade (axe + NVDA) e narração da página, suíte E2E completa nos 3 navegadores + mobile, otimizações | RNF-01..06 | |
| **11** | Go-live local | Backup/restauração (RF-ADM-23), HTTPS local, configuração de produção, README final, manual do admin, procedimento de incidente LGPD, tag `v1.0.0` | RNF-08 | **M6** |

## Dependências externas (necessárias até a etapa indicada)
| Item | Necessário até | Responsável |
|---|---|---|
| Dados da empresa (razão social, CNPJ, IE, endereço, regime tributário, CEP de origem) | Etapa 4 | PO |
| Conta em agregador de frete (recomendado: Melhor Envio), ou decisão de seguir só com a tabela manual | Etapa 4 (sandbox) / Etapa 11 (produção) | PO |
| Conta em gateway de pagamento (ex.: Mercado Pago, Asaas, PagSeguro) | Etapa 5 (sandbox) / Etapa 11 | PO |
| Certificado digital A1 + provedor de NF-e + validação de NCM/CFOP pelo contador | Etapa 6 (sandbox) / Etapa 11 | PO + contador |
| Conta de e-mail para envio (SMTP: Gmail Workspace, Outlook, Brevo…) | Etapa 7 | PO |
| Textos de Termos de Uso, Política de Privacidade e nome do Encarregado (DPO) | Etapa 11 (rascunho fornecido pelo dev na Etapa 2) | PO / jurídico |
| Logo | Qualquer momento (placeholder até lá) | PO |

> Todas as integrações funcionam em **modo simulado** enquanto a dependência não chega, então nenhuma etapa fica travada.
