# 30-day SLO observation alarms (Phase A weeks 5–8).
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\setup-slo-30day-watch.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$SnsTopic = "arn:aws:sns:us-east-1:386441242657:zappora-tenant-push-notifications"

Write-Host "Ensuring SLO dashboard..." -ForegroundColor Cyan
& (Join-Path $PSScriptRoot "setup-slo-dashboard.ps1") -Profile $Profile -Region $Region

$alarms = @(
    @{
        Name = "Zappora-Lambda-Errors-5min"
        Metric = "Errors"
        Namespace = "AWS/Lambda"
        Dimension = "FunctionName=Order-Creation-Lambda"
        Threshold = 5
        Comparison = "GreaterThanThreshold"
        Period = 300
        Eval = 1
        Stat = "Sum"
        Desc = "Order-Creation-Lambda error burst"
    },
    @{
        Name = "Zappora-SF2-FailedExecutions"
        Metric = "ExecutionsFailed"
        Namespace = "AWS/States"
        Dimension = "StateMachineArn=arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment"
        Threshold = 1
        Comparison = "GreaterThanOrEqualToThreshold"
        Period = 3600
        Eval = 1
        Stat = "Sum"
        Desc = "SF2 production deployment failures"
    }
)

foreach ($a in $alarms) {
    Write-Host "Putting alarm $($a.Name)..." -ForegroundColor Gray
    $dimName, $dimValue = ($a.Dimension -split "=", 2)
    aws cloudwatch put-metric-alarm `
        --alarm-name $a.Name `
        --alarm-description $a.Desc `
        --namespace $a.Namespace `
        --metric-name $a.Metric `
        --dimensions Name=$dimName,Value=$dimValue `
        --statistic $a.Stat `
        --period $a.Period `
        --evaluation-periods $a.Eval `
        --threshold $a.Threshold `
        --comparison-operator $a.Comparison `
        --treat-missing-data notBreaching `
        --alarm-actions $SnsTopic `
        --profile $Profile `
        --region $Region | Out-Null
}

Write-Host "SLO 30-day watch alarms configured." -ForegroundColor Green
Write-Host "Do NOT publish SLA to pricing until 30 consecutive days without alarm breach." -ForegroundColor Yellow
Write-Host "Dashboard: https://us-east-1.console.aws.amazon.com/cloudwatch/home?region=us-east-1#dashboards:name=Zappora-SLO-Production"
