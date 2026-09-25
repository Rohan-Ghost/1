# Publish sf1-preview-pipeline.asl.json to sf1-zappora-preview-pipeline-final
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$MachineName = "sf1-zappora-preview-pipeline-final"
$Root = Split-Path -Parent $PSScriptRoot
$Definition = Join-Path $Root "infra\step-functions\sf1-preview-pipeline.asl.json"

if (-not (Test-Path $Definition)) {
    throw "Missing definition: $Definition"
}

$arn = "arn:aws:states:${Region}:386441242657:stateMachine:${MachineName}"
Write-Host "Updating state machine $MachineName ..."
aws stepfunctions update-state-machine `
    --state-machine-arn $arn `
    --definition "file://$Definition" `
    --region $Region `
    --profile $Profile | Out-Null

Write-Host "Done. SF1 preview pipeline definition published."
