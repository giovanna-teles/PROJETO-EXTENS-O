# 03 — Arquitetura

## 1. Visão geral

**Monolito modular**: uma API Python serve tanto os endpoints REST quanto a interface React já compilada. Tudo roda **neste computador**, como um único processo de servidor, sobre um banco **SQLite**.

```
 Navegador (cliente/admin)
        │  HTTPS (localhost / rede)
        ▼
 ┌───────────────────────────────────────────────────────────┐
 │  Uvicorn  (servidor ASGI)                                  │
 │  ┌─────────────────────────────────────────────────────┐  │
 │  │ FastAPI                                              │  │
 │  │  /            → SPA React (arquivos estáticos)       │  │
 │  │  /api/v1/...  → rotas REST                           │  │
 │  │  /api/docs    → documentação OpenAPI (só em dev)     │  │
 │  │                                                      │  │
 │  │  Rotas → Serviços (regras) → Repositórios → ORM      │  │
 │  │              │                                       │  │
 │  │              └→ Integrações (adaptadores + mocks)    │  │
 │  │                  pagamento · frete · NF-e · e-mail   │  │
 │  │  Agendador (APScheduler): expirar pedidos, fila de   │  │
 │  │  e-mails, alertas, rastreio, backup diário           │  │
 │  └─────────────────────────────────────────────────────┘  │
 └───────────────────────────────────────────────────────────┘
        │ SQLAlchemy 2 (async) + Alembic (migrações)
        ▼
   SQLite (modo WAL)  ── backup diário ──► pasta backups/
```

### Por que monolito modular?
- Há um único admin, uma única máquina e um único desenvolvedor-mantenedor. Microsserviços trariam só custo.
- Os módulos têm fronteiras claras (`catalogo`, `pedidos`, `financeiro`...). Se um dia algum precisar ser extraído, a extração é direta.

## 2. Decisões de arquitetura (ADRs)

| # | Decisão | Motivo | Alternativa descartada |
|---|---|---|---|
| ADR-01 | **FastAPI** (Python 3.12) | Assíncrono e rápido, validação com Pydantic v2, OpenAPI automática | Django (mais pesado, menos alinhado a API + SPA) |
| ADR-02 | **SQLite em modo WAL** via **SQLAlchemy 2.0 async** + **Alembic** | Decisão da PO: local, sem servidor de banco. O WAL permite leituras concorrentes durante escritas. Com o ORM, migrar para PostgreSQL é só configuração (RNF-11) | Firebase (descartado pela PO) |
| ADR-03 | **React 19 + React Router 7 + TypeScript + Vite + Tailwind CSS 4** | Moderno, rápido, tipado, mobile-first | Templates server-side (UX inferior para o admin) |
| ADR-04 | **Componentes acessíveis Radix UI (shadcn/ui)** | Já seguem os padrões WAI-ARIA, o que atende RNF-04 | Componentes próprios do zero |
| ADR-05 | **Autenticação própria com sessão em cookie httpOnly** + senha com **Argon2id** + **2FA TOTP** para o admin | Mesmo domínio (a SPA é servida pela API), então o cookie é o mais seguro: o JavaScript não consegue ler a sessão (protege contra XSS). A sessão fica no banco e pode ser revogada | JWT no localStorage (vulnerável a XSS) |
| ADR-06 | **Padrão Adapter** para pagamento, frete, NF-e e e-mail | Contratos ainda não existem. Os mocks permitem desenvolver e testar, e o provedor real entra por configuração | Acoplar direto a um fornecedor |
| ADR-07 | **Outbox de e-mails** (tabela + agendador com retentativas) | Falha no SMTP não derruba o pedido, e o e-mail não se perde | Envio síncrono na requisição |
| ADR-08 | **Valores monetários em centavos (inteiro)** | Evita erro de arredondamento de ponto flutuante | `float` |
| ADR-09 | **uv** como gerenciador de pacotes Python, **npm** no front | uv é o padrão moderno, muito rápido, com lockfile | pip + requirements soltos |
| ADR-10 | **Playwright** para E2E, **pytest** para back, **Vitest** para front, **Locust** para carga | Ferramentas atuais, todas com suporte em Windows | Selenium (mais lento e frágil) |

## 3. Desempenho com 1.000 usuários simultâneos (RNF-01)

Transparência: o SQLite **serializa as escritas** (uma por vez). As leituras (navegar no catálogo) escalam bem, e as escritas de uma loja (pedidos, cadastros) são curtas e raras em comparação. Estratégia:
1. WAL + `synchronous=NORMAL` + `busy_timeout` + transações curtas.
2. Índices em todas as colunas de busca e filtro. Paginação obrigatória.
3. Cache em memória do catálogo, da home e das configurações (invalidado na escrita).
4. Arquivos estáticos e imagens com cache HTTP e compressão (gzip/brotli). Imagens convertidas para WebP.
5. Validação real com **Locust (1.000 usuários virtuais)** na Etapa 10, com relatório.
6. Se a meta não for atingida, o plano B documentado é trocar `DATABASE_URL` para PostgreSQL, sem mudar o código.

> ⚠️ O limite real também depende do hardware deste computador e da rede. Ver risco R-01 em [09-riscos-e-pendencias.md](09-riscos-e-pendencias.md).

## 4. Estrutura de pastas

```
EXTENSÃO/                        ← raiz do repositório PROJETO-EXTENS-O
├── README.md
├── CONTEXTO.MD
├── .gitignore  .editorconfig  .pre-commit-config.yaml
├── .env.example                 # modelo de configuração (sem segredos)
├── docs/                        # documentação do kickoff (este pacote)
├── backend/
│   ├── pyproject.toml  uv.lock
│   ├── alembic.ini
│   ├── migracoes/               # migrações Alembic
│   ├── app/
│   │   ├── main.py              # cria o app FastAPI
│   │   ├── nucleo/              # config, segurança, banco, logs, erros, auditoria
│   │   ├── compartilhado/       # validadores (CPF/CNPJ/CEP), dinheiro, paginação
│   │   ├── modulos/
│   │   │   ├── autenticacao/    # cada módulo contém:
│   │   │   ├── clientes/        #   rotas.py      → endpoints HTTP
│   │   │   ├── catalogo/        #   esquemas.py   → Pydantic (entrada/saída)
│   │   │   ├── estoque/         #   modelos.py    → tabelas SQLAlchemy
│   │   │   ├── carrinho/        #   repositorio.py→ consultas ao banco
│   │   │   ├── descontos/       #   servico.py    → REGRAS DE NEGÓCIO
│   │   │   ├── pedidos/
│   │   │   ├── pagamentos/
│   │   │   ├── envios/
│   │   │   ├── fiscal/          # NF-e
│   │   │   ├── financeiro/
│   │   │   ├── relatorios/
│   │   │   ├── notificacoes/    # e-mails (outbox)
│   │   │   ├── configuracoes/
│   │   │   └── auditoria/
│   │   ├── integracoes/
│   │   │   ├── pagamento/  (base.py, mock.py, mercadopago.py ...)
│   │   │   ├── frete/      (base.py, tabela_manual.py, melhor_envio.py)
│   │   │   ├── nfe/        (base.py, mock.py, focus_nfe.py ...)
│   │   │   ├── email/      (base.py, console.py, smtp.py)
│   │   │   └── cep/        (viacep.py)
│   │   └── tarefas/             # jobs agendados
│   ├── scripts/                 # criar_admin.py, popular_dados_demo.py, backup.py
│   └── testes/
│       ├── unitarios/
│       ├── integracao/
│       └── carga/               # locustfile.py
├── frontend/
│   ├── package.json  vite.config.ts  tailwind.config.ts
│   └── src/
│       ├── main.tsx  App.tsx
│       ├── rotas/               # definição de rotas + guardas (cliente/admin)
│       ├── paginas/
│       │   ├── publico/         # Home, Catalogo, Produto, Login, Cadastro, Politicas
│       │   ├── cliente/         # Carrinho, Checkout, Pagamento, MeusPedidos, MeusDados
│       │   └── admin/           # Dashboard, Produtos, Estoque, Pedidos, Envios, ...
│       ├── componentes/         # ui/ (base acessível), layout/, formularios/
│       ├── servicos/            # cliente HTTP tipado da API
│       ├── hooks/
│       ├── utilitarios/         # formatação BRL, máscaras CPF/CNPJ/CEP
│       └── estilos/
├── e2e/                         # Playwright: jornadas completas + verificação de acessibilidade (axe)
├── scripts/                     # iniciar.ps1, testar_tudo.ps1, backup.ps1
├── dados/                       # elicibelts.db (NÃO versionado)
└── .pre-commit-config.yaml      # lint, tipos e segredos verificados a cada commit (Git local)
```

## 5. Convenções de nomes

| Item | Convenção | Exemplo |
|---|---|---|
| Idioma | **Português BR**, sem acentos nos identificadores | `calcular_frete`, `PedidoServico` |
| Arquivos Python | `snake_case.py` | `servico.py` |
| Classes | `PascalCase` | `class Pedido`, `class PedidoServico` |
| Funções/variáveis | `snake_case` com verbo no infinitivo | `reservar_estoque()` |
| Constantes | `MAIUSCULAS` | `PRAZO_ARREPENDIMENTO_DIAS = 7` |
| Enums (valores) | `MAIUSCULAS` | `StatusPedido.EM_SEPARACAO` |
| Tabelas | `snake_case`, **plural** | `pedidos`, `itens_pedido` |
| Colunas | `snake_case`; FK = `<entidade>_id`; datas `*_em`; booleanos `eh_*`/`tem_*`; dinheiro `*_centavos` | `cliente_id`, `criado_em`, `eh_ativo`, `preco_venda_centavos` |
| Rotas REST | `kebab-case`, substantivos no plural, versionadas | `GET /api/v1/pedidos/{id}`, `POST /api/v1/pedidos/{id}/cancelar` |
| Componentes React | `PascalCase.tsx` | `CartaoProduto.tsx` |
| Hooks | `useNome` | `useCarrinho` |
| Testes | `test_<comportamento>` | `test_nao_permite_vender_sem_estoque` |
| Branches Git | `main` (estável), `etapa/NN-nome`, `correcao/descricao` | `etapa/03-catalogo` |
| Commits | Conventional Commits, em PT-BR | `feat(pedidos): reserva estoque ao criar pedido [RN-EST-04]` |

## 6. Bibliotecas principais

**Back-end:** fastapi, uvicorn, pydantic-settings, sqlalchemy[asyncio], aiosqlite, alembic, argon2-cffi, pyotp, slowapi (rate limit), httpx (integrações), apscheduler, structlog, openpyxl (Excel), reportlab (PDF), pillow (imagens), validate-docbr (CPF/CNPJ).
**Back-end (dev):** pytest, pytest-asyncio, pytest-cov, ruff, mypy, locust, pre-commit, pip-audit.
**Front-end:** react 19, react-router 7 (≥ 7.18.5, versão com correção de segurança), @tanstack/react-query, react-hook-form, zod, tailwindcss, @radix-ui/*, recharts, lucide-react.
**Front-end (dev):** vitest, @testing-library/react, eslint, prettier, typescript, @playwright/test, @axe-core/playwright.

## 7. Identidade visual
| Token | Cor | Uso |
|---|---|---|
| `primaria` | Azul `#1E4FD8` (escuro `#163A9E`) | Cabeçalho, botões principais, links |
| `secundaria` | Amarelo `#F5B700` | Destaques, promoções, avisos. **Texto escuro por cima** (contraste) |
| `sucesso` | Verde `#16A34A` | Confirmações, status "Pago/Entregue", disponibilidade |
| Neutros | `#0F172A` → `#F8FAFC` | Textos e fundos |

- Tipografia: **Inter** (textos/interface) e **Poppins** (títulos), servidas localmente (sem depender da internet).
- Logo: placeholder textual "Elicibelts" até o envio da arte.
- Todas as combinações de cor são verificadas para contraste WCAG AA (≥ 4.5:1).
