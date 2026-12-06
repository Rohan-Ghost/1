# SES + Amazon Location IAM for Order-Creation-Lambda and place index provisioning
# Usage: $env:AWS_PROFILE = "zappora"; powershell -File scripts\setup-tenant-integrations-iam.ps1

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$AccountId = "343665659284"
$RoleName = "Order-Creation-Lambda-role-7imqerpa"
$PlaceIndex = "zappora-tenant-places"

Write-Host "=== Tenant integrations IAM + Location ==="
Write-Host "Account:" (aws sts get-caller-identity --profile $Profile --query Account --output text)

$policyFile = Join-Path $env:TEMP "zappora-tenant-integrations-policy.json"
@'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["ses:SendEmail", "ses:SendRawEmail"],
      "Resource": [
        "arn:aws:ses:us-east-1:343665659284:identity/zappora.co",
        "arn:aws:ses:us-east-1:343665659284:identity/noreply@zappora.co",
        "arn:aws:ses:us-east-1:343665659284:configuration-set/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["geo:SearchPlaceIndexForText"],
      "Resource": "arn:aws:geo:us-east-1:343665659284:place-index/zappora-tenant-places"
    }
  ]
}
'@ | Set-Content -Encoding ascii $policyFile

aws iam put-role-policy `
    --role-name $RoleName `
    --policy-name ZapporaTenantIntegrations `
    --policy-document "file://$policyFile" `
    --profile $Profile
Write-Host "Attached ZapporaTenantIntegrations to $RoleName"

$existing = aws location list-place-indexes --profile $Profile --region $Region --output json 2>$null | ConvertFrom-Json
$found = $false
if ($existing -and $existing.Entries) {
    foreach ($entry in $existing.Entries) {
        if ($entry.IndexName -eq $PlaceIndex) { $found = $true }
    }
}
if (-not $found) {
    Write-Host "Creating place index $PlaceIndex ..."
    aws location create-place-index `
        --index-name $PlaceIndex `
        --data-source "Esri" `
        --pricing-plan "RequestBasedUsage" `
        --description "Zappora tenant geocoding" `
        --profile $Profile --region $Region | Out-Null
    Write-Host "Created place index $PlaceIndex"
} else {
    Write-Host "Place index $PlaceIndex already exists"
}

Write-Host "Done."
