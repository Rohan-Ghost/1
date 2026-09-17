# Create SF2 v2 artifact bucket (required for distributed stage handoff).
param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1",
    [string]$BucketName = "zappora-tenant-artifacts-prod"
)

$ErrorActionPreference = "Stop"
Write-Host "Ensuring SF2 artifact bucket: $BucketName ($Region)" -ForegroundColor Cyan

$exists = $false
try {
    aws s3api head-bucket --bucket $BucketName --region $Region --profile $Profile 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) { $exists = $true }
} catch { }

if (-not $exists) {
    Write-Host "Creating bucket $BucketName ..."
    if ($Region -eq "us-east-1") {
        aws s3api create-bucket --bucket $BucketName --region $Region --profile $Profile | Out-Null
    } else {
        aws s3api create-bucket --bucket $BucketName --region $Region --profile $Profile `
            --create-bucket-configuration LocationConstraint=$Region | Out-Null
    }
}

aws s3api put-public-access-block --bucket $BucketName --region $Region --profile $Profile `
    --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true | Out-Null

$encPath = Join-Path $env:TEMP "sf2-artifact-bucket-encryption.json"
@'
{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}
'@ | Set-Content -Encoding ascii $encPath
aws s3api put-bucket-encryption --bucket $BucketName --region $Region --profile $Profile `
    --server-side-encryption-configuration "file://$($encPath.Replace('\','/'))" | Out-Null

aws s3api put-bucket-versioning --bucket $BucketName --region $Region --profile $Profile `
    --versioning-configuration Status=Enabled | Out-Null

Write-Host "SF2 artifact bucket ready: s3://$BucketName/sf2/{deploymentId}/" -ForegroundColor Green
