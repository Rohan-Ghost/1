# Deploy zappora-backend to Order-Creation-Lambda (HTTP API umb7hbo965, account 343665659284).
# Preview routes (/generate, /preview, /status) are served by this unified Lambda via routes_preview.py
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts\deploy-lambda-umb7hbo965.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$LambdaFunctionName = if ($env:ZAPPORA_LAMBDA_NAME) { $env:ZAPPORA_LAMBDA_NAME } else { "zappora-platform-api" }
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"
$Package = Join-Path $Backend "package"
$Zip = Join-Path $Backend "lambda.zip"
$Bucket = "cdk-hnb659fds-assets-343665659284-us-east-1"

Write-Host "Building Lambda package..."
$python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

if (Test-Path $Package) { Remove-Item $Package -Recurse -Force }
New-Item -ItemType Directory -Path $Package | Out-Null

& $python -m pip install -r (Join-Path $Backend "requirements.txt") -t $Package -q
$dirsToCopy = @("api", "services", "agents", "handlers", "sf1", "sf2", "tenant_runtime", "compliance", "identity", "store", "provisioning", "compilers", "schema", "config")
foreach ($dir in $dirsToCopy) {
    $src = Join-Path $Backend $dir
    if (Test-Path $src) {
        Copy-Item -Recurse -Force $src -Destination $Package
    }
}
Copy-Item -Force (Join-Path $Backend "index.py"), (Join-Path $Backend "router.py"), (Join-Path $Backend "sf2_trigger.py"), (Join-Path $Backend "sf2_sqs_consumer.py") -Destination $Package

$configSrc = Join-Path $Root "config\plan-architecture.json"
$configDstDir = Join-Path $Package "config"
if (Test-Path $configSrc) {
    if (Test-Path $configDstDir -PathType Leaf) { Remove-Item $configDstDir -Force }
    New-Item -ItemType Directory -Path $configDstDir -Force | Out-Null
    Copy-Item -Force $configSrc -Destination (Join-Path $configDstDir "plan-architecture.json")
    Write-Host "  Bundled config/plan-architecture.json"
} else {
    Write-Warning "Missing config/plan-architecture.json - SF2 pipeline will fail at runtime"
}

if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Package "*") -DestinationPath $Zip -Force

$Key = "lambda/zappora-unified-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
Write-Host "Uploading to s3://$Bucket/$Key ..."
aws s3 cp $Zip "s3://$Bucket/$Key" --profile $Profile --region $Region
Write-Host "Updating Lambda $LambdaFunctionName ..."
aws lambda update-function-code --function-name $LambdaFunctionName --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile
aws lambda wait function-updated --function-name $LambdaFunctionName --region $Region --profile $Profile

$SplitLambdas = @("zappora-deploy-api", "sf2-hybrid-pipeline")
$ConsumerLambda = "zappora-sf2-trigger"
foreach ($splitName in $SplitLambdas) {
    Write-Host "Updating split Lambda $splitName ..."
    aws lambda update-function-code --function-name $splitName --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile | Out-Null
    aws lambda wait function-updated --function-name $splitName --region $Region --profile $Profile
}

# Update consumer Lambda handler
Write-Host "Updating consumer Lambda $ConsumerLambda handler to sf2_queue_consumer.handler ..."
aws lambda update-function-configuration --function-name $ConsumerLambda --handler sf2_queue_consumer.handler --region $Region --profile $Profile | Out-Null
aws lambda wait function-updated --function-name $ConsumerLambda --region $Region --profile $Profile

Write-Host "Setting production auth env on platform Lambdas ..."
    $ProdEnvKeys = @{
    "ZAPPORA_PRODUCTION_AUTH" = "true"
    "SF2_QUALITY_GATE_STRICT" = "true"
    "SF2_BYPASS_WHATSAPP_GATE" = "true"
    "SF2_TENANT_AMPLIFY_APP_ID" = "dwsc929pwn9h7"
    "SF2_STATE_MACHINE_ARN_V2" = "arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2"
}
$IntegrationKeys = @(
    "SES_FROM_EMAIL", "SES_REGION", "AMAZON_LOCATION_PLACE_INDEX", "LOCATION_REGION", "LOCATION_BIAS_COUNTRY",
    "GROWTH_TENANT_API_BASE_URL", "GROWTH_TENANT_API_ID", "LAUNCH_TENANT_API_BASE_URL", "LAUNCH_TENANT_API_ID",
    "SCALE_TENANT_API_BASE_URL", "SCALE_TENANT_API_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET",
    "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_QUALITY_GATE_PHONE",
    "COGNITO_USER_POOL_ID", "COGNITO_APP_CLIENT_ID", "COGNITO_REGION"
)
$sourceRaw = aws lambda get-function-configuration --function-name $LambdaFunctionName --region $Region --profile $Profile --query "Environment.Variables" --output json | ConvertFrom-Json
$sourceVars = @{}
$sourceRaw.PSObject.Properties | ForEach-Object { $sourceVars[$_.Name] = $_.Value }

foreach ($fnName in @($LambdaFunctionName, "zappora-deploy-api", "sf2-hybrid-pipeline", $ConsumerLambda)) {
    $raw = aws lambda get-function-configuration --function-name $fnName --region $Region --profile $Profile --query "Environment.Variables" --output json | ConvertFrom-Json
    $vars = @{}
    $raw.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
    foreach ($key in $ProdEnvKeys.Keys) { $vars[$key] = $ProdEnvKeys[$key] }
    if ($fnName -ne $LambdaFunctionName) {
        foreach ($key in $IntegrationKeys) {
            if ($sourceVars[$key]) { $vars[$key] = $sourceVars[$key] }
        }
    }
    $envFile = Join-Path $env:TEMP "zappora-lambda-env-$fnName.json"
    @{ Variables = $vars } | ConvertTo-Json -Compress | Set-Content -Encoding ascii $envFile
    aws lambda update-function-configuration --function-name $fnName --region $Region --profile $Profile --environment "file://$($envFile.Replace('\','/'))" | Out-Null
    aws lambda wait function-updated --function-name $fnName --region $Region --profile $Profile
}

Write-Host "Done. API base: https://umb7hbo965.execute-api.us-east-1.amazonaws.com"
Write-Host "Webhook: https://umb7hbo965.execute-api.us-east-1.amazonaws.com/webhooks/razorpay"
Write-Host ""
Write-Host "Next steps (after deploying sf2-payment-trigger.yaml):"
Write-Host "1. Get ConsumerRoleArn from template outputs:"
Write-Host "   aws cloudformation describe-stacks --stack-name zappora-sf2-payment-trigger --query 'Stacks[0].Outputs[?OutputKey==\`'ConsumerRoleArn\`'].OutputValue' --region us-east-1"
Write-Host "2. Update consumer Lambda to use the new role (replace ROLE_ARN):"
Write-Host "   aws lambda update-function-configuration --function-name $ConsumerLambda --role ROLE_ARN --region us-east-1"
