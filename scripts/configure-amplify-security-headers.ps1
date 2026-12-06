# Apply Amplify Hosting custom security headers via AWS CLI.
# Account: 343665659284 | Region: us-east-1 | Profile: zappora

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$AppId = "d20kfrefzf4l9a"
)

$ErrorActionPreference = "Stop"

Write-Host "Applying Amplify custom headers from customHttp.yml to app $AppId ..."
$customHttpPath = Join-Path $PSScriptRoot "..\customHttp.yml"
$customHttpPath = (Resolve-Path $customHttpPath).Path

aws amplify update-app `
    --app-id $AppId `
    --custom-headers "file://$($customHttpPath -replace '\\','/')" `
    --profile $Profile `
    --region $Region `
    --output json | Out-Null

Write-Host "Done. Security headers applied to zappora.co Amplify app."
