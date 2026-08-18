# Create CloudWatch dashboard for Zappora API P95 latency (EMF metrics)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$DashboardFile = Join-Path $env:TEMP "zappora-dashboard.json"

$dashboard = @{
    widgets = @(
        @{
            type = "metric"
            width = 12
            height = 6
            properties = @{
                title = "API P95 Latency ms"
                region = $Region
                period = 300
                view = "timeSeries"
                metrics = @(
                    @("Zappora/API", "LatencyMs", "Service", "billing", "Route", "/payments/create-order", "Method", "POST", @{ stat = "p95" }),
                    @("...", "deploy", ".", "/api/v1/deploy", ".", "POST", @{ stat = "p95" }),
                    @("...", "preview", ".", "/api/v1/preview", ".", "POST", @{ stat = "p95" })
                )
            }
        }
    )
}

$dashboard | ConvertTo-Json -Depth 10 -Compress | Set-Content -Encoding utf8 $DashboardFile
$body = Get-Content $DashboardFile -Raw

aws cloudwatch put-dashboard `
    --dashboard-name "Zappora-API-Scaling" `
    --dashboard-body $body `
    --region $Region --profile $Profile

Write-Host "Dashboard Zappora-API-Scaling created."
