param(
    [int]$Limit = 25,
    [string]$PetId = "",
    [switch]$Force,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$backendDir = Join-Path $repoRoot "backend"
$pythonExe = Join-Path $backendDir ".venv\\Scripts\\python.exe"

if (-not (Test-Path $pythonExe)) {
    throw "Backend virtualenv python was not found at $pythonExe"
}

$env:WOOFER_AI_ENRICHMENT_ENABLED = "1"
$env:WOOFER_AI_PUBLIC_READ_ENABLED = "1"

$command = @(
    "manage.py",
    "generate_pet_ai_enrichment",
    "--limit",
    "$Limit",
    "--approve"
)

if ($PetId) {
    $command += @("--pet-id", $PetId)
}

if ($Force) {
    $command += "--force"
}

if ($DryRun) {
    $command += "--dry-run"
}

Write-Host "Generating approved Woofer AI summaries for launch-visible pets..." -ForegroundColor Cyan
Write-Host "Backend: $backendDir"
Write-Host "Limit: $Limit"
if ($PetId) {
    Write-Host "PetId: $PetId"
}
if ($Force) {
    Write-Host "Mode: force refresh"
}
if ($DryRun) {
    Write-Host "Mode: dry run"
}

Push-Location $backendDir
try {
    & $pythonExe @command
}
finally {
    Pop-Location
}
