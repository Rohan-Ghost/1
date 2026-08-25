# Wire HTTP API umb7hbo965 routes to split Zappora Lambdas
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "386441242657"
$ApiId = "umb7hbo965"

$BillingArn = "arn:aws:lambda:${Region}:${AccountId}:function:zappora-billing-api"
$PreviewArn = "arn:aws:lambda:${Region}:${AccountId}:function:zappora-preview-api"
$DeployArn = "arn:aws:lambda:${Region}:${AccountId}:function:zappora-deploy-api"

function Get-OrCreateIntegration($name, $lambdaArn) {
    $integrations = aws apigatewayv2 get-integrations --api-id $ApiId --region $Region --profile $Profile --output json | ConvertFrom-Json
    $found = $integrations.Items | Where-Object { $_.IntegrationUri -eq $lambdaArn }
    if ($found) { return $found.IntegrationId }

    Write-Host "Creating integration $name ..."
    $id = aws apigatewayv2 create-integration `
        --api-id $ApiId `
        --integration-type AWS_PROXY `
        --integration-uri $lambdaArn `
        --payload-format-version "2.0" `
        --region $Region --profile $Profile `
        --query IntegrationId --output text

    aws lambda add-permission `
        --function-name ($lambdaArn.Split(":")[-1]) `
        --statement-id "apigw-$ApiId-$name" `
        --action lambda:InvokeFunction `
        --principal apigateway.amazonaws.com `
        --source-arn "arn:aws:execute-api:${Region}:${AccountId}:${ApiId}/*" `
        --region $Region --profile $Profile 2>$null | Out-Null

    return $id.Trim()
}

$billingInt = Get-OrCreateIntegration "billing" $BillingArn
$previewInt = Get-OrCreateIntegration "preview" $PreviewArn
$deployInt = Get-OrCreateIntegration "deploy" $DeployArn

$routeMap = @{
    "POST /signup" = $billingInt
    "POST /payments/create-order" = $billingInt
    "POST /payments/verify" = $billingInt
    "POST /webhooks/razorpay" = $billingInt
    "POST /api/v1/billing/trial" = $billingInt
    "POST /api/v1/billing/contact-sales" = $billingInt
    "GET /api/v1/preview/proxy" = $previewInt
    "GET /api/v1/preview/status" = $previewInt
    "POST /api/v1/preview" = $previewInt
    "POST /api/v1/preview/generate" = $previewInt
    "POST /api/v1/onboarding" = $deployInt
    "POST /api/v1/domains/validate" = $deployInt
    "POST /api/v1/deploy" = $deployInt
    "GET /api/v1/deploy/{deploymentId}" = $deployInt
    "GET /api/v1/deploy/{deploymentId}/artifacts/{artifactType}" = $deployInt
}

$routes = aws apigatewayv2 get-routes --api-id $ApiId --region $Region --profile $Profile --output json | ConvertFrom-Json

foreach ($entry in $routeMap.GetEnumerator()) {
    $routeKey = $entry.Key
    $integrationId = $entry.Value
    $found = $routes.Items | Where-Object { $_.RouteKey -eq $routeKey }
    if ($found) {
        Write-Host "Updating route $routeKey -> integration $integrationId"
        aws apigatewayv2 update-route --api-id $ApiId --route-id $found.RouteId `
            --target "integrations/$integrationId" --region $Region --profile $Profile | Out-Null
    } else {
        Write-Host "Creating route $routeKey"
        aws apigatewayv2 create-route --api-id $ApiId --route-key $routeKey `
            --target "integrations/$integrationId" --region $Region --profile $Profile | Out-Null
    }
}

Write-Host "API routes wired to split Lambdas."
