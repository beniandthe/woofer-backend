param(
    [Parameter(Mandatory = $true)]
    [string]$BackupPath,
    [switch]$Force,
    [switch]$SkipSafetyBackup,
    [switch]$SkipMigrate
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

if (-not $Force) {
    throw "db_restore.ps1 overwrites the local database. Re-run with -Force after confirming the target backup."
}

$resolvedBackupPath = [System.IO.Path]::GetFullPath($BackupPath)
if (-not (Test-Path -LiteralPath $resolvedBackupPath)) {
    throw "Backup file not found: $resolvedBackupPath"
}

$context = Get-WooferDbContext
Assert-WooferPython -Context $context
Ensure-WooferPostgresReady -Context $context

if (-not $SkipSafetyBackup) {
    Write-Host "Creating a safety backup before restore..."
    & (Join-Path $PSScriptRoot "db_backup.ps1") -Label "pre_restore"
    if ($LASTEXITCODE -ne 0) {
        throw "Safety backup failed; aborting restore."
    }
}

$containerId = Get-WooferPostgresContainerId -Context $context
$containerDumpPath = "/tmp/woofer_restore.dump"

Write-Host "Uploading backup into the postgres container..."
Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "cp", $resolvedBackupPath, "$containerId`:$containerDumpPath"
) -WorkingDirectory $context.RepoRoot

$escapedDbIdent = $context.PostgresDb.Replace('"', '""')
$escapedDbLiteral = $context.PostgresDb.Replace("'", "''")
$resetSql = @"
SELECT pg_terminate_backend(pid)
FROM pg_stat_activity
WHERE datname = '$escapedDbLiteral' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS "$escapedDbIdent";
CREATE DATABASE "$escapedDbIdent";
"@

Write-Host "Recreating the local database from backup..."
Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "compose", "exec", "-T", "postgres",
    "psql", "-U", $context.PostgresUser, "-d", "postgres", "-v", "ON_ERROR_STOP=1", "-c", $resetSql
) -WorkingDirectory $context.RepoRoot

Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "compose", "exec", "-T", "postgres",
    "pg_restore", "-U", $context.PostgresUser, "-d", $context.PostgresDb, "--clean", "--if-exists", "--no-owner", "--no-privileges", $containerDumpPath
) -WorkingDirectory $context.RepoRoot

Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "compose", "exec", "-T", "postgres",
    "rm", "-f", $containerDumpPath
) -WorkingDirectory $context.RepoRoot

Write-Host "Verifying host-side database connection..."
Invoke-WooferHostDbCheck -Context $context

if (-not $SkipMigrate) {
    Write-Host "Running backend migrations..."
    Invoke-WooferChecked -FilePath $context.PythonExe -ArgumentList @("manage.py", "migrate") -WorkingDirectory $context.BackendDir
}

Write-Host "Restore complete."
