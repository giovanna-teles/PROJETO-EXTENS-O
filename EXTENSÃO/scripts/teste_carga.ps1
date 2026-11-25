<#
.SYNOPSIS
    Teste de carga da loja (RNF-01) com Locust.
.DESCRIPTION
    1. Cria um banco SEPARADO (dados\carga\carga.db) com o catalogo de demonstracao.
    2. Sobe o servidor em modo producao (varios processos) na porta 8020.
    3. Simula N usuarios simultaneos navegando (backend\testes\carga\locustfile.py).
    4. Mostra o resumo e grava os CSVs em dados\carga\.
    Meta: p95 < 500 ms e erros < 1%.
.EXAMPLE
    .\scripts\teste_carga.ps1                      # 1000 usuarios por 2 minutos
    .\scripts\teste_carga.ps1 -Usuarios 200 -Duracao 60s
#>
param(
    [int]$Usuarios = 1000,
    [int]$ChegadaPorSegundo = 50,
    [string]$Duracao = '120s',
    [int]$Processos = 4,
    [int]$Porta = 8020
)
. "$PSScriptRoot\_comum.ps1"

$pastaCarga = Join-Path $Raiz 'dados\carga'
if (Test-Path $pastaCarga) { Remove-Item -Recurse -Force $pastaCarga }
New-Item -ItemType Directory -Force $pastaCarga | Out-Null
$bancoCarga = (Join-Path $pastaCarga 'carga.db').Replace('\', '/')

$env:AMBIENTE = 'producao'
$env:DATABASE_URL = "sqlite+aiosqlite:///$bancoCarga"
$env:PROVEDOR_CEP = 'simulado'
$env:NIVEL_LOG = 'WARNING'
$env:PASTA_IMAGENS = Join-Path $pastaCarga 'imagens'

Escrever-Titulo 'Preparando banco de carga'
Invocar-Comando 'backend' 'Migracoes' { python -m uv run alembic upgrade head }
$env:CATALOGO_DEMO = 'true'
Invocar-Comando 'backend' 'Catalogo de demonstracao' { python -m uv run python -m scripts.popular_dados_demo }

Escrever-Titulo "Subindo servidor ($Processos processos, porta $Porta)"
$servidor = Start-Process -PassThru -WindowStyle Hidden -WorkingDirectory (Join-Path $Raiz 'backend') `
    -FilePath python -ArgumentList '-m', 'uv', 'run', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
    '--port', "$Porta", '--workers', "$Processos", '--no-access-log', '--timeout-keep-alive', '75'
try {
    $pronto = $false
    foreach ($tentativa in 1..60) {
        try {
            Invoke-RestMethod "http://127.0.0.1:$Porta/api/v1/saude" -TimeoutSec 2 | Out-Null
            $pronto = $true
            break
        } catch { Start-Sleep -Seconds 1 }
    }
    if (-not $pronto) { throw 'Servidor nao respondeu.' }

    Escrever-Titulo "Carga: $Usuarios usuarios, $ChegadaPorSegundo novos/s, duracao $Duracao"
    # O Locust sai com código 1 se houver QUALQUER falha; o resumo abaixo avalia a meta (< 1%).
    Push-Location (Join-Path $Raiz 'backend')
    python -m uv run locust -f testes/carga/locustfile.py --headless --only-summary `
        -u $Usuarios -r $ChegadaPorSegundo -t $Duracao --host "http://127.0.0.1:$Porta" `
        --csv (Join-Path $pastaCarga 'resultado')
    Pop-Location
}
finally {
    # Encerra o servidor e todos os processos filhos (workers).
    taskkill /PID $servidor.Id /T /F | Out-Null
    Remove-Item Env:AMBIENTE, Env:DATABASE_URL, Env:PROVEDOR_CEP, Env:NIVEL_LOG, Env:PASTA_IMAGENS -ErrorAction SilentlyContinue
}

Escrever-Titulo 'Resumo (tempos em ms)'
$linhas = Import-Csv (Join-Path $pastaCarga 'resultado_stats.csv')
$linhas | Select-Object Name, 'Request Count', 'Failure Count', 'Median Response Time', '95%', '99%', 'Requests/s' | Format-Table -AutoSize
$total = $linhas | Where-Object Name -eq 'Aggregated'
$falhas = [double]$total.'Failure Count' / [math]::Max([double]$total.'Request Count', 1) * 100
$p95 = [double]$total.'95%'
$cor = if ($p95 -lt 500 -and $falhas -lt 1) { 'Green' } else { 'Red' }
Write-Host ("Meta RNF-01: p95 = {0} ms (meta < 500) | erros = {1:N2}% (meta < 1%)" -f $p95, $falhas) -ForegroundColor $cor
