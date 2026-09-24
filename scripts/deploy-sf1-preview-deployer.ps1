# Deploy sf1-zappora-preview-deployer (finalize + S3 upload) — uses unified lambda.zip
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$FunctionName = "sf1-zappora-preview-deployer"
$Root = Split-Path -Parent $PSScriptRoot
$Zip = Join-Path $Root "zappora-backend\lambda.zip"

if (-not (Test-Path $Zip)) {
    Write-Host "Building lambda.zip via deploy-lambda-umb7hbo965.ps1 ..."
    & (Join-Path $Root "scripts\deploy-lambda-umb7hbo965.ps1")
}

Write-Host "Updating $FunctionName ..."
aws lambda update-function-code `
    --function-name $FunctionName `
    --zip-file "fileb://$Zip" `
    --region $Region `
    --profile $Profile | Out-Null

aws lambda update-function-configuration `
    --function-name $FunctionName `
    --handler "sf1.preview_deploy_handler.handler" `
    --timeout 120 `
    --memory-size 1024 `
    --region $Region `
    --profile $Profile | Out-Null

Write-Host "Done. Preview deployer: sf1.preview_deploy_handler.handler"
