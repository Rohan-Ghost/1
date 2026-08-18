# Run all Week-1 scaling infrastructure setup steps (account 386441242657)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "=== 1. Create SQS queue + DLQ ==="
& (Join-Path $PSScriptRoot "create-sf2-deploy-queue.ps1")

Write-Host "`n=== 2. Deploy split Lambdas ==="
& (Join-Path $PSScriptRoot "deploy-lambda-split.ps1")

Write-Host "`n=== 3. Wire API Gateway routes ==="
& (Join-Path $PSScriptRoot "wire-split-api-routes.ps1")

Write-Host "`n=== 4. Wire SQS consumer trigger ==="
& (Join-Path $PSScriptRoot "wire-sf2-sqs-consumer.ps1")

Write-Host "`n=== 5. Apply IAM policy for SQS ==="
$RoleName = "Order-Creation-Lambda-role-7imqerpa"
$PolicyFile = Join-Path $PSScriptRoot "sf2-sqs-iam-policy.json"
aws iam put-role-policy --role-name $RoleName --policy-name ZapporaSf2SqsAccess --policy-document "file://$PolicyFile" --profile $Profile

Write-Host "`n=== 6. Apply cost tags ==="
& (Join-Path $PSScriptRoot "apply-cost-tags.ps1")

Write-Host "`n=== 7. Configure CloudFront cache behaviors ==="
& (Join-Path $PSScriptRoot "configure-cloudfront-cache-policy.ps1")

Write-Host "`n=== 8. Restore Lambda environment variables ==="
& (Join-Path $PSScriptRoot "restore-lambda-env.ps1")

Write-Host "`n=== 9. Create CloudWatch dashboard ==="
& (Join-Path $PSScriptRoot "create-cloudwatch-dashboard.ps1")

Write-Host "`n=== DONE ==="
Write-Host "Dashboard: CloudWatch -> Dashboards -> Zappora-API-Scaling"
Write-Host "If payments fail, run: scripts\restore-lambda-env.ps1"
