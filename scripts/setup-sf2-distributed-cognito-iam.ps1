# Grant Cognito Admin provisioning to sf2-distributed-pipeline-role (SF2 v2 tenant user seeding).
# Usage: powershell -File scripts\setup-sf2-distributed-cognito-iam.ps1

param([string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }))

$ErrorActionPreference = "Stop"
$RoleName = "sf2-distributed-pipeline-role"
$PolicyName = "ZapporaCognitoAdminProvision"
$PolicyFile = Join-Path $PSScriptRoot "cognito-admin-provision-policy.json"

Write-Host "Attaching $PolicyName to $RoleName ..."
aws iam put-role-policy `
    --role-name $RoleName `
    --policy-name $PolicyName `
    --policy-document "file://$PolicyFile" `
    --profile $Profile

Write-Host "Done. Cognito AdminGetUser/AdminCreateUser enabled for SF2 v2 distributed Lambdas."
