# Sobe o sistema REAL para os testes E2E, com banco e pastas exclusivos (e2e/.dados).
# Chamado automaticamente pelo Playwright (playwright.config.ts -> webServer).
$ErrorActionPreference = 'Stop'
$e2e = $PSScriptRoot
$dados = Join-Path $e2e '.dados'

# Comeca sempre do zero: banco vazio, sem e-mails antigos.
if (Test-Path $dados) { Remove-Item -Recurse -Force $dados }
New-Item -ItemType Directory -Force $dados | Out-Null

Set-Location (Join-Path $e2e '..\backend')
python -m uv run alembic upgrade head
if ($LASTEXITCODE -ne 0) { exit 1 }

# Administrador de teste: o segredo do 2FA vai para .dados/admin.json (lido pelos testes).
python -m uv run python -m scripts.criar_admin --nome "Administrador E2E" --email "admin@elicibelts.com.br" --arquivo-saida (Join-Path $dados 'admin.json')
if ($LASTEXITCODE -ne 0) { exit 1 }

# Catalogo de demonstracao (categorias, marcas, produtos e estoque inicial).
$env:CATALOGO_DEMO = 'true'
python -m uv run python -m scripts.popular_dados_demo
if ($LASTEXITCODE -ne 0) { exit 1 }

python -m uv run uvicorn app.main:app --host 127.0.0.1 --port $env:PORTA_E2E --timeout-keep-alive 75
