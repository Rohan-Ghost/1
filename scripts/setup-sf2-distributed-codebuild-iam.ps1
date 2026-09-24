# Grant CodeBuild StartBuild + S3 mobile artifacts to sf2-distributed-pipeline-role.
# Usage: powershell -File scripts\setup-sf2-distributed-codebuild-iam.ps1

param([string]$Profile = $(if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }))

$ErrorActionPreference = "Stop"
$RoleName = "sf2-distributed-pipeline-role"
$PolicyName = "ZapporaCodeBuildMobile"
$PolicyFile = Join-Path $PSScriptRoot "sf2-distributed-codebuild-policy.json"

Write-Host "Attaching $PolicyName to $RoleName ..."
aws iam put-role-policy `
    --role-name $RoleName `
    --policy-name $PolicyName `
    --policy-document "file://$PolicyFile" `
    --profile $Profile

Write-Host "Done. sf2-stage-deploy-mobile can StartBuild on zappora-mobile-apk-build and zappora-mobile-android-release."
