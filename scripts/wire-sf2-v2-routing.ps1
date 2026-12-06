# Point all SF2 triggers at sf2-production-deployment-v2 (not v1 hybrid monolith).
param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$AccountId = "343665659284"
$SfV1Arn = "arn:aws:states:${Region}:${AccountId}:stateMachine:sf2-production-deployment"
$SfV2Arn = "arn:aws:states:${Region}:${AccountId}:stateMachine:sf2-production-deployment-v2"

# zappora-sf2-sqs-consumer is the Lambda that actually starts Step Functions after payment capture.
$targets = @("Order-Creation-Lambda", "sf2-trigger", "sf2-hybrid-pipeline", "zappora-sf2-sqs-consumer")
foreach ($target in $targets) {
    try {
        $cfg = aws lambda get-function-configuration --function-name $target --region $Region --profile $Profile --output json | ConvertFrom-Json
    } catch {
        Write-Host "Skip $target (not found)" -ForegroundColor Yellow
        continue
    }
    $vars = @{}
    if ($cfg.Environment.Variables) {
        $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
    }
    $vars["SF2_PIPELINE_VERSION"] = "v2"
    $vars["PRODUCTION_STATE_MACHINE_ARN"] = $SfV2Arn
    $vars["PRODUCTION_STATE_MACHINE_ARN_V2"] = $SfV2Arn
    $vars["PRODUCTION_STATE_MACHINE_NAME"] = "sf2-production-deployment-v2"
    $vars["PRODUCTION_STATE_MACHINE_NAME_V2"] = "sf2-production-deployment-v2"
    $vars["PRODUCTION_STATE_MACHINE_NAME_V1"] = "sf2-production-deployment"
    $vars["SF2_STATE_MACHINE_ARN"] = $SfV2Arn
    $vars["SF2_STATE_MACHINE_ARN_V2"] = $SfV2Arn
    $vars["SF2_STATE_MACHINE_ARN_V1"] = $SfV1Arn
    $vars["DEPLOYMENTS_TABLE"] = "zappora-deployments"
    $vars["SF2_ARTIFACT_BUCKET"] = "zappora-tenant-artifacts-prod"
    $envPath = Join-Path $env:TEMP "sf2-v2-wire-$target.json"
    $payload = @{ FunctionName = $target; Environment = @{ Variables = $vars } }
    [System.IO.File]::WriteAllText($envPath, ($payload | ConvertTo-Json -Depth 5 -Compress))
    aws lambda update-function-configuration --cli-input-json "file://$($envPath.Replace('\','/'))" --region $Region --profile $Profile | Out-Null
    aws lambda wait function-updated --function-name $target --region $Region --profile $Profile
    Write-Host "Wired $target -> v2" -ForegroundColor Green
}

Write-Host "SF2 production routing is now sf2-production-deployment-v2" -ForegroundColor Cyan
Write-Host "v1 fallback ARN preserved as SF2_STATE_MACHINE_ARN_V1=$SfV1Arn" -ForegroundColor Gray
