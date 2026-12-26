$ErrorActionPreference = "Stop"

$repo = (Get-Location).Path
$bridge = Join-Path $repo "asia_bridge\bridge.py"

if (-not (Test-Path $bridge)) {
    throw "Run this script from the OpenUltron repository root."
}

$branch = (git -C $repo branch --show-current).Trim()
if ($branch -ne "asia-dev") {
    throw "Safety stop: current branch is '$branch'. Switch to asia-dev before starting ASIA Bridge."
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) { throw "Python was not found on PATH. Install Python 3.11 or newer first." }

$version = & python --version 2>&1
if ($LASTEXITCODE -ne 0 -or $version -notmatch "Python 3\.(1[1-9]|[2-9][0-9])") {
    throw "Python 3.11 or newer is required. Detected: $version"
}

$codex = Get-Command codex -ErrorAction SilentlyContinue
if (-not $codex) {
    Write-Host "Codex CLI was not found in this Windows environment." -ForegroundColor Yellow
    Write-Host "The Codex session embedded in ChatGPT is separate from a local Windows CLI."
    Write-Host "Install the official CLI with: npm install -g @openai/codex"
    Write-Host "Then sign in with: codex login"
    throw "Install and authenticate the packaged Codex CLI, reopen PowerShell, then run this script again."
}

$env:ASIA_WORKSPACE = $repo
$env:CODEX_BIN = $codex.Source
$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
$rng.Dispose()
$env:ASIA_BRIDGE_TOKEN = [Convert]::ToBase64String($bytes)

Write-Host "Starting ASIA Bridge on 127.0.0.1:8765."
Write-Host "A temporary token has been generated for this PowerShell session."
Write-Host "Do not share the token or expose this service to your LAN or the internet."
& python $bridge
