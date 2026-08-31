# Set plan-tier tenant API Gateway env vars on SF2 and unified API Lambdas
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$configPath = Join-Path $PSScriptRoot "..\config\plan-architecture.json"
$config = Get-Content $configPath -Raw | ConvertFrom-Json

$newVars = @{
    LAUNCH_TENANT_API_ID = $config.plans.launch.apiGateway.apiId
    LAUNCH_TENANT_API_BASE_URL = $config.plans.launch.apiGateway.defaultBaseUrl
    GROWTH_TENANT_API_ID = $config.plans.growth.apiGateway.apiId
    GROWTH_TENANT_API_BASE_URL = $config.plans.growth.apiGateway.defaultBaseUrl
    SCALE_TENANT_API_ID = $config.plans.scale.apiGateway.apiId
    SCALE_TENANT_API_BASE_URL = $config.plans.scale.apiGateway.defaultBaseUrl
}

foreach ($fn in @("sf2-hybrid-pipeline", "Order-Creation-Lambda")) {
    $raw = aws lambda get-function-configuration --function-name $fn --region $Region --profile $Profile --query "Environment.Variables" --output json
    $obj = $raw | ConvertFrom-Json
    $merged = @{}
    $obj.PSObject.Properties | ForEach-Object { $merged[$_.Name] = $_.Value }
    foreach ($entry in $newVars.GetEnumerator()) {
        $merged[$entry.Key] = $entry.Value
    }
    $envFile = Join-Path $env:TEMP "lambda-env-$fn.json"
    @{ Variables = $merged } | ConvertTo-Json -Depth 5 | Out-File -FilePath $envFile -Encoding ascii
    aws lambda update-function-configuration --function-name $fn --region $Region --profile $Profile --environment "file://$envFile" --query "FunctionName" --output text
    Remove-Item $envFile -ErrorAction SilentlyContinue
    Write-Host "Updated $fn"
}

Write-Host "Done."
