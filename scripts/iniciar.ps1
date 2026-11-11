<#
.SYNOPSIS
    Inicia o sistema Elicibelts.
.PARAMETER Modo
    desenvolvimento (padrão): API com recarga automática (porta 8000) + front-end Vite (porta 5173),
                              cada um em sua própria janela. Acesse http://localhost:5173
    producao: compila o front-end e sobe uma única API servindo tudo. Acesse http://localhost:8000
.PARAMETER Https
    Só no modo producao: usa o certificado de dados\certificados (gere com
    "python -m scripts.gerar_certificado" na pasta backend). Acesse https://localhost:8000
.EXAMPLE
    .\scripts\iniciar.ps1
    .\scripts\iniciar.ps1 -Modo producao
    .\scripts\iniciar.ps1 -Modo producao -Https
#>
param(
    [ValidateSet('desenvolvimento', 'producao')]
    [string]$Modo = 'desenvolvimento',
    [int]$Porta = 8000,
    [switch]$Https
)
. "$PSScriptRoot\_comum.ps1"

Invocar-Comando 'backend' 'Aplicando migrações do banco' { python -m uv run alembic upgrade head }

if ($Modo -eq 'desenvolvimento') {
    Escrever-Titulo 'Modo DESENVOLVIMENTO'
    $backend = Join-Path $Raiz 'backend'
    $frontend = Join-Path $Raiz 'frontend'
    Start-Process powershell -ArgumentList '-NoExit', '-Command',
        "Set-Location '$backend'; `$env:Path='$env:Path'; python -m uv run uvicorn app.main:app --reload --port $Porta --timeout-keep-alive 75"
    Start-Process powershell -ArgumentList '-NoExit', '-Command',
        "Set-Location '$frontend'; `$env:Path='$env:Path'; npm run dev"
    Write-Host ''
    Write-Host 'API:          http://localhost:8000/api/docs' -ForegroundColor Green
    Write-Host 'Loja (front): http://localhost:5173' -ForegroundColor Green
    Write-Host 'Feche as duas janelas abertas para encerrar.'
}
else {
    Escrever-Titulo 'Modo PRODUÇÃO'
    Invocar-Comando 'frontend' 'Compilando o front-end' { npm run build }
    $env:AMBIENTE = 'producao'
    $protocolo = 'http'
    $tls = @()
    if ($Https) {
        $certificados = Join-Path $Raiz 'dados\certificados'
        $chave = Join-Path $certificados 'localhost-chave.pem'
        $certificado = Join-Path $certificados 'localhost-certificado.pem'
        if (-not (Test-Path $certificado)) {
            Invocar-Comando 'backend' 'Gerando certificado HTTPS local' { python -m uv run python -m scripts.gerar_certificado }
        }
        $protocolo = 'https'
        $tls = @('--ssl-keyfile', $chave, '--ssl-certfile', $certificado)
    }
    # Links enviados por e-mail apontam para o endereco da loja neste modo.
    if (-not $env:URL_PUBLICA) { $env:URL_PUBLICA = "${protocolo}://localhost:$Porta" }
    Write-Host "Loja: ${protocolo}://localhost:$Porta  (Ctrl+C para encerrar)" -ForegroundColor Green
    Invocar-Comando 'backend' 'Servidor' {
        python -m uv run uvicorn app.main:app --host 0.0.0.0 --port $Porta --workers 4 --no-server-header --timeout-keep-alive 75 @tls
    }
}
