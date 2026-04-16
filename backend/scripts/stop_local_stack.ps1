. (Join-Path $PSScriptRoot "local_stack_common.ps1")

if (-not (Test-Path (Get-LocalStackPaths).pid_file)) {
    Write-Host "No recorded local stack processes found."
    exit 0
}

try {
    $record = Read-LocalStackRecord
    if (-not $record) {
        Remove-Item (Get-LocalStackPaths).pid_file -ErrorAction SilentlyContinue
        throw "Could not parse local stack record."
    }

    foreach ($name in @("backend", "web")) {
        $pidValue = $record.$name.pid
        if ($pidValue) {
            Stop-Process -Id $pidValue -ErrorAction SilentlyContinue
            Write-Host "Stopped $name pid=$pidValue"
        }
    }

    Remove-Item (Get-LocalStackPaths).pid_file -ErrorAction SilentlyContinue
    Write-Host "Local stack stopped."
} catch {
    throw
}
