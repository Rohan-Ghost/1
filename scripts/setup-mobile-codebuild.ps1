# Create CodeBuild project for Zappora installable Android APK builds
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "386441242657"
$Root = Split-Path -Parent $PSScriptRoot
$ProjectName = "zappora-mobile-apk-build"
$RoleName = "zappora-mobile-codebuild-role"
$Bucket = "zappora-previews-prod-sf1"

Write-Host "=== Zappora Mobile CodeBuild Setup ==="

$trust = @'
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"codebuild.amazonaws.com"},"Action":"sts:AssumeRole"}]}
'@
$trustFile = Join-Path $env:TEMP "zappora-codebuild-trust.json"
$trust | Set-Content -Encoding ascii $trustFile
aws iam create-role --role-name $RoleName --assume-role-policy-document "file://$trustFile" --profile $Profile 2>$null

$policy = @"
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:PutObject"],
      "Resource": ["arn:aws:s3:::$Bucket/*"]
    }
  ]
}
"@
$policyFile = Join-Path $env:TEMP "zappora-codebuild-policy.json"
$policy | Set-Content -Encoding ascii $policyFile
aws iam put-role-policy --role-name $RoleName --policy-name ZapporaMobileCodeBuild --policy-document "file://$policyFile" --profile $Profile

$RoleArn = "arn:aws:iam::${AccountId}:role/$RoleName"
$Buildspec = (Join-Path $Root "infra\codebuild\mobile-apk-buildspec.yml") -replace '\\', '/'

aws codebuild create-project `
    --name $ProjectName `
    --source "type=S3,location=$Bucket/codebuild/mobile/" `
    --artifacts "type=S3,location=$Bucket,path=artifacts,packaging=NONE" `
    --environment "type=LINUX_CONTAINER,image=aws/codebuild/standard:7.0,computeType=BUILD_GENERAL1_MEDIUM,privilegedMode=false" `
    --service-role $RoleArn `
    --buildspec "file://$Buildspec" `
    --timeout-in-minutes 15 `
    --region $Region --profile $Profile 2>$null

Write-Host "CodeBuild project: $ProjectName"
Write-Host "Set MOBILE_CODEBUILD_PROJECT=$ProjectName on sf2-hybrid-pipeline Lambda"
