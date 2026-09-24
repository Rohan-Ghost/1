# Day 6 — CodeBuild IAM fix, mobile projects, rehydrate all live tenants, Razorpay readiness.
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }),
    [switch]$SkipRehydrate,
    [switch]$SkipMobileSetup,
    [switch]$TriggerFitnessApk
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Py = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
if (-not (Test-Path $Py)) { $Py = "python" }

$env:AWS_PROFILE = $Profile
Set-Location $Root

Write-Host "=== Day 6: CodeBuild IAM + mobile projects ===" -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "setup-sf2-distributed-codebuild-iam.ps1") -Profile $Profile
if (-not $SkipMobileSetup) {
    & (Join-Path $PSScriptRoot "setup-mobile-codebuild.ps1") -Profile $Profile
    & (Join-Path $PSScriptRoot "setup-mobile-android-release-codebuild.ps1") -Profile $Profile
    aws s3 cp (Join-Path $Root "infra\codebuild\mobile-expo-android-buildspec.yml") "s3://zappora-previews-prod-sf1/codebuild/mobile/mobile-expo-android-buildspec.yml" --profile $Profile --region us-east-1 | Out-Null
}

Write-Host "=== Razorpay live readiness ===" -ForegroundColor Cyan
& $Py (Join-Path $PSScriptRoot "razorpay-live-readiness.py")

if (-not $SkipRehydrate) {
    Write-Host "=== Rehydrate all live tenants (runtime v20 + feed) ===" -ForegroundColor Cyan
    & $Py (Join-Path $PSScriptRoot "rehydrate-live-tenants.py") --no-amplify
}

if ($TriggerFitnessApk) {
    Write-Host "=== Trigger Android release APK (fitness demo) ===" -ForegroundColor Cyan
    & $Py (Join-Path $PSScriptRoot "trigger-demo-android-release.py") --tenant-id tenant_zappora_demo_fitness
}

Write-Host "Day 6 script finished." -ForegroundColor Green
