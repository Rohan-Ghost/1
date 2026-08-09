# DynamoDB stream on zappora-payments → EventBridge Pipe sf2-trigger-pipe → Lambda sf2-trigger → sf2
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "386441242657"
$TableName = "zappora-payments"
$PipeName = "sf2-trigger-pipe"
$LambdaName = "sf2-trigger"
$PipeRoleName = "sf2-trigger-pipe-role"
$ScriptDir = $PSScriptRoot
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"

Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

# Enable DynamoDB stream (NEW_AND_OLD_IMAGES)
$streamArn = aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile `
    --query "Table.LatestStreamArn" --output text
if (-not $streamArn -or $streamArn -eq "None") {
    Write-Host "Enabling DynamoDB stream on $TableName ..."
    aws dynamodb update-table --table-name $TableName --region $Region --profile $Profile `
        --stream-specification StreamEnabled=true,StreamViewType=NEW_AND_OLD_IMAGES
    aws dynamodb wait table-exists --table-name $TableName --region $Region --profile $Profile
    $streamArn = aws dynamodb describe-table --table-name $TableName --region $Region --profile $Profile `
        --query "Table.LatestStreamArn" --output text
}
Write-Host "Stream ARN: $streamArn"

# Pipe IAM role
$roleExists = $false
aws iam get-role --role-name $PipeRoleName --profile $Profile --output text 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { $roleExists = $true }
if (-not $roleExists) {
    Write-Host "Creating IAM role $PipeRoleName ..."
    aws iam create-role --role-name $PipeRoleName `
        --assume-role-policy-document "file://$ScriptDir/sf2-trigger-pipe-assume-role.json" `
        --profile $Profile
}
aws iam put-role-policy --role-name $PipeRoleName --policy-name Sf2TriggerPipeAccess `
    --policy-document "file://$ScriptDir/sf2-trigger-pipe-role-policy.json" --profile $Profile
$PipeRoleArn = "arn:aws:iam::${AccountId}:role/$PipeRoleName"

# Deploy sf2-trigger Lambda (reuse create-sf2-trigger-eventbridge build section)
& "$ScriptDir\create-sf2-trigger-eventbridge.ps1"

$LambdaArn = "arn:aws:lambda:us-east-1:${AccountId}:function:$LambdaName"
$dlqUrl = aws sqs get-queue-url --queue-name sf2-trigger-dlq --region $Region --profile $Profile --query QueueUrl --output text
$dlqArn = aws sqs get-queue-attributes --queue-url $dlqUrl --attribute-names QueueArn --region $Region --profile $Profile --query Attributes.QueueArn --output text

# Disable legacy EventBridge bus rule target (avoid double triggers)
aws events disable-rule --name sf2-trigger-rule --event-bus-name sf2-trigger --region $Region --profile $Profile 2>$null

$pipeExists = $false
aws pipes describe-pipe --name $PipeName --region $Region --profile $Profile 2>$null | Out-Null
if ($LASTEXITCODE -eq 0) { $pipeExists = $true }

$filterFile = Join-Path $ScriptDir "sf2-trigger-pipe-filter.json"
$sourceParams = "DynamoDBStreamParameters={StartingPosition=LATEST,BatchSize=1,MaximumBatchingWindowInSeconds=0},FilterCriteria={Filters=[{Pattern=file://$filterFile}]}"

if (-not $pipeExists) {
    Write-Host "Creating pipe $PipeName ..."
    aws pipes create-pipe --name $PipeName --region $Region --profile $Profile `
        --role-arn $PipeRoleArn `
        --source $streamArn `
        --source-parameters $sourceParams `
        --target $LambdaArn `
        --target-parameters "LambdaFunctionParameters={InvocationType=REQUEST_RESPONSE}" `
        --desired-state RUNNING `
        --log-configuration "CloudwatchLogsLogDestination={LogGroupArn=arn:aws:logs:us-east-1:${AccountId}:log-group:/aws/vendedlogs/pipes/sf2-trigger-pipe},Level=INFO"
} else {
    Write-Host "Updating pipe $PipeName ..."
    aws pipes update-pipe --name $PipeName --region $Region --profile $Profile `
        --role-arn $PipeRoleArn `
        --source $streamArn `
        --source-parameters $sourceParams `
        --target $LambdaArn `
        --target-parameters "LambdaFunctionParameters={InvocationType=REQUEST_RESPONSE}" `
        --desired-state RUNNING
}

aws lambda add-permission --function-name $LambdaName `
    --statement-id "pipes-sf2-trigger-pipe" `
    --action lambda:InvokeFunction `
    --principal pipes.amazonaws.com `
    --source-arn "arn:aws:pipes:us-east-1:${AccountId}:pipe/$PipeName" `
    --region $Region --profile $Profile 2>$null

Write-Host ""
Write-Host "sf2-trigger-pipe setup complete."
Write-Host "  Table stream: $TableName"
Write-Host "  Pipe:         $PipeName"
Write-Host "  Lambda:       $LambdaName"
Write-Host "  Flow:         DDB captured+deploy_payload -> pipe -> sf2"
