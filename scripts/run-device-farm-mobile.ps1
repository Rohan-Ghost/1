# Upload and schedule zappora.co mobile web tests on AWS Device Farm
param(
    [string]$RunName = "zappora-co-mobile-web"
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-west-2"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "config\aws-production.json"
$TestDir = Join-Path $Root "tests\devicefarm"
$ZipPath = Join-Path $env:TEMP "zappora-devicefarm-mobile-tests.zip"

$config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$projectArn = $config.deviceFarm.mobileProjectArn
$devicePoolArn = $config.deviceFarm.devicePoolArn
if (-not $projectArn -or -not $devicePoolArn) {
    throw "Missing deviceFarm config. Run scripts/setup-device-farm.ps1 first."
}

Write-Host "=== Zappora Mobile Web Test Run ==="
Write-Host "Project:    $projectArn"
Write-Host "DevicePool: $devicePoolArn"

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }

$staging = Join-Path $env:TEMP "zappora-devicefarm-staging"
if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
New-Item -ItemType Directory -Path $staging | Out-Null
Copy-Item (Join-Path $TestDir "requirements.txt") $staging
Copy-Item (Join-Path $TestDir "mobile\conftest.py") $staging
New-Item -ItemType Directory -Path (Join-Path $staging "tests") | Out-Null
Get-ChildItem (Join-Path $TestDir "mobile\*.py") | Where-Object { $_.Name -ne "conftest.py" } |
    ForEach-Object { Copy-Item $_.FullName (Join-Path $staging "tests") }

$Python = if ($env:PYTHON) { $env:PYTHON } else { "C:\Users\paygh\AppData\Local\Python\bin\python.exe" }
if (-not (Test-Path $Python)) { $Python = "python" }
& $Python -c "import os, zipfile; root=r'$staging'; z=zipfile.ZipFile(r'$ZipPath','w',zipfile.ZIP_DEFLATED); [z.write(os.path.join(dp,f), os.path.relpath(os.path.join(dp,f), root)) for dp,_,fs in os.walk(root) for f in fs]; z.close()"

$upload = aws devicefarm create-upload `
    --profile $Profile --region $Region `
    --project-arn $projectArn `
    --name "zappora-mobile-web-tests.zip" `
    --type "APPIUM_WEB_PYTHON_TEST_PACKAGE" `
    --output json | ConvertFrom-Json

$uploadArn = $upload.upload.arn
$uploadUrl = $upload.upload.url
Write-Host "Uploading test package to Device Farm..."
curl.exe -sS -T $ZipPath $uploadUrl 2>$null | Out-Null

for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 5
    $status = aws devicefarm get-upload `
        --profile $Profile --region $Region `
        --arn $uploadArn `
        --query "upload.status" --output text
    Write-Host "Upload status: $status"
    if ($status -eq "SUCCEEDED") { break }
    if ($status -eq "FAILED") { throw "Test package upload failed" }
}

$testSpecArn = "arn:aws:devicefarm:us-west-2::upload:416c946d-9e4d-5692-9ee6-0ab2a71b887a"

$run = aws devicefarm schedule-run `
    --profile $Profile --region $Region `
    --project-arn $projectArn `
    --device-pool-arn $devicePoolArn `
    --name $RunName `
    --test "type=APPIUM_WEB_PYTHON,testSpecArn=$testSpecArn,testPackageArn=$uploadArn" `
    --output json | ConvertFrom-Json

$runArn = $run.run.arn
Write-Host ""
Write-Host "Scheduled run: $runArn"
Write-Host "Console: https://us-west-2.console.aws.amazon.com/devicefarm/home?region=us-west-2#/projects/$($projectArn.Split(':')[-1])/runs/$($runArn.Split('/')[-1])"
