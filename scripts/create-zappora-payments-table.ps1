# Create DynamoDB table zappora-payments (account 386441242657, profile: zappora)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$TableName = "zappora-payments"

Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

$tableExists = $false
try {
    aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile --output text 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $tableExists = $true }
} catch { }

if ($tableExists) {
    Write-Host "Table $TableName already exists."
    exit 0
}

$gsiFile = Join-Path $PSScriptRoot "zappora-payments-gsi.json"

Write-Host "Creating table $TableName ..."
aws dynamodb create-table `
    --table-name $TableName `
    --billing-mode PAY_PER_REQUEST `
    --region $Region `
    --profile $Profile `
    --attribute-definitions `
        AttributeName=payment_id,AttributeType=S `
        AttributeName=razorpay_order_id,AttributeType=S `
        AttributeName=razorpay_payment_id,AttributeType=S `
    --key-schema AttributeName=payment_id,KeyType=HASH `
    --global-secondary-indexes "file://$gsiFile"

aws dynamodb wait table-exists --table-name $TableName --region $Region --profile $Profile
Write-Host "Done. Set PAYMENTS_TABLE=$TableName on Order-Creation-Lambda."
