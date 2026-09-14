# Master Phase A/B/C execution runner — production-grade gate sequence.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\run-phase-execution.ps1 [-Phase A|B|C|All]

param(
    [ValidateSet("A", "B", "C", "All")]
    [string]$Phase = "All",
    [string]$LiveTenantId = ""
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$env:AWS_PROFILE = $Profile

Write-Host "Zappora Phase Execution — Phase $Phase" -ForegroundColor Cyan
Write-Host "Account 386441242657 · Region us-east-1`n" -ForegroundColor Gray

if ($Phase -in @("A", "All")) {
    Write-Host ">>> PHASE A (Weeks 1–8): Prove L2 → L3" -ForegroundColor Magenta
    if ($LiveTenantId) {
        & (Join-Path $PSScriptRoot "golden-path-matrix.ps1") -LiveTenantId $LiveTenantId
    } else {
        & (Join-Path $PSScriptRoot "golden-path-matrix.ps1")
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & (Join-Path $PSScriptRoot "sync-production-runtime-s3.ps1")
    & (Join-Path $PSScriptRoot "setup-slo-30day-watch.ps1")
    & (Join-Path $PSScriptRoot "redeploy-vertical-tenants.ps1") -Vertical food -Count 2
    & (Join-Path $PSScriptRoot "redeploy-vertical-tenants.ps1") -Vertical retail -Count 1
    & (Join-Path $PSScriptRoot "run-l3-exit-gate.ps1")
    if ($LASTEXITCODE -ne 0) { Write-Warning "L3 gate has failures — complete manual checklist in config/golden-path-pilot.json" }
}

if ($Phase -in @("B", "All")) {
    Write-Host "`n>>> PHASE B (Weeks 9–16): Vertical L3 parity" -ForegroundColor Magenta
    $Python = "python"
    if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
        $Python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
    }
    Set-Location (Split-Path -Parent $PSScriptRoot)
    & $Python -m pytest tests/test_vertical_nav_parity.py tests/test_domain_packs_nav.py -q --tb=line
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "  PASS: Vertical nav parity tests" -ForegroundColor Green
    Write-Host "  Manual: Complete docs/ZAPPORA_QA_MATRIX.csv for all 8 verticals × Web/Android/iOS" -ForegroundColor Yellow
    Write-Host "  Reference: docs/MOBILE_POSITIONING.md" -ForegroundColor Gray
}

if ($Phase -in @("C", "All")) {
    Write-Host "`n>>> PHASE C (Weeks 17–26+): Platform L3 → L4" -ForegroundColor Magenta
    & (Join-Path $PSScriptRoot "setup-production-integrations.ps1")
    $Python = "python"
    if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
        $Python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
    }
    Set-Location (Split-Path -Parent $PSScriptRoot)
    & $Python scripts/ai-deploy-quality-eval.py --golden
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "  Set SF2_REQUIRE_LIVE_RAZORPAY=true when moving Growth/Scale to live Razorpay" -ForegroundColor Yellow
    Write-Host "  Enterprise track: docs/SCALE_TIER_HONEST_POSITIONING.md" -ForegroundColor Gray
}

Write-Host "`nPhase $Phase execution complete." -ForegroundColor Green
