# Deploy Zappora Tenant Runtime — tables, Lambda, API routes, production runtime JS
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"
$ApiId = "umb7hbo965"
$Bucket = "zappora-previews-prod-sf1"

Write-Host "=== Tenant Runtime Deploy ==="

# 1. DynamoDB tables
Write-Host "`n[1/5] Deploying tenant-runtime CloudFormation stack ..."
aws cloudformation deploy `
    --template-file (Join-Path $Root "infra\cdk\tenant-runtime.yaml") `
    --stack-name zappora-tenant-runtime `
    --profile $Profile --region $Region --no-fail-on-empty-changeset

# 2. Upload production runtime assets to CloudFront origin bucket
Write-Host "`n[2/5] Uploading production runtime assets to S3 ..."
$runtimeDir = Join-Path $Root "frontend\runtime"
$runtimeFiles = @(
    "production-runtime.js",
    "production-domain-packs.js",
    "production-app-shell.js",
    "production-site-bridge.js",
    "production-shell.css",
    "production-runtime-loader.js",
    "production-mnc.css"
)
foreach ($file in $runtimeFiles) {
    $localPath = Join-Path $runtimeDir $file
    if (Test-Path $localPath) {
        $contentType = if ($file -like "*.css") { "text/css" } else { "application/javascript" }
        aws s3 cp $localPath "s3://$Bucket/runtime/$file" --content-type $contentType --profile $Profile --region $Region
        Write-Host "  Uploaded: $file"
    }
}

# Self-host Tailwind play CDN for production pages (avoids third-party CDN at runtime)
$vendorDir = Join-Path $runtimeDir "vendor"
$tailwindLocal = Join-Path $vendorDir "tailwind.min.js"
if (-not (Test-Path $tailwindLocal)) {
    New-Item -ItemType Directory -Force -Path $vendorDir | Out-Null
    Write-Host "  Downloading Tailwind play CDN to vendor/tailwind.min.js ..."
    Invoke-WebRequest -Uri "https://cdn.tailwindcss.com" -OutFile $tailwindLocal -UseBasicParsing
}
if (Test-Path $tailwindLocal) {
    aws s3 cp $tailwindLocal "s3://$Bucket/runtime/vendor/tailwind.min.js" --content-type "application/javascript" --profile $Profile --region $Region
    Write-Host "  Uploaded: vendor/tailwind.min.js"
}

# 3. Build + deploy Lambdas (reuse sf2 hybrid deploy package steps)
Write-Host "`n[3/5] Building Lambda package ..."
& (Join-Path $Root "scripts\deploy-sf2-hybrid-platform.ps1")

# 4. Wire tenant API routes on HTTP API
Write-Host "`n[4/5] Wiring tenant API routes ..."
$UnifiedArn = "arn:aws:lambda:us-east-1:386441242657:function:Order-Creation-Lambda"
$integrations = aws apigatewayv2 get-integrations --api-id $ApiId --region $Region --profile $Profile --output json | ConvertFrom-Json
$unifiedInt = ($integrations.Items | Where-Object { $_.IntegrationUri -like "*Order-Creation-Lambda*" }).IntegrationId
if (-not $unifiedInt) {
    $unifiedInt = aws apigatewayv2 create-integration --api-id $ApiId --integration-type AWS_PROXY `
        --integration-uri $UnifiedArn --payload-format-version "2.0" `
        --region $Region --profile $Profile --query IntegrationId --output text
}

$tenantRoutes = @(
    "GET /api/v1/apps/{tenantId}",
    "GET /api/v1/apps/{tenantId}/{proxy+}",
    "POST /api/v1/apps/{tenantId}/{proxy+}",
    "PUT /api/v1/apps/{tenantId}/{proxy+}",
    "PATCH /api/v1/apps/{tenantId}/{proxy+}",
    "DELETE /api/v1/apps/{tenantId}/{proxy+}"
)
$existing = aws apigatewayv2 get-routes --api-id $ApiId --region $Region --profile $Profile --output json | ConvertFrom-Json
foreach ($routeKey in $tenantRoutes) {
    $found = $existing.Items | Where-Object { $_.RouteKey -eq $routeKey }
    if ($found) {
        aws apigatewayv2 update-route --api-id $ApiId --route-id $found.RouteId `
            --target "integrations/$unifiedInt" --region $Region --profile $Profile | Out-Null
    } else {
        aws apigatewayv2 create-route --api-id $ApiId --route-key $routeKey `
            --target "integrations/$unifiedInt" --region $Region --profile $Profile | Out-Null
    }
    Write-Host "  Route: $routeKey"
}

Write-Host "`n[5/5] Tenant runtime deploy complete."
Write-Host "Tenant API base: https://umb7hbo965.execute-api.us-east-1.amazonaws.com/api/v1/apps/{tenantId}"
