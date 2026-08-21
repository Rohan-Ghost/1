# Upload frontend/preview/* to Amplify hosting (zappora.co/preview/*).
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts\deploy-preview-assets.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AppId = "d20kfrefzf4l9a"
$Branch = if ($env:ZAPPORA_AMPLIFY_BRANCH) { $env:ZAPPORA_AMPLIFY_BRANCH } else { "main" }
$Root = Split-Path -Parent $PSScriptRoot
$PreviewDir = Join-Path $Root "frontend\preview"
$Zip = Join-Path $env:TEMP "zappora-preview-assets-$(Get-Date -Format 'yyyyMMddHHmmss').zip"

if (-not (Test-Path $PreviewDir)) {
    throw "Preview directory not found: $PreviewDir"
}

Write-Host "Creating deployment package from $PreviewDir ..."
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $PreviewDir "*") -DestinationPath $Zip -Force

Write-Host "Starting Amplify deployment (app $AppId, branch $Branch) ..."
$job = aws amplify create-deployment --app-id $AppId --branch-name $Branch --region $Region --profile $Profile --output json | ConvertFrom-Json
$jobId = $job.jobId
$uploadUrl = $job.zipUploadUrl

Write-Host "Uploading to $uploadUrl ..."
curl.exe -sS -X PUT -H "Content-Type: application/zip" --data-binary "@$Zip" $uploadUrl | Out-Null

Write-Host "Starting deployment job $jobId ..."
aws amplify start-deployment --app-id $AppId --branch-name $Branch --job-id $jobId --region $Region --profile $Profile | Out-Null

Write-Host "Waiting for deployment ..."
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 5
    $status = aws amplify get-job --app-id $AppId --branch-name $Branch --job-id $jobId --region $Region --profile $Profile --output json | ConvertFrom-Json
    $step = $status.job.steps[0].status
    Write-Host "  status: $step"
    if ($step -eq "SUCCEED") {
        Write-Host "Done. Preview assets live at https://zappora.co/preview/"
        exit 0
    }
    if ($step -eq "FAILED" -or $step -eq "CANCELLED") {
        throw "Amplify deployment failed: $step"
    }
}

Write-Host "Deployment still running - check Amplify console for job $jobId"
