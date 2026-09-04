# Schedule production iOS mobile web tests on AWS Device Farm
param(
    [string]$RunName = ""
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$DfScriptDir = Join-Path $PSScriptRoot "device-farm"

if (-not $RunName) { $RunName = "zappora-prod-ios-$(Get-Date -Format 'yyyy-MM-dd_HHmmss')" }

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$projectArn = $config.deviceFarm.ios.projectArn
$devicePoolArn = $config.deviceFarm.ios.devicePoolArn
$testSpecArn = $config.deviceFarm.testSpecArn
if (-not $projectArn -or -not $devicePoolArn) {
    throw "Missing iOS config. Run scripts/setup-device-farm-production.ps1 first."
}

Write-Host "============================================================"
Write-Host "  ZAPPORA PRODUCTION iOS TEST RUN"
Write-Host "  Project: $($config.deviceFarm.ios.name)"
Write-Host "  Run:     $RunName"
Write-Host "============================================================"

$uploadArn = & (Join-Path $DfScriptDir "mobile-package.ps1") `
    -ProjectArn $projectArn `
    -PackageName "zappora-prod-ios-tests.zip" `
    -Profile $Profile -Region $Region

$run = aws devicefarm schedule-run `
    --profile $Profile --region $Region `
    --project-arn $projectArn `
    --device-pool-arn $devicePoolArn `
    --name $RunName `
    --execution-configuration "jobTimeoutMinutes=60" `
    --test "type=APPIUM_WEB_PYTHON,testSpecArn=$testSpecArn,testPackageArn=$uploadArn" `
    --output json | ConvertFrom-Json

$runArn = $run.run.arn
$projectId = $projectArn.Split(':')[-1]
$runId = $runArn.Split('/')[-1]
$console = "https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects/$projectId/runs/$runId"

Write-Host ""
Write-Host "Scheduled: $runArn"
Write-Host "Console:   $console"

@{
    platform = "ios"
    runArn = $runArn
    consoleUrl = $console
    scheduledAt = (Get-Date -Format "o")
} | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $Root "tests\devicefarm\results\latest-ios-run.json")

return $runArn
