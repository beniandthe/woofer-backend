param(
    [string]$AllowedHosts = "woofer.example",
    [string]$TrustedOrigins = "https://woofer.example",
    [string]$SecretKey = "woofer-beta-release-gate-secret-1234567890-abcdef-uvwxyz",
    [switch]$IncludeDockerBuild
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repoRoot = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$backendDir = Join-Path $repoRoot "backend"
$webDir = Join-Path $repoRoot "web"
$backendPython = Join-Path $backendDir ".venv\Scripts\python.exe"
$webPython = Join-Path $webDir ".venv\Scripts\python.exe"

function Assert-PathExists {
    param(
        [string]$Path,
        [string]$Label
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        throw "$Label not found: $Path"
    }
}

function Invoke-CheckedCommand {
    param(
        [string]$WorkingDirectory,
        [string]$Label,
        [scriptblock]$Command
    )

    Write-Host ""
    Write-Host "==> $Label"

    Push-Location $WorkingDirectory
    try {
        & $Command
        if ($LASTEXITCODE -ne 0) {
            throw "$Label failed with exit code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }
}

Assert-PathExists -Path $backendPython -Label "Backend Python"
Assert-PathExists -Path $webPython -Label "Web Python"

$previousEnv = @{
    DJANGO_SECRET_KEY = $env:DJANGO_SECRET_KEY
    DJANGO_ALLOWED_HOSTS = $env:DJANGO_ALLOWED_HOSTS
    DJANGO_CSRF_TRUSTED_ORIGINS = $env:DJANGO_CSRF_TRUSTED_ORIGINS
}

try {
    $env:DJANGO_SECRET_KEY = $SecretKey
    $env:DJANGO_ALLOWED_HOSTS = $AllowedHosts
    $env:DJANGO_CSRF_TRUSTED_ORIGINS = $TrustedOrigins

    Invoke-CheckedCommand -WorkingDirectory $backendDir -Label "Backend production settings tests" -Command {
        & $backendPython manage.py test config.tests.test_prod_settings
    }

    Invoke-CheckedCommand -WorkingDirectory $webDir -Label "Web production settings tests" -Command {
        & $webPython manage.py test woofer_web.tests.test_prod_settings
    }

    Invoke-CheckedCommand -WorkingDirectory $backendDir -Label "Backend deploy check" -Command {
        & $backendPython manage.py check --deploy --settings config.settings.prod
    }

    Invoke-CheckedCommand -WorkingDirectory $webDir -Label "Web deploy check" -Command {
        & $webPython manage.py check --deploy --settings woofer_web.settings_prod
    }

    Invoke-CheckedCommand -WorkingDirectory $backendDir -Label "Backend collectstatic dry run" -Command {
        & $backendPython manage.py collectstatic --dry-run --settings config.settings.prod --noinput --verbosity 0
    }

    Invoke-CheckedCommand -WorkingDirectory $webDir -Label "Web collectstatic dry run" -Command {
        & $webPython manage.py collectstatic --dry-run --settings woofer_web.settings_prod --noinput --verbosity 0
    }

    Invoke-CheckedCommand -WorkingDirectory $repoRoot -Label "Production compose config" -Command {
        docker compose -f docker-compose.prod.yml config
    }

    if ($IncludeDockerBuild) {
        Invoke-CheckedCommand -WorkingDirectory $repoRoot -Label "Production docker build" -Command {
            docker compose -f docker-compose.prod.yml build backend web
        }
    }

    Write-Host ""
    Write-Host "Beta release gate passed."
    Write-Host "Allowed hosts: $AllowedHosts"
    Write-Host "Trusted origins: $TrustedOrigins"
}
finally {
    foreach ($key in $previousEnv.Keys) {
        $value = $previousEnv[$key]
        if ($null -eq $value) {
            Remove-Item "Env:$key" -ErrorAction SilentlyContinue
        }
        else {
            Set-Item "Env:$key" -Value $value
        }
    }
}
