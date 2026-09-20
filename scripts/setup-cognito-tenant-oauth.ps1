# Register platform + tenant OAuth callbacks on existing Zappora Cognito pool.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\setup-cognito-tenant-oauth.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Root = Split-Path -Parent $PSScriptRoot
$AwsConfig = Get-Content (Join-Path $Root "config\aws-production.json") -Raw | ConvertFrom-Json

$UserPoolId = $AwsConfig.cognito.userPoolId
$ClientId = $AwsConfig.cognito.appClientId
$DomainRaw = [string]$AwsConfig.cognito.domain
if ($DomainRaw -match "https?://([^.]+)\.auth\.") {
    $DomainPrefix = $Matches[1]
} elseif ($DomainRaw -match "^[^.]+\.auth\.") {
    $DomainPrefix = $DomainRaw.Split(".auth.")[0]
} else {
    $DomainPrefix = $DomainRaw.Trim().TrimEnd("/")
}
$Platform = "zappora.co"

Write-Host "=== Zappora Cognito Tenant OAuth Setup ===" -ForegroundColor Cyan
Write-Host "Pool: $UserPoolId"
Write-Host "Domain prefix: $DomainPrefix"

$Callbacks = @(
    "https://$Platform/auth/tenant-oauth-callback.html",
    "https://$Platform/auth/callback.html",
    "https://www.$Platform/auth/tenant-oauth-callback.html",
    "https://www.$Platform/auth/callback.html",
    "https://$Platform",
    "https://www.$Platform"
)

$Logouts = @(
    "https://$Platform",
    "https://www.$Platform",
    "https://$Platform/home",
    "https://www.$Platform/home"
)

$current = aws cognito-idp describe-user-pool-client `
    --user-pool-id $UserPoolId --client-id $ClientId `
    --profile $Profile --region $Region --output json | ConvertFrom-Json

$mergedCallbacks = @($current.UserPoolClient.CallbackURLs + $Callbacks | Select-Object -Unique)
$mergedLogouts = @($current.UserPoolClient.LogoutURLs + $Logouts | Select-Object -Unique)

$authFlows = @(
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
    "ALLOW_USER_SRP_AUTH"
)
if ($current.UserPoolClient.ExplicitAuthFlows) {
    $authFlows = @($current.UserPoolClient.ExplicitAuthFlows + $authFlows | Select-Object -Unique)
}

aws cognito-idp update-user-pool-client `
    --user-pool-id $UserPoolId `
    --client-id $ClientId `
    --client-name $current.UserPoolClient.ClientName `
    --callback-urls $mergedCallbacks `
    --logout-urls $mergedLogouts `
    --supported-identity-providers COGNITO Google `
    --allowed-o-auth-flows code `
    --allowed-o-auth-scopes "openid" "email" "profile" `
    --allowed-o-auth-flows-user-pool-client `
    --explicit-auth-flows $authFlows `
    --profile $Profile --region $Region | Out-Null
Write-Host "Enabled USER_PASSWORD_AUTH for tenant admin sign-in." -ForegroundColor Green

Write-Host "Ensuring plan-tier Cognito groups..." -ForegroundColor Yellow
foreach ($g in @("zappora-plan-launch", "zappora-plan-growth", "zappora-plan-scale")) {
    aws cognito-idp create-group --user-pool-id $UserPoolId --group-name $g `
        --description "Zappora plan tier RBAC" --profile $Profile --region $Region 2>$null
    Write-Host "  group: $g"
}

Write-Host "Done. Set COGNITO_DOMAIN=$DomainPrefix on SF2 Lambdas (deploy-sf2-distributed.ps1)." -ForegroundColor Green
