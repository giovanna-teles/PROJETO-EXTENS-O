# Funções compartilhadas pelos scripts do projeto (Windows PowerShell 5.1+).

$ErrorActionPreference = 'Stop'
$script:Raiz = Split-Path -Parent $PSScriptRoot

# Recarrega o PATH do Windows (útil logo após instalar Python/Node/Git sem reabrir o terminal).
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' +
            [Environment]::GetEnvironmentVariable('Path', 'User')

function Escrever-Titulo([string]$texto) {
    Write-Host ''
    Write-Host ('=' * 70) -ForegroundColor DarkCyan
    Write-Host "  $texto" -ForegroundColor Cyan
    Write-Host ('=' * 70) -ForegroundColor DarkCyan
}

# Executa um comando externo numa pasta e interrompe o script se ele falhar.
function Invocar-Comando([string]$pasta, [string]$descricao, [scriptblock]$comando) {
    Write-Host "-> $descricao" -ForegroundColor Yellow
    Push-Location (Join-Path $script:Raiz $pasta)
    try {
        & $comando
        if ($LASTEXITCODE -ne 0) { throw "Falhou: $descricao (código $LASTEXITCODE)" }
    }
    finally {
        Pop-Location
    }
}

function Verificar-Ferramenta([string]$nome) {
    if (-not (Get-Command $nome -ErrorAction SilentlyContinue)) {
        throw "Ferramenta '$nome' não encontrada. Rode scripts\instalar.ps1 ou reabra o terminal."
    }
}
