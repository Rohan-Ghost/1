# Load test tenant API gateways (Launch / Growth / Scale) — burst health checks.
# Usage: .\scripts\load-test-tenant-apis.ps1 [-Requests 100]

param([int]$Requests = 50, [string]$TenantId = $env:ZAPPORA_LOAD_TEST_TENANT_ID)

$ErrorActionPreference = "Continue"
if (-not $TenantId) {
    Write-Host "Set ZAPPORA_LOAD_TEST_TENANT_ID to a live tenant id for accurate load test." -ForegroundColor Yellow
    $TenantId = "tenant_demo"
}
$Apis = @(
    @{ Name = "Launch"; Url = "https://a98tu4d6c9.execute-api.us-east-1.amazonaws.com/api/v1/apps/$TenantId/health" },
    @{ Name = "Growth"; Url = "https://unqwouw33f.execute-api.us-east-1.amazonaws.com/api/v1/apps/$TenantId/health" },
    @{ Name = "Scale"; Url = "https://ftwpksh8dj.execute-api.us-east-1.amazonaws.com/api/v1/apps/$TenantId/health" }
)

Write-Host "=== Tenant API load smoke ($Requests requests each) ===" -ForegroundColor Cyan

foreach ($api in $Apis) {
    $ok = 0
    $fail = 0
    $times = @()
    for ($i = 0; $i -lt $Requests; $i++) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $r = Invoke-WebRequest -Uri $api.Url -Method GET -TimeoutSec 10 -UseBasicParsing
            $sw.Stop()
            if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 400) { $ok++ } else { $fail++ }
            $times += $sw.ElapsedMilliseconds
        } catch {
            $fail++
        }
    }
    $avg = if ($times.Count) { [math]::Round(($times | Measure-Object -Average).Average, 1) } else { 0 }
    $p95 = if ($times.Count -gt 1) { ($times | Sort-Object)[([int]($times.Count * 0.95))] } else { 0 }
    Write-Host "$($api.Name): ok=$ok fail=$fail avgMs=$avg p95Ms=$p95" -ForegroundColor $(if ($fail -eq 0) { "Green" } else { "Yellow" })
}

Write-Host "`nFor production SLA use k6/Artillery at higher concurrency against a live tenant /health path." -ForegroundColor Gray
