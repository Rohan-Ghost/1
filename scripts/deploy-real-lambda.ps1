#!/usr/bin/env pwsh
# Deploy real backend code to zappora-platform-api Lambda
# Account: 343665659284 | Region: us-east-1
# Run from repo root: .\scripts\deploy-real-lambda.ps1

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$ZipPath = "lambda-deploy-real.zip"
)

$FunctionName = "zappora-platform-api"
$S3Bucket = "zappora-assets-343665659284"
$S3Key = "lambda-deploy/zappora-platform-api-real.zip"

Write-Host "=== Zappora Lambda Deploy ==="
Write-Host "Function : $FunctionName"
Write-Host "ZIP      : $ZipPath"
Write-Host "Account  : 343665659284"

# 1. Verify account
Write-Host "`n[1/4] Verifying AWS account..."
$identity = aws sts get-caller-identity --profile $Profile --region $Region --output json 2>&1 | ConvertFrom-Json
if ($identity.Account -ne "343665659284") {
    Write-Error "Wrong account: $($identity.Account). Expected 343665659284. Aborting."
    exit 1
}
Write-Host "Account verified: $($identity.Account)"

# 2. Upload zip to S3
Write-Host "`n[2/4] Uploading ZIP to S3..."
aws s3 cp $ZipPath "s3://$S3Bucket/$S3Key" --profile $Profile --region $Region
if ($LASTEXITCODE -ne 0) { Write-Error "S3 upload failed"; exit 1 }
Write-Host "Uploaded to s3://$S3Bucket/$S3Key"

# 3. Update Lambda code
Write-Host "`n[3/4] Updating Lambda function code..."
aws lambda update-function-code `
    --function-name $FunctionName `
    --s3-bucket $S3Bucket `
    --s3-key $S3Key `
    --profile $Profile `
    --region $Region `
    --output json
if ($LASTEXITCODE -ne 0) { Write-Error "Lambda update failed"; exit 1 }

# 4. Wait for update to complete then verify
Write-Host "`n[4/4] Waiting for update to complete..."
aws lambda wait function-updated `
    --function-name $FunctionName `
    --profile $Profile `
    --region $Region
Write-Host "Deploy complete: $FunctionName is live with real backend code."
