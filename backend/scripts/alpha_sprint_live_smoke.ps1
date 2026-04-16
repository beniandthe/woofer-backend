param(
    [int]$BackendPort = 8000,
    [int]$WebPort = 8001,
    [string]$DevUser = "",
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$startScript = Join-Path $PSScriptRoot "start_local_stack.ps1"
$smokeScript = Join-Path $PSScriptRoot "local_stack_smoke.ps1"
$stopScript = Join-Path $PSScriptRoot "stop_local_stack.ps1"

& $startScript -BackendPort $BackendPort -WebPort $WebPort -DevUser $DevUser

try {
    & $smokeScript
} catch {
    & $stopScript
    throw
}

if (-not $KeepRunning) {
    & $stopScript
} else {
    Write-Host ""
    Write-Host "Servers are still running. Stop them with:"
    Write-Host ".\backend\scripts\stop_local_stack.ps1"
}
