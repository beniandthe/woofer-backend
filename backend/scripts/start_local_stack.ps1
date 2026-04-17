param(
    [int]$BackendPort = 8000,
    [int]$WebPort = 8001,
    [string]$DevUser = ""
)

. (Join-Path $PSScriptRoot "local_stack_common.ps1")

$paths = Get-LocalStackPaths
$backendBaseUrl = "http://127.0.0.1:$BackendPort"
$webBaseUrl = "http://127.0.0.1:$WebPort"
$resolvedDevUser = if ([string]::IsNullOrWhiteSpace($DevUser)) {
    "web_smoke_{0}" -f (Get-Date -Format "yyyyMMdd_HHmmss")
} else {
    $DevUser
}
$previousDevUserEnv = $env:WOOFER_DEV_USER

Stop-RecordedLocalStack

$backendRecord = $null
$webRecord = $null

try {
    $env:WOOFER_DEV_USER = $resolvedDevUser

    $backendRecord = Start-LocalAppServer `
        -Name "backend" `
        -WorkingDirectory $paths.backend_dir `
        -PythonPath $paths.backend_python `
        -HealthUrl "$backendBaseUrl/api/health" `
        -Port $BackendPort

    $webRecord = Start-LocalAppServer `
        -Name "web" `
        -WorkingDirectory $paths.web_dir `
        -PythonPath $paths.web_python `
        -HealthUrl "$webBaseUrl/health/" `
        -Port $WebPort

    Write-LocalStackRecord `
        -BackendRecord $backendRecord `
        -WebRecord $webRecord `
        -BackendBaseUrl $backendBaseUrl `
        -WebBaseUrl $webBaseUrl `
        -DevUser $resolvedDevUser

    Write-Host ""
    Write-Host "Local stack is running."
    Write-Host "Backend: $backendBaseUrl/api/health"
    Write-Host "Web: $webBaseUrl/"
    Write-Host "Likes: $webBaseUrl/likes/"
    Write-Host "Applications: $webBaseUrl/applications/"
    Write-Host "Smoke user: $resolvedDevUser"
    Write-Host ""
    Write-Host "Run smoke with:"
    Write-Host ".\backend\scripts\local_stack_smoke.ps1"
    Write-Host ""
    Write-Host "Stop the stack with:"
    Write-Host ".\backend\scripts\stop_local_stack.ps1"
} catch {
    if ($backendRecord -and $backendRecord.started -and $backendRecord.pid) {
        Stop-Process -Id $backendRecord.pid -ErrorAction SilentlyContinue
    }
    if ($webRecord -and $webRecord.started -and $webRecord.pid) {
        Stop-Process -Id $webRecord.pid -ErrorAction SilentlyContinue
    }
    throw
} finally {
    if ($null -eq $previousDevUserEnv) {
        Remove-Item Env:WOOFER_DEV_USER -ErrorAction SilentlyContinue
    } else {
        $env:WOOFER_DEV_USER = $previousDevUserEnv
    }
}
