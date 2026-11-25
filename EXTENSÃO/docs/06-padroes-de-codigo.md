# 06 — Padrões de Código

## 1. Ferramentas obrigatórias (rodam automaticamente no pre-commit e no `scripts/testar_tudo.ps1`)
| Camada | Lint | Formatação | Tipos | Segurança |
|---|---|---|---|---|
| Python | **Ruff** (regras E, F, I, B, UP, S, SIM, N, ASYNC, PL) | **Ruff format** (linha de 100) | **mypy --strict** | Ruff `S` (bandit), pip-audit |
| TypeScript | **ESLint** (typescript-eslint, react-hooks, jsx-a11y) | **Prettier** | `tsc --noEmit` com `strict: true` | npm audit |
| Geral | gitleaks (segredos), EditorConfig, fim de linha LF | | | |

Um commit que não passa no pre-commit não entra. Se o `testar_tudo.ps1` falhar, a etapa não é entregue.

## 2. Princípios
- **Clean Code / SOLID**, sem exagero: funções pequenas e nomes que explicam.
- **Regra de negócio fica só no `servico.py`**. As rotas só recebem, validam e delegam; os repositórios só acessam o banco.
- Nenhuma regra de negócio duplicada no front. O front pode **pré-validar** para melhorar a experiência, mas o servidor é a fonte da verdade.
- Dinheiro sempre em centavos (inteiro). Formatação BRL só na interface.
- Datas armazenadas em UTC e exibidas em `America/Sao_Paulo`.
- Erros de negócio usam exceções próprias (`RegraNegocioErro`, `NaoEncontradoErro`, `PermissaoNegadaErro`) que viram respostas HTTP padronizadas: `{"erro": {"codigo": "ESTOQUE_INSUFICIENTE", "mensagem": "...", "id_correlacao": "..."}}`.

## 3. SEMPRE fazer
1. Validar todas as entradas (Pydantic no back, Zod no front).
2. **Comentar cada regra de negócio com o ID dela** (ex.: `# RN-EST-01: só vende com estoque disponível`).
3. Escrever o teste junto com o código. Bug corrigido ganha um teste que o reproduz.
4. Usar transação nas operações que alteram mais de uma tabela (pedido + estoque + financeiro).
5. Registrar auditoria nas ações do admin.
6. Usar tipagem em 100% do código (Python e TS).
7. Criar migração Alembic para toda mudança no banco; nunca alterar o banco manualmente.
8. Dar texto alternativo às imagens, rótulo aos campos e mensagens de erro anunciáveis (`aria-live`).
9. Atualizar a documentação (README / docs) quando o comportamento mudar.

## 4. NUNCA fazer
1. Hardcode de senhas, chaves, URLs de produção ou dados pessoais.
2. SQL concatenado / f-string em consultas.
3. `except Exception: pass` (engolir erro). Toda exceção é tratada ou registrada.
4. `print()` para log; usar o logger.
5. `any` no TypeScript ou `# type: ignore` sem justificativa no comentário.
6. Código comentado/morto no repositório.
7. Commitar direto na `main` sem os testes passarem.
8. Alterar uma regra de negócio sem atualizar o [02-regras-de-negocio.md](02-regras-de-negocio.md) e os testes.
9. Inventar regra de negócio: na dúvida, perguntar à PO.

## 5. Comentários e documentação
- **Docstring** em toda função pública de serviço, explicando **o porquê** e as regras (IDs) aplicadas. Não descrever o óbvio.
- Comentário de linha só onde a intenção não é evidente.
- Os endpoints têm `summary`, `description` e exemplos, que aparecem no OpenAPI (`/api/docs`).
- Cada módulo tem um cabeçalho curto descrevendo sua responsabilidade.
- README com: requisitos, instalação, como rodar, como testar, como fazer backup e restaurar, e variáveis de ambiente.

Exemplo do padrão esperado:
```python
async def reservar_estoque(self, produto_id: int, quantidade: int, pedido_id: int) -> None:
    """Reserva unidades para um pedido recém-criado.

    Regras:
        RN-EST-01: só reserva se (físico - reservado) >= quantidade.
        RN-EST-02: registra a movimentação com saldo antes/depois.
        RN-EST-06: a checagem e a reserva acontecem num único UPDATE atômico,
                   impedindo que dois pedidos levem a última unidade.

    Raises:
        EstoqueInsuficienteErro: se não houver disponibilidade.
    """
```

## 6. Git (repositório local, sem envio ao GitHub)
- Branches: `main` (sempre estável e testada) e `etapa/NN-nome` para cada etapa; merge na `main` só com o `testar_tudo.ps1` verde.
- Commits no padrão **Conventional Commits**: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`, `perf`, `security`, com escopo e ID da regra: `feat(estoque): reserva atômica ao criar pedido [RN-EST-04]`.
- Tag por marco: `v0.1.0` (M1), `v0.2.0` (M2) …
