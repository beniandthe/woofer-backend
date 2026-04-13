param(
    [int]$BackendPort = 8000,
    [int]$WebPort = 8001,
    [string]$DevUser = "",
    [switch]$KeepRunning
)

$ErrorActionPreference = "Stop"

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$backendDir = Join-Path $repoRoot "backend"
$webDir = Join-Path $repoRoot "web"
$stateDir = Join-Path $backendDir "tmp\smoke"
$pidFile = Join-Path $stateDir "alpha_sprint_live_smoke.processes.json"

New-Item -ItemType Directory -Path $stateDir -Force | Out-Null

$backendPython = Join-Path $backendDir ".venv\Scripts\python.exe"
$webPython = Join-Path $webDir ".venv\Scripts\python.exe"

if (-not (Test-Path $backendPython)) {
    throw "Backend interpreter not found at $backendPython"
}

if (-not (Test-Path $webPython)) {
    throw "Web interpreter not found at $webPython"
}

$backendBaseUrl = "http://127.0.0.1:$BackendPort"
$webBaseUrl = "http://127.0.0.1:$WebPort"
$resolvedDevUser = if ([string]::IsNullOrWhiteSpace($DevUser)) {
    "web_smoke_{0}" -f (Get-Date -Format "yyyyMMdd_HHmmss")
} else {
    $DevUser
}
$previousDevUserEnv = $env:WOOFER_DEV_USER


function Stop-RecordedProcesses {
    param([string]$Path)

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


function Wait-ForUrl {
    param(
        [string]$Url,
        [hashtable]$Headers = @{},
        [int]$MaxAttempts = 40,
        [int]$DelaySeconds = 1
    )

    for ($attempt = 1; $attempt -le $MaxAttempts; $attempt++) {
        try {
            $response = Invoke-WebRequest -Uri $Url -Headers $Headers -TimeoutSec 5
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
                return $response
            }
        } catch {
        }

        Start-Sleep -Seconds $DelaySeconds
    }

    throw "Timed out waiting for $Url"
}


function Try-Request {
    param(
        [string]$Url,
        [hashtable]$Headers = @{}
    )

    try {
        return Invoke-WebRequest -Uri $Url -Headers $Headers -TimeoutSec 3
    } catch {
        return $null
    }
}


function Start-AppServer {
    param(
        [string]$Name,
        [string]$WorkingDirectory,
        [string]$PythonPath,
        [string]$HealthUrl,
        [int]$Port
    )

    $existing = Try-Request -Url $HealthUrl
    if ($existing) {
        Write-Host "$Name already responding at $HealthUrl"
        return @{
            name = $Name
            pid = $null
            started = $false
        }
    }

    $stdout = Join-Path $stateDir "$Name-live-smoke.out.log"
    $stderr = Join-Path $stateDir "$Name-live-smoke.err.log"
    Remove-Item $stdout, $stderr -ErrorAction SilentlyContinue

    $process = Start-Process `
        -FilePath $PythonPath `
        -ArgumentList @("manage.py", "runserver", $Port, "--noreload") `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -PassThru

    Wait-ForUrl -Url $HealthUrl | Out-Null
    Write-Host "$Name started at $HealthUrl (pid=$($process.Id))"

    return @{
        name = $Name
        pid = $process.Id
        started = $true
    }
}


function Stop-AppServer {
    param($Record)

    if ($null -ne $Record -and $Record.started -and $Record.pid) {
        Stop-Process -Id $Record.pid -ErrorAction SilentlyContinue
    }
}


Stop-RecordedProcesses -Path $pidFile

$backendRecord = $null
$webRecord = $null

try {
    $env:WOOFER_DEV_USER = $resolvedDevUser

    $backendRecord = Start-AppServer `
        -Name "backend" `
        -WorkingDirectory $backendDir `
        -PythonPath $backendPython `
        -HealthUrl "$backendBaseUrl/api/health" `
        -Port $BackendPort

    $webRecord = Start-AppServer `
        -Name "web" `
        -WorkingDirectory $webDir `
        -PythonPath $webPython `
        -HealthUrl "$webBaseUrl/" `
        -Port $WebPort

    $backendHeaders = @{
        "Accept" = "application/json"
        "X-Woofer-Dev-User" = $resolvedDevUser
    }

    $health = Invoke-RestMethod -Uri "$backendBaseUrl/api/health" -TimeoutSec 5
    if ($health.data.status -ne "ok") {
        throw "Backend health check did not return status=ok"
    }

    $profileResponse = Invoke-WebRequest -Uri "$backendBaseUrl/api/v1/profile" -Headers $backendHeaders -TimeoutSec 10
    if ($profileResponse.StatusCode -ne 200) {
        throw "Profile endpoint returned HTTP $($profileResponse.StatusCode)"
    }

    $feed = Invoke-RestMethod -Uri "$backendBaseUrl/api/v1/pets?limit=4" -Headers $backendHeaders -TimeoutSec 10
    if (-not $feed.ok) {
        throw "Feed envelope returned ok=false"
    }
    if (-not $feed.data.items -or $feed.data.items.Count -lt 4) {
        throw "Feed returned fewer than four pets for smoke coverage"
    }
    $galleryFeed = Invoke-RestMethod -Uri "$backendBaseUrl/api/v1/pets?limit=12" -Headers $backendHeaders -TimeoutSec 10
    if (-not $galleryFeed.ok) {
        throw "Gallery feed envelope returned ok=false"
    }
    $newestFeed = Invoke-RestMethod -Uri "$backendBaseUrl/api/v1/pets?limit=4&mode=newest" -Headers $backendHeaders -TimeoutSec 10
    if (-not $newestFeed.ok -or $newestFeed.data.mode -ne "newest") {
        throw "Feed newest mode did not return the expected mode payload"
    }

    & (Join-Path $PSScriptRoot "smoke_apply_loop.ps1") -BaseUrl $backendBaseUrl -DevUser $resolvedDevUser

    $comparePetIdA = [string]$feed.data.items[1].pet_id
    $comparePetIdB = [string]$feed.data.items[2].pet_id
    $passPetId = [string]$feed.data.items[3].pet_id

    foreach ($comparePetId in @($comparePetIdA, $comparePetIdB)) {
        $interest = Invoke-RestMethod `
            -Method Post `
            -Uri "$backendBaseUrl/api/v1/pets/$comparePetId/interest" `
            -Headers $backendHeaders `
            -ContentType "application/json" `
            -Body "{}" `
            -TimeoutSec 10
        if (-not $interest.ok) {
            throw "Interest flow failed for compare smoke pet $comparePetId"
        }
    }

    $compareApi = Invoke-RestMethod `
        -Uri "$backendBaseUrl/api/v1/pets/compare?pet_id=$comparePetIdA&pet_id=$comparePetIdB" `
        -Headers $backendHeaders `
        -TimeoutSec 10
    if (-not $compareApi.ok -or $compareApi.data.count -ne 2) {
        throw "Compare API smoke did not return two pets"
    }

    $passPayload = '{"reason_code":"NOT_RIGHT_NOW"}'
    $passResponse = Invoke-RestMethod `
        -Method Post `
        -Uri "$backendBaseUrl/api/v1/pets/$passPetId/pass" `
        -Headers $backendHeaders `
        -ContentType "application/json" `
        -Body $passPayload `
        -TimeoutSec 10
    if (-not $passResponse.ok -or $passResponse.data.reason_code -ne "NOT_RIGHT_NOW") {
        throw "Pass flow smoke did not persist the expected reason"
    }

    $dashboard = Invoke-RestMethod -Uri "$backendBaseUrl/api/v1/dashboard/home" -Headers $backendHeaders -TimeoutSec 10
    if (-not $dashboard.ok) {
        throw "Home dashboard envelope returned ok=false"
    }
    if ($dashboard.data.shortlist_count -lt 2) {
        throw "Home dashboard shortlist count did not reflect smoke shortlist actions"
    }
    if ($dashboard.data.application_summary.total -lt 1) {
        throw "Home dashboard did not reflect the tracked application flow"
    }
    if (-not ($dashboard.data.alerts | Where-Object { $_.kind -eq "likes" })) {
        throw "Home dashboard did not return the likes resume alert"
    }

    $listingReview = Invoke-RestMethod -Uri "$backendBaseUrl/api/v1/dashboard/listing-review?publish_state=HELD" -Headers $backendHeaders -TimeoutSec 10
    if (-not $listingReview.ok) {
        throw "Listing review envelope returned ok=false"
    }
    if (-not $listingReview.data.summary) {
        throw "Listing review did not return a summary payload"
    }

    $homePage = Invoke-WebRequest -Uri "$webBaseUrl/" -TimeoutSec 10
    if ($homePage.StatusCode -ne 200) {
        throw "Web home returned HTTP $($homePage.StatusCode)"
    }
    if (
        $homePage.Content -notmatch "Woofer" `
        -or $homePage.Content -notmatch "Best Match" `
        -or $homePage.Content -notmatch "Match profile" `
        -or $homePage.Content -notmatch "Likes"
    ) {
        throw "Web home did not render the expected return-loop dashboard sections"
    }
    $newestHome = Invoke-WebRequest -Uri "$webBaseUrl/?mode=newest" -TimeoutSec 10
    if ($newestHome.StatusCode -ne 200) {
        throw "Web newest-mode home returned HTTP $($newestHome.StatusCode)"
    }

    $profilePage = Invoke-WebRequest -Uri "$webBaseUrl/profile/" -TimeoutSec 10
    if ($profilePage.StatusCode -ne 200) {
        throw "Web profile returned HTTP $($profilePage.StatusCode)"
    }
    $applicationsPage = Invoke-WebRequest -Uri "$webBaseUrl/applications/" -TimeoutSec 10
    if ($applicationsPage.StatusCode -ne 200) {
        throw "Web applications returned HTTP $($applicationsPage.StatusCode)"
    }
    $listingReviewPage = Invoke-WebRequest -Uri "$webBaseUrl/review/listings/?publish_state=HELD" -TimeoutSec 10
    if ($listingReviewPage.StatusCode -ne 200) {
        throw "Web listing review returned HTTP $($listingReviewPage.StatusCode)"
    }
    $likesPage = Invoke-WebRequest -Uri "$webBaseUrl/likes/" -TimeoutSec 10
    if ($likesPage.StatusCode -ne 200) {
        throw "Web likes returned HTTP $($likesPage.StatusCode)"
    }
    $comparePage = Invoke-WebRequest -Uri "$webBaseUrl/compare/?pet_id=$comparePetIdA&pet_id=$comparePetIdB" -TimeoutSec 10
    if ($comparePage.StatusCode -ne 200) {
        throw "Web compare returned HTTP $($comparePage.StatusCode)"
    }
    $passPage = Invoke-WebRequest -Uri "$webBaseUrl/pets/$passPetId/pass/?next=%2F" -TimeoutSec 10
    if ($passPage.StatusCode -ne 200) {
        throw "Web pass page returned HTTP $($passPage.StatusCode)"
    }

    $galleryCandidate = @($galleryFeed.data.items | Where-Object { $_.photos -and $_.photos.Count -gt 1 }) | Select-Object -First 1
    $firstPetId = if ($galleryCandidate) { [string]$galleryCandidate.pet_id } else { [string]$feed.data.items[0].pet_id }
    $petDetail = Invoke-WebRequest -Uri "$webBaseUrl/pets/$firstPetId/" -TimeoutSec 10
    if ($petDetail.StatusCode -ne 200) {
        throw "Web pet detail returned HTTP $($petDetail.StatusCode)"
    }
    if ($galleryCandidate) {
        if (
            $petDetail.Content -notmatch "data-gallery" `
            -or $petDetail.Content -notmatch "Open larger photo view" `
            -or $petDetail.Content -notmatch "Photo 1 of"
        ) {
            throw "Web pet detail did not render the expected multi-photo gallery controls"
        }
    }

    $webApplySession = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    $webApplyPage = Invoke-WebRequest -Uri "$webBaseUrl/pets/$comparePetIdA/apply/" -WebSession $webApplySession -TimeoutSec 10
    $applyCsrfMatch = [regex]::Match($webApplyPage.Content, 'name="csrfmiddlewaretoken" value="([^"]+)"')
    if (-not $applyCsrfMatch.Success) {
        throw "Could not extract CSRF token for web apply confirmation smoke"
    }
    $webApplyResponse = Invoke-WebRequest `
        -Method Post `
        -Uri "$webBaseUrl/pets/$comparePetIdA/apply/" `
        -WebSession $webApplySession `
        -Body @{
            csrfmiddlewaretoken = $applyCsrfMatch.Groups[1].Value
            message = "Smoke check: we have a fenced yard and flexible timing."
        } `
        -TimeoutSec 10
    if (
        $webApplyResponse.StatusCode -ne 200 `
        -or $webApplyResponse.Content -notmatch "on your tracker" `
        -or $webApplyResponse.Content -notmatch "fenced yard and flexible timing"
    ) {
        throw "Web apply confirmation did not render the expected journey content"
    }

    Write-Host ""
    Write-Host "Alpha sprint live smoke passed."
    Write-Host "Backend: $backendBaseUrl/api/health"
    Write-Host "Smoke user: $resolvedDevUser"
    Write-Host "Web home: $webBaseUrl/"
    Write-Host "Web home (newest): $webBaseUrl/?mode=newest"
    Write-Host "Web profile: $webBaseUrl/profile/"
    Write-Host "Web applications: $webBaseUrl/applications/"
    Write-Host "Web listing review: $webBaseUrl/review/listings/?publish_state=HELD"
    Write-Host "Web likes: $webBaseUrl/likes/"
    Write-Host "Web compare: $webBaseUrl/compare/?pet_id=$comparePetIdA&pet_id=$comparePetIdB"
    Write-Host "Web pass page: $webBaseUrl/pets/$passPetId/pass/?next=%2F"
    Write-Host "Web pet detail: $webBaseUrl/pets/$firstPetId/"
    Write-Host "Web apply confirmation: $webBaseUrl/pets/$comparePetIdA/apply/"

    if ($KeepRunning) {
        @{
            started_at = (Get-Date).ToString("o")
            backend = $backendRecord
            web = $webRecord
            backend_base_url = $backendBaseUrl
            web_base_url = $webBaseUrl
            dev_user = $resolvedDevUser
        } | ConvertTo-Json -Depth 4 | Set-Content -Path $pidFile

        Write-Host ""
        Write-Host "Servers are still running. Stop them with:"
        Write-Host ".\backend\scripts\alpha_sprint_stop_live_smoke.ps1"
    }
} catch {
    Stop-AppServer -Record $backendRecord
    Stop-AppServer -Record $webRecord
    throw
} finally {
    if ($null -eq $previousDevUserEnv) {
        Remove-Item Env:WOOFER_DEV_USER -ErrorAction SilentlyContinue
    } else {
        $env:WOOFER_DEV_USER = $previousDevUserEnv
    }
}

if (-not $KeepRunning) {
    Stop-AppServer -Record $backendRecord
    Stop-AppServer -Record $webRecord
    Remove-Item $pidFile -ErrorAction SilentlyContinue
}
