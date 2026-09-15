# Enable Cognito USER_PASSWORD_AUTH for tenant production signin + SF2 quality gate.
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts/setup-cognito-production-auth.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$UserPoolId = "us-east-1_QV5rdAsN8"
$ClientId = "3g82kingkpkr5r3tiavl3ar6p6"

Write-Host "Enabling production password auth on Cognito app client $ClientId ..."
$schema = aws cognito-idp describe-user-pool --user-pool-id $UserPoolId --profile $Profile --region $Region --query "UserPool.SchemaAttributes[?starts_with(Name, 'custom:')].Name" --output json | ConvertFrom-Json
if ($schema -notcontains "custom:tenant_id") {
    Write-Host "Adding custom:tenant_id and custom:role to user pool schema ..."
    aws cognito-idp add-custom-attributes `
        --user-pool-id $UserPoolId `
        --custom-attributes "Name=tenant_id,AttributeDataType=String,Mutable=true" "Name=role,AttributeDataType=String,Mutable=true" `
        --profile $Profile --region $Region 2>$null
}

aws cognito-idp update-user-pool-client `
    --user-pool-id $UserPoolId `
    --client-id $ClientId `
    --client-name "ZAPPOrA Oauth Login Signup" `
    --explicit-auth-flows ALLOW_USER_PASSWORD_AUTH ALLOW_REFRESH_TOKEN_AUTH ALLOW_USER_SRP_AUTH `
    --supported-identity-providers COGNITO Google `
    --callback-urls "https://www.zappora.co" "https://zappora.co" "https://zappora.co/auth/callback.html" `
    --logout-urls "https://www.zappora.co" "https://www.zappora.co/home" "https://zappora.co" "https://zappora.co/home" `
    --allowed-o-auth-flows code `
    --allowed-o-auth-scopes email openid profile `
    --allowed-o-auth-flows-user-pool-client `
    --prevent-user-existence-errors ENABLED `
    --enable-token-revocation `
    --auth-session-validity 3 `
    --access-token-validity 60 `
    --id-token-validity 60 `
    --refresh-token-validity 5 `
    --token-validity-units AccessToken=minutes,IdToken=minutes,RefreshToken=days `
    --profile $Profile `
    --region $Region

Write-Host "Done. Tenant /auth/signin can use USER_PASSWORD_AUTH for provisioned users."
