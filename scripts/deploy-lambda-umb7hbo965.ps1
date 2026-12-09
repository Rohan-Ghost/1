# Deploy zappora-backend to zappora-platform-api (HTTP API 6oz1e82lv9, account 343665659284).
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts\deploy-lambda-umb7hbo965.ps1
#
# Safety (Step 9 / Step 10 RCA):
#   - Builds for the Lambda runtime via scripts/build_lambda_package.py (never the host interpreter).
#   - Aborts BEFORE any AWS change if the package fails validation.
#   - Updates only Lambdas that exist; prints the previous CodeSha256 for rollback.
#   - Verifies the deployed CodeSha256 equals the local package, then smoke-tests.

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Account = "343665659284"
$LambdaFunctionName = if ($env:ZAPPORA_LAMBDA_NAME) { $env:ZAPPORA_LAMBDA_NAME } else { "zappora-platform-api" }
$ConsumerLambda = "zappora-sf2-trigger"
$OptionalLambdas = @("zappora-deploy-api", "sf2-hybrid-pipeline")
$ApiBase = "https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com"
$Root = Split-Path -Parent $PSScriptRoot
$Bucket = "cdk-hnb659fds-assets-343665659284-us-east-1"
$Zip = Join-Path $Root "build\zappora-platform-api.zip"

function Invoke-Aws([string[]]$AwsArgs) {
    $prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $out = & aws @AwsArgs --region $Region --profile $Profile 2>$null } finally { $ErrorActionPreference = $prev }
    if ($LASTEXITCODE -ne 0) { throw "aws $($AwsArgs[0..1] -join ' ') failed (exit $LASTEXITCODE)" }
    return $out
}

function Test-LambdaExists([string]$Name) {
    $prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & aws lambda get-function --function-name $Name --region $Region --profile $Profile --query "Configuration.FunctionName" --output text 2>$null | Out-Null; $ok = ($LASTEXITCODE -eq 0) } finally { $ErrorActionPreference = $prev }
    return $ok
}

# 0. Confirm account
$caller = Invoke-Aws @("sts", "get-caller-identity", "--query", "Account", "--output", "text")
if ($caller.Trim() -ne $Account) { throw "Wrong AWS account $caller (expected $Account). Aborting." }

$python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

# 0b. DynamoDB key schemas must match config (code is tested against config)
Write-Host "Checking DynamoDB key schemas against config/aws-production.json ..."
& $python (Join-Path $PSScriptRoot "check_dynamodb_key_schema.py") --profile $Profile
if ($LASTEXITCODE -ne 0) { throw "DynamoDB key schema drift. Update config + code before deploying." }

# 1. Build + validate (no AWS changes yet)
Write-Host "Building Lambda package for python3.12 / manylinux x86_64 ..."
$buildOut = & $python (Join-Path $PSScriptRoot "build_lambda_package.py") --output $Zip
if ($LASTEXITCODE -ne 0) { throw "Build/validation failed. Nothing was deployed." }
$LocalSha = (($buildOut | Where-Object { $_ -like "SHA256=*" }) -replace "^SHA256=", "").Trim()
Write-Host "  package: $Zip"
Write-Host "  sha256 : $LocalSha"

# 2. Resolve targets that exist; record rollback info
$Targets = @($LambdaFunctionName)
foreach ($name in $OptionalLambdas + @($ConsumerLambda)) {
    if (Test-LambdaExists $name) { $Targets += $name } else { Write-Warning "Skipping $name (does not exist)" }
}
if (-not (Test-LambdaExists $LambdaFunctionName)) { throw "$LambdaFunctionName does not exist. Aborting." }
# SF2 stage Lambdas share this package but MUST run their own handler (never index.handler).
$StageHandlers = @{}
((Get-Content (Join-Path $Root "config\aws-production.json") -Raw -Encoding UTF8) | ConvertFrom-Json).sf2StageHandlers.PSObject.Properties |
    Where-Object { -not $_.Name.StartsWith("_") } | ForEach-Object { $StageHandlers[$_.Name] = $_.Value }
$StageTargets = @()
foreach ($name in $StageHandlers.Keys) {
    if (Test-LambdaExists $name) { $StageTargets += $name } else { Write-Warning "Skipping stage $name (does not exist)" }
}
Write-Host "Rollback info (previous CodeSha256 / Handler):"
foreach ($fn in $Targets + $StageTargets) {
    $prev = Invoke-Aws @("lambda", "get-function-configuration", "--function-name", $fn, "--query", "[CodeSha256,Handler]", "--output", "text")
    Write-Host "  $fn = $prev"
}

# 3. Upload + update code
$Key = "lambda/zappora-unified-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
Write-Host "Uploading to s3://$Bucket/$Key ..."
Invoke-Aws @("s3", "cp", $Zip, "s3://$Bucket/$Key") | Out-Null
foreach ($fn in $Targets + $StageTargets) {
    Write-Host "Updating code: $fn"
    Invoke-Aws @("lambda", "update-function-code", "--function-name", $fn, "--s3-bucket", $Bucket, "--s3-key", $Key) | Out-Null
    Invoke-Aws @("lambda", "wait", "function-updated", "--function-name", $fn) | Out-Null
    $deployed = (Invoke-Aws @("lambda", "get-function-configuration", "--function-name", $fn, "--query", "CodeSha256", "--output", "text")).Trim()
    if ($deployed -ne $LocalSha) { throw "$fn CodeSha256 $deployed != local $LocalSha" }
}
foreach ($fn in $StageTargets) {
    Write-Host "Setting handler: $fn -> $($StageHandlers[$fn])"
    Invoke-Aws @("lambda", "update-function-configuration", "--function-name", $fn, "--handler", $StageHandlers[$fn]) | Out-Null
    Invoke-Aws @("lambda", "wait", "function-updated", "--function-name", $fn) | Out-Null
}
if ($Targets -contains $ConsumerLambda) {
    Invoke-Aws @("lambda", "update-function-configuration", "--function-name", $ConsumerLambda, "--handler", "sf2_queue_consumer.handler") | Out-Null
    Invoke-Aws @("lambda", "wait", "function-updated", "--function-name", $ConsumerLambda) | Out-Null
}

# 4. Production env flags (merged into existing env; values are never printed)
$ProdEnvKeys = @{
    "ZAPPORA_PRODUCTION_AUTH" = "true"
    "SF2_QUALITY_GATE_STRICT" = "true"
    "SF2_BYPASS_WHATSAPP_GATE" = "true"
    "SF2_TENANT_AMPLIFY_APP_ID" = "dwsc929pwn9h7"
    "SF2_STATE_MACHINE_ARN_V2" = "arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2"
}
$IntegrationKeys = @(
    "SES_FROM_EMAIL", "SES_REGION", "AMAZON_LOCATION_PLACE_INDEX", "LOCATION_REGION", "LOCATION_BIAS_COUNTRY",
    "GROWTH_TENANT_API_BASE_URL", "GROWTH_TENANT_API_ID", "LAUNCH_TENANT_API_BASE_URL", "LAUNCH_TENANT_API_ID",
    "SCALE_TENANT_API_BASE_URL", "SCALE_TENANT_API_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET",
    "WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "WHATSAPP_QUALITY_GATE_PHONE",
    "COGNITO_USER_POOL_ID", "COGNITO_APP_CLIENT_ID", "COGNITO_REGION"
)
$sourceVars = @{}
(Invoke-Aws @("lambda", "get-function-configuration", "--function-name", $LambdaFunctionName, "--query", "Environment.Variables", "--output", "json") | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $sourceVars[$_.Name] = $_.Value }
# Stage Lambdas run the feature quality gate (SES/WhatsApp/Location) and need the same flags + integration keys.
foreach ($fn in $Targets + $StageTargets) {
    $vars = @{}
    (Invoke-Aws @("lambda", "get-function-configuration", "--function-name", $fn, "--query", "Environment.Variables", "--output", "json") | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $vars[$_.Name] = $_.Value }
    foreach ($k in $ProdEnvKeys.Keys) { $vars[$k] = $ProdEnvKeys[$k] }
    if ($fn -ne $LambdaFunctionName) { foreach ($k in $IntegrationKeys) { if ($sourceVars[$k]) { $vars[$k] = $sourceVars[$k] } } }
    $envFile = Join-Path $env:TEMP "zappora-lambda-env-$fn.json"
    @{ Variables = $vars } | ConvertTo-Json -Compress | Set-Content -Encoding ascii $envFile
    try {
        Invoke-Aws @("lambda", "update-function-configuration", "--function-name", $fn, "--environment", "file://$($envFile.Replace('\','/'))") | Out-Null
        Invoke-Aws @("lambda", "wait", "function-updated", "--function-name", $fn) | Out-Null
    } finally {
        Remove-Item $envFile -ErrorAction SilentlyContinue
    }
}

# 5. Smoke tests (fail loudly)
Write-Host "Smoke tests ..."
$failed = $false
& $python (Join-Path $PSScriptRoot "check_sf2_stage_handlers.py") --profile $Profile
if ($LASTEXITCODE -ne 0) { Write-Error "SF2 stage handler check failed."; $failed = $true }
foreach ($path in @("/payments/create-order", "/api/v1/onboarding")) {
    try {
        $r = Invoke-WebRequest -Uri "$ApiBase$path" -Method Options -UseBasicParsing -Headers @{
            "Origin" = "https://zappora.co"; "Access-Control-Request-Method" = "POST"; "Access-Control-Request-Headers" = "authorization,content-type"
        }
        Write-Host "  OPTIONS $path -> $($r.StatusCode)"
    } catch {
        Write-Error "  OPTIONS $path failed: $($_.Exception.Message)"; $failed = $true
    }
}
if ($failed) {
    Write-Error "Smoke test failed. Check /aws/lambda/$LambdaFunctionName and roll back to the CodeSha256 printed above."
    exit 1
}
Write-Host "Done. $LambdaFunctionName = $LocalSha"
