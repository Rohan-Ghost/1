# Run zappora.co desktop browser tests on AWS Device Farm TestGrid
param(
    [string]$Browser = "chrome",
    [string]$Platform = "windows"
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$TestDir = Join-Path $Root "tests\devicefarm"

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$projectArn = $config.deviceFarm.testGridProjectArn
if (-not $projectArn) {
    throw "Missing deviceFarm.testGridProjectArn in config/aws-production.json. Run scripts/setup-device-farm.ps1 first."
}

$env:AWS_PROFILE = $Profile
$env:AWS_REGION = $Region
$env:TESTGRID_PROJECT_ARN = $projectArn
$env:TESTGRID_BROWSER = $Browser
$env:TESTGRID_PLATFORM = $Platform
$env:ZAPPORA_BASE_URL = $config.productionUrl

Write-Host "=== Zappora Desktop Browser Tests (TestGrid) ==="
Write-Host "Project:  $projectArn"
Write-Host "Browser:  $Browser on $Platform"
Write-Host "Target:   $($config.productionUrl)"

$Python = if ($env:PYTHON) { $env:PYTHON } else { "C:\Users\paygh\AppData\Local\Python\bin\python.exe" }
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Push-Location $TestDir
try {
    & $Python -m pip install -q -r requirements.txt
    & $Python -m pytest desktop/ -v --tb=short
} finally {
    Pop-Location
}
