# Create and wire Zappora plan-tier tenant API Gateways (Launch, Growth, Scale)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "386441242657"
$LambdaName = "Order-Creation-Lambda"
$LambdaArn = "arn:aws:lambda:${Region}:${AccountId}:function:${LambdaName}"
$StackName = "zappora-plan-tenant-apis"
$Template = Join-Path $PSScriptRoot "..\infra\cdk\plan-api-gateways.yaml"

Write-Host "Deploying CloudFormation stack $StackName ..."

$stackStatus = aws cloudformation describe-stacks `
    --stack-name $StackName `
    --region $Region `
    --profile $Profile `
    --query "Stacks[0].StackStatus" `
    --output text 2>$null

if ($stackStatus -eq "ROLLBACK_COMPLETE") {
    Write-Host "Deleting failed stack before redeploy..."
    aws cloudformation delete-stack --stack-name $StackName --region $Region --profile $Profile
    aws cloudformation wait stack-delete-complete --stack-name $StackName --region $Region --profile $Profile
}

aws cloudformation deploy `
    --template-file $Template `
    --stack-name $StackName `
    --parameter-overrides UnifiedLambdaArn=$LambdaArn `
    --capabilities CAPABILITY_IAM `
    --region $Region `
    --profile $Profile

$outputs = aws cloudformation describe-stacks `
    --stack-name $StackName `
    --region $Region `
    --profile $Profile `
    --query "Stacks[0].Outputs" `
    --output json | ConvertFrom-Json

function Get-Output($key) {
    ($outputs | Where-Object { $_.OutputKey -eq $key }).OutputValue
}

$launchId = Get-Output "LaunchTenantApiId"
$growthId = Get-Output "GrowthTenantApiId"
$scaleId = Get-Output "ScaleTenantApiId"
$launchUrl = Get-Output "LaunchTenantApiBaseUrl"
$growthUrl = Get-Output "GrowthTenantApiBaseUrl"
$scaleUrl = Get-Output "ScaleTenantApiBaseUrl"

if (-not $launchId) {
    Write-Error "Stack deployment failed or outputs missing. Check: aws cloudformation describe-stack-events --stack-name $StackName"
    exit 1
}

Write-Host ""
Write-Host "=== Plan Tenant API Gateways ==="
Write-Host "Launch: $launchId -> $launchUrl"
Write-Host "Growth: $growthId -> $growthUrl"
Write-Host "Scale:  $scaleId -> $scaleUrl"
Write-Host ""
Write-Host "Set on sf2-hybrid-pipeline Lambda environment:"
Write-Host "  LAUNCH_TENANT_API_ID=$launchId"
Write-Host "  LAUNCH_TENANT_API_BASE_URL=$launchUrl"
Write-Host "  GROWTH_TENANT_API_ID=$growthId"
Write-Host "  GROWTH_TENANT_API_BASE_URL=$growthUrl"
Write-Host "  SCALE_TENANT_API_ID=$scaleId"
Write-Host "  SCALE_TENANT_API_BASE_URL=$scaleUrl"

# Update plan-architecture.json apiId fields if stack succeeded
$configPath = Join-Path $PSScriptRoot "..\config\plan-architecture.json"
if (Test-Path $configPath) {
    $config = Get-Content $configPath -Raw | ConvertFrom-Json
    $config.plans.launch.apiGateway | Add-Member -NotePropertyName apiId -NotePropertyValue $launchId -Force
    $config.plans.growth.apiGateway | Add-Member -NotePropertyName apiId -NotePropertyValue $growthId -Force
    $config.plans.scale.apiGateway | Add-Member -NotePropertyName apiId -NotePropertyValue $scaleId -Force
    $config.plans.launch.apiGateway.defaultBaseUrl = $launchUrl.TrimEnd("/")
    $config.plans.growth.apiGateway.defaultBaseUrl = $growthUrl.TrimEnd("/")
    $config.plans.scale.apiGateway.defaultBaseUrl = $scaleUrl.TrimEnd("/")
    $config | ConvertTo-Json -Depth 20 | Set-Content $configPath -Encoding UTF8
    Write-Host "Updated config/plan-architecture.json with API IDs"
}

Write-Host "Done."
