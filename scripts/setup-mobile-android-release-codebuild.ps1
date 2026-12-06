# CodeBuild project for Expo Android release APK + AAB (Play Store).
param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$AccountId = "343665659284"
$Root = Split-Path -Parent $PSScriptRoot
$ProjectName = "zappora-mobile-android-release"
$RoleName = "zappora-mobile-codebuild-role"
$Bucket = "zappora-previews-prod-sf1"
$BuildspecLocal = Join-Path $Root "infra\codebuild\mobile-expo-android-buildspec.yml"
$BuildspecKey = "codebuild/mobile/mobile-expo-android-buildspec.yml"

Write-Host "=== Android Release CodeBuild ($ProjectName) ===" -ForegroundColor Cyan
aws s3 cp $BuildspecLocal "s3://$Bucket/$BuildspecKey" --profile $Profile --region $Region | Out-Null

$RoleArn = "arn:aws:iam::${AccountId}:role/$RoleName"
$projectFile = Join-Path $env:TEMP "zappora-android-release-codebuild.json"
@{
    name = $ProjectName
    source = @{
        type = "S3"
        location = "$Bucket/codebuild/mobile/"
        buildspec = "arn:aws:s3:::$Bucket/$BuildspecKey"
    }
    artifacts = @{ type = "S3"; location = $Bucket; packaging = "NONE" }
    environment = @{
        type = "LINUX_CONTAINER"
        image = "aws/codebuild/standard:7.0"
        computeType = "BUILD_GENERAL1_LARGE"
        privilegedMode = $true
    }
    serviceRole = $RoleArn
    timeoutInMinutes = 60
} | ConvertTo-Json -Depth 6 | Set-Content -Encoding utf8 $projectFile

$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
aws codebuild create-project --cli-input-json "file://$($projectFile.Replace('\','/'))" --profile $Profile --region $Region 2>$null
$ErrorActionPreference = $prevEap
aws codebuild update-project --cli-input-json "file://$($projectFile.Replace('\','/'))" --profile $Profile --region $Region | Out-Null

# Allow CodeBuild role to read signing secret
$policy = @"
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["secretsmanager:GetSecretValue"],
    "Resource": "arn:aws:secretsmanager:${Region}:${AccountId}:secret:zappora/android-signing/*"
  }]
}
"@
$policyFile = Join-Path $env:TEMP "zappora-codebuild-secrets-policy.json"
$policy | Set-Content -Encoding ascii $policyFile
aws iam put-role-policy --role-name $RoleName --policy-name ZapporaAndroidSigningRead `
    --policy-document "file://$policyFile" --profile $Profile | Out-Null

Write-Host "Done. Set MOBILE_ANDROID_RELEASE_PROJECT=$ProjectName on SF2 Lambdas." -ForegroundColor Green
