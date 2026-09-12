param([ValidateSet('replay','ollama')][string]$Backend = 'replay', [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not (Test-Path '.venv/Scripts/python.exe')) {
    uv sync --frozen --link-mode copy
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
}
$pythonExe = Join-Path (Get-Location) '.venv/Scripts/python.exe'
if (-not ((Test-Path 'runtime/warehouse.duckdb') -and (Test-Path 'runtime/manifest.json') -and (Test-Path 'runtime/documents.json'))) {
    & $pythonExe -m horizon seed
    if ($LASTEXITCODE -ne 0) { throw 'Dataset generation failed' }
}
$retrieval = 'lexical'
if ($Backend -eq 'ollama') {
    & "$PSScriptRoot/setup-ollama.ps1"
    if (-not $?) { throw 'Ollama setup failed' }
    & $pythonExe -m horizon ingest
    if ($LASTEXITCODE -ne 0) { throw 'Embedding ingestion failed' }
    $retrieval = 'chroma'
}
Write-Host "Open http://127.0.0.1:$Port (Ctrl+C stops the API)"
& $pythonExe -m horizon --backend $Backend --retrieval $retrieval serve --port $Port
