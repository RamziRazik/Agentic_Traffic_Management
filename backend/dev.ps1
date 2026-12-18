# Dot-source this in a PowerShell terminal before working on the backend:
#   . .\dev.ps1
# It keeps temp files, pip cache and XMPP certificates inside the project (the C: drive is full).

$Backend = $PSScriptRoot
$Project = Split-Path $Backend -Parent

$env:TEMP = Join-Path $Project ".tmp"
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $Project ".cache\pip"
$env:PYJABBER_HOME = Join-Path $Backend ".pyjabber"
New-Item -ItemType Directory -Force $env:TEMP, $env:PIP_CACHE_DIR | Out-Null

& (Join-Path $Backend ".venv\Scripts\Activate.ps1")
Write-Host "Backend environment ready (venv active, temp/cache inside the project)."
