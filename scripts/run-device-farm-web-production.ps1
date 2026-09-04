# Production-grade desktop web test suite (TestGrid: Chrome, Firefox, Edge + API)
param(
    [string]$RunName = ""
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$TestDir = Join-Path $Root "tests\devicefarm"
$ResultsDir = Join-Path $TestDir "results"
$Timestamp = Get-Date -Format "yyyy-MM-dd_HHmmss"
$RunDir = Join-Path $ResultsDir "prod-web-$Timestamp"

$Python = if ($env:PYTHON) { $env:PYTHON } else { "C:\Users\paygh\AppData\Local\Python\bin\python.exe" }
if (-not (Test-Path $Python)) { $Python = "python" }

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$projectArn = $config.deviceFarm.web.testGridProjectArn
if (-not $projectArn) { $projectArn = $config.deviceFarm.testGridProjectArn }
if (-not $projectArn) { throw "Run scripts/setup-device-farm-production.ps1 first." }

New-Item -ItemType Directory -Path $RunDir -Force | Out-Null
$env:AWS_PROFILE = $Profile
$env:AWS_REGION = $Region
$env:TESTGRID_PROJECT_ARN = $projectArn
$env:ZAPPORA_BASE_URL = $config.productionUrl

Write-Host "============================================================"
Write-Host "  ZAPPORA PRODUCTION WEB (DESKTOP) TEST SUITE"
Write-Host "  Project: $($config.deviceFarm.web.name)"
Write-Host "  Target:  $($config.productionUrl)"
Write-Host "  Results: $RunDir"
Write-Host "============================================================"

Push-Location $TestDir
& $Python -m pip install -q -r requirements.txt

$allResults = @()
$totalPassed = 0
$totalFailed = 0

Write-Host "`n[Phase 1] API & Backend Health"
$apiLog = Join-Path $RunDir "01-api-health.log"
& $Python -m pytest desktop/test_05_api_health.py -v --tb=short 2>&1 | Tee-Object -FilePath $apiLog
$allResults += [PSCustomObject]@{ Phase = "API"; Browser = "N/A"; ExitCode = $LASTEXITCODE; Log = $apiLog }

$browsers = @(
    @{ Browser = "chrome"; Platform = "windows" },
    @{ Browser = "firefox"; Platform = "windows" },
    @{ Browser = "MicrosoftEdge"; Platform = "windows" }
)
$desktopTests = @(
    "desktop/test_01_homepage.py", "desktop/test_02_navigation.py", "desktop/test_03_pricing.py",
    "desktop/test_04_seo_security.py", "desktop/test_06_auth_guards.py",
    "desktop/test_07_preview_early_access.py", "desktop/test_08_forms_ui.py"
)

foreach ($b in $browsers) {
    $label = "$($b.Browser)-$($b.Platform)"
    Write-Host "`n[Phase 2] Desktop: $($b.Browser) on $($b.Platform)"
    $env:TESTGRID_BROWSER = $b.Browser
    $env:TESTGRID_PLATFORM = $b.Platform
    $log = Join-Path $RunDir "02-desktop-$label.log"
    & $Python -m pytest $desktopTests -v --tb=short --junitxml="$(Join-Path $RunDir "02-desktop-$label.xml")" 2>&1 | Tee-Object -FilePath $log
    $allResults += [PSCustomObject]@{ Phase = "Desktop"; Browser = $b.Browser; ExitCode = $LASTEXITCODE; Log = $log }
    $content = Get-Content $log -Raw -ErrorAction SilentlyContinue
    if ($content -match "(\d+) passed") { $totalPassed += [int]$Matches[1] }
    if ($content -match "(\d+) failed") { $totalFailed += [int]$Matches[1] }
    if ($content -match "(\d+) error") { $totalFailed += [int]$Matches[1] }
}

Pop-Location

$summary = @"
# Zappora Production Web Test Results
**Date:** $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
**Project:** $($config.deviceFarm.web.name)
**Target:** $($config.productionUrl)

| Phase | Browser | Status |
|-------|---------|--------|
"@
foreach ($r in $allResults) {
    $status = if ($r.ExitCode -eq 0) { "PASS" } else { "FAIL" }
    $summary += "| $($r.Phase) | $($r.Browser) | **$status** |`n"
}
$summary += "`n**Desktop tests passed:** $totalPassed | **failed:** $totalFailed`n"
$summary | Set-Content -Encoding utf8 (Join-Path $RunDir "SUMMARY.md")

Write-Host "`n============================================================"
Write-Host "  WEB SUITE COMPLETE - Passed: $totalPassed | Failed: $totalFailed"
Write-Host "  Summary: $(Join-Path $RunDir 'SUMMARY.md')"
Write-Host "============================================================"
exit $(if ($totalFailed -gt 0 -or ($allResults | Where-Object { $_.ExitCode -ne 0 }).Count -gt 0) { 1 } else { 0 })
