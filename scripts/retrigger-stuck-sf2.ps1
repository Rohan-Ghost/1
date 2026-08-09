# Re-trigger sf2 for captured payments missing execution_arn in zappora-payments.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\retrigger-stuck-sf2.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Root = Split-Path -Parent $PSScriptRoot
$Python = "C:\Users\paygh\AppData\Local\Python\pythoncore-3.14-64\python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

$env:AWS_PROFILE = $Profile
& $Python -m pip install boto3 -q 2>$null
& $Python (Join-Path $PSScriptRoot "retrigger_stuck_sf2.py")

