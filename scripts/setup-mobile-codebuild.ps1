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
$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
aws iam create-role --role-name $RoleName --assume-role-policy-document "file://$trustFile" --profile $Profile 2>&1 | Out-Null
$ErrorActionPreference = $prevEap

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
      "Action": ["s3:GetObject", "s3:PutObject", "s3:ListBucket"],
      "Resource": [
        "arn:aws:s3:::$Bucket",
        "arn:aws:s3:::$Bucket/*"
      ]
    }
  ]
}
"@
$policyFile = Join-Path $env:TEMP "zappora-codebuild-policy.json"
$policy | Set-Content -Encoding ascii $policyFile
aws iam put-role-policy --role-name $RoleName --policy-name ZapporaMobileCodeBuild --policy-document "file://$policyFile" --profile $Profile

$RoleArn = "arn:aws:iam::${AccountId}:role/$RoleName"
$BuildspecLocal = Join-Path $Root "infra\codebuild\mobile-apk-buildspec.yml"
$BuildspecKey = "codebuild/mobile/mobile-apk-buildspec.yml"
aws s3 cp $BuildspecLocal "s3://$Bucket/$BuildspecKey" --profile $Profile --region $Region | Out-Null

$projectFile = Join-Path $env:TEMP "zappora-mobile-codebuild-project.json"
@{
  name = $ProjectName
  source = @{
    type = "S3"
    location = "$Bucket/codebuild/mobile/"
    buildspec = "arn:aws:s3:::$Bucket/$BuildspecKey"
  }
  artifacts = @{
    type = "S3"
    location = $Bucket
    path = "artifacts"
    packaging = "NONE"
  }
  environment = @{
    type = "LINUX_CONTAINER"
    image = "aws/codebuild/standard:7.0"
    computeType = "BUILD_GENERAL1_MEDIUM"
    privilegedMode = $true
  }
  serviceRole = $RoleArn
  timeoutInMinutes = 30
} | ConvertTo-Json -Depth 6 | Set-Content -Encoding ascii $projectFile

$existing = aws codebuild batch-get-projects --names $ProjectName --profile $Profile --region $Region --output json | ConvertFrom-Json
if ($existing.projects.Count -gt 0) {
  aws codebuild update-project --cli-input-json "file://$($projectFile.Replace('\','/'))" --profile $Profile --region $Region | Out-Null
  Write-Host "Updated CodeBuild project: $ProjectName"
} else {
  aws codebuild create-project --cli-input-json "file://$($projectFile.Replace('\','/'))" --profile $Profile --region $Region | Out-Null
  Write-Host "Created CodeBuild project: $ProjectName"
}
Write-Host "Set MOBILE_CODEBUILD_PROJECT=$ProjectName on sf2-hybrid-pipeline Lambda"
