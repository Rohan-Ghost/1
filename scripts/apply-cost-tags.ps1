# Apply standard cost allocation tags to Zappora production resources
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$Root = Split-Path -Parent $PSScriptRoot
$TagsFile = Join-Path $Root "infra\tags.json"
$TagMap = Get-Content $TagsFile | ConvertFrom-Json

$TagList = @()
foreach ($prop in $TagMap.PSObject.Properties) {
    $TagList += "Key=$($prop.Name),Value=$($prop.Value)"
}
$TagString = $TagList -join " "

Write-Host "Applying tags: $TagString"

$lambdas = @(
    "Order-Creation-Lambda",
    "zappora-billing-api",
    "zappora-preview-api",
    "zappora-deploy-api",
    "zappora-sf2-sqs-consumer",
    "sf2-trigger"
)

foreach ($fn in $lambdas) {
    try {
        aws lambda tag-resource `
            --resource "arn:aws:lambda:${Region}:${AccountId}:function:${fn}" `
            --tags "Environment=$($TagMap.Environment),Service=$($TagMap.Service),TenantTier=$($TagMap.TenantTier),Project=$($TagMap.Project)" `
            --region $Region --profile $Profile 2>$null
        Write-Host "Tagged Lambda: $fn"
    } catch {
        Write-Host "Skip Lambda (not found): $fn"
    }
}

$tables = @(
    "zappora-payments",
    "zappora-deployments",
    "zappora-onboarding",
    "Plans",
    "EarlyAccessSignups-dev"
)

foreach ($table in $tables) {
    try {
        aws dynamodb tag-resource `
            --resource-arn "arn:aws:dynamodb:${Region}:${AccountId}:table/${table}" `
            --tags "Key=Environment,Value=$($TagMap.Environment)" "Key=Service,Value=$($TagMap.Service)" "Key=TenantTier,Value=$($TagMap.TenantTier)" "Key=Project,Value=$($TagMap.Project)" `
            --region $Region --profile $Profile 2>$null
        Write-Host "Tagged DynamoDB: $table"
    } catch {
        Write-Host "Skip table: $table"
    }
}

$queues = @("zappora-sf2-deploy.fifo", "zappora-sf2-deploy-dlq.fifo")
foreach ($q in $queues) {
    try {
        $url = aws sqs get-queue-url --queue-name $q --region $Region --profile $Profile --query QueueUrl --output text
        aws sqs tag-queue --queue-url $url --tags $TagString --region $Region --profile $Profile 2>$null
        Write-Host "Tagged SQS: $q"
    } catch {
        Write-Host "Skip queue: $q"
    }
}

$stateMachines = @("sf2-production-deployment", "sf1-zappora-preview-pipeline-final")
foreach ($sm in $stateMachines) {
    try {
        aws stepfunctions tag-resource `
            --resource-arn "arn:aws:states:${Region}:${AccountId}:stateMachine:${sm}" `
            --tags "key=Environment,value=$($TagMap.Environment)" "key=Service,value=$($TagMap.Service)" "key=TenantTier,value=$($TagMap.TenantTier)" "key=Project,value=$($TagMap.Project)" `
            --region $Region --profile $Profile 2>$null
        Write-Host "Tagged Step Functions: $sm"
    } catch {
        Write-Host "Skip state machine: $sm"
    }
}

Write-Host "Done. View tags in AWS Cost Explorer -> Cost allocation tags."
