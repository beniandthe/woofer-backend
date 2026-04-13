param(
    [switch]$SkipPasswordRepair,
    [switch]$SkipMigrate
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

$context = Get-WooferDbContext
Assert-WooferPython -Context $context
Ensure-WooferPostgresReady -Context $context

if (-not $SkipPasswordRepair) {
    $escapedUser = $context.PostgresUser.Replace('"', '""')
    $escapedPassword = $context.PostgresPassword.Replace("'", "''")
    $sql = "ALTER ROLE ""$escapedUser"" WITH PASSWORD '$escapedPassword';"

    Write-Host "Syncing postgres role password to the current env file..."
    Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
        "compose", "exec", "-T", "postgres",
        "psql", "-U", $context.PostgresUser, "-d", $context.PostgresDb, "-v", "ON_ERROR_STOP=1", "-c", $sql
    ) -WorkingDirectory $context.RepoRoot
}

Write-Host "Verifying host-side database connection..."
Invoke-WooferHostDbCheck -Context $context

if (-not $SkipMigrate) {
    Write-Host "Running backend migrations..."
    Invoke-WooferChecked -FilePath $context.PythonExe -ArgumentList @("manage.py", "migrate") -WorkingDirectory $context.BackendDir
}

Write-Host "DB workflow check complete."
