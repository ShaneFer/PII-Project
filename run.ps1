param([ValidateRange(1,65535)][int]$Port = 5173)
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw "Run setup.ps1 first." }
Push-Location -LiteralPath $PSScriptRoot
try {
    & $python -m scripts.serve --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Server stopped with exit code $LASTEXITCODE." }
} finally {
    Pop-Location
}
