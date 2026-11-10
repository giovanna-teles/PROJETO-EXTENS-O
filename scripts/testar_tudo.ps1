<#
.SYNOPSIS
    Executa TODAS as verificações do projeto. Obrigatório antes de cada entrega (doc 07).
.DESCRIPTION
    1. Back-end:  formatação, lint, tipos, testes unitários + integração com cobertura >= 80%
    2. Front-end: formatação, lint, tipos, testes, build de produção
    3. E2E:       jornadas no sistema real em Chromium, Firefox, WebKit e celular + acessibilidade
    4. Segurança: auditoria de vulnerabilidades nas dependências (pip-audit / npm audit)
    Interrompe na primeira falha.
.PARAMETER PularE2E
    Pula os testes E2E (apenas para iterações rápidas — NUNCA antes de uma entrega).
#>
param([switch]$PularE2E)
. "$PSScriptRoot\_comum.ps1"

$inicio = Get-Date

Escrever-Titulo '1/4  BACK-END'
Invocar-Comando 'backend' 'Formatação (ruff format)' { python -m uv run ruff format --check . }
Invocar-Comando 'backend' 'Lint (ruff)' { python -m uv run ruff check . }
Invocar-Comando 'backend' 'Tipos (mypy)' { python -m uv run mypy app testes scripts }
Invocar-Comando 'backend' 'Testes unitários + integração (pytest)' {
    python -m uv run pytest --cov --cov-report=term-missing
}

Escrever-Titulo '2/4  FRONT-END'
Invocar-Comando 'frontend' 'Formatação (prettier)' { npm run format:check }
Invocar-Comando 'frontend' 'Lint (eslint + jsx-a11y)' { npm run lint }
Invocar-Comando 'frontend' 'Tipos (tsc)' { npm run typecheck }
Invocar-Comando 'frontend' 'Testes (vitest)' { npm test }
Invocar-Comando 'frontend' 'Build de produção (vite)' { npm run build }

Escrever-Titulo '3/4  E2E (sistêmico) + ACESSIBILIDADE'
if ($PularE2E) {
    Write-Host 'ATENÇÃO: E2E pulado. Não entregue sem rodar a suíte completa.' -ForegroundColor Red
}
else {
    Invocar-Comando 'e2e' 'Playwright (chromium, firefox, webkit, celular)' { npx playwright test }
}

Escrever-Titulo '4/4  SEGURANÇA DAS DEPENDÊNCIAS'
Invocar-Comando 'backend' 'pip-audit' { python -m uv run pip-audit --skip-editable --progress-spinner off }
Invocar-Comando 'frontend' 'npm audit (dependências de produção)' { npm audit --omit=dev --audit-level=moderate }

$duracao = [int]((Get-Date) - $inicio).TotalSeconds
Write-Host ''
Write-Host "TUDO VERDE em $duracao s. Pronto para entrega." -ForegroundColor Green
