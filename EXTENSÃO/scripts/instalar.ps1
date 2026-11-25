<#
.SYNOPSIS
    Prepara o ambiente de desenvolvimento do Elicibelts (executar uma vez).
.DESCRIPTION
    Instala dependências do back-end (uv), do front-end e dos testes E2E (npm),
    os navegadores do Playwright, cria/atualiza o banco e ativa o pre-commit no Git.
    Pré-requisitos: Python 3.12, Node.js LTS e Git instalados.
#>
. "$PSScriptRoot\_comum.ps1"

Escrever-Titulo 'Verificando ferramentas'
Verificar-Ferramenta python
Verificar-Ferramenta node
Verificar-Ferramenta npm
Verificar-Ferramenta git
python -m uv --version 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host '-> Instalando uv (gerenciador de pacotes Python)' -ForegroundColor Yellow
    python -m pip install --user --quiet uv
}

Escrever-Titulo 'Back-end'
Invocar-Comando 'backend' 'Instalando dependências Python' { python -m uv sync }
Invocar-Comando 'backend' 'Aplicando migrações do banco' { python -m uv run alembic upgrade head }

Escrever-Titulo 'Front-end'
Invocar-Comando 'frontend' 'Instalando dependências' { npm install --no-fund --no-audit }

Escrever-Titulo 'Testes E2E'
Invocar-Comando 'e2e' 'Instalando Playwright' { npm install --no-fund --no-audit }
Invocar-Comando 'e2e' 'Instalando navegadores' { npx playwright install chromium firefox webkit }

Escrever-Titulo 'Git'
if (-not (Test-Path (Join-Path $Raiz '.git'))) {
    Invocar-Comando '.' 'Criando repositório Git local' { git init -b main }
}
Invocar-Comando '.' 'Ativando verificações no commit (pre-commit)' {
    & (Join-Path $Raiz 'backend\.venv\Scripts\pre-commit.exe') install
}

Write-Host ''
Write-Host 'Ambiente pronto! Use scripts\iniciar.ps1 para rodar o sistema.' -ForegroundColor Green
