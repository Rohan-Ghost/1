# Create/update CloudFront Response Headers Policy and attach to Zappora distributions.
# Account: 386441242657 | Region: us-east-1 | Profile: zappora

param(
    [string]$Profile = "zappora",
    [string]$Region = "us-east-1"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$ConfigPath = Join-Path $Root "infra\cloudfront-response-headers-policy.json"
$Config = Get-Content $ConfigPath -Raw | ConvertFrom-Json
$PolicyName = $Config.Name

function Write-JsonFileNoBom {
    param([string]$Path, [object]$Object, [int]$Depth = 10)
    $json = $Object | ConvertTo-Json -Depth $Depth -Compress:$false
    $utf8NoBom = New-Object System.Text.UTF8Encoding $false
    [System.IO.File]::WriteAllText($Path, $json, $utf8NoBom)
}

function Get-PolicyConfigObject {
    return [ordered]@{
        Name = $Config.Name
        Comment = $Config.Comment
        SecurityHeadersConfig = $Config.SecurityHeadersConfig
        CustomHeadersConfig = $Config.CustomHeadersConfig
    }
}

function Get-OrCreateResponseHeadersPolicyId {
    param([string]$Name)

    $listJson = aws cloudfront list-response-headers-policies `
        --type custom `
        --profile $Profile `
        --output json | ConvertFrom-Json

    $existing = $null
    foreach ($item in ($listJson.ResponseHeadersPolicyList.Items | Where-Object { $_ })) {
        if ($item.ResponseHeadersPolicy.ResponseHeadersPolicyConfig.Name -eq $Name) {
            $existing = $item.ResponseHeadersPolicy.Id
            break
        }
    }

    $policyConfig = Get-PolicyConfigObject
    $tmpFile = Join-Path $env:TEMP "cf-rhp-$Name.json"
    Write-JsonFileNoBom -Path $tmpFile -Object $policyConfig

    if ($existing) {
        Write-Host "  Updating existing policy $Name ($existing) ..."
        $etag = aws cloudfront get-response-headers-policy-config `
            --id $existing `
            --profile $Profile `
            --query ETag `
            --output text

        aws cloudfront update-response-headers-policy `
            --id $existing `
            --if-match $etag `
            --response-headers-policy-config "file://$($tmpFile -replace '\\','/')" `
            --profile $Profile | Out-Null

        return $existing
    }

    Write-Host "  Creating policy $Name ..."
    $created = aws cloudfront create-response-headers-policy `
        --response-headers-policy-config "file://$($tmpFile -replace '\\','/')" `
        --profile $Profile `
        --query "ResponseHeadersPolicy.Id" `
        --output text

    if (-not $created) {
        throw "Failed to create CloudFront response headers policy."
    }

    return $created
}

function Set-BehaviorResponseHeadersPolicy {
    param(
        [object]$Behavior,
        [string]$PolicyId
    )
    if ($Behavior.PSObject.Properties.Name -contains 'ResponseHeadersPolicyId') {
        $Behavior.ResponseHeadersPolicyId = $PolicyId
    } else {
        $Behavior | Add-Member -NotePropertyName ResponseHeadersPolicyId -NotePropertyValue $PolicyId -Force
    }
}

function Attach-PolicyToDistribution {
    param(
        [string]$DistributionId,
        [string]$PolicyId
    )

    Write-Host "Attaching policy to distribution $DistributionId ..."
    $etag = aws cloudfront get-distribution-config --id $DistributionId --profile $Profile --query ETag --output text
    $configJson = aws cloudfront get-distribution-config --id $DistributionId --profile $Profile --output json | ConvertFrom-Json
    $config = $configJson.DistributionConfig

    Set-BehaviorResponseHeadersPolicy -Behavior $config.DefaultCacheBehavior -PolicyId $PolicyId

    if ($config.CacheBehaviors -and $config.CacheBehaviors.Items) {
        foreach ($behavior in $config.CacheBehaviors.Items) {
            Set-BehaviorResponseHeadersPolicy -Behavior $behavior -PolicyId $PolicyId
        }
    }

    $tmpFile = Join-Path $env:TEMP "cf-dist-$DistributionId.json"
    Write-JsonFileNoBom -Path $tmpFile -Object $config -Depth 20

    try {
        aws cloudfront update-distribution `
            --id $DistributionId `
            --if-match $etag `
            --distribution-config "file://$($tmpFile -replace '\\','/')" `
            --profile $Profile | Out-Null
        Write-Host "  Attached to $DistributionId"
    } catch {
        if ($_.Exception.Message -match 'Free pricing plan') {
            Write-Host "  Skipped $DistributionId (CloudFront Free tier does not support response headers policies)."
        } else {
            throw
        }
    }
}

function Get-AmplifyCloudFrontDistributionIds {
    param([string]$AppId, [string]$Domain)

    $ids = @()
    try {
        $app = aws amplify get-app --app-id $AppId --profile $Profile --region $Region --output json | ConvertFrom-Json
        if ($app.app.defaultDomain) {
            $cfDomain = $app.app.defaultDomain
            $match = aws cloudfront list-distributions --profile $Profile --output json | ConvertFrom-Json
            foreach ($item in $match.DistributionList.Items) {
                if ($item.DomainName -eq $cfDomain) {
                    $ids += $item.Id
                }
            }
        }
    } catch {
        Write-Host "  Could not resolve Amplify default domain distribution."
    }

    try {
        $associations = aws amplify list-domain-associations `
            --app-id $AppId `
            --profile $Profile `
            --region $Region `
            --output json | ConvertFrom-Json

        foreach ($assoc in $associations.domainAssociations) {
            if ($Domain -and $assoc.domainName -ne $Domain) { continue }
            foreach ($sub in $assoc.subDomains) {
                $dns = $sub.dnsRecord
                if (-not $dns) { continue }
                $match = aws cloudfront list-distributions --profile $Profile --output json | ConvertFrom-Json
                foreach ($item in $match.DistributionList.Items) {
                    if ($item.DomainName -eq $dns -and $ids -notcontains $item.Id) {
                        $ids += $item.Id
                    }
                }
            }
        }
    } catch {
        Write-Host "  Could not resolve custom domain CloudFront distributions."
    }

    return $ids
}

Write-Host "=== CloudFront Security Headers ==="
$policyId = Get-OrCreateResponseHeadersPolicyId -Name $PolicyName
Write-Host "Policy ID: $policyId"

$distributionIds = [System.Collections.Generic.HashSet[string]]::new()
foreach ($distId in $Config.DistributionIds) { [void]$distributionIds.Add($distId) }

if ($Config.AmplifyAppId) {
    $amplifyIds = Get-AmplifyCloudFrontDistributionIds -AppId $Config.AmplifyAppId -Domain $Config.AmplifyDomain
    foreach ($distId in $amplifyIds) { [void]$distributionIds.Add($distId) }
}

foreach ($distId in $distributionIds) {
    Attach-PolicyToDistribution -DistributionId $distId -PolicyId $policyId
}

Write-Host "Done. Security headers policy applied to $($distributionIds.Count) CloudFront distribution(s)."
