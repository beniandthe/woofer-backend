param(
  [string]$BaseUrl = "http://127.0.0.1:8000",
  [string]$DevUser = "web_smoke_user"
)

Write-Host "Smoke: GET /api/v1/pets?limit=3"

$feedRaw = curl.exe -s -w "`nHTTP_STATUS:%{http_code}`n" `
  -H "X-Woofer-Dev-User: $DevUser" `
  -H "Accept: application/json" `
  "$BaseUrl/api/v1/pets?limit=3"

$feedHttp = (($feedRaw -split "`n") | Where-Object { $_ -like "HTTP_STATUS:*" } | Select-Object -Last 1) -replace "HTTP_STATUS:", ""
$feedBody = (($feedRaw -split "`n") | Where-Object { $_ -notlike "HTTP_STATUS:*" }) -join "`n"

if ($feedHttp.Trim() -ne "200") {
  Write-Host "HTTP/1.1 $($feedHttp.Trim()) (feed)"
  Write-Host $feedBody
  throw "Feed HTTP $feedHttp"
}

$pets = $feedBody | ConvertFrom-Json
if (-not $pets.ok) {
  Write-Host $feedBody
  throw "Feed not ok"
}
if ($pets.data.items.Count -lt 1) { throw "No pets returned" }

$petId = $pets.data.items[0].pet_id
Write-Host "Using pet_id=$petId"
Write-Host ""

Write-Host "Smoke: POST /api/v1/pets/$petId/apply expects verification gate"
$applyUrl = "$BaseUrl/api/v1/pets/$petId/apply"

$tmpJson = Join-Path $env:TEMP "woofer_apply_body.json"
[System.IO.File]::WriteAllText($tmpJson, '{"message":"Smoke check application.","payload":{}}', (New-Object System.Text.UTF8Encoding($false)))

$applyRaw = curl.exe -s -w "`nHTTP_STATUS:%{http_code}`n" `
  -H "X-Woofer-Dev-User: $DevUser" `
  -H "Accept: application/json" `
  -H "Content-Type: application/json" `
  --data-binary "@$tmpJson" `
  "$applyUrl"

Remove-Item $tmpJson -ErrorAction SilentlyContinue

$applyHttp = (($applyRaw -split "`n") | Where-Object { $_ -like "HTTP_STATUS:*" } | Select-Object -Last 1) -replace "HTTP_STATUS:", ""
$applyBody = (($applyRaw -split "`n") | Where-Object { $_ -notlike "HTTP_STATUS:*" }) -join "`n"

if ($applyHttp.Trim() -ne "400") {
  Write-Host "HTTP/1.1 $($applyHttp.Trim()) (apply gate)"
  Write-Host $applyBody
  throw "Apply gate HTTP $applyHttp"
}

$apply = $applyBody | ConvertFrom-Json
if (-not $apply.error.details.verification) {
  Write-Host $applyBody
  throw "Expected verification error details in apply gate response"
}

Write-Host "HTTP/1.1 400 Verification Required"
Write-Host ""
Write-Host "Apply gate is active:"
Write-Host " verification message = $($apply.error.details.verification)"
