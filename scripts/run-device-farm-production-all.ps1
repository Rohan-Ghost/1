# Run all three production Device Farm projects: Web, Android, iOS
param(
    [switch]$SkipWeb,
    [switch]$WebOnly
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"

Write-Host "============================================================"
Write-Host "  ZAPPORA PRODUCTION DEVICE FARM - FULL SUITE"
Write-Host "  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host "============================================================"

# Ensure projects exist
& (Join-Path $PSScriptRoot "setup-device-farm-production.ps1")

$runs = @{}

if (-not $SkipWeb) {
    Write-Host "`n>>> [1/3] WEB (Desktop TestGrid)"
    & (Join-Path $PSScriptRoot "run-device-farm-web-production.ps1")
    $runs.web = @{ status = if ($LASTEXITCODE -eq 0) { "PASS" } else { "FAIL" } }
    if ($WebOnly) { exit $LASTEXITCODE }
}

Write-Host "`n>>> [2/3] ANDROID (Device Farm)"
$androidArn = & (Join-Path $PSScriptRoot "run-device-farm-android-production.ps1") -RunName "zappora-prod-android-$Timestamp"
$runs.android = @{ runArn = $androidArn }

Write-Host "`n>>> [3/3] iOS (Device Farm)"
$iosArn = & (Join-Path $PSScriptRoot "run-device-farm-ios-production.ps1") -RunName "zappora-prod-ios-$Timestamp"
$runs.ios = @{ runArn = $iosArn }

$manifest = @{
    timestamp = $Timestamp
    web = $runs.web
    android = $runs.android
    ios = $runs.ios
} | ConvertTo-Json -Depth 5

$manifestPath = Join-Path $Root "tests\devicefarm\results\prod-all-$Timestamp.json"
$manifest | Set-Content -Encoding utf8 $manifestPath

Write-Host "`n============================================================"
Write-Host "  ALL RUNS SCHEDULED"
Write-Host "  Manifest: $manifestPath"
if ($runs.android.runArn) { Write-Host "  Android: $($runs.android.runArn)" }
if ($runs.ios.runArn) { Write-Host "  iOS:     $($runs.ios.runArn)" }
Write-Host "  Mobile results ready in ~45-90 min"
Write-Host "============================================================"
