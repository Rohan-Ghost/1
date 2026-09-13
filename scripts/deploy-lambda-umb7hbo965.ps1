# Deploy zappora-backend to Order-Creation-Lambda (HTTP API umb7hbo965, account 386441242657).
# NOTE: Preview proxy/status routes are served by zappora-preview-api — use deploy-lambda-split.ps1 for preview fixes.
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts\deploy-lambda-umb7hbo965.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$LambdaFunctionName = if ($env:ZAPPORA_LAMBDA_NAME) { $env:ZAPPORA_LAMBDA_NAME } else { "Order-Creation-Lambda" }
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"
$Package = Join-Path $Backend "package"
$Zip = Join-Path $Backend "lambda.zip"
$Bucket = "cdk-hnb659fds-assets-386441242657-us-east-1"

Write-Host "Building Lambda package..."
$python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

& $python -m pip install -r (Join-Path $Backend "requirements.txt") -t $Package -q
$dirsToCopy = @("api", "services", "handlers", "sf2", "tenant_runtime", "compliance", "identity", "store", "provisioning", "compilers", "schema", "config")
foreach ($dir in $dirsToCopy) {
    $src = Join-Path $Backend $dir
    if (Test-Path $src) {
        Copy-Item -Recurse -Force $src -Destination $Package
    }
}
Copy-Item -Force (Join-Path $Backend "index.py"), (Join-Path $Backend "router.py"), (Join-Path $Backend "sf2_trigger.py"), (Join-Path $Backend "sf2_sqs_consumer.py") -Destination $Package

if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Package "*") -DestinationPath $Zip -Force

$Key = "lambda/zappora-unified-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
Write-Host "Uploading to s3://$Bucket/$Key ..."
aws s3 cp $Zip "s3://$Bucket/$Key" --profile $Profile --region $Region
Write-Host "Updating Lambda $LambdaFunctionName ..."
aws lambda update-function-code --function-name $LambdaFunctionName --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile
aws lambda wait function-updated --function-name $LambdaFunctionName --region $Region --profile $Profile

$SplitLambdas = @("zappora-deploy-api", "sf2-hybrid-pipeline")
foreach ($splitName in $SplitLambdas) {
    Write-Host "Updating split Lambda $splitName ..."
    aws lambda update-function-code --function-name $splitName --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile | Out-Null
    aws lambda wait function-updated --function-name $splitName --region $Region --profile $Profile
}

Write-Host "Setting production auth env on platform Lambdas ..."
$ProdEnvKeys = @{
    "ZAPPORA_PRODUCTION_AUTH" = "true"
    "SF2_QUALITY_GATE_STRICT" = "true"
}
foreach ($fnName in @($LambdaFunctionName, "zappora-deploy-api", "sf2-hybrid-pipeline")) {
    $raw = aws lambda get-function-configuration --function-name $fnName --region $Region --profile $Profile --query "Environment.Variables" --output json | ConvertFrom-Json
    $vars = @{}
    $raw.PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
    foreach ($key in $ProdEnvKeys.Keys) { $vars[$key] = $ProdEnvKeys[$key] }
    $envFile = Join-Path $env:TEMP "zappora-lambda-env-$fnName.json"
    @{ Variables = $vars } | ConvertTo-Json -Compress | Set-Content -Encoding ascii $envFile
    aws lambda update-function-configuration --function-name $fnName --region $Region --profile $Profile --environment "file://$($envFile.Replace('\','/'))" | Out-Null
    aws lambda wait function-updated --function-name $fnName --region $Region --profile $Profile
}

Write-Host "Done. API base: https://umb7hbo965.execute-api.us-east-1.amazonaws.com"
Write-Host "Webhook: https://umb7hbo965.execute-api.us-east-1.amazonaws.com/webhooks/razorpay"
