param(
    [int]$BackupCount = 5
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

$context = Get-WooferDbContext
Assert-WooferPython -Context $context

$canonicalValues = Get-WooferEnvFileValues -Path $context.CanonicalEnvPath
$legacyPaths = @($context.RootLegacyEnvPath, $context.BackendLegacyEnvPath)
$notes = New-Object System.Collections.Generic.List[string]
$attentionItems = New-Object System.Collections.Generic.List[string]

if (-not (Test-Path -LiteralPath $context.CanonicalEnvPath)) {
    $attentionItems.Add("Canonical .env is missing. Copy .env.example to .env before running local DB workflows.")
}

if (Test-WooferWeakSecret -Value $canonicalValues["POSTGRES_PASSWORD"] -Kind "db_password") {
    $attentionItems.Add("POSTGRES_PASSWORD in .env is missing, placeholder, or too weak.")
}

if (Test-WooferWeakSecret -Value $canonicalValues["DJANGO_SECRET_KEY"] -Kind "django_secret") {
    $attentionItems.Add("DJANGO_SECRET_KEY in .env is missing, placeholder, or too weak.")
}

$dockerStatus = $null
$dockerError = $null
try {
    $dockerStatus = Get-WooferPostgresServiceStatus -Context $context
}
catch {
    $dockerError = $_.Exception.Message
    $attentionItems.Add("Docker postgres status could not be determined.")
}

$connectivityStatus = "failed"
$connectivityError = $null
try {
    Invoke-WooferHostDbCheck -Context $context
    $connectivityStatus = "ok"
}
catch {
    $connectivityError = $_.Exception.Message
    $attentionItems.Add("Host-side database connectivity failed.")
}

$pendingMigrations = New-Object System.Collections.Generic.List[string]
$migrationError = $null
try {
    $migrationLines = Invoke-WooferCaptured -FilePath $context.PythonExe -ArgumentList @("manage.py", "showmigrations", "--list") -WorkingDirectory $context.BackendDir
    foreach ($line in $migrationLines) {
        if ($line -match '^\s*\[\s\]\s+(.+)$') {
            $pendingMigrations.Add($matches[1].Trim())
        }
    }
}
catch {
    $migrationError = $_.Exception.Message
    $attentionItems.Add("Migration status could not be determined.")
}

foreach ($legacyPath in $legacyPaths) {
    if (-not (Test-Path -LiteralPath $legacyPath)) {
        continue
    }

    $legacyValues = Get-WooferEnvFileValues -Path $legacyPath
    foreach ($key in @("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_TEST_DB")) {
        if ($legacyValues.Contains($key) -and $canonicalValues.Contains($key) -and $legacyValues[$key] -ne $canonicalValues[$key]) {
            $notes.Add("$legacyPath differs from .env for $key.")
        }
    }

    if ($legacyValues.Contains("POSTGRES_PASSWORD")) {
        if (Test-WooferPlaceholderValue -Value $legacyValues["POSTGRES_PASSWORD"]) {
            $notes.Add("$legacyPath keeps a placeholder POSTGRES_PASSWORD, which is fine because .env is canonical.")
        }
        elseif ($canonicalValues.Contains("POSTGRES_PASSWORD") -and $legacyValues["POSTGRES_PASSWORD"] -ne $canonicalValues["POSTGRES_PASSWORD"]) {
            $notes.Add("$legacyPath carries a different POSTGRES_PASSWORD than .env.")
        }
    }

    if ($legacyValues.Contains("DJANGO_SECRET_KEY")) {
        if (Test-WooferPlaceholderValue -Value $legacyValues["DJANGO_SECRET_KEY"]) {
            $notes.Add("$legacyPath keeps a placeholder DJANGO_SECRET_KEY, which is fine because .env is canonical.")
        }
        elseif ($canonicalValues.Contains("DJANGO_SECRET_KEY") -and $legacyValues["DJANGO_SECRET_KEY"] -ne $canonicalValues["DJANGO_SECRET_KEY"]) {
            $notes.Add("$legacyPath carries a different DJANGO_SECRET_KEY than .env.")
        }
    }
}

$backups = @()
if (Test-Path -LiteralPath $context.BackupDir) {
    $backups = @(Get-ChildItem -LiteralPath $context.BackupDir -Filter "*.dump" -File | Sort-Object LastWriteTime -Descending | Select-Object -First $BackupCount)
}

Write-Host "Woofer DB Status"
Write-Host "================"
Write-Host "Canonical env: $($context.CanonicalEnvPath)"
Write-Host "Postgres target: db=$($context.PostgresDb) user=$($context.PostgresUser) host=$($context.PostgresHost) port=$($context.PostgresPort)"
Write-Host "Test database: $($context.PostgresTestDb)"

if ($dockerStatus) {
    Write-Host "Docker postgres: status=$($dockerStatus.Status) health=$($dockerStatus.Health) container=$($dockerStatus.ContainerId)"
}
elseif ($dockerError) {
    Write-Host "Docker postgres: unavailable ($dockerError)"
}

Write-Host "Host DB connectivity: $connectivityStatus"
if ($connectivityError) {
    Write-Host "Connectivity detail: $connectivityError"
}

if ($migrationError) {
    Write-Host "Pending migrations: unknown"
    Write-Host "Migration detail: $migrationError"
}
else {
    Write-Host "Pending migrations: $($pendingMigrations.Count)"
    foreach ($migration in $pendingMigrations | Select-Object -First 10) {
        Write-Host " - $migration"
    }
}

Write-Host "Recent backups:"
if ($backups.Count -eq 0) {
    Write-Host " - none found under $($context.BackupDir)"
}
else {
    foreach ($backup in $backups) {
        $sizeMb = [math]::Round($backup.Length / 1MB, 2)
        Write-Host " - $($backup.Name) | $sizeMb MB | $($backup.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))"
    }
}

if ($notes.Count -gt 0) {
    Write-Host "Notes:"
    foreach ($note in $notes) {
        Write-Host " - $note"
    }
}

if ($attentionItems.Count -gt 0) {
    Write-Host "Attention:"
    foreach ($item in $attentionItems) {
        Write-Host " - $item"
    }
}
else {
    Write-Host "Status looks aligned."
}
