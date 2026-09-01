# Apply all production hosting fixes for zappora.co:
#   1. Amplify rewrites (/home, /login, /signup)
#   2. Amplify custom security headers (customHttp.yml)
#   3. CloudFront response headers policy (preview distributions)
# Account: 386441242657 | Region: us-east-1 | Profile: zappora

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$AppId = "d20kfrefzf4l9a",
    [switch]$SkipCloudFront
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== 1. Amplify redirects (/home, /login, /signup) ==="
& (Join-Path $PSScriptRoot "configure-amplify-home-route.ps1") -Profile $Profile -Region $Region -AppId $AppId

Write-Host "`n=== 2. Amplify custom security headers ==="
& (Join-Path $PSScriptRoot "configure-amplify-security-headers.ps1") -Profile $Profile -Region $Region -AppId $AppId
Write-Host "customHttp.yml also present at repo root for git-based deploys."

if (-not $SkipCloudFront) {
    Write-Host "`n=== 3. CloudFront response headers policy ==="
    & (Join-Path $PSScriptRoot "configure-cloudfront-security-headers.ps1") -Profile $Profile -Region $Region
}

Write-Host "`n=== DONE ==="
Write-Host "Deploy frontend: .\scripts\deploy-frontend-production.ps1"
Write-Host "Verify: curl -I https://zappora.co/home"
Write-Host "Verify: curl -I https://zappora.co/ | findstr /i strict-transport-security"
