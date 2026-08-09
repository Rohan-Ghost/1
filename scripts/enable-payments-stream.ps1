# Enable DynamoDB stream on zappora-payments (required for sf2-trigger-pipe).
# Run with production profile:  $env:AWS_PROFILE = "zappora"
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$TableName = "zappora-payments"
$ExpectedAccount = "386441242657"

$account = aws sts get-caller-identity --profile $Profile --query Account --output text
Write-Host "AWS account: $account"
if ($account -ne $ExpectedAccount) {
    Write-Warning "Expected production account $ExpectedAccount but using $account."
    Write-Warning "Payments and sf2 live in account $ExpectedAccount (us-east-1)."
}

$streamArn = aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile `
    --query "Table.LatestStreamArn" --output text 2>$null

if (-not $streamArn -or $streamArn -eq "None") {
    Write-Host "Enabling DynamoDB stream on $TableName ..."
    aws dynamodb update-table --table-name $TableName --region $Region --profile $Profile `
        --stream-specification StreamEnabled=true,StreamViewType=NEW_AND_OLD_IMAGES
    aws dynamodb wait table-exists --table-name $TableName --region $Region --profile $Profile
    $streamArn = aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile `
        --query "Table.LatestStreamArn" --output text
    Write-Host "Stream enabled: $streamArn"
} else {
    Write-Host "Stream already enabled: $streamArn"
}

$itemCount = aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile `
    --query "Table.ItemCount" --output text
Write-Host "Table item count (approx): $itemCount"
Write-Host ""
Write-Host "Next: run .\scripts\create-sf2-trigger-pipe.ps1 to wire stream -> sf2-trigger Lambda -> sf2"
