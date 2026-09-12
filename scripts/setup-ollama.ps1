param([string]$Model = 'qwen3:8b', [switch]$SkipPull)
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path $PSScriptRoot -Parent
$runtimeDir = Join-Path $projectDir 'runtime'
$ollamaDir = Join-Path $runtimeDir 'ollama'
$ollamaExe = Join-Path $ollamaDir 'ollama.exe'
New-Item -ItemType Directory -Force -Path $ollamaDir | Out-Null
if (-not (Test-Path -LiteralPath $ollamaExe)) {
    $archive = Join-Path $runtimeDir 'ollama-windows-amd64.zip'
    if (-not (Test-Path -LiteralPath $archive)) {
        Write-Host 'Downloading official Ollama v0.33.3 portable package (about 1.5 GB)...'
        & curl.exe --fail --location --retry 3 --output $archive 'https://github.com/ollama/ollama/releases/download/v0.33.3/ollama-windows-amd64.zip'
        if ($LASTEXITCODE -ne 0) { throw 'Ollama download failed' }
    }
    Write-Host 'Extracting portable runtime...'
    Expand-Archive -LiteralPath $archive -DestinationPath $ollamaDir -Force
}
$env:OLLAMA_HOST = '127.0.0.1:11434'
$env:OLLAMA_MODELS = Join-Path $runtimeDir 'models'
$env:OLLAMA_MAX_LOADED_MODELS = '1'
$env:OLLAMA_NUM_PARALLEL = '1'
$env:OLLAMA_CONTEXT_LENGTH = '8192'
$env:OLLAMA_FLASH_ATTENTION = '1'
$env:OLLAMA_KV_CACHE_TYPE = 'q8_0'
$ready = $false
try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags'; $ready = $true } catch { }
if (-not $ready) {
    $server = Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $runtimeDir 'ollama.stdout.log') -RedirectStandardError (Join-Path $runtimeDir 'ollama.stderr.log')
    $server.Id | Set-Content (Join-Path $runtimeDir 'ollama.pid')
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        Start-Sleep -Seconds 1
        try { $null = Invoke-RestMethod 'http://127.0.0.1:11434/api/tags'; $ready = $true; break } catch { }
    }
}
if (-not $ready) { throw 'Ollama did not become ready; inspect runtime/ollama.stderr.log' }
if (-not $SkipPull) {
    $installedModels = (Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models.name
    foreach ($requestedModel in @($Model, 'nomic-embed-text')) {
        $canonicalModel = if ($requestedModel.Contains(':')) { $requestedModel } else { "$($requestedModel):latest" }
        if ($installedModels -contains $canonicalModel) {
            Write-Host "Using installed model: $canonicalModel"
            continue
        }
        & $ollamaExe pull $requestedModel
        if ($LASTEXITCODE -ne 0) { throw "Model pull failed: $requestedModel" }
    }
}
Write-Host 'Ollama ready at http://127.0.0.1:11434'
