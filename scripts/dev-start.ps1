<#
.SYNOPSIS
    Start VaultDFIR local development services on Windows 11.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot

Write-Host "Checking required tools..." -ForegroundColor Cyan
foreach ($cmd in @("uv", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Missing required tool: $cmd"
        exit 1
    }
}

# Check Docker Desktop (optional for in-memory dev, required for Postgres)
$dockerRunning = $false
if (Get-Command "docker" -ErrorAction SilentlyContinue) {
    docker info 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $dockerRunning = $true
        Write-Host "Docker Desktop is running." -ForegroundColor Green
    } else {
        Write-Warning "Docker Desktop is not running. Starting backend in-memory mode (without Postgres)."
    }
}

$PidFile = Join-Path $RepoRoot ".dev-pids.json"
$pids = @{}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backendProc = Start-Process -FilePath "uv" `
    -ArgumentList "run", "uvicorn", "app.api.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory (Join-Path $RepoRoot "backend") `
    -PassThru -WindowStyle Minimized
$pids["backend"] = $backendProc.Id

Write-Host "Starting Vite frontend on http://localhost:5173 ..." -ForegroundColor Cyan
$frontendProc = Start-Process -FilePath "npm" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory (Join-Path $RepoRoot "frontend") `
    -PassThru -WindowStyle Minimized
$pids["frontend"] = $frontendProc.Id

$pids | ConvertTo-Json | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "VaultDFIR local services started:" -ForegroundColor Green
Write-Host "  Frontend: http://localhost:5173"
Write-Host "  Backend:  http://127.0.0.1:8000"
Write-Host "  API Docs: http://127.0.0.1:8000/docs"
Write-Host "  Health:   http://127.0.0.1:8000/health"
Write-Host ""
Write-Host "Run .\scripts\dev-stop.ps1 to stop these services."
