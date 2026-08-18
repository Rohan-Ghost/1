# Create SQS FIFO queue + DLQ for sf2 production deployment jobs (account 386441242657)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"

$DlqName = "zappora-sf2-deploy-dlq.fifo"
$QueueName = "zappora-sf2-deploy.fifo"

Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

function Get-QueueUrl($name) {
    try {
        $url = aws sqs get-queue-url --queue-name $name --region $Region --profile $Profile --output text 2>$null
        if ($LASTEXITCODE -eq 0) { return $url }
    } catch { }
    return $null
}

$dlqUrl = Get-QueueUrl $DlqName
if (-not $dlqUrl) {
    Write-Host "Creating DLQ $DlqName ..."
    $dlqAttrs = Join-Path $env:TEMP "zappora-sf2-dlq-attrs.json"
    '{"FifoQueue":"true","ContentBasedDeduplication":"true"}' | Set-Content -Encoding ascii -NoNewline $dlqAttrs
    $dlqUrl = aws sqs create-queue `
        --queue-name $DlqName `
        --attributes "file://$dlqAttrs" `
        --tags "Environment=production,Service=zappora,TenantTier=platform,Project=zappora-saas" `
        --region $Region --profile $Profile `
        --query QueueUrl --output text
}

$dlqArn = aws sqs get-queue-attributes --queue-url $dlqUrl --attribute-names QueueArn `
    --region $Region --profile $Profile --query Attributes.QueueArn --output text

$queueUrl = Get-QueueUrl $QueueName
$redriveInner = (@{ deadLetterTargetArn = $dlqArn; maxReceiveCount = 5 } | ConvertTo-Json -Compress)
$redriveEscaped = $redriveInner.Replace('"', '\"')

if (-not $queueUrl) {
    Write-Host "Creating queue $QueueName ..."
    $attrsFile = Join-Path $env:TEMP "zappora-sf2-queue-attrs.json"
    @"
{"FifoQueue":"true","ContentBasedDeduplication":"true","VisibilityTimeout":"300","RedrivePolicy":"$redriveEscaped"}
"@ | Set-Content -Encoding ascii -NoNewline $attrsFile

    $queueUrl = aws sqs create-queue `
        --queue-name $QueueName `
        --attributes "file://$attrsFile" `
        --tags "Environment=production,Service=zappora,TenantTier=platform,Project=zappora-saas" `
        --region $Region --profile $Profile `
        --query QueueUrl --output text
} else {
    Write-Host "Updating redrive policy on $QueueName ..."
    $redriveFile = Join-Path $env:TEMP "zappora-sf2-redrive.json"
    "{`"RedrivePolicy`":`"$redriveEscaped`"}" | Set-Content -Encoding ascii -NoNewline $redriveFile
    aws sqs set-queue-attributes --queue-url $queueUrl --attributes "file://$redriveFile" --region $Region --profile $Profile
}

$queueArn = aws sqs get-queue-attributes --queue-url $queueUrl --attribute-names QueueArn `
    --region $Region --profile $Profile --query Attributes.QueueArn --output text

Write-Host ""
Write-Host "SF2_DEPLOY_QUEUE_URL=$queueUrl"
Write-Host "SF2_DEPLOY_QUEUE_ARN=$queueArn"
Write-Host "SF2_DEPLOY_DLQ_ARN=$dlqArn"
