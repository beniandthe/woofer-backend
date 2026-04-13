param(
    [string]$PostgresPassword,
    [string]$DjangoSecretKey,
    [switch]$SkipDjangoSecret,
    [switch]$SyncLegacyFallbacks
)

$ErrorActionPreference = "Stop"
. "$PSScriptRoot\db_common.ps1"

$context = Get-WooferDbContext
Assert-WooferPython -Context $context

if (-not (Test-Path -LiteralPath $context.CanonicalEnvPath)) {
    if (Test-Path -LiteralPath $context.EnvExamplePath) {
        Copy-Item -LiteralPath $context.EnvExamplePath -Destination $context.CanonicalEnvPath
    }
    else {
        New-Item -ItemType File -Force -Path $context.CanonicalEnvPath | Out-Null
    }
}

$resolvedPostgresPassword = if ($PostgresPassword) { $PostgresPassword } else { New-WooferHexSecret -Bytes 24 }
$resolvedDjangoSecret = $null
if (-not $SkipDjangoSecret) {
    $resolvedDjangoSecret = if ($DjangoSecretKey) { $DjangoSecretKey } else { New-WooferHexSecret -Bytes 32 }
}

Write-Host "Updating canonical local secrets in $($context.CanonicalEnvPath)..."
Set-WooferEnvValueInFile -Path $context.CanonicalEnvPath -Key "POSTGRES_PASSWORD" -Value $resolvedPostgresPassword
Set-WooferEnvValueInFile -Path $context.CanonicalEnvPath -Key "POSTGRES_TEST_DB" -Value $context.PostgresTestDb

if ($resolvedDjangoSecret) {
    Set-WooferEnvValueInFile -Path $context.CanonicalEnvPath -Key "DJANGO_SECRET_KEY" -Value $resolvedDjangoSecret
}

if ($SyncLegacyFallbacks) {
    foreach ($legacyPath in @($context.RootLegacyEnvPath, $context.BackendLegacyEnvPath)) {
        Write-Host "Syncing legacy fallback secrets in $legacyPath..."
        Set-WooferEnvValueInFile -Path $legacyPath -Key "POSTGRES_PASSWORD" -Value $resolvedPostgresPassword
        Set-WooferEnvValueInFile -Path $legacyPath -Key "POSTGRES_TEST_DB" -Value $context.PostgresTestDb
        if ($resolvedDjangoSecret) {
            Set-WooferEnvValueInFile -Path $legacyPath -Key "DJANGO_SECRET_KEY" -Value $resolvedDjangoSecret
        }
    }
}

$env:POSTGRES_PASSWORD = $resolvedPostgresPassword
$env:POSTGRES_TEST_DB = $context.PostgresTestDb
if ($resolvedDjangoSecret) {
    $env:DJANGO_SECRET_KEY = $resolvedDjangoSecret
}

Write-Host "Syncing the live postgres role to the updated local env..."
& (Join-Path $PSScriptRoot "db_doctor.ps1")
if ($LASTEXITCODE -ne 0) {
    throw "db_doctor.ps1 failed after rotating local secrets."
}

Write-Host "Secret rotation complete."
Write-Host "Updated canonical env: $($context.CanonicalEnvPath)"
if ($resolvedDjangoSecret) {
    Write-Host "Django secret key was rotated."
}
else {
    Write-Host "Django secret key was left unchanged."
}
if ($SyncLegacyFallbacks) {
    Write-Host "Legacy fallback env files were also updated."
}
else {
    Write-Host "Legacy fallback env files were left untouched; repo-root .env remains the source of truth."
}
