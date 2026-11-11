# Relatório — Hardening (Etapa 10)

| Item | Valor |
|---|---|
| Data | 11/11/2026 |
| Escopo | Segurança (OWASP Top 10), LGPD, carga com 1.000 usuários, acessibilidade, suíte E2E completa |
| Validação | `scripts/testar_tudo.ps1` — back-end, front-end, E2E em Chromium, Firefox, WebKit (Safari) e celular, auditoria de dependências |

## 1. Segurança — OWASP Top 10 (2021)

| Categoria | Situação | Como é garantido (e testado) |
|---|---|---|
| A01 Controle de acesso quebrado | ✅ | **Varredura automática de TODAS as rotas** (`test_hardening.py`): cada rota `/admin` recusa visitante (401) e cliente (403); cada rota de cliente exige login. Rotas novas entram na varredura sozinhas. IDOR: pedidos, notas, comprovantes e devoluções sempre filtrados pelo dono (testes em pedidos e pós-venda). |
| A02 Falhas criptográficas | ✅ | Senhas com Argon2id; 2FA e chaves Pix cifrados (Fernet); cookies `HttpOnly`/`Secure`/`SameSite`; HSTS em produção. |
| A03 Injeção | ✅ | Só ORM/consultas parametrizadas; XML de NF-e lido com `defusedxml` (XXE/"billion laughs" testados); escape de HTML nos e-mails; planilhas/CSV protegidos contra **injeção de fórmula** (`'=`). |
| A04 Design inseguro | ✅ | Servidor recalcula preços; estoque com `UPDATE` atômico; idempotência de pedidos e webhooks; fila de e-mails sem envio duplicado (teste de concorrência). |
| A05 Configuração incorreta | ✅ | CSP rígida (sem `unsafe-inline` na loja), `nosniff`, `X-Frame-Options: DENY`, documentação da API desligada em produção, simuladores (gateway, NF-e, etiquetas) bloqueados em produção. |
| A06 Componentes vulneráveis | ✅ | `pip-audit` e `npm audit` a cada entrega: **0 vulnerabilidades**. |
| A07 Falhas de autenticação | ✅ | Limite de tentativas, bloqueio progressivo, 2FA obrigatório no admin, sessão revogável, CSRF (double-submit) — teste de escrita sem token. |
| A08 Integridade de dados | ✅ | Webhook com assinatura HMAC e processamento único; lançamentos financeiros nunca excluídos (cancelados com motivo). |
| A09 Logs e monitoramento | ✅ | Logs estruturados com ID de correlação; dados pessoais mascarados; auditoria de toda ação do admin. |
| A10 SSRF | ✅ | O servidor só chama URLs fixas de integrações (ViaCEP, Melhor Envio, SMTP configurado); nenhuma URL vem do usuário. |

## 2. LGPD — correções desta etapa

As funções de "Meus dados" eram da Etapa 2 e não acompanhavam o que veio depois:

| Lacuna encontrada | Correção |
|---|---|
| "Exportar meus dados" devolvia **pedidos vazios** | Exporta pedidos, itens, entrega, devoluções e estornos (sem a chave Pix). |
| "Excluir conta" não limpava o pós-venda | Apaga chaves Pix de estornos **concluídos** e devoluções encerradas (as pendentes ficam: a loja ainda precisa devolver o dinheiro). |
| E-mail e telefone copiados nos pedidos | Anonimizados (não são exigidos pela legislação fiscal). Nome, documento e endereço ficam pelo prazo fiscal de 5 anos (art. 16, I). |
| Cópias dos e-mails automáticos | O conteúdo é removido: os enviados ao titular e os avisos ao admin sobre os pedidos dele. |

## 3. Teste de carga (RNF-01)

| Rodada | Usuários | Requisições | Erros | Mediana | p95 | p99 | Vazão |
|---|---|---|---|---|---|---|---|
| Etapa 4 (final) | 1.000 | 32.128 | 0% | 1,3 s | 2,7 s | 3,8 s | 267 req/s |
| **Etapa 10** | **1.000** | **42.670** | **0%** | **640 ms** | **970 ms** | 1,3 s | **358 req/s** |

Mesma máquina (notebook i7 de 4 núcleos), com o gerador de carga rodando nela própria. O sistema ficou **2,8 vezes mais rápido no p95** com mais funcionalidades. **Nenhum erro** com 1.000 usuários. A meta de p95 < 500 ms segue fora de alcance **neste notebook** (risco R-01): o processador é dividido entre o servidor e o próprio teste. Para 1.000 usuários reais, a recomendação continua sendo um servidor dedicado (Linux, 4 a 8 núcleos) e, se preciso, PostgreSQL — só muda a `DATABASE_URL`.

Escritas concorrentes (duas pessoas comprando a última unidade, dois processos enviando e-mails, cupom simultâneo) estão cobertas por testes de integração específicos, que são mais confiáveis que um teste de carga para provar ausência de condição de corrida.

## 4. Acessibilidade (RNF-04)

- **Automático:** axe (WCAG 2.1 AA) em todas as telas, nos 4 navegadores da suíte E2E. Nesta etapa e nas anteriores ele encontrou e foram corrigidas: nomes acessíveis colados ("Pix5%"), mensagens de sucesso que sumiam, tabelas largas sem acesso pelo teclado (DRE, fluxo de caixa, relatórios).
- **Firefox desta máquina:** o navegador de teste trava com o axe em páginas longas (falha gráfica do ambiente); nessas páginas o axe roda nos outros 3 navegadores, e o motivo fica registrado no relatório do Playwright.
- **Gráficos:** descrição em texto para leitores de tela e tabela equivalente ("Ver como tabela").
- **Narração da página:** botão "Ouvir página" (Web Speech API) testado.
- **Verificação manual recomendada antes do go-live (NVDA, 15 min):** navegar só pelo teclado (Tab/Shift+Tab) pela compra completa; conferir que o NVDA lê os títulos (tecla H), os campos com rótulo e erro, as mensagens de sucesso/erro e a tabela do carrinho; zoom de 200% sem perder conteúdo.

## 5. Conclusão

A suíte completa passa com **todos os controles acima testados automaticamente**. Pendências que dependem da PO/infraestrutura, e não de código: P-02 (onde a loja vai rodar), P-06 (gateway real), P-07 (provedor de NF-e), P-08 (SMTP) e P-09 (dados reais da empresa).
