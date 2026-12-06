# CloudWatch alarms for SF2 ops — Lambda errors + Step Functions failures.
# Usage: .\scripts\setup-cloudwatch-alarms.ps1

$ErrorActionPreference = "Continue"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$TopicName = "zappora-ops-alerts"
$TopicArn = "arn:aws:sns:${Region}:${AccountId}:${TopicName}"

Write-Host "=== CloudWatch alarms ===" -ForegroundColor Cyan

aws sns create-topic --name $TopicName --profile $Profile --region $Region 2>$null | Out-Null

$Alarms = @(
    @{
        Name = "zappora-sf2-hybrid-errors"
        Namespace = "AWS/Lambda"
        Metric = "Errors"
        Dimensions = "FunctionName=sf2-hybrid-pipeline"
        Threshold = 1
        Period = 300
    },
    @{
        Name = "zappora-deploy-api-errors"
        Namespace = "AWS/Lambda"
        Metric = "Errors"
        Dimensions = "FunctionName=zappora-deploy-api"
        Threshold = 5
        Period = 300
    },
    @{
        Name = "zappora-order-lambda-errors"
        Namespace = "AWS/Lambda"
        Metric = "Errors"
        Dimensions = "FunctionName=Order-Creation-Lambda"
        Threshold = 10
        Period = 300
    }
)

foreach ($a in $Alarms) {
    aws cloudwatch put-metric-alarm `
        --alarm-name $a.Name `
        --alarm-description "Zappora ops alert" `
        --namespace $a.Namespace `
        --metric-name $a.Metric `
        --dimensions Name=$($a.Dimensions.Split('=')[0]),Value=$($a.Dimensions.Split('=')[1]) `
        --statistic Sum `
        --period $a.Period `
        --threshold $a.Threshold `
        --comparison-operator GreaterThanOrEqualToThreshold `
        --evaluation-periods 1 `
        --alarm-actions $TopicArn `
        --profile $Profile `
        --region $Region 2>$null
    Write-Host "  Alarm: $($a.Name)" -ForegroundColor Green
}

Write-Host "`nSubscribe email: aws sns subscribe --topic-arn $TopicArn --protocol email --notification-endpoint YOUR_EMAIL --profile $Profile" -ForegroundColor Cyan
