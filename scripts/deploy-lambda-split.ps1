# Deploy split Zappora Lambdas (billing, preview, deploy, sf2 consumer) to account 343665659284
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$RoleArn = "arn:aws:iam::343665659284:role/service-role/Order-Creation-Lambda-role-7imqerpa"
$Bucket = "cdk-hnb659fds-assets-343665659284-us-east-1"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "zappora-backend"
$Package = Join-Path $Backend "package"
$Zip = Join-Path $Backend "lambda.zip"

$Functions = @(
    @{ Name = "zappora-billing-api"; Handler = "handlers.billing_handler.handler" },
    @{ Name = "zappora-preview-api"; Handler = "handlers.preview_handler.handler" },
    @{ Name = "zappora-deploy-api"; Handler = "handlers.deploy_handler.handler" },
    @{ Name = "zappora-sf2-sqs-consumer"; Handler = "sf2_sqs_consumer.handler" },
    @{ Name = "Order-Creation-Lambda"; Handler = "index.handler" }
)

Write-Host "Building Lambda package..."
$python = "python"
if (Test-Path "C:\Users\paygh\AppData\Local\Python\bin\python.exe") {
    $python = "C:\Users\paygh\AppData\Local\Python\bin\python.exe"
}

if (Test-Path $Package) { Remove-Item -Recurse -Force $Package }
New-Item -ItemType Directory -Path $Package | Out-Null

& $python -m pip install -r (Join-Path $Backend "requirements.txt") -t $Package -q
$dirsToCopy = @("api", "services", "agents", "handlers", "sf2", "tenant_runtime", "compliance", "identity", "store", "provisioning", "compilers", "schema")
foreach ($dir in $dirsToCopy) {
    $src = Join-Path $Backend $dir
    if (Test-Path $src) {
        Copy-Item -Recurse -Force $src -Destination $Package
    }
}
Copy-Item -Force (Join-Path $Backend "index.py"), (Join-Path $Backend "router.py"), (Join-Path $Backend "sf2_trigger.py"), (Join-Path $Backend "sf2_sqs_consumer.py") -Destination $Package

$configSrc = Join-Path $Root "config\plan-architecture.json"
$configDstDir = Join-Path $Package "config"
if (Test-Path $configSrc) {
    if (Test-Path $configDstDir -PathType Leaf) { Remove-Item $configDstDir -Force }
    New-Item -ItemType Directory -Path $configDstDir -Force | Out-Null
    Copy-Item -Force $configSrc -Destination (Join-Path $configDstDir "plan-architecture.json")
    Write-Host "  Bundled config/plan-architecture.json"
} else {
    Write-Warning "Missing config/plan-architecture.json - SF2 pipeline will fail at runtime"
}

if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Package "*") -DestinationPath $Zip -Force

$Key = "lambda/zappora-split-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
Write-Host "Uploading to s3://$Bucket/$Key ..."
aws s3 cp $Zip "s3://$Bucket/$Key" --profile $Profile --region $Region

foreach ($fn in $Functions) {
    $exists = $false
    try {
        aws lambda get-function --function-name $fn.Name --region $Region --profile $Profile --output text 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $exists = $true }
    } catch { }

    if (-not $exists) {
        Write-Host "Creating $($fn.Name) ..."
        aws lambda create-function `
            --function-name $fn.Name `
            --runtime python3.10 `
            --role $RoleArn `
            --handler $fn.Handler `
            --code "S3Bucket=$Bucket,S3Key=$Key" `
            --timeout 300 `
            --memory-size 512 `
            --region $Region --profile $Profile | Out-Null
    } else {
        Write-Host "Updating $($fn.Name) ..."
        aws lambda update-function-code --function-name $fn.Name --s3-bucket $Bucket --s3-key $Key --region $Region --profile $Profile | Out-Null
        aws lambda wait function-updated --function-name $fn.Name --region $Region --profile $Profile
        aws lambda update-function-configuration --function-name $fn.Name --handler $fn.Handler --region $Region --profile $Profile | Out-Null
        aws lambda wait function-updated --function-name $fn.Name --region $Region --profile $Profile
    }
}

Write-Host ""
Write-Host "Done. Next: run scripts\wire-split-api-routes.ps1 to point API Gateway routes to split Lambdas."
Write-Host "Set SF2_DEPLOY_QUEUE_URL on deploy/billing Lambdas and wire SQS trigger on zappora-sf2-sqs-consumer."
