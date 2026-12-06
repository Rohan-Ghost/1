# EventBridge bus sf2-trigger + sf2-trigger Lambda + rule
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$BusName = "sf2-trigger"
$RuleName = "sf2-trigger-rule"
$LambdaName = "sf2-trigger"
$DlqName = "sf2-trigger-dlq"
$SfV1Arn = "arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment"
$SfV2Arn = "arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment-v2"
$SfArn = $SfV2Arn
$ApiRoleName = "Order-Creation-Lambda-role-7imqerpa"
$LambdaRoleArn = "arn:aws:iam::343665659284:role/service-role/Order-Creation-Lambda-role-7imqerpa"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"
$ScriptDir = $PSScriptRoot

Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

# Event bus (idempotent)
try {
    aws events describe-event-bus --name $BusName --region $Region --profile $Profile | Out-Null
    Write-Host "Event bus $BusName exists."
} catch {
    Write-Host "Creating event bus $BusName ..."
    aws events create-event-bus --name $BusName --region $Region --profile $Profile
}

# DLQ (idempotent)
$dlqUrl = $null
try {
    $dlqUrl = aws sqs get-queue-url --queue-name $DlqName --region $Region --profile $Profile --query QueueUrl --output text
} catch { }
if (-not $dlqUrl) {
    Write-Host "Creating DLQ $DlqName ..."
    aws sqs create-queue --queue-name $DlqName --region $Region --profile $Profile `
        --attributes VisibilityTimeout=60,MessageRetentionPeriod=1209600 | Out-Null
    $dlqUrl = aws sqs get-queue-url --queue-name $DlqName --region $Region --profile $Profile --query QueueUrl --output text
}
$dlqArn = aws sqs get-queue-attributes --queue-url $dlqUrl --attribute-names QueueArn --region $Region --profile $Profile --query Attributes.QueueArn --output text

# IAM: API Lambda can PutEvents to sf2-trigger bus
$putEventsPolicy = Join-Path $ScriptDir "sf2-trigger-putevents-policy.json"
aws iam put-role-policy --role-name $ApiRoleName --policy-name Sf2TriggerPutEvents `
    --policy-document "file://$putEventsPolicy" --profile $Profile

# Build zip
Write-Host "Building sf2-trigger Lambda package ..."
$python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}
$Package = Join-Path $Backend "package"
$Zip = Join-Path $Backend "sf2-trigger.zip"
if (-not (Test-Path (Join-Path $Package "sf2_trigger.py"))) {
    & $python -m pip install -r (Join-Path $Backend "requirements.txt") -t $Package -q
    Copy-Item -Recurse -Force (Join-Path $Backend "api"), (Join-Path $Backend "services") -Destination $Package
    Copy-Item -Force (Join-Path $Backend "index.py"), (Join-Path $Backend "sf2_trigger.py") -Destination $Package
}
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Package "*") -DestinationPath $Zip -Force

$envJson = @{
    Variables = @{
        PAYMENTS_TABLE = "zappora-payments"
        SF2_PIPELINE_VERSION = "v2"
        PRODUCTION_STATE_MACHINE_ARN = $SfV2Arn
        PRODUCTION_STATE_MACHINE_NAME = "sf2-production-deployment-v2"
        SF2_STATE_MACHINE_ARN_V2 = $SfV2Arn
        SF2_STATE_MACHINE_ARN_V1 = $SfV1Arn
        AWS_ACCOUNT_ID = $AccountId
    }
} | ConvertTo-Json -Compress
$envFile = Join-Path $env:TEMP "sf2-trigger-env.json"
$envJson | Set-Content -Encoding ascii $envFile

$Bucket = "cdk-hnb659fds-assets-343665659284-us-east-1"
$Key = "lambda/sf2-trigger-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
Write-Host "Uploading to s3://$Bucket/$Key ..."
aws s3 cp $Zip "s3://$Bucket/$Key" --profile $Profile --region $Region

$lambdaExists = $false
$lambdaCheck = aws lambda get-function --function-name $LambdaName --region $Region --profile $Profile --output text 2>&1
if ($LASTEXITCODE -eq 0) { $lambdaExists = $true }

if (-not $lambdaExists) {
    Write-Host "Creating Lambda $LambdaName ..."
    aws lambda create-function `
        --function-name $LambdaName `
        --runtime python3.10 `
        --role $LambdaRoleArn `
        --handler sf2_trigger.handler `
        --timeout 30 `
        --memory-size 256 `
        --code S3Bucket=$Bucket,S3Key=$Key `
        --environment "file://$envFile" `
        --region $Region --profile $Profile
    aws lambda wait function-active --function-name $LambdaName --region $Region --profile $Profile
} else {
    Write-Host "Updating Lambda $LambdaName ..."
    aws lambda update-function-code --function-name $LambdaName --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile
    aws lambda wait function-updated --function-name $LambdaName --region $Region --profile $Profile
    aws lambda update-function-configuration --function-name $LambdaName `
        --handler sf2_trigger.handler --environment "file://$envFile" `
        --region $Region --profile $Profile
    aws lambda wait function-updated --function-name $LambdaName --region $Region --profile $Profile
}

$SfTriggerLambdaArn = "arn:aws:lambda:us-east-1:${AccountId}:function:$LambdaName"
$ruleArn = "arn:aws:events:us-east-1:${AccountId}:rule/$BusName/$RuleName"

$patternFile = Join-Path $ScriptDir "sf2-trigger-event-pattern.json"

Write-Host "Creating rule $RuleName on bus $BusName ..."
aws events put-rule `
    --name $RuleName `
    --event-bus-name $BusName `
    --event-pattern "file://$patternFile" `
    --state ENABLED `
    --region $Region --profile $Profile

aws events put-targets `
    --rule $RuleName `
    --event-bus-name $BusName `
    --targets "Id=sf2-trigger-lambda,Arn=$SfTriggerLambdaArn,DeadLetterConfig={Arn=$dlqArn}" `
    --region $Region --profile $Profile

aws lambda add-permission `
    --function-name $LambdaName `
    --statement-id "eventbridge-sf2-trigger" `
    --action lambda:InvokeFunction `
    --principal events.amazonaws.com `
    --source-arn $ruleArn `
    --region $Region --profile $Profile 2>$null

Write-Host ""
Write-Host "sf2-trigger setup complete."
Write-Host "  Bus:    $BusName"
Write-Host "  Rule:   $RuleName"
Write-Host "  Lambda: $LambdaName"
Write-Host "  DLQ:    $DlqName"
