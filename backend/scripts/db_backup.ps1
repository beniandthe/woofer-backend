param(
    [string]$Label = "manual",
    [string]$OutputPath
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

$context = Get-WooferDbContext
Ensure-WooferPostgresReady -Context $context

$backupPath = if ($OutputPath) { $OutputPath } else { New-WooferBackupPath -Context $context -Label $Label }
$backupPath = [System.IO.Path]::GetFullPath($backupPath)
$backupDir = Split-Path -Parent $backupPath
New-Item -ItemType Directory -Force -Path $backupDir | Out-Null

$containerId = Get-WooferPostgresContainerId -Context $context
$containerDumpPath = "/tmp/woofer_backup.dump"

Write-Host "Creating database backup..."
Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "compose", "exec", "-T", "postgres",
    "pg_dump", "-U", $context.PostgresUser, "-d", $context.PostgresDb, "-Fc", "-f", $containerDumpPath
) -WorkingDirectory $context.RepoRoot

Write-Host "Copying backup to $backupPath"
Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "cp", "$containerId`:$containerDumpPath", $backupPath
) -WorkingDirectory $context.RepoRoot

Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
    "compose", "exec", "-T", "postgres",
    "rm", "-f", $containerDumpPath
) -WorkingDirectory $context.RepoRoot

$manifestPath = "$backupPath.json"
$manifest = [ordered]@{
    created_at = (Get-Date).ToString("o")
    database = $context.PostgresDb
    user = $context.PostgresUser
    host = $context.PostgresHost
    port = $context.PostgresPort
    backup_path = $backupPath
    label = $Label
    format = "pg_dump_custom"
}
$manifest | ConvertTo-Json | Set-Content -LiteralPath $manifestPath -Encoding utf8

Write-Host "Backup complete."
Write-Host $backupPath
