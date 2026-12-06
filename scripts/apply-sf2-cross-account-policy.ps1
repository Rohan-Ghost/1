# Apply on AWS account 343665659284 (production) ONLY if your API Lambda runs there
# and sf2-production-deployment is in the same account.
#
# 1. Sign in to account 343665659284
# 2. Find the Lambda execution role behind HTTP API umb7hbo965:
#    API Gateway -> umb7hbo965 -> Integrations -> Lambda -> Role name
# 3. Replace REPLACE_WITH_UMB7HBO965_LAMBDA_EXECUTION_ROLE in sf2-cross-account-resource-policy.json
# 4. Step Functions -> sf2-production-deployment -> Permissions -> Add resource-based policy
#    OR attach states:StartExecution + states:DescribeExecution on sf2 to the Lambda role directly (preferred same-account).
#
# REMOVE any policy that allowed arn:aws:iam::723619975529:role/amplify-zapporanewlanding-* (sandbox account).

$PolicyFile = Join-Path $PSScriptRoot "sf2-cross-account-resource-policy.json"
Write-Host "Production sf2 resource policy (account 343665659284):"
Get-Content $PolicyFile
Write-Host ""
Write-Host "Razorpay webhook URL:"
Write-Host "  https://umb7hbo965.execute-api.us-east-1.amazonaws.com/webhooks/razorpay"
