# Wire SQS trigger on zappora-sf2-sqs-consumer Lambda
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$FunctionName = "zappora-sf2-sqs-consumer"
$QueueName = "zappora-sf2-deploy.fifo"

$queueUrl = aws sqs get-queue-url --queue-name $QueueName --region $Region --profile $Profile --query QueueUrl --output text
$queueArn = aws sqs get-queue-attributes --queue-url $queueUrl --attribute-names QueueArn `
    --region $Region --profile $Profile --query Attributes.QueueArn --output text

Write-Host "Queue: $queueArn"

$existing = aws lambda list-event-source-mappings --function-name $FunctionName --region $Region --profile $Profile --output json | ConvertFrom-Json
$mapped = $existing.EventSourceMappings | Where-Object { $_.EventSourceArn -eq $queueArn }
if ($mapped) {
    Write-Host "Event source mapping already exists: $($mapped.UUID)"
    exit 0
}

aws lambda create-event-source-mapping `
    --function-name $FunctionName `
    --event-source-arn $queueArn `
    --batch-size 1 `
    --function-response-types ReportBatchItemFailures `
    --region $Region --profile $Profile

Write-Host "SQS trigger created for $FunctionName"
