param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$env:AWS_PROFILE = $Profile
$env:AWS_DEFAULT_REGION = $Region

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$bodyFile = Join-Path $scriptDir "slo-dashboard-body.json"

Write-Host "Creating Zappora SLO CloudWatch dashboard..." -ForegroundColor Cyan

aws cloudwatch put-dashboard `
    --dashboard-name "Zappora-SLO-Production" `
    --dashboard-body "file://$($bodyFile -replace '\\','/')"

Write-Host "Dashboard Zappora-SLO-Production created/updated." -ForegroundColor Green
Write-Host "Open: https://${Region}.console.aws.amazon.com/cloudwatch/home?region=${Region}#dashboards:name=Zappora-SLO-Production"
