# Create platform Android signing keystore in Secrets Manager for Play Store AAB builds.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\setup-android-signing.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$SecretName = "zappora/android-signing/platform"
$KeystorePath = Join-Path $env:TEMP "zappora-release.keystore"
$Alias = "zappora-platform"
$StorePass = "ZapporaPlat$(Get-Random -Maximum 999999)"
$KeyPass = $StorePass

if (-not (Test-Path $KeystorePath)) {
    Write-Host "Generating release keystore at $KeystorePath ..."
    keytool -genkeypair -v -keystore $KeystorePath -alias $Alias -keyalg RSA -keysize 2048 -validity 10000 `
        -storepass $StorePass -keypass $KeyPass `
        -dname "CN=Zappora Platform, OU=Mobile, O=Zappora, L=Pune, ST=Maharashtra, C=IN"
}

$bytes = [Convert]::ToBase64String([IO.File]::ReadAllBytes($KeystorePath))
$payload = @{
    keystoreBase64 = $bytes
    storePassword = $StorePass
    keyPassword = $KeyPass
    keyAlias = $Alias
} | ConvertTo-Json -Compress

$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
aws secretsmanager create-secret --name $SecretName --secret-string $payload --profile $Profile --region $Region 2>$null
$ErrorActionPreference = $prevEap
aws secretsmanager put-secret-value --secret-id $SecretName --secret-string $payload --profile $Profile --region $Region | Out-Null

Write-Host "Android signing secret stored: $SecretName" -ForegroundColor Green
Write-Host "Upload this keystore to Google Play App Signing when publishing the first app."
