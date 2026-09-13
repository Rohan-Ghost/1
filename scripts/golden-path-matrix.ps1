# Golden-path matrix — smoke test deploy pipeline per vertical (local pytest).
# Usage: .\scripts\golden-path-matrix.ps1

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $Python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

Write-Host "=== Golden Path Matrix ===" -ForegroundColor Cyan
Write-Host "Running SF2 hybrid tests (includes pipeline + compliance)..." -ForegroundColor Gray

Set-Location $Root
& $Python -m pytest tests/test_sf2_hybrid.py -q --tb=line
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "`n=== Vertical matrix (manual E2E checklist) ===" -ForegroundColor Cyan
$verticals = @(
    "Fitness",
    "Beauty & Wellness",
    "Food & Beverage",
    "Retail",
    "Education",
    "Field Services",
    "Professional Services",
    "Real Estate",
    "Healthcare (Scale plan only)"
)
foreach ($v in $verticals) {
    Write-Host "  [ ] $v — prompt, preview, pay, deploy, login, legal URLs, mobile artifact" -ForegroundColor White
}
Write-Host "`nRecord results in docs/ZAPPORA_90_DAY_EXECUTION.md" -ForegroundColor Gray
