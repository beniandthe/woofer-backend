param(
    [switch]$Force,
    [switch]$SkipBackup
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

if (-not $Force) {
    throw "db_reset.ps1 destroys the local Docker Postgres volume. Re-run with -Force after confirming you want a clean local database."
}

$context = Get-WooferDbContext

if (-not $SkipBackup) {
    Write-Host "Creating a safety backup before reset..."
    & (Join-Path $PSScriptRoot "db_backup.ps1") -Label "pre_reset"
    if ($LASTEXITCODE -ne 0) {
        throw "Safety backup failed; aborting reset."
    }
}

Write-Host "Destroying the local postgres volume..."
Invoke-WooferChecked -FilePath "docker" -ArgumentList @("compose", "down", "-v") -WorkingDirectory $context.RepoRoot

Write-Host "Rebuilding a clean local database..."
& (Join-Path $PSScriptRoot "db_doctor.ps1")
if ($LASTEXITCODE -ne 0) {
    throw "db_doctor.ps1 failed after reset."
}

Write-Host "Reset complete."
