<#
.SYNOPSIS
    Stop VaultDFIR local development services started by dev-start.ps1.
#>
$ErrorActionPreference = "SilentlyContinue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PidFile = Join-Path $RepoRoot ".dev-pids.json"

if (Test-Path $PidFile) {
    $pids = Get-Content -Path $PidFile -Raw | ConvertFrom-Json
    foreach ($name in @("backend", "frontend")) {
        $procId = $pids.$name
        if ($procId) {
            Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            Write-Host "Stopped $name (PID $procId)" -ForegroundColor Yellow
        }
    }
    Remove-Item -Path $PidFile -Force
} else {
    Write-Host "No .dev-pids.json found. Nothing to stop."
}
