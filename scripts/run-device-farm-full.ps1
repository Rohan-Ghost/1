# Run full production-grade Device Farm test suite for zappora.co
param(
    [switch]$SkipMobile,
    [switch]$SkipCrossBrowser
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$TestDir = Join-Path $Root "tests\devicefarm"
$ResultsDir = Join-Path $Root "tests\devicefarm\results"
$Timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
$RunDir = Join-Path $ResultsDir $Timestamp

$Python = if ($env:PYTHON) { $env:PYTHON } else { "C:\Users\paygh\AppData\Local\Python\bin\python.exe" }
if (-not (Test-Path $Python)) { $Python = "python" }

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$projectArn = $config.deviceFarm.testGridProjectArn

New-Item -ItemType Directory -Path $RunDir -Force | Out-Null

$env:AWS_PROFILE = $Profile
$env:AWS_REGION = $Region
$env:TESTGRID_PROJECT_ARN = $projectArn
$env:ZAPPORA_BASE_URL = $config.productionUrl

Write-Host "============================================================"
Write-Host "  ZAPPORA.CO PRODUCTION DEVICE FARM TEST SUITE"
Write-Host "  $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
Write-Host "  Target: $($config.productionUrl)"
Write-Host "  Results: $RunDir"
Write-Host "============================================================"

Push-Location $TestDir
& $Python -m pip install -q -r requirements.txt

$allResults = @()
$totalPassed = 0
$totalFailed = 0
$totalSkipped = 0

# --- Phase 1: API health (no browser) ---
Write-Host "`n[Phase 1] API & Backend Health Tests"
$apiLog = Join-Path $RunDir "01-api-health.log"
& $Python -m pytest desktop/test_05_api_health.py -v --tb=short 2>&1 | Tee-Object -FilePath $apiLog
$apiExit = $LASTEXITCODE
$allResults += [PSCustomObject]@{ Phase = "API Health"; Browser = "N/A"; Platform = "N/A"; ExitCode = $apiExit; Log = $apiLog }

# --- Phase 2: Desktop cross-browser ---
$browsers = @(
    @{ Browser = "chrome";  Platform = "windows" },
    @{ Browser = "firefox"; Platform = "windows" }
)
if (-not $SkipCrossBrowser) {
    $browsers += @{ Browser = "MicrosoftEdge"; Platform = "windows" }
}

$desktopTests = @(
    "desktop/test_01_homepage.py",
    "desktop/test_02_navigation.py",
    "desktop/test_03_pricing.py",
    "desktop/test_04_seo_security.py",
    "desktop/test_06_auth_guards.py",
    "desktop/test_07_preview_early_access.py",
    "desktop/test_08_forms_ui.py"
)

foreach ($b in $browsers) {
    $label = "$($b.Browser)-$($b.Platform -replace ' ','')"
    Write-Host "`n[Phase 2] Desktop Browser Tests: $($b.Browser) on $($b.Platform)"
    $env:TESTGRID_BROWSER = $b.Browser
    $env:TESTGRID_PLATFORM = $b.Platform
    $log = Join-Path $RunDir "02-desktop-$label.log"
    $junit = Join-Path $RunDir "02-desktop-$label.xml"

    & $Python -m pytest $desktopTests -v --tb=short --junitxml=$junit 2>&1 | Tee-Object -FilePath $log
    $exit = $LASTEXITCODE
    $allResults += [PSCustomObject]@{ Phase = "Desktop"; Browser = $b.Browser; Platform = $b.Platform; ExitCode = $exit; Log = $log }

    # Parse results from log
    $logContent = Get-Content $log -Raw -ErrorAction SilentlyContinue
    if ($logContent -match "(\d+) passed") { $totalPassed += [int]$Matches[1] }
    if ($logContent -match "(\d+) failed") { $totalFailed += [int]$Matches[1] }
    if ($logContent -match "(\d+) error") { $totalFailed += [int]$Matches[1] }
    if ($logContent -match "(\d+) skipped") { $totalSkipped += [int]$Matches[1] }
}

Pop-Location

# --- Phase 3: Mobile Device Farm ---
$mobileRunArn = $null
if (-not $SkipMobile) {
    Write-Host "`n[Phase 3] Scheduling Mobile Device Farm Run..."
    $mobileLog = Join-Path $RunDir "03-mobile-schedule.log"
    $prevEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "run-device-farm-mobile.ps1") -RunName "zappora-prod-$Timestamp" *>&1 |
            Tee-Object -FilePath $mobileLog | Write-Host
        $mobileOutput = Get-Content $mobileLog -Raw -ErrorAction SilentlyContinue
        if ($mobileOutput -match "Scheduled run: (arn:aws:devicefarm[^\s]+)") {
            $mobileRunArn = $Matches[1]
            $allResults += [PSCustomObject]@{ Phase = "Mobile"; Browser = "Android+iOS"; Platform = "Device Farm"; ExitCode = 0; Log = $mobileLog }
        } else {
            Write-Host "Mobile scheduling failed - see $mobileLog"
            $allResults += [PSCustomObject]@{ Phase = "Mobile"; Browser = "Android+iOS"; Platform = "Device Farm"; ExitCode = 1; Log = $mobileLog }
        }
    } catch {
        Write-Host "Mobile scheduling failed: $_"
        $allResults += [PSCustomObject]@{ Phase = "Mobile"; Browser = "Android+iOS"; Platform = "Device Farm"; ExitCode = 1; Log = $mobileLog }
    } finally {
        $ErrorActionPreference = $prevEap
    }
}

# --- Generate summary report ---
$summaryPath = Join-Path $RunDir "SUMMARY.md"
$summary = @"
# Zappora.co Production Test Results
**Date:** $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss UTCzzz')
**Target:** $($config.productionUrl)
**Device Farm Region:** us-west-2
**Account:** 386441242657

## Test Phases

| Phase | Browser | Platform | Status |
|-------|---------|----------|--------|
"@

foreach ($r in $allResults) {
    $status = if ($r.ExitCode -eq 0) { "PASS" } else { "FAIL" }
    $summary += "| $($r.Phase) | $($r.Browser) | $($r.Platform) | **$status** |`n"
}

$summary += @"

## Desktop Test Counts (approximate)
- Passed: $totalPassed
- Failed: $totalFailed
- Skipped: $totalSkipped

## Mobile Run
"@

if ($mobileRunArn) {
    $projectId = $config.deviceFarm.mobileProjectArn.Split(':')[-1]
    $runId = $mobileRunArn.Split('/')[-1]
    $summary += "- ARN: ``$mobileRunArn```n"
    $summary += "- Console: https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects/$projectId/runs/$runId`n"
} else {
    $summary += "- Not scheduled or scheduling failed`n"
}

$summary += @"

## Log Files
All detailed logs are in: ``$RunDir``

## Test Coverage
- Homepage (hero, sections, modals, footer)
- Navigation (header, footer, pricing link)
- Pricing page (schema, Razorpay, AWS config)
- SEO & Security (HTTPS, meta, headers, mixed content)
- API Health (all pages, API gateways, CORS, config JS)
- Auth Guards (dashboard redirect, generate auth, Cognito)
- Preview & Early Access pages
- Forms & UI (inputs, color picker, accessibility)
- Mobile web (homepage, pricing, preview, auth)
"@

$summary | Set-Content -Encoding utf8 $summaryPath

Write-Host "`n============================================================"
Write-Host "  TEST SUITE COMPLETE"
Write-Host "  Summary: $summaryPath"
Write-Host "  Passed: ~$totalPassed | Failed: ~$totalFailed"
if ($mobileRunArn) {
    Write-Host "  Mobile run: $mobileRunArn"
    Write-Host "  (Mobile results take 10-20 min - check console)"
}
Write-Host "============================================================"
