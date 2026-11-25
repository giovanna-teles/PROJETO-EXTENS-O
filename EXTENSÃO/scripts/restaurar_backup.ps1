<#
.SYNOPSIS
    Restaura um backup. A loja precisa estar FECHADA. Antes de restaurar, o estado atual é
    guardado num backup de segurança.
.EXAMPLE
    .\scriptsestaurar_backup.ps1 -Arquivo dadosackups\elicibelts-20261111-090000.zip
#>
param([Parameter(Mandatory = $true)][string]$Arquivo)
. "$PSScriptRoot\_comum.ps1"
$caminho = (Resolve-Path $Arquivo -ErrorAction SilentlyContinue)
if (-not $caminho) { $caminho = $Arquivo }
Invocar-Comando 'backend' 'Restaurando backup' { python -m uv run python -m scripts.backup --restaurar "$caminho" }
Invocar-Comando 'backend' 'Aplicando migrações do banco' { python -m uv run alembic upgrade head }
Write-Host 'Pronto. Abra a loja normalmente (.\scripts\iniciar.ps1).' -ForegroundColor Green
