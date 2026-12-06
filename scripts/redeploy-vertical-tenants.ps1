# Redeploy existing tenants for a vertical so CloudFront /live/{id}/ picks up new runtime JS.
# Usage: $env:AWS_PROFILE = "zappora"; .\scripts\redeploy-vertical-tenants.ps1 -Vertical food -Count 2

param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("food", "retail", "beauty", "fitness", "education", "field", "real_estate", "business")]
    [string]$Vertical,

    [int]$Count = 2
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Table = "zappora-tenants"
$SfnArn = "arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment"

Write-Host "Finding up to $Count live tenants for vertical '$Vertical' ..."
$valuesFile = Join-Path $env:TEMP "zappora-redeploy-values.json"
@{ ":live" = @{ "S" = "live" }; ":v" = @{ "S" = $Vertical } } | ConvertTo-Json -Compress | Set-Content -Encoding ascii $valuesFile
$namesFile = Join-Path $env:TEMP "zappora-redeploy-names.json"
'{"#s":"status"}' | Set-Content -Encoding ascii $namesFile

$raw = aws dynamodb scan `
    --table-name $Table `
    --filter-expression "#s = :live AND vertical = :v" `
    --expression-attribute-names "file://$($namesFile.Replace('\','/'))" `
    --expression-attribute-values "file://$($valuesFile.Replace('\','/'))" `
    --profile $Profile `
    --region $Region `
    --output json | ConvertFrom-Json

$items = @($raw.Items | Select-Object -First $Count)
if (-not $items.Count) {
    Write-Warning "No live tenants found for vertical '$Vertical'. Try listing tenants or redeploy by project_id manually."
    exit 0
}

foreach ($item in $items) {
    $tenantId = $item.tenant_id.S
    $projectId = if ($item.project_id) { $item.project_id.S } else { $null }
    Write-Host "Triggering SF2 redeploy for tenant $tenantId (project $projectId) ..."
    $inputObj = @{
        source = "vertical_redeploy"
        tenantId = $tenantId
        project_id = $projectId
        vertical = $Vertical
        redeployRuntimeOnly = $true
    }
    $inputFile = Join-Path $env:TEMP "zappora-sfn-input-$tenantId.json"
    $inputObj | ConvertTo-Json -Compress | Set-Content -Encoding ascii $inputFile
    aws stepfunctions start-execution `
        --state-machine-arn $SfnArn `
        --name "redeploy-$Vertical-$tenantId-$(Get-Date -Format 'yyyyMMddHHmmss')" `
        --input "file://$($inputFile.Replace('\','/'))" `
        --profile $Profile `
        --region $Region | Out-Null
}

Write-Host "Started $($items.Count) redeploy execution(s). Monitor Step Functions console."
