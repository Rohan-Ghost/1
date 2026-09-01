# Deploy the full static frontend to Amplify Hosting (zappora.co).
# Note: Manual zip deploy only works when the app is NOT git-connected.
# For git-connected apps, push to main and trigger an Amplify build instead.
# Account: 386441242657 | Region: us-east-1 | Profile: zappora

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$AppId = "d20kfrefzf4l9a",
    [string]$Branch = "main"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $Root "frontend"
$Zip = Join-Path $env:TEMP "zappora-frontend-$(Get-Date -Format 'yyyyMMddHHmmss').zip"

if (-not (Test-Path $FrontendDir)) {
    throw "Frontend directory not found: $FrontendDir"
}

Write-Host "Creating deployment package from $FrontendDir ..."
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $FrontendDir "*") -DestinationPath $Zip -Force

Write-Host "Starting Amplify deployment (app $AppId, branch $Branch) ..."
$job = aws amplify create-deployment `
    --app-id $AppId `
    --branch-name $Branch `
    --region $Region `
    --profile $Profile `
    --output json | ConvertFrom-Json

$jobId = $job.jobId
$uploadUrl = $job.zipUploadUrl

Write-Host "Uploading package ..."
curl.exe -sS -X PUT -H "Content-Type: application/zip" --data-binary "@$Zip" $uploadUrl | Out-Null

Write-Host "Starting deployment job $jobId ..."
aws amplify start-deployment `
    --app-id $AppId `
    --branch-name $Branch `
    --job-id $jobId `
    --region $Region `
    --profile $Profile | Out-Null

Write-Host "Waiting for deployment ..."
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 5
    $status = aws amplify get-job `
        --app-id $AppId `
        --branch-name $Branch `
        --job-id $jobId `
        --region $Region `
        --profile $Profile `
        --output json | ConvertFrom-Json
    $step = $status.job.steps[0].status
    Write-Host "  status: $step"
    if ($step -eq "SUCCEED") {
        Write-Host "Done. Frontend live at https://zappora.co/home"
        exit 0
    }
    if ($step -eq "FAILED" -or $step -eq "CANCELLED") {
        throw "Amplify deployment failed: $step"
    }
}

Write-Host "Deployment still running - check Amplify console for job $jobId"
