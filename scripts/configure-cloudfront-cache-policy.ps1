# Apply CloudFront cache behaviors for Zappora preview/generated static assets
$ErrorActionPreference = "Stop"
$Profile = if ($env:AWS_PROFILE) { $env:AWS_PROFILE } else { "zappora" }
$Region = "us-east-1"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "infra\cloudfront-cache-policy.json"
$Config = Get-Content $ConfigPath | ConvertFrom-Json

$ManagedCacheOptimized = "658327ea-f89d-4fab-a63d-7e88639e58f6"

foreach ($distId in $Config.DistributionIds) {
    Write-Host "Updating distribution $distId ..."
    $etag = aws cloudfront get-distribution-config --id $distId --profile $Profile --query ETag --output text
    $configJson = aws cloudfront get-distribution-config --id $distId --profile $Profile --output json | ConvertFrom-Json
    $config = $configJson.DistributionConfig

    $behaviors = @($config.CacheBehaviors.Items)
    $patterns = @(
        @{ Path = "/assets/*"; TTL = 31536000 },
        @{ Path = "/preview/*"; TTL = 300 },
        @{ Path = "/apps/*"; TTL = 3600 }
    )

    foreach ($pattern in $patterns) {
        $existing = $behaviors | Where-Object { $_.PathPattern -eq $pattern.Path }
        $behavior = @{
            PathPattern = $pattern.Path
            TargetOriginId = $config.Origins.Items[0].Id
            ViewerProtocolPolicy = "redirect-to-https"
            AllowedMethods = @{
                Quantity = 2
                Items = @("GET", "HEAD")
                CachedMethods = @{ Quantity = 2; Items = @("GET", "HEAD") }
            }
            Compress = $true
            CachePolicyId = $ManagedCacheOptimized
            OriginRequestPolicyId = "88a5eaf4-2fd4-4709-b370-b4c650ea3fcf"
        }
        if ($existing) {
            $idx = [array]::IndexOf($behaviors.PathPattern, $pattern.Path)
            $behaviors[$idx] = $behavior
        } else {
            $behaviors += $behavior
        }
    }

    $config.CacheBehaviors = @{
        Quantity = $behaviors.Count
        Items = $behaviors
    }

    if ($Config.OriginShield.Enabled) {
        foreach ($origin in $config.Origins.Items) {
            $origin.OriginShield = @{ Enabled = $true; OriginShieldRegion = $Config.OriginShield.Region }
        }
    }

    $tmpFile = Join-Path $env:TEMP "cf-config-$distId.json"
    $config | ConvertTo-Json -Depth 20 | Set-Content -Encoding utf8 $tmpFile
    aws cloudfront update-distribution --id $distId --if-match $etag --distribution-config "file://$tmpFile" --profile $Profile | Out-Null
    Write-Host "  Updated cache behaviors for $distId"
}

Write-Host "Done. Verify cache hit ratio in CloudWatch after 24h."
