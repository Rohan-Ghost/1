# Apply production environment variables to Zappora platform Lambdas.
# Account: 386441242657 | Region: us-east-1 | Profile: zappora
#
# Usage: .\scripts\setup-production-env.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "386441242657"

$LambdaNames = @(
    "Order-Creation-Lambda",
    "zappora-deploy-api",
    "sf2-hybrid-pipeline"
)

$SnsTopicName = "zappora-tenant-push-notifications"
$SnsTopicArn = "arn:aws:sns:${Region}:${AccountId}:${SnsTopicName}"

Write-Host "=== Zappora production env setup (profile: $Profile) ===" -ForegroundColor Cyan

Write-Host "`n[1/4] SNS push topic..." -ForegroundColor Yellow
aws sns create-topic --name $SnsTopicName --profile $Profile --region $Region 2>$null | Out-Null
Write-Host "  SNS topic ready: $SnsTopicArn"

Write-Host "`n[2/4] IAM SNS publish policy..." -ForegroundColor Yellow
$RoleName = "Order-Creation-Lambda-role-7imqerpa"
$PolicyName = "ZapporaSnsPushPublish"
$PolicyDoc = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["sns:Publish"],
      "Resource": "$SnsTopicArn"
    }
  ]
}
"@
$PolicyPath = Join-Path $env:TEMP "zappora-sns-policy.json"
[System.IO.File]::WriteAllText($PolicyPath, $PolicyDoc)
aws iam put-role-policy `
    --role-name $RoleName `
    --policy-name $PolicyName `
    --policy-document "file://$PolicyPath" `
    --profile $Profile 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Warning "  IAM SNS policy attach failed (may already exist or need manual fix)"
} else {
    Write-Host "  Attached inline policy $PolicyName to $RoleName"
}

Write-Host "`n[3/4] CloudWatch log groups..." -ForegroundColor Yellow
$LogGroups = @(
    @{ Name = "/zappora/compliance/audit"; Retention = 90 },
    @{ Name = "/aws/lambda/sf2-hybrid-pipeline"; Retention = 30 },
    @{ Name = "/aws/lambda/Order-Creation-Lambda"; Retention = 30 },
    @{ Name = "/aws/lambda/zappora-deploy-api"; Retention = 30 }
)
$prevEap = $ErrorActionPreference
$ErrorActionPreference = "Continue"
foreach ($lg in $LogGroups) {
    aws logs create-log-group --log-group-name $lg.Name --profile $Profile --region $Region 2>$null | Out-Null
    aws logs put-retention-policy --log-group-name $lg.Name --retention-in-days $lg.Retention --profile $Profile --region $Region 2>$null | Out-Null
    Write-Host "  $($lg.Name) retention=$($lg.Retention)d"
}
$ErrorActionPreference = $prevEap

Write-Host "`n[4/4] Lambda environment variables..." -ForegroundColor Yellow

$ProductionVars = @{
    SF2_QUALITY_GATE_STRICT = "true"
    ZAPPORA_PRODUCTION_AUTH = "true"
    SF2_COMPLIANCE_AUDIT = "true"
    SNS_PUSH_TOPIC_ARN = $SnsTopicArn
    ROUTE53_HOSTED_ZONE_ID = "Z03371671AGZU0W8II65W"
    ZAPPORA_PLATFORM_DOMAIN = "zappora.co"
    ZAPPORA_COMPLIANCE_LOG_GROUP = "/zappora/compliance/audit"
    SF2_BYPASS_WHATSAPP_GATE = "true"
    WHATSAPP_QUALITY_GATE_PHONE = "+918668545216"
    RAZORPAY_MODE = "test"
}

foreach ($Fn in $LambdaNames) {
    Write-Host "  Updating $Fn..." -ForegroundColor Gray
    $raw = aws lambda get-function-configuration --function-name $Fn --profile $Profile --region $Region --output json
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  Could not read $Fn - skipping"
        continue
    }
    $cfg = $raw | ConvertFrom-Json
    $env = @{}
    if ($cfg.Environment -and $cfg.Environment.Variables) {
        $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $env[$_.Name] = $_.Value }
    }
    foreach ($key in $ProductionVars.Keys) {
        $env[$key] = $ProductionVars[$key]
    }
    if (-not $env["RAZORPAY_KEY_ID"]) { $env["RAZORPAY_KEY_ID"] = "rzp_test_TJLXeQ9lhCbg0O" }

    $envObj = @{}
    $env.GetEnumerator() | ForEach-Object { $envObj[$_.Key] = $_.Value }
    $envFile = Join-Path $env:TEMP "lambda-env-$Fn.json"
    $envPayload = @{ Variables = $envObj } | ConvertTo-Json -Depth 5
    [System.IO.File]::WriteAllText($envFile, $envPayload)

    aws lambda update-function-configuration `
        --function-name $Fn `
        --environment "file://$envFile" `
        --profile $Profile `
        --region $Region | Out-Null

    if ($Fn -eq "sf2-hybrid-pipeline") {
        aws lambda update-function-configuration `
            --function-name $Fn `
            --timeout 900 `
            --memory-size 2048 `
            --profile $Profile `
            --region $Region | Out-Null
    }
    Write-Host "  $Fn updated"
}

Write-Host "`n=== Production env applied ===" -ForegroundColor Green
Write-Host "NOT set by design: SF2_ZONE_B_IMPLEMENTED, SF2_ZONE_C_IMPLEMENTED, RAZORPAY_MODE=live"
Write-Host "Optional: WHATSAPP_ACCESS_TOKEN and WHATSAPP_PHONE_NUMBER_ID for strict WhatsApp gate"
Write-Host "Docs: docs/SF2_AWS_WELL_ARCHITECTED.md"
