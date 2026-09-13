# Verify all production integrations are configured on platform Lambdas.
# Usage: .\scripts\setup-production-integrations.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Lambdas = @("Order-Creation-Lambda", "zappora-deploy-api", "sf2-hybrid-pipeline")

$Required = @(
    @{ Key = "SF2_QUALITY_GATE_STRICT"; Expected = "true" },
    @{ Key = "ZAPPORA_PRODUCTION_AUTH"; Expected = "true" },
    @{ Key = "SNS_PUSH_TOPIC_ARN"; Expected = "arn:aws:sns" },
    @{ Key = "SES_FROM_EMAIL"; Expected = "@" },
    @{ Key = "AMAZON_LOCATION_PLACE_INDEX"; Expected = "zappora" }
)

$Optional = @(
    "WHATSAPP_ACCESS_TOKEN",
    "WHATSAPP_PHONE_NUMBER_ID",
    "WHATSAPP_QUALITY_GATE_PHONE",
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET"
)

Write-Host "=== Zappora integration verification ===" -ForegroundColor Cyan

foreach ($Fn in $Lambdas) {
    Write-Host "`nLambda: $Fn" -ForegroundColor Yellow
    $cfg = aws lambda get-function-configuration --function-name $Fn --profile $Profile --region $Region --output json | ConvertFrom-Json
    $env = @{}
    if ($cfg.Environment.Variables) {
        $cfg.Environment.Variables.PSObject.Properties | ForEach-Object { $env[$_.Name] = $_.Value }
    }
    foreach ($r in $Required) {
        $val = $env[$r.Key]
        if (-not $val) {
            Write-Host "  MISSING required: $($r.Key)" -ForegroundColor Red
        } elseif ($r.Expected -and $val -notlike "*$($r.Expected)*") {
            Write-Host "  WARN $($r.Key)=$val" -ForegroundColor DarkYellow
        } else {
            Write-Host "  OK $($r.Key)" -ForegroundColor Green
        }
    }
    foreach ($k in $Optional) {
        if ($env[$k]) { Write-Host "  OK $k (set)" -ForegroundColor Green }
        else { Write-Host "  optional $k not set" -ForegroundColor Gray }
    }
}

Write-Host "`nRun setup-production-env.ps1 first if required vars missing." -ForegroundColor Cyan
Write-Host "For Razorpay live: set RAZORPAY_MODE=live with rzp_live_* keys manually." -ForegroundColor Cyan
