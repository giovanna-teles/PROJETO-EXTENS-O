# Elicibelts

Sistema de vendas online de correias para maquinário, com gestão de estoque, pedidos, envios, NF-e e financeiro.

> **Status:** **v1.0.0 — todas as etapas (0 a 11) concluídas.** Para vender de verdade, siga o checklist de [docs/11-go-live.md](docs/11-go-live.md) (contas e dados da empresa). Manual do dia a dia: [docs/10-manual-do-administrador.md](docs/10-manual-do-administrador.md).

## Pré-requisitos (já instalados neste computador)
| Ferramenta | Versão |
|---|---|
| Python | 3.12 |
| Node.js | 24 LTS |
| Git | 2.x |
| uv (gerenciador Python) | instalado pelo `instalar.ps1` |

## Como usar

Todos os comandos rodam a partir da pasta do projeto, num terminal PowerShell.

> Se o Windows bloquear a execução de scripts, use `powershell -ExecutionPolicy Bypass -File scripts\<script>.ps1`.

### 1. Preparar o ambiente (uma vez)
```powershell
.\scripts\instalar.ps1
```
O script instala as dependências do back-end, do front-end e dos testes, além dos navegadores de teste. Também cria o banco `dados\elicibelts.db` e ativa as verificações automáticas no commit.

### 2. Criar o administrador (uma vez)
O sistema tem **um único administrador** (RN-ADM-01), criado pelo terminal, nunca pela tela de cadastro:
```powershell
cd backend
python -m uv run python -m scripts.criar_admin --nome "Seu Nome" --email voce@empresa.com.br
```
1. Digite a senha quando o terminal pedir. Ela precisa ter no mínimo 10 caracteres, com letras e números, e não pode conter o seu e-mail.
2. No celular, abra um aplicativo autenticador (Google Authenticator, Microsoft Authenticator…) e escolha **inserir chave de configuração**. Use a **chave** exibida no terminal.
3. Guarde os **8 códigos de recuperação** em local seguro. Cada um vale uma única vez, se você perder o celular.

No login do admin, depois da senha, o sistema pede o código de 6 dígitos do aplicativo.

### 2.1 Catálogo de demonstração (opcional)
O comando abaixo cria 10 categorias, 8 marcas e 30 correias com ficha técnica e estoque inicial, para você testar a loja:
```powershell
cd backend
python -m uv run python -m scripts.popular_dados_demo
```
Por padrão ele carrega o **catálogo real** da loja: as 8 correias planas de poliamida de `backend/scripts/popular_catalogo_real.py`, com fotos em `backend/scripts/catalogo_real/`, vendidas por metro. Os preços, custos e estoques desse catálogo são **estimativas** e devem ser conferidos no painel. O catálogo fictício de 30 produtos só entra com `CATALOGO_DEMO=true`, que os testes E2E e de carga já definem. Ele só roda com o catálogo vazio, então não duplica nem apaga nada. **Atenção (catálogo de demonstração):** os preços e estoques são fictícios. Os NCMs seguem a posição 4010.3x e precisam ser **conferidos pelo contador** antes do uso real. O script também cria uma tabela de frete e formas de pagamento **fictícias** (chave Pix e conta inexistentes): troque-as em **Admin → Configurações** antes de vender de verdade.

### 2.2 Pagamentos
| Forma | Como funciona |
|---|---|
| **Pix pela chave** e **transferência** | O cliente vê os dados para pagar e envia o comprovante em *Minha conta → Pedidos*. Você confere no extrato e clica em **Confirmar pagamento** (Admin → Pedidos). |
| **Pix automático** | Precisa de um gateway contratado (pendência P-06). Para testes existe um gateway **simulado** (`GATEWAY_PAGAMENTO=simulado` + `WEBHOOK_SEGREDO` no `.env`), bloqueado em produção. |

Pedido não pago no prazo (configurável) é cancelado automaticamente e o estoque reservado volta para a venda. Pedido com comprovante enviado não expira: aguarda a sua conferência. O painel do admin avisa quando há comprovantes esperando.

### 2.3 Envio, NF-e e pós-venda
Preencha antes **Admin → Configurações → Dados da empresa**. Esses dados identificam o emitente da NF-e, o remetente das etiquetas e aparecem na página pública *Trocas, devoluções e contato*.

| Etapa do pedido | O que fazer em **Admin → Pedidos → (pedido)** |
|---|---|
| Em separação | **NF-e:** emita pelo emissor configurado, ou emita fora (emissor da SEFAZ ou contador) e **anexe o XML** autorizado. O sistema lê a chave e confere o cliente. |
| Em separação | **Etiqueta:** gere pelo Melhor Envio (precisa de `MELHOR_ENVIO_TOKEN` e de frete cotado por ele) ou compre fora e **informe o código de rastreio**. |
| Enviado / Entregue | **Marcar como enviado** exige NF-e e rastreio. **Confirmar entrega** inicia os prazos de devolução; com o Melhor Envio, a entrega é confirmada automaticamente pelo rastreio. |
| Cancelado (já pago) | O cliente cancela sozinho até o envio. Faça o Pix para a chave que ele informou e clique em **Registrar estorno feito**, anexando o comprovante. |
| Devolução | **Aprovar** (com as instruções de postagem; o frete de retorno é da loja) → **Registrar recebimento** (o produto volta ao estoque ou é registrado como perda) → **Registrar estorno feito**. |

A lista **Admin → Pós-venda** mostra os estornos a fazer e as devoluções. O painel avisa quando há pendências.

> **Desenvolvimento:** `PROVEDOR_NFE=simulado` e `ETIQUETAS_SIMULADAS=true` no `.env` geram NF-e e etiquetas **sem valor fiscal**, bloqueadas em produção. O provedor real de NF-e entra com a pendência P-07.

### 2.4 Financeiro
Em **Admin → Financeiro**:

| Aba | Para que serve |
|---|---|
| Contas a pagar e receber | Lançamentos manuais (com opção de repetir todo mês, mantendo 3 meses à frente), pagamento com juros/multa/desconto e cancelamento com motivo (nada é apagado). |
| Fluxo de caixa | Realizado (data do pagamento) e previsto (vencimento), com saldo acumulado e contas atrasadas à parte. |
| DRE | Mês a mês, pelo regime de competência: receita, deduções, CMV, despesas, resultado e margem bruta. |
| Cadastros e configurações | Plano de contas, fornecedores, alíquota estimada de impostos e o resumo diário de contas a pagar por e-mail. |

O sistema lança sozinho a receita das vendas pagas (produtos e frete), a taxa do meio de pagamento, o custo das etiquetas e os estornos. A entrada de estoque com custo atualiza o **custo médio** do produto e pode gerar a **conta a pagar** ao fornecedor.

### 2.5 Dashboard e relatórios
- **Painel (Admin → Painel):** vendas do dia e do mês, ticket médio, contas a pagar, pedidos em andamento e o gráfico de faturamento (12 meses ou 30 dias), com tabela equivalente para leitores de tela.
- **Admin → Relatórios:** os 15 relatórios (REL-01 a REL-15), com período e opções, na tela ou baixados em **Excel, CSV ou PDF**. "Venda" = pedido pago no período, sem compras de teste e sem cancelados.
- **Planilha de produtos (mesma tela):** exporte, altere e importe de volta. A prévia mostra os erros linha a linha; com qualquer erro, nada é gravado. O estoque não é importado.

### 2.6 Backup
Todo dia, na primeira vez que a loja está aberta, o sistema gera um backup em `dados\backups\` (banco, fotos, comprovantes, documentos fiscais e a chave de criptografia) e apaga os com mais de 30 dias. **Admin → Backup** gera um na hora. Para restaurar, feche a loja e rode `.\scripts\restaurar_backup.ps1 -Arquivo <arquivo.zip>`. **Copie a pasta de backups para outro disco ou nuvem.**

### 3. Rodar o sistema
```powershell
.\scripts\iniciar.ps1                  # desenvolvimento: abre a API e o front-end em duas janelas
.\scripts\iniciar.ps1 -Modo producao   # produção: compila e sobe tudo num único servidor
```
| Modo | Loja | Documentação da API |
|---|---|---|
| Desenvolvimento | http://localhost:5173 | http://localhost:8000/api/docs |
| Produção | http://localhost:8000 | (desativada por segurança) |

> **E-mails:** sem SMTP configurado, todas as mensagens são **gravadas em `dados\emails\`** (abra o `.html` no navegador). Para enviar de verdade, preencha no `.env` as variáveis `PROVEDOR_EMAIL=smtp`, `SMTP_HOST`, `SMTP_PORTA`, `SMTP_USUARIO`, `SMTP_SENHA` e `EMAIL_REMETENTE` (veja o `.env.example`) e use **Admin → E-mails → Enviar e-mail de teste para mim**.
>
> Os e-mails de pedido, pagamento, envio, entrega, cancelamento, devolução e estoque baixo (EM-03 a EM-12) passam por uma **fila**: se o envio falhar, o sistema tenta de novo (1 min, 5 min, 30 min, 2 h e 6 h). Os que falharem em todas as tentativas aparecem em **Admin → E-mails** com o botão **Reenviar**. Os e-mails com link de segurança (confirmação de cadastro e troca de senha) saem na hora e não ficam guardados.

### 4. Testar tudo (OBRIGATÓRIO antes de cada entrega)
```powershell
.\scripts\testar_tudo.ps1
```
Executa, nesta ordem, e para na primeira falha:
1. **Back-end:** formatação, lint, tipos, testes unitários e de integração (cobertura mínima de 80%).
2. **Front-end:** formatação, lint (incluindo regras de acessibilidade), tipos, testes e build.
3. **E2E:** o sistema real rodando no Chromium, Firefox, WebKit (Safari) e num celular, com verificação automática de acessibilidade WCAG 2.1 AA.
4. **Segurança:** busca de vulnerabilidades conhecidas nas dependências.

### Teste de carga (desempenho)
```powershell
.\scripts\teste_carga.ps1                                  # 1.000 usuários por 2 minutos
.\scripts\teste_carga.ps1 -Usuarios 300 -Duracao 90s       # outra carga
```
O teste sobe a loja num banco separado (`dados\carga\`) e mostra o tempo de resposta (p95) e a taxa de erros. Resultados da Etapa 4: [docs/relatorios/carga-etapa-04.md](docs/relatorios/carga-etapa-04.md).

### Comandos individuais
```powershell
# Back-end (pasta backend)
python -m uv run pytest                                  # testes
python -m uv run alembic revision --autogenerate -m "x"  # nova migração
python -m uv run alembic upgrade head                    # aplicar migrações

# Front-end (pasta frontend)
npm test          # testes
npm run lint      # lint

# E2E (pasta e2e) — exige "npm run build" no front-end antes
npx playwright test
npx playwright show-report relatorio                     # relatório visual
```

## Estrutura
```
backend/    API Python (FastAPI), banco (SQLAlchemy + Alembic) e testes (pytest)
frontend/   Interface React + TypeScript + Tailwind, com testes (Vitest)
e2e/        Testes de ponta a ponta (Playwright + axe)
scripts/    instalar.ps1 · iniciar.ps1 · testar_tudo.ps1 · backup.ps1 · restaurar_backup.ps1 · teste_carga.ps1
docs/       Documentação completa do projeto
dados/      Banco SQLite (não versionado)
```

## Configuração
Opcional: copie `.env.example` para `.env` e ajuste. Sem `.env`, o sistema usa padrões seguros de desenvolvimento. **Nunca** coloque senhas reais no `.env.example` ou no código.

## Versionamento
Git **local** (sem envio ao GitHub). Cada commit passa automaticamente por: lint, formatação, tipagem e detecção de senhas/chaves vazadas.

## Documentação do projeto
| Documento | Conteúdo |
|---|---|
| [00 — Termo de Abertura](docs/00-termo-de-abertura.md) | Objetivos, escopo, premissas, marcos |
| [01 — Requisitos](docs/01-requisitos.md) | Requisitos funcionais, não funcionais, relatórios e e-mails |
| [02 — Regras de Negócio](docs/02-regras-de-negocio.md) | Estoque, pedidos, descontos, CDC, pagamento, frete, NF-e, financeiro |
| [03 — Arquitetura](docs/03-arquitetura.md) | Stack, decisões (ADRs), pastas, convenções, identidade visual |
| [04 — Modelo de Dados](docs/04-modelo-de-dados.md) | Tabelas, campos, relacionamentos, integridade |
| [05 — Segurança e LGPD](docs/05-seguranca-lgpd.md) | Ameaças, controles, auditoria, direitos do titular |
| [06 — Padrões de Código](docs/06-padroes-de-codigo.md) | Lint, formatação, sempre/nunca fazer, Git |
| [07 — Plano de Testes](docs/07-plano-de-testes.md) | Pirâmide, casos de regra, jornadas E2E, Definition of Done |
| [08 — Backlog e Cronograma](docs/08-backlog-e-cronograma.md) | Etapas 0–11 e dependências externas |
| [09 — Riscos e Pendências](docs/09-riscos-e-pendencias.md) | Matriz de riscos e decisões pendentes |
| [10 — Manual do Administrador](docs/10-manual-do-administrador.md) | Rotina diária, pedidos, NF-e, devoluções, financeiro, relatórios, backup |
| [11 — Go-live](docs/11-go-live.md) | Checklist para vender de verdade, comandos e procedimento de incidente (LGPD) |
| [Relatórios técnicos](docs/relatorios/) | Testes de carga (Etapas 4 e 10) e hardening |

## Stack
Python 3.12 · FastAPI · SQLAlchemy 2 · SQLite (WAL) · Alembic · React 19 · React Router 7 · TypeScript · Vite · Tailwind CSS 4 · Playwright · pytest · Vitest
