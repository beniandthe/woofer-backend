$ErrorActionPreference = "Stop"

$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$script:BackendDir = Join-Path $script:RepoRoot "backend"
$script:WebDir = Join-Path $script:RepoRoot "web"
$script:StateDir = Join-Path $script:BackendDir "tmp\smoke"
$script:PidFile = Join-Path $script:StateDir "local_stack.processes.json"

New-Item -ItemType Directory -Path $script:StateDir -Force | Out-Null

function Get-LocalStackPaths {
    return @{
        repo_root = $script:RepoRoot
        backend_dir = $script:BackendDir
        web_dir = $script:WebDir
        state_dir = $script:StateDir
        pid_file = $script:PidFile
        backend_python = Join-Path $script:BackendDir ".venv\Scripts\python.exe"
        web_python = Join-Path $script:WebDir ".venv\Scripts\python.exe"
    }
}

function Get-HttpStatus {
    param(
        [string]$Url,
        [hashtable]$Headers = @{}
    )

    $args = @("-s", "-o", "NUL", "-w", "%{http_code}")
    foreach ($key in $Headers.Keys) {
        $args += @("-H", ("{0}: {1}" -f $key, $Headers[$key]))
    }
    $args += $Url

    $status = & curl.exe @args
    if (-not $status) {
        return 0
    }

    $trimmed = $status.Trim()
    if ($trimmed -match "^\d+$") {
        return [int]$trimmed
    }

    return 0
}

function Get-UrlResponse {
    param(
        [string]$Url,
        [hashtable]$Headers = @{},
        [string]$CookieJar = ""
    )

    $args = @("-s", "-L", "-w", "`nHTTP_STATUS:%{http_code}`n")
    foreach ($key in $Headers.Keys) {
        $args += @("-H", ("{0}: {1}" -f $key, $Headers[$key]))
    }
    if ($CookieJar) {
        $args += @("-b", $CookieJar, "-c", $CookieJar)
    }
    $args += $Url

    $raw = & curl.exe @args
    $statusLine = (($raw -split "`n") | Where-Object { $_ -like "HTTP_STATUS:*" } | Select-Object -Last 1)
    $body = (($raw -split "`n") | Where-Object { $_ -notlike "HTTP_STATUS:*" }) -join "`n"
    $status = ($statusLine -replace "HTTP_STATUS:", "").Trim()

    return @{
        status = if ($status -match "^\d+$") { [int]$status } else { 0 }
        body = $body
    }
}

function Wait-ForHttpStatus {
    param(
        [string]$Url,
        [hashtable]$Headers = @{},
        [int]$MaxAttempts = 40,
        [int]$DelaySeconds = 1
    )

    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        $status = Get-HttpStatus -Url $Url -Headers $Headers
        if ($status -ge 200 -and $status -lt 500) {
            return $status
        }
        Start-Sleep -Seconds $DelaySeconds
    }

    throw "Timed out waiting for $Url"
}

function Stop-RecordedLocalStack {
    param([string]$Path = $script:PidFile)

    if (-not (Test-Path $Path)) {
        return
    }

    try {
        $record = Get-Content $Path -Raw | ConvertFrom-Json
    } catch {
        Remove-Item $Path -ErrorAction SilentlyContinue
        return
    }

    foreach ($name in @("backend", "web")) {
        $pidValue = $record.$name.pid
        if ($pidValue) {
            Stop-Process -Id $pidValue -ErrorAction SilentlyContinue
        }
    }

    Remove-Item $Path -ErrorAction SilentlyContinue
}

function Start-LocalAppServer {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$PythonPath,
        [string]$HealthUrl,
        [int]$Port
    )

    if (-not (Test-Path $PythonPath)) {
        throw "$Name interpreter not found at $PythonPath"
    }

    $existingStatus = Get-HttpStatus -Url $HealthUrl
    if ($existingStatus -ge 200 -and $existingStatus -lt 500) {
        Write-Host "$Name already responding at $HealthUrl"
        return @{
            name = $Name
            pid = $null
            started = $false
        }
    }

    $stdout = Join-Path $script:StateDir "$Name-local-stack.out.log"
    $stderr = Join-Path $script:StateDir "$Name-local-stack.err.log"
    Remove-Item $stdout, $stderr -ErrorAction SilentlyContinue

    $process = Start-Process `
        -FilePath $PythonPath `
        -ArgumentList @("manage.py", "runserver", $Port, "--noreload") `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -PassThru

    Wait-ForHttpStatus -Url $HealthUrl | Out-Null
    Write-Host "$Name started at $HealthUrl (pid=$($process.Id))"

    return @{
        name = $Name
        pid = $process.Id
        started = $true
    }
}

function Write-LocalStackRecord {
    param(
        [hashtable]$BackendRecord,
        [hashtable]$WebRecord,
        [string]$BackendBaseUrl,
        [string]$WebBaseUrl,
        [string]$DevUser
    )

    @{
        started_at = (Get-Date).ToString("o")
        backend = $BackendRecord
        web = $WebRecord
        backend_base_url = $BackendBaseUrl
        web_base_url = $WebBaseUrl
        dev_user = $DevUser
    } | ConvertTo-Json -Depth 4 | Set-Content -Path $script:PidFile
}

function Read-LocalStackRecord {
    param([string]$Path = $script:PidFile)

    if (-not (Test-Path $Path)) {
        return $null
    }

    try {
        return Get-Content $Path -Raw | ConvertFrom-Json
    } catch {
        return $null
    }
}
