# Phase A L3 exit gate — automated checks before starting Phase B.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\run-l3-exit-gate.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== L3 Exit Gate (Phase A → Phase B) ===" -ForegroundColor Cyan
$failures = @()

function Fail($msg) { $script:failures += $msg; Write-Host "  FAIL: $msg" -ForegroundColor Red }
function Pass($msg) { Write-Host "  PASS: $msg" -ForegroundColor Green }

# 1. Automated test suite
Set-Location $Root
& powershell -File (Join-Path $PSScriptRoot "golden-path-matrix.ps1") -SkipSlow
if ($LASTEXITCODE -ne 0) { Fail "Golden path matrix tests failed" } else { Pass "Golden path + blocked vertical tests" }

# 2. SLO dashboard exists
try {
    $dash = aws cloudwatch get-dashboard --dashboard-name "Zappora-SLO-Production" --profile $Profile --region $Region --output json 2>$null | ConvertFrom-Json
    if ($dash.DashboardBody) { Pass "CloudWatch dashboard Zappora-SLO-Production exists" }
    else { Fail "SLO dashboard missing body" }
} catch {
    Fail "SLO dashboard Zappora-SLO-Production not found — run setup-slo-dashboard.ps1"
}

# 3. Lambda strict gate env
$strict = aws lambda get-function-configuration --function-name Order-Creation-Lambda --profile $Profile --region $Region --query "Environment.Variables.SF2_QUALITY_GATE_STRICT" --output text
if ($strict -eq "true") { Pass "SF2_QUALITY_GATE_STRICT=true on Order-Creation-Lambda" }
else { Fail "SF2_QUALITY_GATE_STRICT not true on Lambda" }

# 4. Runtime JS present locally
$runtimeFiles = @(
    "frontend/runtime/production-domain-packs.js",
    "frontend/runtime/production-app-shell.js",
    "frontend/runtime/production-runtime.js"
)
foreach ($f in $runtimeFiles) {
    if (Test-Path (Join-Path $Root $f)) { Pass "Runtime file $f" }
    else { Fail "Missing $f" }
}

# 5. Blocked vertical policy files
if (Test-Path (Join-Path $Root "zappora-backend/compliance/blocked_verticals.py")) { Pass "blocked_verticals.py" }
else { Fail "blocked_verticals.py missing" }

# 6. QA matrix
if (Test-Path (Join-Path $Root "docs/ZAPPORA_QA_MATRIX.csv")) { Pass "QA matrix CSV" }
else { Fail "docs/ZAPPORA_QA_MATRIX.csv missing" }

Write-Host ""
if ($failures.Count) {
    Write-Host "L3 GATE: BLOCKED ($($failures.Count) failures)" -ForegroundColor Red
    $failures | ForEach-Object { Write-Host "  - $_" }
    exit 1
}

Write-Host "L3 GATE: AUTOMATED CHECKS PASSED" -ForegroundColor Green
Write-Host "Manual sign-off still required:" -ForegroundColor Yellow
Write-Host "  [ ] Golden customer on live Razorpay (config/golden-path-pilot.json)"
Write-Host "  [ ] Play Internal Test APK validated"
Write-Host "  [ ] 30-day SLO observation started (setup-slo-30day-watch.ps1)"
Write-Host "  [ ] Food/Retail tenants redeployed (redeploy-vertical-tenants.ps1)"
exit 0
