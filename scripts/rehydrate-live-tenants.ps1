# Rehydrate all live tenant apps (runtime v10 + OAuth) — does NOT touch zappora.co SaaS Amplify (d20kfrefzf4l9a).
# Usage:
#   $env:AWS_PROFILE = "zappora"
#   .\scripts\rehydrate-live-tenants.ps1
#   .\scripts\rehydrate-live-tenants.ps1 -DryRun
#   .\scripts\rehydrate-live-tenants.ps1 -TenantId tenant_test20-09-26

param(
    [string[]]$TenantId = @(),
    [switch]$DryRun,
    [switch]$NoAmplify,
    [switch]$OauthOnly
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $env:AWS_PROFILE) { $env:AWS_PROFILE = "zappora" }
$env:AWS_DEFAULT_REGION = "us-east-1"
$env:PYTHONPATH = Join-Path $Root "zappora-backend"

$pyArgs = @("$Root\scripts\rehydrate-live-tenants.py")
foreach ($t in $TenantId) {
    if ($t) { $pyArgs += @("--tenant-id", $t) }
}
if ($DryRun) { $pyArgs += "--dry-run" }
if ($NoAmplify) { $pyArgs += "--no-amplify" }
if ($OauthOnly) { $pyArgs += "--oauth-only" }

Write-Host "Rehydrating live tenants (profile=$env:AWS_PROFILE) ..." -ForegroundColor Cyan
python @pyArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
