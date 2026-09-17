# Configure Zappora in AWS account 386441242657 (profile: zappora)
$ErrorActionPreference = "Stop"
$Profile = "zappora"
$Region = "us-east-1"
$ApiId = "umb7hbo965"
$LambdaName = "Order-Creation-Lambda"
$LambdaArn = "arn:aws:lambda:us-east-1:386441242657:function:Order-Creation-Lambda"
$RoleName = "Order-Creation-Lambda-role-7imqerpa"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

# DynamoDB tables for deploy/onboarding tracking
$tables = @(
    @{ Name = "zappora-deployments"; Key = "deployment_id" },
    @{ Name = "zappora-onboarding"; Key = "workspace_id" }
)
foreach ($t in $tables) {
    $tableExists = $false
    try {
        aws dynamodb describe-table --table-name $t.Name --region $Region --profile $Profile --output text 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { $tableExists = $true }
    } catch { }
    if (-not $tableExists) {
        Write-Host "Creating table $($t.Name) ..."
        aws dynamodb create-table --table-name $t.Name --billing-mode PAY_PER_REQUEST --region $Region --profile $Profile `
            --attribute-definitions AttributeName=$($t.Key),AttributeType=S `
            --key-schema AttributeName=$($t.Key),KeyType=HASH
        aws dynamodb wait table-exists --table-name $t.Name --region $Region --profile $Profile
    }
}

# IAM: Step Functions access for unified API Lambda
$sfPolicy = @{
    Version = "2012-10-17"
    Statement = @(
        @{
            Effect = "Allow"
            Action = @("states:StartExecution", "states:DescribeExecution")
            Resource = @(
                "arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment",
                "arn:aws:states:us-east-1:386441242657:execution:sf2-production-deployment:*",
                "arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment-v2",
                "arn:aws:states:us-east-1:386441242657:execution:sf2-production-deployment-v2:*"
            )
        }
    )
} | ConvertTo-Json -Depth 5
$sfPolicyFile = Join-Path $env:TEMP "zappora-sf-policy.json"
$sfPolicy | Set-Content -Encoding utf8 $sfPolicyFile
aws iam put-role-policy --role-name $RoleName --policy-name ZapporaStepFunctionsAccess --policy-document "file://$sfPolicyFile" --profile $Profile

# API Gateway invoke permission
aws lambda add-permission --function-name $LambdaName --statement-id "apigw-umb7hbo965-all" `
    --action lambda:InvokeFunction --principal apigateway.amazonaws.com `
    --source-arn "arn:aws:execute-api:us-east-1:386441242657:${ApiId}/*" `
    --region $Region --profile $Profile 2>$null

# CORS: allow Razorpay webhook signature header
aws apigatewayv2 update-api --api-id $ApiId --region $Region --profile $Profile `
    --cors-configuration "AllowCredentials=true,AllowHeaders=authorization,content-type,x-razorpay-signature,AllowMethods=GET,POST,OPTIONS,AllowOrigins=https://zappora.co,https://www.zappora.co"

# Routes -> Order-Creation-Lambda (integration xeokrnh)
$integrationId = "xeokrnh"
$routes = @(
    "POST /payments/verify",
    "POST /api/v1/onboarding",
    "POST /api/v1/billing/trial",
    "POST /api/v1/billing/contact-sales",
    "POST /api/v1/domains/validate",
    "POST /api/v1/deploy",
    "GET /api/v1/deploy/{deploymentId}",
    "POST /signup",
    "OPTIONS /payments/create-order",
    "OPTIONS /webhooks/razorpay"
)

$existing = aws apigatewayv2 get-routes --api-id $ApiId --region $Region --profile $Profile --output json | ConvertFrom-Json
foreach ($routeKey in $routes) {
    $found = $existing.Items | Where-Object { $_.RouteKey -eq $routeKey }
    if ($found) {
        Write-Host "Route exists: $routeKey"
        continue
    }
    Write-Host "Creating route $routeKey"
    aws apigatewayv2 create-route --api-id $ApiId --route-key $routeKey --target "integrations/$integrationId" --region $Region --profile $Profile
}

# Point webhook integration to same Lambda as create-order
aws apigatewayv2 update-integration --api-id $ApiId --integration-id hfeamfa --integration-uri $LambdaArn --region $Region --profile $Profile

Write-Host "Configuration script complete."
