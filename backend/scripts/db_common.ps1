$ErrorActionPreference = "Stop"

function Get-WooferDbContext {
    $scriptDir = Split-Path -Parent $PSScriptRoot
    $backendDir = $scriptDir
    $repoRoot = Split-Path -Parent $backendDir
    $pythonExe = Join-Path $backendDir ".venv\Scripts\python.exe"
    $canonicalEnvPath = Join-Path $repoRoot ".env"
    $backendEnvPath = Join-Path $backendDir ".env"
    $rootLegacyEnvPath = Join-Path $repoRoot ".env.dev"
    $backendLegacyEnvPath = Join-Path $backendDir ".env.dev"
    $envExamplePath = Join-Path $repoRoot ".env.example"

    Import-WooferDotEnv $canonicalEnvPath
    Import-WooferDotEnv $backendEnvPath
    Import-WooferDotEnv $rootLegacyEnvPath
    Import-WooferDotEnv $backendLegacyEnvPath

    $postgresDb = if ($env:POSTGRES_DB) { $env:POSTGRES_DB } else { "woofer" }
    $postgresUser = if ($env:POSTGRES_USER) { $env:POSTGRES_USER } else { "woofer" }
    $postgresPassword = if ($env:POSTGRES_PASSWORD) { $env:POSTGRES_PASSWORD } else { "woofer" }
    $postgresHost = if ($env:POSTGRES_HOST) { $env:POSTGRES_HOST } else { "127.0.0.1" }
    $postgresPort = if ($env:POSTGRES_PORT) { $env:POSTGRES_PORT } else { "5432" }
    $postgresTestDb = if ($env:POSTGRES_TEST_DB) { $env:POSTGRES_TEST_DB } else { "test_$postgresDb" }

    return [pscustomobject]@{
        RepoRoot = $repoRoot
        BackendDir = $backendDir
        PythonExe = $pythonExe
        CanonicalEnvPath = $canonicalEnvPath
        BackendEnvPath = $backendEnvPath
        RootLegacyEnvPath = $rootLegacyEnvPath
        BackendLegacyEnvPath = $backendLegacyEnvPath
        EnvExamplePath = $envExamplePath
        PostgresDb = $postgresDb
        PostgresUser = $postgresUser
        PostgresPassword = $postgresPassword
        PostgresHost = $postgresHost
        PostgresPort = $postgresPort
        PostgresTestDb = $postgresTestDb
        BackupDir = Join-Path $backendDir "tmp\db"
    }
}

function Import-WooferDotEnv {
    param([string]$Path)

    if (-not (Test-Path -LiteralPath $Path)) {
        return
    }

    foreach ($rawLine in Get-Content -LiteralPath $Path) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
            continue
        }

        $parts = $line -split "=", 2
        $key = $parts[0].Trim()
        $value = $parts[1]

        if (-not (Test-Path "Env:$key")) {
            Set-Item -Path "Env:$key" -Value $value
        }
    }
}

function Invoke-WooferChecked {
    param(
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory
    )

    Push-Location $WorkingDirectory
    try {
        & $FilePath @ArgumentList
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed: $FilePath $($ArgumentList -join ' ')"
        }
    }
    finally {
        Pop-Location
    }
}

function Invoke-WooferCaptured {
    param(
        [string]$FilePath,
        [string[]]$ArgumentList,
        [string]$WorkingDirectory
    )

    Push-Location $WorkingDirectory
    try {
        $output = & $FilePath @ArgumentList 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Command failed: $FilePath $($ArgumentList -join ' ')"
        }
        return @($output)
    }
    finally {
        Pop-Location
    }
}

function Assert-WooferPython {
    param([pscustomobject]$Context)

    if (-not (Test-Path -LiteralPath $Context.PythonExe)) {
        throw "Backend virtualenv python not found at $($Context.PythonExe)"
    }
}

function Ensure-WooferPostgresReady {
    param([pscustomobject]$Context)

    Write-Host "Starting local postgres service..."
    Invoke-WooferChecked -FilePath "docker" -ArgumentList @("compose", "up", "-d", "postgres") -WorkingDirectory $Context.RepoRoot

    Write-Host "Waiting for postgres to accept local connections..."
    $ready = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        try {
            Invoke-WooferChecked -FilePath "docker" -ArgumentList @(
                "compose", "exec", "-T", "postgres",
                "psql", "-U", $Context.PostgresUser, "-d", $Context.PostgresDb, "-Atqc", "select 1"
            ) -WorkingDirectory $Context.RepoRoot
            $ready = $true
            break
        }
        catch {
            Start-Sleep -Seconds 2
        }
    }

    if (-not $ready) {
        throw "Postgres did not become ready in time."
    }
}

function Get-WooferPostgresContainerId {
    param([pscustomobject]$Context)

    Push-Location $Context.RepoRoot
    try {
        $id = (& docker compose ps -q postgres).Trim()
        if (-not $id) {
            throw "Could not resolve the postgres container id."
        }
        return $id
    }
    finally {
        Pop-Location
    }
}

function Get-WooferPostgresServiceStatus {
    param([pscustomobject]$Context)

    Push-Location $Context.RepoRoot
    try {
        $containerId = (& docker compose ps -q postgres).Trim()
        if (-not $containerId) {
            return [pscustomobject]@{
                IsRunning = $false
                ContainerId = ""
                Status = "not_created"
                Health = "unknown"
            }
        }

        $status = (& docker inspect -f "{{.State.Status}}" $containerId).Trim()
        $health = (& docker inspect -f "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}" $containerId).Trim()

        return [pscustomobject]@{
            IsRunning = $status -eq "running"
            ContainerId = $containerId
            Status = $status
            Health = $health
        }
    }
    finally {
        Pop-Location
    }
}

function Invoke-WooferHostDbCheck {
    param([pscustomobject]$Context)

    $verifyScript = @'
import os
import psycopg

conn = psycopg.connect(
    dbname=os.environ.get("POSTGRES_DB", "woofer"),
    user=os.environ.get("POSTGRES_USER", "woofer"),
    password=os.environ.get("POSTGRES_PASSWORD", "woofer"),
    host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
    port=os.environ.get("POSTGRES_PORT", "5432"),
)
cur = conn.cursor()
cur.execute("select current_user, current_database()")
cur.fetchone()
conn.close()
'@
    $verifyScript | & $Context.PythonExe -
    if ($LASTEXITCODE -ne 0) {
        throw "Host-side database verification failed."
    }
}

function New-WooferBackupPath {
    param(
        [pscustomobject]$Context,
        [string]$Label = "manual"
    )

    New-Item -ItemType Directory -Force -Path $Context.BackupDir | Out-Null
    $safeLabel = if ($Label) { $Label } else { "manual" }
    $safeLabel = ($safeLabel -replace '[^A-Za-z0-9_-]', '_').Trim('_')
    if (-not $safeLabel) {
        $safeLabel = "manual"
    }
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $fileName = "{0}_{1}_{2}.dump" -f $Context.PostgresDb, $safeLabel, $timestamp
    return Join-Path $Context.BackupDir $fileName
}

function New-WooferHexSecret {
    param([int]$Bytes = 32)

    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $buffer = New-Object byte[] $Bytes
        $rng.GetBytes($buffer)
        return ([System.BitConverter]::ToString($buffer)).Replace("-", "").ToLower()
    }
    finally {
        $rng.Dispose()
    }
}

function Get-WooferEnvFileValues {
    param([string]$Path)

    $values = [ordered]@{}
    if (-not (Test-Path -LiteralPath $Path)) {
        return $values
    }

    foreach ($rawLine in Get-Content -LiteralPath $Path) {
        $line = $rawLine.Trim()
        if (-not $line -or $line.StartsWith("#") -or -not $line.Contains("=")) {
            continue
        }

        $parts = $line -split "=", 2
        $key = $parts[0].Trim()
        $value = $parts[1]
        $values[$key] = $value
    }

    return $values
}

function Test-WooferPlaceholderValue {
    param([string]$Value)

    if (-not $Value) {
        return $false
    }

    $normalized = $Value.Trim().ToLower()
    return $normalized -in @(
        "replace-with-your-local-db-password",
        "replace-with-a-long-random-dev-secret",
        "replace-with-your-rescuegroups-api-key",
        "changeme"
    )
}

function Test-WooferWeakSecret {
    param(
        [string]$Value,
        [string]$Kind = "generic"
    )

    if (-not $Value) {
        return $true
    }

    if (Test-WooferPlaceholderValue -Value $Value) {
        return $true
    }

    $normalized = $Value.Trim().ToLower()
    switch ($Kind) {
        "db_password" {
            if ($normalized -in @("woofer", "postgres", "password", "devpassword", "localdev")) {
                return $true
            }
            return $Value.Length -lt 24
        }
        "django_secret" {
            if ($normalized -in @("dev-insecure-secret-key", "secret", "changeme")) {
                return $true
            }
            return $Value.Length -lt 40
        }
        default {
            return $Value.Length -lt 16
        }
    }
}

function Set-WooferEnvValueInFile {
    param(
        [string]$Path,
        [string]$Key,
        [string]$Value
    )

    $lines = @()
    if (Test-Path -LiteralPath $Path) {
        $lines = Get-Content -LiteralPath $Path
    }

    $updated = $false
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i] -match "^\s*$([regex]::Escape($Key))=") {
            $lines[$i] = "$Key=$Value"
            $updated = $true
            break
        }
    }

    if (-not $updated) {
        $lines += "$Key=$Value"
    }

    $parent = Split-Path -Parent $Path
    if ($parent) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }

    Set-Content -LiteralPath $Path -Value $lines -Encoding utf8
}
