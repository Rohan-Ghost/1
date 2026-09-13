# Grant Cognito Admin provisioning to Order-Creation-Lambda role (SF2 tenant user seeding).
# Usage: powershell -File scripts\setup-cognito-provision-iam.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$RoleName = "Order-Creation-Lambda-role-7imqerpa"
$PolicyName = "ZapporaCognitoAdminProvision"
$PolicyFile = Join-Path $PSScriptRoot "cognito-admin-provision-policy.json"

Write-Host "Attaching $PolicyName to $RoleName ..."
aws iam put-role-policy `
    --role-name $RoleName `
    --policy-name $PolicyName `
    --policy-document "file://$PolicyFile" `
    --profile $Profile

Write-Host "Done. Cognito AdminCreateUser/AdminSetUserPassword enabled for tenant provisioning."
