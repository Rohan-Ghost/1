# Merge addon modules/features onto an existing live tenant (idempotent)
# Usage: powershell -File scripts\patch-tenant-modules.ps1 -TenantId tenant_test100926 -Modules inventory,email

param(
    [Parameter(Mandatory = $true)][string]$TenantId,
    [string[]]$Modules = @("inventory"),
    [string[]]$Features = @("inventory")
)

$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"

$keyFile = Join-Path $env:TEMP "tenant-patch-key.json"
@{ tenant_id = @{ S = $TenantId } } | ConvertTo-Json -Compress | Set-Content -Encoding ascii $keyFile

$item = aws dynamodb get-item `
    --table-name zappora-tenants `
    --key "file://$($keyFile.Replace('\','/'))" `
    --profile $Profile --region $Region --output json | ConvertFrom-Json

if (-not $item.Item) {
    Write-Error "Tenant $TenantId not found"
}

$modules = @{}
if ($item.Item.modules -and $item.Item.modules.M) {
    foreach ($entry in $item.Item.modules.M.PSObject.Properties) {
        if ($entry.Value.BOOL -ne $null) {
            $modules[$entry.Name] = $entry.Value.BOOL
        } elseif ($entry.Value.M) {
            $modules[$entry.Name] = @{}
            foreach ($sub in $entry.Value.M.PSObject.Properties) {
                if ($sub.Value.S) { $modules[$entry.Name][$sub.Name] = $sub.Value.S }
                elseif ($sub.Value.BOOL -ne $null) { $modules[$entry.Name][$sub.Name] = $sub.Value.BOOL }
            }
        }
    }
}
foreach ($mod in $Modules) {
    $modules[$mod] = $true
}

$features = @()
if ($item.Item.features -and $item.Item.features.L) {
    foreach ($f in $item.Item.features.L) { $features += $f.S }
}
foreach ($feat in $Features) {
    if ($features -notcontains $feat) { $features += $feat }
}

$exprFile = Join-Path $env:TEMP "tenant-patch-expr.json"
@{
    ":modules" = @{ M = @{} }
    ":features" = @{ L = @() }
} | Out-Null

# Build DynamoDB JSON manually for update
$modulesJson = "{"
$moduleParts = @()
foreach ($key in $modules.Keys) {
    $val = $modules[$key]
    if ($val -is [bool]) {
        $moduleParts += "`"$key`":{\"BOOL\":$($val.ToString().ToLower())}"
    }
}
$modulesJson = "{ $($moduleParts -join ',') }"
$featuresJson = "[" + (($features | ForEach-Object { "{`"S`":`"$_`"}" }) -join ',') + "]"

$updateFile = Join-Path $env:TEMP "tenant-patch-update.json"
@"
{
  "TableName": "zappora-tenants",
  "Key": { "tenant_id": { "S": "$TenantId" } },
  "UpdateExpression": "SET modules = :modules, features = :features, updated_at = :ts",
  "ExpressionAttributeValues": {
    ":modules": { "M": $(if ($moduleParts.Count) { "{ $($moduleParts -join ',') }" } else { "{}" }) },
    ":features": { "L": $(($features | ForEach-Object { "{`"S`":`"$_`"}" }) -join ',') },
    ":ts": { "S": "$((Get-Date).ToUniversalTime().ToString('o'))" }
  }
}
"@ | Set-Content -Encoding ascii $updateFile

Write-Host "Patching $TenantId modules=$($Modules -join ',') features=$($Features -join ',')"
# Use Python for reliable DynamoDB attribute formatting
& python -c @"
import boto3, json
from datetime import datetime, timezone
session = boto3.Session(profile_name='$Profile', region_name='$Region')
table = session.resource('dynamodb').Table('zappora-tenants')
item = table.get_item(Key={'tenant_id': '$TenantId'}).get('Item') or {}
modules = dict(item.get('modules') or {})
for m in '$($Modules -join ',')'.split(','):
    if m: modules[m] = True
features = list(item.get('features') or [])
for f in '$($Features -join ',')'.split(','):
    if f and f not in features: features.append(f)
table.update_item(
    Key={'tenant_id': '$TenantId'},
    UpdateExpression='SET modules = :m, features = :f, updated_at = :t',
    ExpressionAttributeValues={
        ':m': modules,
        ':f': features,
        ':t': datetime.now(timezone.utc).isoformat(),
    },
)
print('Patched', '$TenantId', 'modules=', modules, 'features=', features)
"@

Write-Host "Done."
