# Remove leftover Zappora resources in AWS account 723619975529 (sandbox).
# Run AFTER CloudFormation stack delete completes. Requires AWS CLI + account 723619975529 credentials.

$ErrorActionPreference = "Continue"
$Region = "us-east-1"

Write-Host "Account:" (aws sts get-caller-identity --query Account --output text)
if ((aws sts get-caller-identity --query Account --output text) -ne "723619975529") {
    Write-Warning "Expected account 723619975529. Aborting."
    exit 1
}

$Tables = @(
    "zappora-early-access",
    "zappora-deployments",
    "zappora-onboarding",
    "zappora-payments",
    "zappora-plans"
)

foreach ($table in $Tables) {
    Write-Host "Deleting DynamoDB table $table ..."
    aws dynamodb delete-table --table-name $table --region $Region 2>&1
}

Write-Host "Deleting Step Function sf2-production-deployment (if exists) ..."
$sfArn = aws stepfunctions list-state-machines --region $Region `
    --query "stateMachines[?name=='sf2-production-deployment'].stateMachineArn" --output text
if ($sfArn) {
    aws stepfunctions delete-state-machine --state-machine-arn $sfArn --region $Region 2>&1
}

Write-Host "Deleting REST API jwhezs3ubc (if exists) ..."
aws apigateway delete-rest-api --rest-api-id jwhezs3ubc --region $Region 2>&1

Write-Host "Done. Verify with:"
Write-Host "  aws dynamodb list-tables --region $Region"
Write-Host "  aws lambda list-functions --region $Region --query 'Functions[?contains(FunctionName,`Zappora`)].FunctionName'"
