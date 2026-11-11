# 09 — Riscos e Pendências

## 1. Matriz de riscos
| ID | Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|---|
| **R-01** | **SQLite + computador pessoal não sustentarem 1.000 usuários simultâneos** — **CONFIRMADO PARCIALMENTE na Etapa 4**: 0% de erros com 1.000 usuários, mas p95 de 2,7 s; meta atingida até ~300 usuários neste notebook (ver docs/relatorios/carga-etapa-04.md). **Etapa 10:** 0% de erros e p95 de 970 ms com 1.000 usuários (2,8× melhor), ainda acima da meta neste notebook — ver docs/relatorios/hardening-etapa-10.md | Alta | Alto | WAL, cache, transações curtas, teste de carga cedo (Etapa 4). Plano B pronto: trocar `DATABASE_URL` para PostgreSQL |
| **R-02** | **Loja em computador pessoal não fica acessível a clientes na internet**: os clientes externos não alcançam `localhost`; se o PC desligar, a loja sai do ar | **Alta** | **Alto** | Para uso real, publicar via túnel seguro (ex.: Cloudflare Tunnel, gratuito, com HTTPS) ou migrar para nuvem. A arquitetura é portátil (sem dependência de Windows). **Decisão da PO necessária antes do go-live** |
| R-03 | Perda de dados (disco, exclusão acidental) | Média | Alto | Backup automático diário + cópia externa recomendada (OneDrive/Google Drive/HD externo) |
| R-04 | Ausência de contrato com os Correios impede gerar etiqueta pela API oficial | Certa | Médio | Agregador de frete (Melhor Envio) ou modo manual |
| R-05 | NF-e depende de certificado A1, provedor e validação fiscal | Alta | Alto | Modo simulado + anexo manual de XML; acionar o contador cedo |
| R-06 | Gateway de pagamento ainda não escolhido | Alta | Médio | Pix manual / transferência com confirmação do admin; adaptador pronto para o gateway |
| R-07 | Regras fiscais/jurídicas (CDC para PJ, NCM, tributos) interpretadas de forma errada | Média | Alto | Marcadas como [PROP] e [LEI]; validação com contador/jurídico |
| R-08 | Atributos de produto incompletos para algum tipo de correia | Média | Baixo | Campo `especificacoes_extras` (JSON) + revisão com o cliente (combinado) |
| R-09 | Escopo crescer durante o projeto | Média | Médio | Mudanças entram no backlog e são priorizadas pela PO na aprovação de cada etapa |
| R-10 | Computador desligado ou em suspensão interrompe jobs (expiração de pedidos, e-mails) | Média | Médio | Os jobs recuperam pendências ao iniciar; o script de inicialização configura início automático com o Windows |

## 2. Pendências com a PO

> Nenhuma bloqueia o início da Etapa 1.

| # | Pendência | Bloqueia a partir de |
|---|---|---|
| P-01 | **Aprovar este kickoff** (principalmente as regras marcadas [PROP] em 02-regras-de-negocio.md) | Etapa 1 |
| P-02 | Decisão sobre R-02: a loja será acessada só neste computador/rede local (demonstração/projeto de extensão) ou por clientes reais na internet? | Etapa 11 |
| P-03 | Prazos de expiração de pedido não pago — **Etapa 5: configuráveis pelo admin**; padrão adotado: Pix 30 min, transferência 72 h (confirmar) | — |
| P-04 | ~~Aplicar a política do CDC também a clientes PJ?~~ **Decidido (11/11/2026): sim, a mesma política para PF e PJ** | — |
| P-05 | Agregador de frete: Melhor Envio — **integração pronta (Etapa 4)**; falta criar a conta e gerar o token | Etapa 11 |
| P-06 | Gateway de pagamento (Pix automático/cartão) — **Etapa 5: loja já vende com Pix pela chave e transferência (confirmação manual)**; o gateway real entra pelo mesmo adaptador do simulado | Etapa 11 |
| P-07 | Provedor de NF-e + contador — **Etapa 6: NF-e anexada manualmente (XML emitido fora) e emissor simulado prontos**; falta escolher o provedor (Focus NFe, NFE.io, PlugNotas…), o certificado A1 e a validação de NCM/CFOP/regime pelo contador | Etapa 11 |
| P-08 | Provedor de e-mail (SMTP) — **Etapa 7: envio SMTP pronto e configurável pelo `.env`**; falta escolher o provedor (Gmail Workspace, Microsoft 365, Brevo…), criar a conta do remetente e configurar SPF/DKIM do domínio | Etapa 11 |
| P-09 | Dados da empresa e CEP de origem — **telas prontas em Admin → Configurações**; falta a empresa preencher | Etapa 11 |
| P-10 | Encarregado de dados (DPO) para a Política de Privacidade | Etapa 11 |
| P-11 | Logo | — |
| P-12 | ~~Custo da entrada de estoque atualiza o preço de custo?~~ **Decidido (11/11/2026): custo médio ponderado** | — |
| P-13 | Frete grátis: confirmar que a opção mais barata é a gratuita (RN-DES-05) | Etapa 11 |
| P-14 | Desconto do Pix: hoje incide só sobre os produtos (não sobre o frete) e vale para Pix pela chave e Pix automático — confirmar | Etapa 11 |
| P-15 | ~~Cancelamento de pedido JÁ PAGO e devoluções~~ **Decidido e entregue na Etapa 6**: o cliente informa a chave Pix e o admin faz o Pix e anexa o comprovante; devolução parcial por item; frete de retorno por instruções do admin | — |
| P-16 | Valor sugerido do estorno na devolução: parte paga pelos itens (com cupom e desconto do Pix); o frete de ida só entra quando a devolução completa o pedido inteiro. O admin pode ajustar ao aprovar. Confirmar | Etapa 11 |
| P-17 | Troca de produto com defeito (CDC art. 18): hoje o sistema registra a devolução e o estorno; a **troca** (novo envio sem nova cobrança) é combinada fora do sistema. Precisa de fluxo próprio? | Etapa 11 |
| P-19 | Avisos ao administrador (EM-09 a EM-12) vão para o e-mail do **único administrador** (RN-ADM-01). Precisa de outro endereço (ex.: e-mail da loja)? | Etapa 11 |
| P-20 | ~~EM-13~~ **Entregue na Etapa 8**: resumo diário às 7 h (pode ser desligado) | — |
| P-21 | Resumo diário de contas a pagar: vencidas + as que vencem nos próximos **7 dias** (ajustável de 1 a 30 em Financeiro → Cadastros). Confirmar o padrão | Etapa 11 |
| P-22 | Alíquota estimada de impostos para a DRE gerencial: começa em 0%; informar o valor com o contador (Simples Nacional: alíquota efetiva do anexo da empresa) | Etapa 11 |
| P-23 | Relatórios: "venda" = pedido pago no período (sem teste e sem cancelados); curva ABC com cortes de 80% e 95% — **adotado (recomendação aceita pela PO)** | — |
| P-24 | Importação de produtos: SKU existente atualiza, novo cria; categoria/marca precisam existir; estoque não é importado; tudo ou nada — **adotado (recomendação aceita pela PO)** | — |
| P-25 | Backup pela tela: só GERAR. A restauração é feita pelo terminal com a loja fechada (`scripts\restaurar_backup.ps1`), para não corromper dados com a loja em uso — **adotado (recomendação aceita pela PO)** | — |
| P-18 | Prazo de cancelamento da NF-e: usado o padrão de 24 h (RN-NFE-03). Confirmar com o contador o prazo da SEFAZ da UF da empresa | Etapa 11 |
