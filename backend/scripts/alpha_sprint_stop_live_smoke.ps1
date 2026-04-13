$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$backendDir = Join-Path $repoRoot "backend"
$pidFile = Join-Path $backendDir "tmp\smoke\alpha_sprint_live_smoke.processes.json"

if (-not (Test-Path $pidFile)) {
    Write-Host "No recorded alpha sprint live smoke processes found."
    exit 0
}

try {
    $record = Get-Content $pidFile -Raw | ConvertFrom-Json
} catch {
    Remove-Item $pidFile -ErrorAction SilentlyContinue
    throw "Could not parse $pidFile"
}

foreach ($name in @("backend", "web")) {
    $pidValue = $record.$name.pid
    if ($pidValue) {
        Stop-Process -Id $pidValue -ErrorAction SilentlyContinue
        Write-Host "Stopped $name pid=$pidValue"
    }
}

Remove-Item $pidFile -ErrorAction SilentlyContinue
Write-Host "Alpha sprint live smoke servers stopped."
