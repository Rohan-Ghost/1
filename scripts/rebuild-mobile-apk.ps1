# Trigger CodeBuild mobile APK rebuild for an existing SF2 app
param(
    [Parameter(Mandatory = $true)][string]$ProjectId,
    [Parameter(Mandatory = $true)][string]$ShortId,
    [Parameter(Mandatory = $true)][string]$AppName,
    [Parameter(Mandatory = $true)][string]$PackageName,
    [Parameter(Mandatory = $true)][string]$LiveUrl,
    [Parameter(Mandatory = $true)][string]$ApiUrl,
    [Parameter(Mandatory = $true)][string]$TenantId,
    [string]$ApiKey = "",
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }),
    [string]$Region = "us-east-1",
    [string]$Bucket = "zappora-previews-prod-sf1",
    [string]$CodeBuildProject = "zappora-mobile-apk-build",
    [int]$PollSeconds = 900
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

Write-Host "=== Mobile APK rebuild: $ProjectId / $ShortId ==="

$buildConfig = @{
    appName = $AppName
    packageName = $PackageName
    liveUrl = $LiveUrl
    apiUrl = $ApiUrl
    apiKey = $ApiKey
    tenantId = $TenantId
} | ConvertTo-Json -Depth 4

$redirectHtml = @"
<!DOCTYPE html><html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>$AppName</title></head><body><p>Loading $AppName…</p>
<script>location.replace("$LiveUrl");</script></body></html>
"@

$packageJson = @{
    name = ($PackageName.Split('.')[-1])
    version = "1.0.0"
    private = $true
    scripts = @{ build = "echo web assets ready" }
    dependencies = @{
        "@capacitor/core" = "^6.2.0"
        "@capacitor/cli" = "^6.2.0"
        "@capacitor/android" = "^6.2.0"
    }
} | ConvertTo-Json -Depth 4

$capConfig = @{
    appId = $PackageName
    appName = $AppName
    webDir = "www"
    server = @{ url = $LiveUrl; cleartext = $false }
} | ConvertTo-Json -Depth 4

$zipPath = Join-Path $env:TEMP "$ProjectId-$ShortId-capacitor.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }

$zip = [System.IO.Compression.ZipFile]::Open($zipPath, [System.IO.Compression.ZipArchiveMode]::Create)
function Add-ZipEntry([string]$Name, [string]$Content) {
    $entry = $zip.CreateEntry($Name)
    $writer = New-Object System.IO.StreamWriter($entry.Open())
    $writer.Write($Content)
    $writer.Close()
}
Add-ZipEntry "zappora-build.json" $buildConfig
Add-ZipEntry "www/index.html" $redirectHtml
Add-ZipEntry "package.json" $packageJson
Add-ZipEntry "capacitor.config.json" $capConfig
$zip.Dispose()

$inputKey = "codebuild/mobile/$ProjectId/$ShortId-source.zip"
Write-Host "Uploading source s3://$Bucket/$inputKey"
aws s3 cp $zipPath "s3://$Bucket/$inputKey" --profile $Profile --region $Region | Out-Null

$buildFile = Join-Path $env:TEMP "zappora-mobile-build-$ShortId.json"
@{
    projectName = $CodeBuildProject
    sourceTypeOverride = "S3"
    sourceLocationOverride = "$Bucket/$inputKey"
    artifactsOverride = @{
        type = "S3"
        location = $Bucket
        path = "artifacts/$ProjectId/android"
        name = $ShortId
        packaging = "NONE"
    }
    environmentVariablesOverride = @(
        @{ name = "ZAPPORA_PROJECT_ID"; value = $ProjectId; type = "PLAINTEXT" }
        @{ name = "ZAPPORA_SHORT_ID"; value = $ShortId; type = "PLAINTEXT" }
    )
} | ConvertTo-Json -Depth 6 | Set-Content -Encoding ascii $buildFile

Write-Host "Starting CodeBuild project $CodeBuildProject ..."
$buildResp = aws codebuild start-build --cli-input-json "file://$($buildFile.Replace('\','/'))" --profile $Profile --region $Region --output json | ConvertFrom-Json
$buildId = $buildResp.build.id
Write-Host "Build ID: $buildId"

$deadline = (Get-Date).AddSeconds($PollSeconds)
$status = "IN_PROGRESS"
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 15
    $info = aws codebuild batch-get-builds --ids $buildId --profile $Profile --region $Region --output json | ConvertFrom-Json
    $status = $info.builds[0].buildStatus
    Write-Host "  Status: $status"
    if ($status -in @("SUCCEEDED", "FAILED", "FAULT", "STOPPED", "TIMED_OUT")) { break }
}

if ($status -ne "SUCCEEDED") {
    Write-Error "CodeBuild ended with status $status"
}

$apkKey = "artifacts/$ProjectId/android/$ShortId.apk"
$head = aws s3api head-object --bucket $Bucket --key $apkKey --profile $Profile --region $Region --output json 2>$null | ConvertFrom-Json
if (-not $head) { Write-Error "APK not found at s3://$Bucket/$apkKey" }

Write-Host "APK ready: s3://$Bucket/$apkKey ($($head.ContentLength) bytes)"
Write-Host "Presigned download (1h):"
aws s3 presign "s3://$Bucket/$apkKey" --expires-in 3600 --profile $Profile --region $Region
