$ErrorActionPreference = 'Stop'
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Install Python 3.11 or newer and add python to PATH. Then reopen PowerShell."
}
& python (Join-Path $PSScriptRoot 'scripts\setup_app.py')
if ($LASTEXITCODE -ne 0) { throw "Setup failed. See the messages above." }
