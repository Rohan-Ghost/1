# Golden-path matrix — automated Phase A/B quality gate runner.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\golden-path-matrix.ps1 [-LiveTenantId tenant_xxx]

param(
    [string]$LiveTenantId = "",
    [switch]$SkipSlow
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $Python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

Set-Location $Root

Write-Host "=== Phase A/B — Golden Path Matrix ===" -ForegroundColor Cyan

$testFiles = @(
    "tests/test_blocked_verticals.py",
    "tests/test_vertical_nav_parity.py",
    "tests/test_sf2_hybrid.py"
)
if (-not $SkipSlow) {
    $testFiles += "tests/test_golden_path_verticals.py"
}

& $Python -m pytest @testFiles -q --tb=line
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n=== AI deploy quality eval (golden prompts) ===" -ForegroundColor Cyan
& $Python scripts/ai-deploy-quality-eval.py --golden
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if ($LiveTenantId) {
    Write-Host "`n=== Live tenant smoke ($LiveTenantId) ===" -ForegroundColor Cyan
    $base = "https://umb7hbo965.execute-api.us-east-1.amazonaws.com/api/v1/apps/$LiveTenantId"
    foreach ($path in @("/health", "/services", "/config")) {
        try {
            $r = Invoke-WebRequest -Uri "$base$path" -UseBasicParsing -TimeoutSec 15
            Write-Host "  OK $path HTTP $($r.StatusCode)" -ForegroundColor Green
        } catch {
            Write-Host "  FAIL $path — $($_.Exception.Message)" -ForegroundColor Red
            exit 1
        }
    }
}

Write-Host "`n=== Supported verticals (8) ===" -ForegroundColor Cyan
@(
    "Beauty & Wellness", "Fitness", "Food & Beverage", "Retail",
    "Education", "Field Services", "Real Estate", "Professional Services"
) | ForEach-Object { Write-Host "  [automated] $_ — pipeline + nav parity" -ForegroundColor Green }

Write-Host "`n=== Blocked verticals ===" -ForegroundColor Yellow
@("Healthcare", "Finance", "Government", "Gaming", "Legal") | ForEach-Object {
    Write-Host "  [blocked] $_" -ForegroundColor Yellow
}

Write-Host "`nPASS: Golden path matrix" -ForegroundColor Green
Write-Host "Manual Phase A: pilot customer, Play Internal Test, 30-day SLO — see config/golden-path-pilot.json" -ForegroundColor Gray
