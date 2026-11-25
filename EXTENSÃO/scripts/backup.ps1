<#
.SYNOPSIS
    Backup da loja (banco, imagens, comprovantes, documentos e chave de criptografia).
.EXAMPLE
    .\scriptsackup.ps1                 # gera um backup agora
    .\scriptsackup.ps1 -Listar         # lista os backups
#>
param([switch]$Listar)
. "$PSScriptRoot\_comum.ps1"
if ($Listar) {
    Invocar-Comando 'backend' 'Backups existentes' { python -m uv run python -m scripts.backup --listar }
}
else {
    Invocar-Comando 'backend' 'Gerando backup' { python -m uv run python -m scripts.backup }
}
