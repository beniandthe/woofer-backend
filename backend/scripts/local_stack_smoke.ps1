param(
    [string]$BackendBaseUrl = "",
    [string]$WebBaseUrl = "",
    [string]$DevUser = ""
)

. (Join-Path $PSScriptRoot "local_stack_common.ps1")

$record = Read-LocalStackRecord
if (-not $BackendBaseUrl) {
    $BackendBaseUrl = if ($record) { $record.backend_base_url } else { "http://127.0.0.1:8000" }
}
if (-not $WebBaseUrl) {
    $WebBaseUrl = if ($record) { $record.web_base_url } else { "http://127.0.0.1:8001" }
}
if (-not $DevUser) {
    $DevUser = if ($record) { $record.dev_user } else { "web_smoke_user" }
}

$backendHeaders = @{
    "Accept" = "application/json"
    "X-Woofer-Dev-User" = $DevUser
}

$health = Invoke-RestMethod -Uri "$BackendBaseUrl/api/health" -TimeoutSec 5
if ($health.data.status -ne "ok") {
    throw "Backend health check did not return status=ok"
}

$profileStatus = Get-HttpStatus -Url "$BackendBaseUrl/api/v1/profile" -Headers $backendHeaders
if ($profileStatus -ne 200) {
    throw "Profile endpoint returned HTTP $profileStatus"
}

$feed = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/pets?limit=4" -Headers $backendHeaders -TimeoutSec 10
if (-not $feed.ok) {
    throw "Feed envelope returned ok=false"
}
if (-not $feed.data.items -or $feed.data.items.Count -lt 4) {
    throw "Feed returned fewer than four pets for smoke coverage"
}
$galleryFeed = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/pets?limit=12" -Headers $backendHeaders -TimeoutSec 10
if (-not $galleryFeed.ok) {
    throw "Gallery feed envelope returned ok=false"
}
$newestFeed = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/pets?limit=4&mode=newest" -Headers $backendHeaders -TimeoutSec 10
if (-not $newestFeed.ok -or $newestFeed.data.mode -ne "newest") {
    throw "Feed newest mode did not return the expected mode payload"
}

& (Join-Path $PSScriptRoot "smoke_apply_loop.ps1") -BaseUrl $BackendBaseUrl -DevUser $DevUser

$comparePetIdA = [string]$feed.data.items[1].pet_id
$comparePetIdB = [string]$feed.data.items[2].pet_id

foreach ($comparePetId in @($comparePetIdA, $comparePetIdB)) {
    $interest = Invoke-RestMethod `
        -Method Post `
        -Uri "$BackendBaseUrl/api/v1/pets/$comparePetId/interest" `
        -Headers $backendHeaders `
        -ContentType "application/json" `
        -Body "{}" `
        -TimeoutSec 10
    if (-not $interest.ok) {
        throw "Interest flow failed for compare smoke pet $comparePetId"
    }
}

$compareApi = Invoke-RestMethod `
    -Uri "$BackendBaseUrl/api/v1/pets/compare?pet_id=$comparePetIdA&pet_id=$comparePetIdB" `
    -Headers $backendHeaders `
    -TimeoutSec 10
if (-not $compareApi.ok -or $compareApi.data.count -ne 2) {
    throw "Compare API smoke did not return two pets"
}

$dashboard = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/dashboard/home" -Headers $backendHeaders -TimeoutSec 10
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

$listingReview = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/dashboard/listing-review?publish_state=HELD" -Headers $backendHeaders -TimeoutSec 10
if (-not $listingReview.ok) {
    throw "Listing review envelope returned ok=false"
}
if (-not $listingReview.data.summary) {
    throw "Listing review did not return a summary payload"
}
$enrichmentReview = Invoke-RestMethod -Uri "$BackendBaseUrl/api/v1/dashboard/enrichment-review" -Headers $backendHeaders -TimeoutSec 10
if (-not $enrichmentReview.ok) {
    throw "Enrichment review envelope returned ok=false"
}
if (-not $enrichmentReview.data.summary) {
    throw "Enrichment review did not return a summary payload"
}

$landingPage = Get-UrlResponse -Url "$WebBaseUrl/"
if ($landingPage.status -ne 200) {
    throw "Web landing returned HTTP $($landingPage.status)"
}
if (
    $landingPage.body -notmatch "Woofer" `
    -or $landingPage.body -notmatch "Create account" `
    -or $landingPage.body -notmatch "Sign in"
) {
    throw "Web landing did not render the expected public entry sections"
}
$signupPage = Get-UrlResponse -Url "$WebBaseUrl/signup/"
if ($signupPage.status -ne 200) {
    throw "Web signup returned HTTP $($signupPage.status)"
}
if (
    $signupPage.body -notmatch "Create your account" `
    -or $signupPage.body -notmatch "Last name"
) {
    throw "Web signup did not render the expected account-creation fields"
}
$accountSetupStatus = Get-HttpStatus -Url "$WebBaseUrl/account/setup/"
if ($accountSetupStatus -ne 302) {
    throw "Web account setup gate returned HTTP $accountSetupStatus instead of redirecting to login"
}
$appHome = Get-UrlResponse -Url "$WebBaseUrl/app/"
if ($appHome.status -ne 200) {
    throw "Web app home returned HTTP $($appHome.status)"
}
if (
    $appHome.body -notmatch "Best Match" `
    -or $appHome.body -notmatch "Likes"
) {
    throw "Web app home did not render the expected app feed sections"
}
$newestHome = Get-UrlResponse -Url "$WebBaseUrl/app/?mode=newest"
if ($newestHome.status -ne 200) {
    throw "Web newest-mode app home returned HTTP $($newestHome.status)"
}

$profilePage = Get-UrlResponse -Url "$WebBaseUrl/profile/"
if ($profilePage.status -ne 200) {
    throw "Web profile returned HTTP $($profilePage.status)"
}
$applicationsPage = Get-UrlResponse -Url "$WebBaseUrl/applications/"
if ($applicationsPage.status -ne 200) {
    throw "Web applications returned HTTP $($applicationsPage.status)"
}
$listingReviewPage = Get-UrlResponse -Url "$WebBaseUrl/review/listings/?publish_state=HELD"
if ($listingReviewPage.status -ne 200) {
    throw "Web listing review returned HTTP $($listingReviewPage.status)"
}
$enrichmentReviewPage = Get-UrlResponse -Url "$WebBaseUrl/review/enrichment/"
if ($enrichmentReviewPage.status -ne 200) {
    throw "Web enrichment review returned HTTP $($enrichmentReviewPage.status)"
}
$likesPage = Get-UrlResponse -Url "$WebBaseUrl/likes/"
if ($likesPage.status -ne 200) {
    throw "Web likes returned HTTP $($likesPage.status)"
}
$comparePage = Get-UrlResponse -Url "$WebBaseUrl/compare/?pet_id=$comparePetIdA&pet_id=$comparePetIdB"
if ($comparePage.status -ne 200) {
    throw "Web compare returned HTTP $($comparePage.status)"
}

$galleryCandidate = @($galleryFeed.data.items | Where-Object { $_.photos -and $_.photos.Count -gt 1 }) | Select-Object -First 1
$firstPetId = if ($galleryCandidate) { [string]$galleryCandidate.pet_id } else { [string]$feed.data.items[0].pet_id }
$petDetail = Get-UrlResponse -Url "$WebBaseUrl/pets/$firstPetId/"
if ($petDetail.status -ne 200) {
    throw "Web pet detail returned HTTP $($petDetail.status)"
}
if ($galleryCandidate) {
    if (
        $petDetail.body -notmatch "data-gallery" `
        -or $petDetail.body -notmatch "Open larger photo view" `
        -or $petDetail.body -notmatch "Photo 1 of"
    ) {
        throw "Web pet detail did not render the expected multi-photo gallery controls"
    }
}

$cookieJar = Join-Path $env:TEMP "woofer_local_stack_smoke.cookies.txt"
Remove-Item $cookieJar -ErrorAction SilentlyContinue
$webApplyPage = Get-UrlResponse -Url "$WebBaseUrl/pets/$comparePetIdA/apply/" -CookieJar $cookieJar
if ($webApplyPage.status -ne 200) {
    throw "Web apply page returned HTTP $($webApplyPage.status)"
}
$applyCsrfMatch = [regex]::Match($webApplyPage.body, 'name="csrfmiddlewaretoken" value="([^"]+)"')
if (-not $applyCsrfMatch.Success) {
    throw "Could not extract CSRF token for web apply confirmation smoke"
}
$encodedMessage = [uri]::EscapeDataString("Smoke check: we have a fenced yard and flexible timing.")
$webApplyRaw = curl.exe -s -L -b $cookieJar -c $cookieJar -w "`nHTTP_STATUS:%{http_code}`n" `
    -d "csrfmiddlewaretoken=$($applyCsrfMatch.Groups[1].Value)&message=$encodedMessage" `
    "$WebBaseUrl/pets/$comparePetIdA/apply/"
$webApplyStatusLine = (($webApplyRaw -split "`n") | Where-Object { $_ -like "HTTP_STATUS:*" } | Select-Object -Last 1)
$webApplyBody = (($webApplyRaw -split "`n") | Where-Object { $_ -notlike "HTTP_STATUS:*" }) -join "`n"
$webApplyStatus = ($webApplyStatusLine -replace "HTTP_STATUS:", "").Trim()
if (
    $webApplyStatus -ne "200" `
    -or $webApplyBody -notmatch "on your tracker" `
    -or $webApplyBody -notmatch "fenced yard and flexible timing"
) {
    throw "Web apply confirmation did not render the expected journey content"
}
Remove-Item $cookieJar -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "Local stack smoke passed."
Write-Host "Backend: $BackendBaseUrl/api/health"
Write-Host "Smoke user: $DevUser"
Write-Host "Web landing: $WebBaseUrl/"
Write-Host "Web signup: $WebBaseUrl/signup/"
Write-Host "Web app home: $WebBaseUrl/app/"
Write-Host "Web app home (newest): $WebBaseUrl/app/?mode=newest"
Write-Host "Web profile: $WebBaseUrl/profile/"
Write-Host "Web applications: $WebBaseUrl/applications/"
Write-Host "Web listing review: $WebBaseUrl/review/listings/?publish_state=HELD"
Write-Host "Web enrichment review: $WebBaseUrl/review/enrichment/"
Write-Host "Web likes: $WebBaseUrl/likes/"
Write-Host "Web compare: $WebBaseUrl/compare/?pet_id=$comparePetIdA&pet_id=$comparePetIdB"
Write-Host "Web pet detail: $WebBaseUrl/pets/$firstPetId/"
Write-Host "Web apply confirmation: $WebBaseUrl/pets/$comparePetIdA/apply/"
