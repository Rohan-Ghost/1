# Create zappora/android-signing/platform in Secrets Manager (Play Store release signing).
param(
    [string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }),
    [string]$Region = "us-east-1",
    [string]$SecretId = "zappora/android-signing/platform"
)

$ErrorActionPreference = "Stop"
$Tmp = Join-Path $env:TEMP "zappora-android-signing"
New-Item -ItemType Directory -Force -Path $Tmp | Out-Null
$Ks = Join-Path $Tmp "zappora-release.keystore"
$Alias = "zappora"
$StorePass = "ZapporaPlatform@2026"
$KeyPass = $StorePass

if (-not (Test-Path $Ks)) {
    keytool -genkeypair -v -keystore $Ks -alias $Alias -keyalg RSA -keysize 2048 -validity 10000 `
        -storepass $StorePass -keypass $KeyPass -dname "CN=Zappora Platform,O=Zappora,C=IN"
}

$bytes = [Convert]::ToBase64String([IO.File]::ReadAllBytes($Ks))
$payload = @{
    keystoreBase64 = $bytes
    storePassword = $StorePass
    keyPassword = $KeyPass
    keyAlias = $Alias
} | ConvertTo-Json -Compress
$jsonFile = Join-Path $Tmp "secret.json"
$payload | Set-Content -Encoding ascii $jsonFile

$prev = $ErrorActionPreference
$ErrorActionPreference = "Continue"
aws secretsmanager create-secret --name $SecretId --secret-string "file://$($jsonFile.Replace('\','/'))" --profile $Profile --region $Region 2>$null
$ErrorActionPreference = $prev
aws secretsmanager put-secret-value --secret-id $SecretId --secret-string "file://$($jsonFile.Replace('\','/'))" --profile $Profile --region $Region | Out-Null
Write-Host "Android signing secret ready: $SecretId" -ForegroundColor Green
Write-Host "Rotate passwords before public Play production; store pass is in team vault only." -ForegroundColor Yellow
