# Merge .env + production config into Lambda environment variables (does not wipe existing keys)
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Root = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $Root ".env"
$AwsConfig = Get-Content (Join-Path $Root "config\aws-production.json") -Raw | ConvertFrom-Json

$vars = @{
    ALLOWED_ORIGIN = "https://zappora.co"
    ZAPPORA_FRONTEND_URL = "https://zappora.co"
    METRICS_NAMESPACE = "Zappora/API"
    PAYMENTS_TABLE = $AwsConfig.dynamodb.paymentsTable
    DEPLOYMENTS_TABLE = $AwsConfig.dynamodb.deploymentsTable
    PLANS_TABLE = $AwsConfig.dynamodb.plansTable
    TABLE_NAME = $AwsConfig.dynamodb.earlyAccessTable
    ONBOARDING_TABLE = $AwsConfig.dynamodb.onboardingTable
    COGNITO_USER_POOL_ID = $AwsConfig.cognito.userPoolId
    COGNITO_APP_CLIENT_ID = $AwsConfig.cognito.appClientId
    COGNITO_REGION = $AwsConfig.cognito.region
    AMPLIFY_APP_ID = $AwsConfig.amplify.appId
    CLOUDFRONT_DISTRIBUTION_IDS = ($AwsConfig.cloudFront.distributionIds -join ",")
    ROUTE53_HOSTED_ZONE_ID = $AwsConfig.route53.hostedZoneId
    PRODUCTION_STATE_MACHINE_NAME = $AwsConfig.stepFunctions.productionDeployment
    PRODUCTION_STATE_MACHINE_ARN = $AwsConfig.stepFunctions.productionDeploymentArn
    PREVIEW_STATE_MACHINE_NAME = $AwsConfig.stepFunctions.previewPipeline
    PREVIEW_JOBS_TABLE = "SF1-Preview-ZapporaJobs-completed-Previews"
    RAZORPAY_KEY_ID = $AwsConfig.razorpay.keyId
    SF2_DEPLOY_QUEUE_URL = "https://sqs.us-east-1.amazonaws.com/386441242657/zappora-sf2-deploy.fifo"
}

if (Test-Path $EnvFile) {
    Get-Content $EnvFile | ForEach-Object {
        if ($_ -match '^\s*([^#=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $val = $matches[2].Trim()
            if ($val) { $vars[$key] = $val }
        }
    }
}

$functions = @(
    "Order-Creation-Lambda",
    "zappora-billing-api",
    "zappora-preview-api",
    "zappora-deploy-api",
    "zappora-sf2-sqs-consumer"
)

$envJson = @{ Variables = $vars } | ConvertTo-Json -Compress
$envFile = Join-Path $env:TEMP "zappora-lambda-env.json"
[System.IO.File]::WriteAllText($envFile, (@{ Variables = $vars } | ConvertTo-Json -Depth 3), (New-Object System.Text.UTF8Encoding $false))
$envFileUri = "file://" + ($envFile -replace '\\', '/')

foreach ($fn in $functions) {
    try {
        aws lambda update-function-configuration `
            --function-name $fn `
            --environment $envFileUri `
            --region $Region --profile $Profile | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "update failed" }
        aws lambda wait function-updated --function-name $fn --region $Region --profile $Profile
        Write-Host "Restored env on $fn"
    } catch {
        Write-Host "Failed $fn"
    }
}

Write-Host "Done."
