# Build and upload a Device Farm Appium web Python test package (mobile-only conftest).
param(
    [Parameter(Mandatory = $true)][string]$ProjectArn,
    [Parameter(Mandatory = $true)][string]$PackageName,
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }),
    [string]$Region = "us-west-2"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$TestDir = Join-Path $Root "tests\devicefarm"
$MobileDir = Join-Path $TestDir "mobile"
$ZipPath = Join-Path $env:TEMP $PackageName

if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }

$staging = Join-Path $env:TEMP "zappora-df-staging-$(Get-Random)"
New-Item -ItemType Directory -Path $staging -Force | Out-Null
try {
    Copy-Item (Join-Path $TestDir "requirements.txt") $staging
    Copy-Item (Join-Path $MobileDir "conftest.py") $staging
    New-Item -ItemType Directory -Path (Join-Path $staging "tests") -Force | Out-Null
    Get-ChildItem (Join-Path $MobileDir "*.py") | Where-Object { $_.Name -ne "conftest.py" } |
        ForEach-Object { Copy-Item $_.FullName (Join-Path $staging "tests") }

    $Python = if ($env:PYTHON) { $env:PYTHON } else { "C:\Users\paygh\AppData\Local\Python\bin\python.exe" }
    if (-not (Test-Path $Python)) { $Python = "python" }
    & $Python -c @"
import os, zipfile
root = r'$staging'
with zipfile.ZipFile(r'$ZipPath', 'w', zipfile.ZIP_DEFLATED) as z:
    for dp, _, fs in os.walk(root):
        for f in fs:
            path = os.path.join(dp, f)
            z.write(path, os.path.relpath(path, root))
"@

    $upload = aws devicefarm create-upload `
        --profile $Profile --region $Region `
        --project-arn $ProjectArn `
        --name $PackageName `
        --type "APPIUM_WEB_PYTHON_TEST_PACKAGE" `
        --output json | ConvertFrom-Json

    $uploadArn = $upload.upload.arn
    $uploadUrl = $upload.upload.url
    Write-Host "Uploading $PackageName ..."
    curl.exe -sS -T $ZipPath $uploadUrl 2>$null | Out-Null

    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 5
        $status = aws devicefarm get-upload `
            --profile $Profile --region $Region `
            --arn $uploadArn `
            --query "upload.status" --output text
        Write-Host "  Upload status: $status"
        if ($status -eq "SUCCEEDED") { break }
        if ($status -eq "FAILED") { throw "Test package upload failed: $PackageName" }
    }

    return $uploadArn
} finally {
    if (Test-Path $staging) { Remove-Item $staging -Recurse -Force }
    if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
}
